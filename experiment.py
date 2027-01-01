"""Central experiment state.

The planner's "single source of truth": every mutation goes through a command
method that snapshots the experiment first, so undo/redo and replay are exact by
construction.  Nothing in this module imports Qt; the UI subscribes to change
notifications and renders.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import chemistry, simulation
from .apparatus import Connection, PortRef, can_connect, port_kind
from .catalog import APPARATUS_BY_ID, reagent as get_reagent
from .species import SPECIES, Phase
from .vessel import Vessel, new_id

DEFAULT_SAVE = Path.home() / ".chemlab" / "experiment.json"
MAX_HISTORY = 80


@dataclass(slots=True)
class ExperimentSettings:
    safety_mode: bool = True
    hood_on: bool = True
    faucet_on: bool = False
    snap_to_grid: bool = True
    show_grid: bool = False
    show_ports: bool = True
    show_environment: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "safety_mode": self.safety_mode,
            "hood_on": self.hood_on,
            "faucet_on": self.faucet_on,
            "snap_to_grid": self.snap_to_grid,
            "show_grid": self.show_grid,
            "show_ports": self.show_ports,
            "show_environment": self.show_environment,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExperimentSettings":
        settings = cls()
        for key in (
            "safety_mode", "hood_on", "faucet_on", "snap_to_grid",
            "show_grid", "show_ports", "show_environment",
        ):
            if key in data:
                setattr(settings, key, bool(data[key]))
        return settings


@dataclass(slots=True)
class LogEntry:
    time_s: float
    kind: str
    text: str


@dataclass(slots=True)
class LabEvent:
    """Transient notification for the view (pours, dispenses, relief)."""

    id: int
    kind: str
    payload: dict[str, Any]
    at_s: float


@dataclass(slots=True)
class Command:
    kind: str
    payload: dict[str, Any] = field(default_factory=dict)
    at_s: float = 0.0


class Experiment:
    def __init__(self) -> None:
        self.vessels: list[Vessel] = []
        self.connections: list[Connection] = []
        self.selected_id: str | None = None
        self.settings = ExperimentSettings()
        self.time_s: float = 0.0
        self.history: list[Command] = []
        self.log: list[LogEntry] = []
        self.status: str = "Ready. Pick a reagent, then click a vessel."
        self.events: list[LabEvent] = []
        self.event_counter = 0
        self._undo: list[dict[str, Any]] = []
        self._redo: list[dict[str, Any]] = []
        self._listeners: list[Callable[[], None]] = []
        self._spawn_counter = 0
        self.dirty = True

    # ------------------------------------------------------------- observers
    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(callback)

        def unsubscribe() -> None:
            if callback in self._listeners:
                self._listeners.remove(callback)

        return unsubscribe

    def notify(self) -> None:
        self.dirty = True
        for callback in list(self._listeners):
            callback()

    # ---------------------------------------------------------------- lookup
    def get(self, vessel_id: str | None) -> Vessel | None:
        if vessel_id is None:
            return None
        for vessel in self.vessels:
            if vessel.id == vessel_id:
                return vessel
        return None

    @property
    def selected(self) -> Vessel | None:
        return self.get(self.selected_id)

    def select(self, vessel_id: str | None) -> None:
        self.selected_id = vessel_id
        self.notify()

    def add_log(self, kind: str, text: str) -> None:
        self.log.append(LogEntry(self.time_s, kind, text))
        if len(self.log) > 120:
            self.log = self.log[-120:]

    def emit_event(self, kind: str, **payload: Any) -> None:
        self.event_counter += 1
        self.events.append(LabEvent(self.event_counter, kind, payload, self.time_s))
        if len(self.events) > 80:
            self.events = self.events[-80:]

    def say(self, text: str) -> None:
        self.status = text

    # --------------------------------------------------------------- command
    def perform(self, command: Command) -> None:
        """Apply a command with an undo snapshot and change notification."""
        self._undo.append(self._snapshot())
        if len(self._undo) > MAX_HISTORY:
            self._undo.pop(0)
        self._redo.clear()
        self.history.append(command)
        if len(self.history) > MAX_HISTORY:
            self.history = self.history[-MAX_HISTORY:]
        self._apply(command)
        self.notify()

    def _apply(self, command: Command) -> None:
        kind = command.kind
        payload = command.payload
        if kind == "spawn":
            self._spawn(**payload)
        elif kind == "add_reagent":
            self._add_reagent(**payload)
        elif kind == "move":
            self._move(**payload)
        elif kind == "remove":
            self._remove(**payload)
        elif kind == "seal":
            self._seal(**payload)
        elif kind == "unseal":
            self._unseal(**payload)
        elif kind == "empty":
            self._empty(**payload)
        elif kind == "transfer":
            self._transfer(**payload)
        elif kind == "connect":
            self._connect(**payload)
        elif kind == "disconnect":
            self._disconnect(**payload)
        elif kind == "tare":
            self._tare(**payload)
        elif kind == "grind":
            self._grind(**payload)
        elif kind == "pump":
            self._pump(**payload)
        elif kind == "set_temp":
            self._set_temp(**payload)
        else:  # pragma: no cover - defensive
            raise ValueError(f"unknown command {kind}")

    # -------------------------------------------------------------- commands
    def spawn_apparatus(
        self, type_id: str, x: float, y: float, count: int = 1, necks: int = 3
    ) -> list[Vessel]:
        before = len(self.vessels)
        self.perform(
            Command(
                "spawn",
                {"type_id": type_id, "x": x, "y": y, "count": count, "necks": necks},
            )
        )
        return self.vessels[before:]

    def add_reagent(self, vessel_id: str, reagent_id: str, amount: float, molarity: float | None = None) -> None:
        self.perform(
            Command(
                "add_reagent",
                {"vessel_id": vessel_id, "reagent_id": reagent_id, "amount": amount, "molarity": molarity},
            )
        )

    def move_vessel(self, vessel_id: str, x: float, y: float) -> None:
        self.perform(Command("move", {"vessel_id": vessel_id, "x": x, "y": y}))

    def remove_vessel(self, vessel_id: str) -> None:
        self.perform(Command("remove", {"vessel_id": vessel_id}))

    def seal(self, vessel_id: str) -> None:
        self.perform(Command("seal", {"vessel_id": vessel_id}))

    def unseal(self, vessel_id: str) -> None:
        self.perform(Command("unseal", {"vessel_id": vessel_id}))

    def empty(self, vessel_id: str) -> None:
        self.perform(Command("empty", {"vessel_id": vessel_id}))

    def transfer(self, source_id: str, target_id: str, volume_ml: float) -> None:
        self.perform(
            Command(
                "transfer",
                {"source_id": source_id, "target_id": target_id, "volume_ml": volume_ml},
            )
        )

    def connect(self, a: PortRef, b: PortRef) -> None:
        self.perform(Command("connect", {"a": (a.vessel_id, a.name), "b": (b.vessel_id, b.name)}))

    def disconnect(self, connection_id: str) -> None:
        self.perform(Command("disconnect", {"connection_id": connection_id}))

    def tare(self, vessel_id: str) -> None:
        self.perform(Command("tare", {"vessel_id": vessel_id}))

    def grind(self, vessel_id: str) -> None:
        self.perform(Command("grind", {"vessel_id": vessel_id}))

    def set_pump(self, vessel_id: str, flow: int) -> None:
        self.perform(Command("pump", {"vessel_id": vessel_id, "flow": flow}))

    def set_temp(self, vessel_id: str, temp_c: float) -> None:
        self.perform(Command("set_temp", {"vessel_id": vessel_id, "temp_c": temp_c}))

    # ----------------------------------------------------------- implementations
    def _spawn(self, type_id: str, x: float, y: float, count: int = 1, necks: int = 3) -> None:
        definition = APPARATUS_BY_ID.get(type_id)
        if definition is None:
            self.say(f"Unknown apparatus {type_id}")
            return
        created: list[Vessel] = []
        for index in range(max(1, min(20, int(count)))):
            self._spawn_counter += 1
            vessel = Vessel(
                id=new_id("a"),
                type_id=type_id,
                label=f"{definition.name.split(' (')[0]} {self._spawn_counter}",
                x=x + index * 24,
                y=y + index * 12,
                temp_c=22.0,
                necks=max(1, min(10, int(necks))) if definition.id == "round_flask" else 1,
            )
            chemistry.reconcile(vessel)
            created.append(vessel)
            self.vessels.append(vessel)
        if created:
            self.selected_id = created[-1].id
            suffix = f" x{len(created)}" if len(created) > 1 else ""
            self.say(f"Placed {definition.name}{suffix} on the bench.")
            self.add_log("spawn", f"placed {definition.name}{suffix}")

    def _add_reagent(self, vessel_id: str, reagent_id: str, amount: float, molarity: float | None) -> None:
        vessel = self.get(vessel_id)
        definition = get_reagent(reagent_id) if reagent_id in _reagent_ids() else None
        if vessel is None or definition is None:
            return
        if not vessel.holds_liquid:
            self.say(f"{vessel.label} cannot hold reagents.")
            return
        portion = definition.portion(max(0.0, amount), molarity)
        added = vessel.add_portion(portion, respect_capacity=True)
        chemistry.reconcile(vessel)
        self.emit_event(
            "dispense",
            vessel_id=vessel.id,
            reagent=reagent_id,
            volume=added,
            colour=vessel.state.colour if vessel.state else None,
        )
        if definition.is_solution:
            if added < portion.volume_ml - 1e-9:
                self.say(f"{vessel.label} is full: added {added:.2f} mL of {definition.name}.")
            else:
                self.say(f"Added {added:.2f} mL of {definition.name} ({portion_temperature_label(molarity)}).")
        else:
            self.say(f"Added {amount:.2f} g of {definition.name} to {vessel.label}.")
        self.add_log("reagent", f"{definition.name} -> {vessel.label}")

    def _move(self, vessel_id: str, x: float, y: float) -> None:
        vessel = self.get(vessel_id)
        if vessel is None:
            return
        x, y = self._snap_to_rack(vessel, float(x), float(y))
        vessel.x = x
        vessel.y = y

    def _snap_to_rack(self, vessel: Vessel, x: float, y: float) -> tuple[float, float]:
        """Stand a vessel on the nearest free slot of a drying rack."""
        from .catalog import RACK_SHELF_OFFSET, RACK_SLOTS

        if vessel.type_id == "drying_rack":
            return x, y
        centre_x = x + vessel.width / 2.0
        centre_y = y + vessel.height / 2.0
        for rack in self.vessels:
            if rack.type_id != "drying_rack" or rack.id == vessel.id:
                continue
            if not (rack.x - 40 <= centre_x <= rack.x + rack.width + 40):
                continue
            if not (rack.y - 40 <= centre_y <= rack.y + rack.height + 120):
                continue
            best_index: int | None = None
            best_distance = 45.0
            for index, fraction in enumerate(RACK_SLOTS):
                slot_x = rack.x + fraction * rack.width
                if self._rack_slot_taken(rack, index, vessel.id):
                    continue
                distance = abs(slot_x - centre_x)
                if distance < best_distance:
                    best_index, best_distance = index, distance
            if best_index is None:
                continue
            slot_x = rack.x + RACK_SLOTS[best_index] * rack.width
            return slot_x - vessel.width / 2.0, rack.y + RACK_SHELF_OFFSET - vessel.height
        return x, y

    def _rack_slot_taken(self, rack: Vessel, index: int, ignore_id: str) -> bool:
        from .catalog import RACK_SHELF_OFFSET, RACK_SLOTS

        slot_x = rack.x + RACK_SLOTS[index] * rack.width
        shelf_y = rack.y + RACK_SHELF_OFFSET
        for other in self.vessels:
            if other.id in (rack.id, ignore_id):
                continue
            other_x = other.x + other.width / 2.0
            if abs(other_x - slot_x) < 14.0 and abs(other.bottom - shelf_y) < 20.0:
                return True
        return False

    def _remove(self, vessel_id: str) -> None:
        vessel = self.get(vessel_id)
        if vessel is None:
            return
        self.vessels = [v for v in self.vessels if v.id != vessel_id]
        self.connections = [
            c for c in self.connections if vessel_id not in (c.a.vessel_id, c.b.vessel_id)
        ]
        if self.selected_id == vessel_id:
            self.selected_id = self.vessels[-1].id if self.vessels else None
        self.say(f"Removed {vessel.label}.")
        self.add_log("remove", f"removed {vessel.label}")

    def _seal(self, vessel_id: str) -> None:
        vessel = self.get(vessel_id)
        if vessel is None or not vessel.holds_liquid:
            return
        vessel.sealed = True
        vessel.seal_plug = vessel.seal_plug or "glass_plug"
        chemistry.reconcile(vessel)
        self.emit_event("seal", vessel_id=vessel.id)
        self.say(f"Sealed {vessel.label}.")

    def _unseal(self, vessel_id: str) -> None:
        vessel = self.get(vessel_id)
        if vessel is None:
            return
        vessel.sealed = False
        chemistry.reconcile(vessel)
        self.emit_event("unseal", vessel_id=vessel.id)
        self.say(f"Unsealed {vessel.label}.")

    def _empty(self, vessel_id: str) -> None:
        vessel = self.get(vessel_id)
        if vessel is None:
            return
        vessel.clear()
        chemistry.reconcile(vessel)
        self.say(f"Emptied and rinsed {vessel.label}.")

    def _transfer(self, source_id: str, target_id: str, volume_ml: float) -> None:
        source = self.get(source_id)
        target = self.get(target_id)
        if source is None or target is None or source is target:
            return
        moved = transfer_material(source, target, volume_ml)
        chemistry.reconcile(source)
        chemistry.reconcile(target)
        if moved > 0:
            self.emit_event(
                "transfer",
                source_id=source.id,
                target_id=target.id,
                volume=moved,
                colour=target.state.colour if target.state else None,
            )
        if moved <= 0:
            self.say("Nothing was transferred.")
        else:
            self.say(f"Transferred {moved:.2f} mL from {source.label} to {target.label}.")
            self.add_log("transfer", f"{source.label} -> {target.label}: {moved:.2f} mL")

    def _connect(self, a: tuple[str, str], b: tuple[str, str]) -> None:
        va, vb = self.get(a[0]), self.get(b[0])
        if va is None or vb is None or va is vb:
            return
        if not can_connect(va.type_id, a[1], vb.type_id, b[1]):
            self.say("Those ports are not compatible (liquid to liquid or gas to gas only).")
            return
        for existing in self.connections:
            if {str(existing.a), str(existing.b)} == {f"{a[0]}:{a[1]}", f"{b[0]}:{b[1]}"}:
                self.say("Those ports are already connected.")
                return
        connection = Connection(
            id=new_id("c"),
            a=PortRef(a[0], a[1]),
            b=PortRef(b[0], b[1]),
            kind=port_kind(va.type_id, a[1]),
        )
        self.connections.append(connection)
        self.say(f"Connected {va.label}/{a[1]} to {vb.label}/{b[1]}.")
        self.add_log("connect", f"{va.label} <-> {vb.label}")

    def _disconnect(self, connection_id: str) -> None:
        self.connections = [c for c in self.connections if c.id != connection_id]
        self.say("Disconnected.")
        self.add_log("connect", "disconnected a line")

    def _tare(self, vessel_id: str) -> None:
        vessel = self.get(vessel_id)
        if vessel is None:
            return
        target = self.balance_target(vessel)
        vessel.tared_offset_g = target.state.mass_g if target and target.state else 0.0
        self.say(f"Balance tared on {target.label if target else 'empty pan'}.")

    def _grind(self, vessel_id: str) -> None:
        vessel = self.get(vessel_id)
        if vessel is None:
            return
        if not vessel.solid_mass_g > 0:
            self.say(f"{vessel.label} has no solid to grind.")
            return
        vessel.ground = True
        self.say(f"Ground the solids in {vessel.label}: surface area increased.")

    def _pump(self, vessel_id: str, flow: int) -> None:
        vessel = self.get(vessel_id)
        if vessel is None:
            return
        vessel.pump_flow = int(flow)
        self.say(f"{vessel.label}: {'forward' if flow > 0 else 'reverse' if flow < 0 else 'stopped'}.")

    def _set_temp(self, vessel_id: str, temp_c: float) -> None:
        vessel = self.get(vessel_id)
        if vessel is None:
            return
        vessel.temp_c = float(temp_c)
        chemistry.reconcile(vessel)

    # ------------------------------------------------------------- geometry
    def balance_target(self, balance: Vessel) -> Vessel | None:
        for other in self.vessels:
            if other.id == balance.id or not other.holds_liquid:
                continue
            if abs(other.center_x - balance.center_x) < 60 and abs(other.bottom - balance.y) < 40:
                return other
        return None

    def probe_target(self, probe: Vessel) -> Vessel | None:
        for other in self.vessels:
            if other.id == probe.id or not other.holds_liquid:
                continue
            if abs(other.center_x - probe.center_x) < 55 and abs(other.y - probe.y) < 80:
                return other
        return None

    # ----------------------------------------------------------------- undo
    def _snapshot(self) -> dict[str, Any]:
        return {
            "vessels": [v.to_dict() for v in self.vessels],
            "connections": [c.to_dict() for c in self.connections],
            "selected_id": self.selected_id,
            "settings": self.settings.to_dict(),
        }

    def _restore(self, data: dict[str, Any]) -> None:
        self.vessels = [Vessel.from_dict(d) for d in data.get("vessels", [])]
        self.connections = [Connection.from_dict(c) for c in data.get("connections", [])]
        self.selected_id = data.get("selected_id")
        self.settings = ExperimentSettings.from_dict(data.get("settings", {}))
        for vessel in self.vessels:
            chemistry.reconcile(vessel)
        self.dirty = True

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo(self) -> bool:
        if not self._undo:
            self.say("Nothing to undo.")
            return False
        self._redo.append(self._snapshot())
        self._restore(self._undo.pop())
        if self.history:
            self.history.pop()
        self.say("Undo.")
        self.notify()
        return True

    def redo(self) -> bool:
        if not self._redo:
            self.say("Nothing to redo.")
            return False
        self._undo.append(self._snapshot())
        self._restore(self._redo.pop())
        self.say("Redo.")
        self.notify()
        return True

    # -------------------------------------------------------------- simulate
    def step(self, dt: float) -> None:
        if dt <= 0:
            return
        self.time_s += dt
        simulation.step(self, dt)
        self.dirty = True

    # ------------------------------------------------------------- serialize
    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 3,
            "saved_at": time.time(),
            "time_s": round(self.time_s, 3),
            "settings": self.settings.to_dict(),
            "vessels": [v.to_dict() for v in self.vessels],
            "connections": [c.to_dict() for c in self.connections],
            "selected_id": self.selected_id,
            "history": [{"kind": c.kind, "payload": _jsonable(c.payload), "at_s": c.at_s} for c in self.history],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Experiment":
        experiment = cls()
        experiment.time_s = float(data.get("time_s", 0.0))
        experiment.settings = ExperimentSettings.from_dict(data.get("settings", {}))
        experiment.vessels = [Vessel.from_dict(v) for v in data.get("vessels", [])]
        experiment.connections = [Connection.from_dict(c) for c in data.get("connections", [])]
        experiment.selected_id = data.get("selected_id")
        for vessel in experiment.vessels:
            chemistry.reconcile(vessel)
        return experiment

    def save(self, path: Path | str = DEFAULT_SAVE) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        self.say(f"Saved to {path.name}.")
        return path

    @classmethod
    def load(cls, path: Path | str = DEFAULT_SAVE) -> "Experiment":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(data)

    # ------------------------------------------------------------------ demo
    @classmethod
    def demo(cls) -> "Experiment":
        experiment = cls()
        # sitting on the bench band (scene is 1600 x 1000, bench top at y=926)
        beaker = Vessel(id=new_id("a"), type_id="beaker_250", label="Beaker 1", x=320, y=830)
        flask = Vessel(id=new_id("a"), type_id="erlenmeyer_250", label="Flask 2", x=520, y=818)
        experiment.vessels = [beaker, flask]
        experiment.selected_id = beaker.id
        beaker.add_portion(get_reagent("water").portion(80))
        beaker.add_portion(get_reagent("cuso4").portion(25))
        flask.add_portion(get_reagent("naoh").portion(40))
        flask.add_portion(get_reagent("phenolphthalein").portion(1, 0.001))
        for vessel in experiment.vessels:
            chemistry.reconcile(vessel)
            vessel.agitation = 0.0
        experiment.say("Demo bench loaded: copper sulfate and an alkaline indicator.")
        return experiment


# ---------------------------------------------------------------------------
# material transfer
# ---------------------------------------------------------------------------
def transfer_material(source: Vessel, target: Vessel, volume_ml: float) -> float:
    """Move ``volume_ml`` of liquid (with its solutes) between vessels.

    Volume is conserved exactly; moles move in proportion to the source's
    composition; the target's free volume caps the transfer.  An energy balance
    keeps the mixture temperature physical.
    """
    if volume_ml <= 0 or source.volume_ml <= 0 or not target.holds_liquid:
        return 0.0
    movable = min(volume_ml, source.volume_ml, target.free_volume_ml)
    if movable <= 1e-9:
        return 0.0
    ratio = movable / source.volume_ml

    for species_id, mol in list(source.contents.items()):
        if SPECIES[species_id].phase is Phase.GAS:
            continue
        moved = mol * ratio
        if moved <= 1e-15:
            continue
        source.contents[species_id] = mol - moved
        if source.contents[species_id] <= 1e-15:
            source.contents.pop(species_id, None)
        target.contents[species_id] = target.contents.get(species_id, 0.0) + moved

    source.volume_ml -= movable
    target.volume_ml += movable
    source.agitation = min(1.0, source.agitation + 0.7)
    target.agitation = min(1.0, target.agitation + 0.9)

    # energy balance
    c_source = source.state.mass_g * 4.0 if source.state else 1.0
    c_target = target.state.mass_g * 4.0 if target.state else 1.0
    if c_source + c_target > 0:
        target.temp_c = (
            target.temp_c * c_target + source.temp_c * (c_source * ratio)
        ) / max(1e-9, c_target + c_source * ratio)
    return movable


def portion_temperature_label(molarity: float | None) -> str:
    return f"{molarity:g} mol/L" if molarity else "stock"


def _reagent_ids() -> set[str]:
    from .catalog import REAGENT_BY_ID

    return set(REAGENT_BY_ID)


def _jsonable(value: Any) -> Any:
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    return value
