"""Lab controller: state, physics tick and every user action.

This is the Python counterpart of the React component's handlers, with
deliberate differences:

* actions are *methods* on a small state machine, so they can be unit-tested
  without a window;
* every mutation calls ``invalidate`` so derived metrics are computed once per
  frame instead of nine times per render (the original's O(n^2) hotspot);
* pours respect the destination's free capacity, reject sealed targets and mix
  temperatures;
* moles are conserved when two portions of the same acid at different
  concentrations are merged;
* sealing remembers *which* plug was used and gives it back on unsealing;
* the transfer pump actually moves liquid;
* every action is snapshot-undoable.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..config import (
    COOL_RATE_C_PER_S,
    FAUCET_ML_PER_S,
    HEAT_RATE_C_PER_S,
    POUR_NEIGHBOUR_DX,
    POUR_NEIGHBOUR_DY,
    POUR_VOLUME_ML,
    SNAP_BOTTOM_ZONE,
    T_AMBIENT_C,
    T_MAX_C,
)
from ..data.apparatus import PLUG_IDS, get_apparatus
from ..data.chemicals import get_chemical
from .metrics import Metrics, compute_metrics
from .vessel import Content, Vessel, new_id

DEFAULT_SAVE_PATH = Path.home() / ".chemlab2d" / "session.json"

TUBE_SHAPES: tuple[str, ...] = ("u_bend", "elbow", "s_bridge", "straight")

PUMP_ML_PER_S = 2.0
MAX_HISTORY = 60


# ---------------------------------------------------------------------------
# settings (the toggles in the header)
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class LabSettings:
    safety_mode: bool = True
    hood_on: bool = True
    faucet_on: bool = False
    eye_wash_until: float = -1.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "safety_mode": self.safety_mode,
            "hood_on": self.hood_on,
            "faucet_on": self.faucet_on,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "LabSettings":
        return cls(
            safety_mode=bool(d.get("safety_mode", True)),
            hood_on=bool(d.get("hood_on", True)),
            faucet_on=bool(d.get("faucet_on", False)),
        )


# ---------------------------------------------------------------------------
# the lab
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class Lab:
    vessels: list[Vessel] = field(default_factory=list)
    settings: LabSettings = field(default_factory=LabSettings)
    selected_id: str | None = None
    toast: str = "Workbench ready. Drag vessels or add reagents."
    lab_time: float = 0.0
    bench_bottom: float = 416.0
    bench_right: float = 814.0
    _metrics: dict[str, Metrics] = field(default_factory=dict, repr=False)
    _undo: list[dict[str, Any]] = field(default_factory=list, repr=False)
    _redo: list[dict[str, Any]] = field(default_factory=list, repr=False)

    # ------------------------------------------------------------- lifecycle
    @classmethod
    def demo(cls) -> "Lab":
        """The two vessels the original app shipped with."""
        lab = cls()
        lab.vessels = [
            Vessel(
                id=new_id("v"),
                type_id="beaker_250",
                label="Beaker #1",
                x=240, y=320, width=76, height=96, max_vol=250,
                temp=22.0, tare_mass=92.4,
                contents=[
                    Content("h2o", 80.0, 55.5),
                    Content("cuso4", 25.0, 0.5),
                ],
            ),
            Vessel(
                id=new_id("v"),
                type_id="erlenmeyer_250",
                label="Erlenmeyer #2",
                x=410, y=308, width=84, height=108, max_vol=250,
                temp=22.0, tare_mass=108.0,
                contents=[
                    Content("naoh", 40.0, 1.0),
                    Content("phenolphthalein", 1.0, 0.05),
                ],
            ),
        ]
        lab.selected_id = lab.vessels[0].id
        return lab

    # ---------------------------------------------------------------- lookup
    @property
    def selected(self) -> Vessel | None:
        return self.get(self.selected_id)

    def get(self, vessel_id: str | None) -> Vessel | None:
        if vessel_id is None:
            return None
        for v in self.vessels:
            if v.id == vessel_id:
                return v
        return None

    def select(self, vessel_id: str | None) -> None:
        self.selected_id = vessel_id

    # ---------------------------------------------------------------- metrics
    def invalidate(self) -> None:
        self._metrics.clear()

    def metrics(self, vessel: Vessel) -> Metrics:
        cached = self._metrics.get(vessel.id)
        if cached is not None:
            return cached
        m = compute_metrics(
            vessel.contents,
            temp_c=vessel.temp,
            max_vol=vessel.max_vol,
            sealed=vessel.sealed,
            tare_mass=vessel.tare_mass,
        )
        self._metrics[vessel.id] = m
        return m

    # ------------------------------------------------------------------ toast
    def say(self, message: str) -> None:
        self.toast = message

    # ------------------------------------------------------------------- tick
    def tick(self, dt: float) -> None:
        """Advance heating, cooling, the DI tap, the pump and the eye wash."""
        if dt <= 0:
            return
        self.lab_time += dt
        self.invalidate()

        burners = [v for v in self.vessels if v.type_id == "bunsen"]
        heated: set[str] = set()
        if burners:
            for v in self.vessels:
                if not v.holds_liquid or self.metrics(v).volume_ml <= 0:
                    continue
                for b in burners:
                    if self._in_heat_zone(v, b):
                        heated.add(v.id)
                        break

        for v in self.vessels:
            if v.id in heated:
                v.temp = min(T_MAX_C, v.temp + HEAT_RATE_C_PER_S * dt)
            elif v.temp > T_AMBIENT_C:
                vent = 1.4 if (self.settings.safety_mode and self.settings.hood_on) else 1.0
                seal = 0.5 if v.sealed else 1.0
                rate = COOL_RATE_C_PER_S * v.insulation * vent * seal
                v.temp = max(T_AMBIENT_C, v.temp - rate * dt)

        if self.settings.safety_mode and self.settings.faucet_on:
            for v in self.vessels:
                if not v.holds_liquid:
                    continue
                if abs(v.x - 105) >= 42:
                    continue
                free = v.max_vol - self.metrics(v).volume_ml
                if free <= 0.001:
                    continue
                add = min(FAUCET_ML_PER_S * dt, free)
                self._mix_temperature(v, add, T_AMBIENT_C)
                v.add("h2o", add, 55.5)
                self.invalidate()

        for pump in self.vessels:
            if pump.type_id == "pump" and pump.pump_flow != 0:
                self._pump_step(pump, dt)

        # A sealed vessel that over-pressurises blows its stopper off.
        for vessel in [v for v in self.vessels if v.sealed]:
            metrics = self.metrics(vessel)
            if not metrics.overpressure:
                continue
            peak = metrics.pressure_kpa
            self.toggle_seal(vessel.id)
            self.say(
                f"Pressure in {vessel.label} blew the stopper off ({peak:.0f} kPa)."
            )

        if self.settings.eye_wash_until >= 0 and self.lab_time > self.settings.eye_wash_until:
            self.settings.eye_wash_until = -1.0

    @staticmethod
    def _in_heat_zone(vessel: Vessel, burner: Vessel) -> bool:
        same_column = abs(burner.center_x - vessel.center_x) < 42
        within_flame = (burner.y - 45) <= vessel.bottom <= (burner.y + 12)
        return same_column and within_flame

    def _pump_step(self, pump: Vessel, dt: float) -> None:
        """Move liquid left->right (flow=1) or right->left (flow=-1)."""
        left: Vessel | None = None
        right: Vessel | None = None
        best_l = best_r = 999.0
        for other in self.vessels:
            if other.id == pump.id or not other.holds_liquid:
                continue
            if abs(other.bottom - pump.bottom) > 120:
                continue
            dx = other.center_x - pump.center_x
            if -170 < dx < 0 and -dx < best_l:
                left, best_l = other, -dx
            elif 0 < dx < 170 and dx < best_r:
                right, best_r = other, dx
        if left is None or right is None:
            return
        source, target = (left, right) if pump.pump_flow == 1 else (right, left)
        moved = self._transfer(source, target, PUMP_ML_PER_S * dt, liquids_only=True)
        if moved > 0:
            self.invalidate()

    # --------------------------------------------------------------- actions
    def add_reagent(self, chem_id: str, qty: float, molarity: float | None = None) -> bool:
        chem = get_chemical(chem_id)
        if chem is None:
            return False
        vessel = self.selected
        if vessel is None or not vessel.holds_liquid:
            self.say("Select a valid vessel on the bench first.")
            return False

        qty = max(0.01, float(qty))
        molarity = max(0.1, float(molarity)) if molarity is not None else None

        if chem.kind == "liquid":
            free = max(0.0, vessel.max_vol - self.metrics(vessel).volume_ml)
            actual = min(qty, free)
            if actual <= 0.001:
                self.say(f"{vessel.label} is already at maximum capacity ({vessel.max_vol:g} mL).")
                return False
            self._mix_temperature(vessel, actual, T_AMBIENT_C)
        else:
            actual = qty
        vessel.add(chem_id, actual, molarity)
        self.invalidate()
        self.say(
            f"Added {actual:.2f} {chem.unit} {chem.formula}"
            + (f" ({molarity:.1f} mol/L)" if chem.kind == "liquid" and molarity else "")
            + f" to {vessel.label}."
        )
        return True

    def spawn_apparatus(
        self, def_id: str, count: int = 1, *, necks: int = 3, bottom: float | None = None
    ) -> list[Vessel]:
        definition = get_apparatus(def_id)
        if definition is None:
            return []
        count = max(1, min(10, int(count)))
        bottom = self.bench_bottom if bottom is None else bottom
        created: list[Vessel] = []
        for i in range(count):
            index = len(self.vessels) + i
            x = 40 + (index % 6) * 92
            x = min(float(x), max(8.0, self.bench_right - definition.width - 12.0))
            created.append(
                Vessel(
                    id=new_id("app"),
                    type_id=definition.id,
                    label=f"{definition.name.split(' (')[0]} #{index + 1}",
                    x=x,
                    y=bottom - definition.height,
                    width=definition.width,
                    height=definition.height,
                    max_vol=definition.max_vol,
                    temp=T_AMBIENT_C,
                    tare_mass=definition.tare_mass,
                    necks=necks if definition.id == "round_flask" else 1,
                )
            )
        self.vessels.extend(created)
        self.selected_id = created[-1].id
        self.invalidate()
        self.say(f"Placed {count}x {definition.name} on the workbench.")
        return created

    def move(self, vessel_id: str, x: float, y: float) -> None:
        vessel = self.get(vessel_id)
        if vessel is None:
            return
        vessel.x = float(x)
        vessel.y = float(y)
        self.invalidate()

    def settle(self, vessel_id: str, *, bottom: float | None = None) -> Vessel | None:
        """Snap to the countertop and try to seat a plug. Returns the seal target."""
        vessel = self.get(vessel_id)
        if vessel is None:
            return None
        bottom = self.bench_bottom if bottom is None else bottom

        if vessel.type_id in PLUG_IDS:
            target = self.find_plug_target(vessel)
            if target is not None:
                self.vessels = [v for v in self.vessels if v.id != vessel.id]
                target.sealed = True
                target.seal_plug = vessel.type_id
                self.selected_id = target.id
                self.invalidate()
                self.say(f"Sealed {target.label}.")
                return target

        if vessel.y > bottom - SNAP_BOTTOM_ZONE:
            vessel.y = bottom - vessel.height
        vessel.x = round(vessel.x)
        vessel.y = round(vessel.y)
        self.invalidate()
        return None

    def find_plug_target(self, plug: Vessel) -> Vessel | None:
        best: Vessel | None = None
        best_dx = 36.0
        for other in self.vessels:
            if other.id == plug.id or not other.holds_liquid or other.sealed:
                continue
            dx = abs(other.center_x - plug.center_x)
            dy = abs(other.y - plug.y)
            if dx < 36.0 and dy < 42.0 and dx < best_dx:
                best, best_dx = other, dx
        return best

    def toggle_seal(self, vessel_id: str) -> None:
        """Seal/unseal. Unsealing puts the original stopper back on the bench."""
        vessel = self.get(vessel_id)
        if vessel is None or not vessel.holds_liquid:
            return
        if vessel.sealed:
            plug_type = vessel.seal_plug or "glass_plug"
            definition = get_apparatus(plug_type)
            if definition is not None:
                self.vessels.append(
                    Vessel(
                        id=new_id("app"),
                        type_id=plug_type,
                        label=definition.name,
                        x=max(8.0, vessel.center_x - definition.width / 2),
                        y=max(8.0, vessel.y - definition.height - 6),
                        width=definition.width,
                        height=definition.height,
                        max_vol=0.0,
                        tare_mass=definition.tare_mass,
                    )
                )
            vessel.sealed = False
            vessel.seal_plug = None
            self.say(f"Unsealed {vessel.label}; stopper returned to the bench.")
        else:
            vessel.sealed = True
            vessel.seal_plug = vessel.seal_plug or "glass_plug"
            self.say(f"Sealed {vessel.label} with {get_apparatus(vessel.seal_plug).name}.")
        self.invalidate()

    def quick_pour(self) -> bool:
        """Pour up to 15 mL of the selected vessel into a close neighbour."""
        source = self.selected
        if source is None or not source.holds_liquid:
            return False
        if not source.can_pour:
            self.say(f"{source.label} is not designed to be poured from.")
            return False
        if source.sealed:
            self.say(f"Unseal {source.label} before pouring.")
            return False
        if self.metrics(source).volume_ml <= 0.1:
            self.say(f"{source.label} has no liquid to pour.")
            return False

        target = self.find_pour_target(source)
        if target is None:
            self.say("Move another vessel next to the active vessel to pour into it.")
            return False
        if target.sealed:
            self.say(f"Unseal {target.label} before pouring into it.")
            return False
        if self.metrics(target).volume_ml >= target.max_vol - 0.001:
            self.say(f"{target.label} is already full.")
            return False

        moved = self._transfer(source, target, POUR_VOLUME_ML)
        if moved <= 0:
            return False
        self.say(f"Poured {moved:.1f} mL from {source.label} into {target.label}.")
        return True

    def _transfer(
        self,
        source: Vessel,
        target: Vessel,
        max_ml: float,
        *,
        liquids_only: bool = False,
    ) -> float:
        """Move up to ``max_ml`` of liquid, limited by the target's free volume.

        Returns the volume actually moved.  Solids travel with the liquid at the
        same ratio (a suspension) unless ``liquids_only``.
        """
        source_metrics = self.metrics(source)
        if source_metrics.volume_ml <= 0 or max_ml <= 0:
            return 0.0
        free = max(0.0, target.max_vol - self.metrics(target).volume_ml)
        movable = min(max_ml, source_metrics.volume_ml, free)
        if movable <= 0.0005:
            return 0.0
        ratio = movable / source_metrics.volume_ml

        moved_liquid = 0.0
        for item in list(source.contents):
            chem = get_chemical(item.chem_id)
            is_liquid = chem is not None and chem.kind == "liquid"
            if liquids_only and not is_liquid:
                continue
            moved = item.amount * ratio
            if moved <= 0:
                continue
            if is_liquid:
                moved_liquid += moved
            target.add(item.chem_id, moved, item.molarity)
            item.amount = round(item.amount - moved, 2)
        source.contents = [c for c in source.contents if c.amount > 0.005]
        self._mix_temperature(target, moved_liquid, source.temp)
        self.invalidate()
        return moved_liquid

    def find_pour_target(self, source: Vessel) -> Vessel | None:
        best: Vessel | None = None
        best_dx = POUR_NEIGHBOUR_DX
        for other in self.vessels:
            if other.id == source.id or not other.holds_liquid:
                continue
            dx = abs(other.center_x - source.center_x)
            dy = abs(other.bottom - source.bottom)
            if dx < POUR_NEIGHBOUR_DX and dy < POUR_NEIGHBOUR_DY and dx < best_dx:
                best, best_dx = other, dx
        return best

    def empty_vessel(self, vessel_id: str) -> None:
        vessel = self.get(vessel_id)
        if vessel is None:
            return
        vessel.clear()
        self.invalidate()
        self.say(f"Emptied and rinsed {vessel.label}.")

    def remove_vessel(self, vessel_id: str) -> None:
        vessel = self.get(vessel_id)
        if vessel is None:
            return
        self.vessels = [v for v in self.vessels if v.id != vessel_id]
        if self.selected_id == vessel_id:
            self.selected_id = self.vessels[-1].id if self.vessels else None
        self.invalidate()
        self.say(f"Removed {vessel.label} from the bench.")

    def cycle_tube_shape(self, vessel_id: str) -> str:
        vessel = self.get(vessel_id)
        if vessel is None:
            return ""
        index = TUBE_SHAPES.index(vessel.tube_shape) if vessel.tube_shape in TUBE_SHAPES else 0
        vessel.tube_shape = TUBE_SHAPES[(index + 1) % len(TUBE_SHAPES)]
        self.say(f"Delivery tube geometry: {vessel.tube_shape.replace('_', ' ').upper()}")
        return vessel.tube_shape

    def toggle_pump(self, vessel_id: str) -> int:
        vessel = self.get(vessel_id)
        if vessel is None:
            return 0
        vessel.pump_flow = 1 if vessel.pump_flow == 0 else (-1 if vessel.pump_flow == 1 else 0)
        label = {1: "PUMP ->", -1: "<- PUMP", 0: "PUMP OFF"}[vessel.pump_flow]
        self.say(f"{vessel.label}: {label}")
        return vessel.pump_flow

    def tare(self, vessel_id: str) -> None:
        vessel = self.get(vessel_id)
        if vessel is None:
            return
        target = self.balance_target(vessel)
        raw = self.metrics(target).total_mass_g if target else 0.0
        vessel.tared_offset = raw
        self.say(f"Balance tared against {target.label if target else 'the empty pan'}.")

    def grind(self, vessel_id: str) -> None:
        vessel = self.get(vessel_id)
        if vessel is None:
            return
        if self.metrics(vessel).solid_mass_g <= 0:
            self.say(f"{vessel.label} contains no solid to grind.")
            return
        self.say(f"Pulverised solids in {vessel.label} into fine analytical powder.")

    def start_eye_wash(self) -> None:
        self.settings.eye_wash_until = self.lab_time + 3.0
        self.say("Emergency eye wash & safety shower activated. Splash neutralised.")

    # ------------------------------------------------------ probe relations
    def balance_target(self, balance: Vessel) -> Vessel | None:
        for other in self.vessels:
            if other.id == balance.id or not other.holds_liquid:
                continue
            if abs(other.center_x - balance.center_x) < 48 and abs(other.bottom - balance.y) < 35:
                return other
        return None

    def probe_target(self, probe: Vessel) -> Vessel | None:
        for other in self.vessels:
            if other.id == probe.id or not other.holds_liquid:
                continue
            if abs(other.center_x - probe.center_x) < 42 and abs(other.y - probe.y) < 60:
                return other
        return None

    def weighed_mass(self, balance: Vessel) -> float:
        target = self.balance_target(balance)
        if target is None:
            return 0.0
        return max(0.0, self.metrics(target).total_mass_g - balance.tared_offset)

    # ---------------------------------------------------------------- helper
    def _mix_temperature(self, vessel: Vessel, added_ml: float, added_temp: float) -> None:
        if added_ml <= 0:
            return
        current = self.metrics(vessel).volume_ml
        total = current + added_ml
        if total <= 0:
            return
        vessel.temp = (current * vessel.temp + added_ml * added_temp) / total

    def clamp_to_bench(self, left: float, right: float, top: float, bottom: float) -> None:
        for v in self.vessels:
            v.width = int(v.width)
            v.height = int(v.height)
            v.x = min(max(left, v.x), max(left, right - v.width))
            v.y = min(max(top, v.y), max(top, bottom - v.height))
        self.invalidate()

    # ----------------------------------------------------------------- undo
    def snapshot(self) -> dict[str, Any]:
        return {
            "vessels": [v.to_dict() for v in self.vessels],
            "selected_id": self.selected_id,
            "settings": self.settings.to_dict(),
        }

    def push_undo(self) -> None:
        self._undo.append(self.snapshot())
        if len(self._undo) > MAX_HISTORY:
            self._undo.pop(0)
        self._redo.clear()

    def undo(self) -> bool:
        if not self._undo:
            self.say("Nothing to undo.")
            return False
        self._redo.append(self.snapshot())
        self._restore(self._undo.pop())
        self.say("Undo.")
        return True

    def redo(self) -> bool:
        if not self._redo:
            self.say("Nothing to redo.")
            return False
        self._undo.append(self.snapshot())
        self._restore(self._redo.pop())
        self.say("Redo.")
        return True

    def _restore(self, data: dict[str, Any]) -> None:
        self.vessels = [Vessel.from_dict(d) for d in data.get("vessels", [])]
        self.selected_id = data.get("selected_id")
        self.settings = LabSettings.from_dict(data.get("settings", {}))
        self.invalidate()

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    # ------------------------------------------------------------ persistence
    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 2,
            "saved_at": time.time(),
            **self.snapshot(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Lab":
        lab = cls()
        lab.settings = LabSettings.from_dict(data.get("settings", {}))
        lab.vessels = [Vessel.from_dict(d) for d in data.get("vessels", [])]
        selected = data.get("selected_id")
        lab.selected_id = selected if lab.get(selected) else (
            lab.vessels[0].id if lab.vessels else None
        )
        return lab

    def save(self, path: Path | str = DEFAULT_SAVE_PATH) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: Path | str = DEFAULT_SAVE_PATH) -> "Lab":
        p = Path(path)
        data = json.loads(p.read_text(encoding="utf-8"))
        return cls.from_dict(data)

    @staticmethod
    def has_save(path: Path | str = DEFAULT_SAVE_PATH) -> bool:
        return Path(path).exists()
