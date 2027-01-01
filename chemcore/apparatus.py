"""Apparatus geometry, ports and connections.

The planner's P0 item: apparatus must expose *explicit ports* so tubes, pumps,
condensers and vessels can be wired together.  Port anchors are expressed as
fractions of the item's bounding box, which keeps the model independent of the
renderer while still giving the UI exact connection points.
"""

from __future__ import annotations

from dataclasses import dataclass

from .catalog import APPARATUS_BY_ID, ApparatusDef

# (fx, fy) in bounding-box fractions; y=0 is the top edge.
PORT_ANCHORS: dict[str, dict[str, tuple[float, float]]] = {
    "beaker_250": {"mouth": (0.5, 0.0)},
    "erlenmeyer_250": {"mouth": (0.5, 0.0)},
    "round_flask": {"neck L": (0.24, 0.0), "neck C": (0.5, 0.0), "neck R": (0.76, 0.0)},
    "test_tube": {"mouth": (0.5, 0.0)},
    "volumetric_flask": {"neck": (0.5, 0.0)},
    "grad_cylinder": {"mouth": (0.5, 0.0)},
    "burette": {"top": (0.5, 0.0), "tip": (0.5, 1.0)},
    "pipette": {"mouth": (0.5, 0.0), "tip": (0.5, 1.0)},
    "dewar_flask": {"mouth": (0.5, 0.0)},
    "condenser": {
        "vapour in": (0.5, 0.0),
        "vapour out": (0.5, 1.0),
        "water in": (0.0, 0.72),
        "water out": (1.0, 0.28),
    },
    "bunsen": {"flame": (0.5, 0.0)},
    "glass_tube": {"left": (0.0, 0.85), "right": (1.0, 0.2)},
    "pump": {"inlet": (0.0, 0.5), "outlet": (1.0, 0.5)},
    "balance": {"pan": (0.5, 0.0)},
    "thermometer": {"probe": (0.5, 1.0)},
    "pressure_gauge": {"port": (0.5, 1.0)},
    "grinder": {"bowl": (0.5, 0.35)},
    "sep_funnel": {"top": (0.5, 0.0), "tip": (0.5, 1.0)},
    "distillation_head": {
        "vapour in": (0.5, 1.0),
        "vapour out": (1.0, 0.32),
        "thermometer": (0.5, 0.0),
    },
    "probe": {"probe": (0.5, 1.0)},
}

#: fallback anchor for a port name when the apparatus has no specific override
PORT_DEFAULTS: dict[str, tuple[float, float]] = {
    "mouth": (0.5, 0.0),
    "top": (0.5, 0.0),
    "tip": (0.5, 1.0),
    "inlet": (0.0, 0.5),
    "outlet": (1.0, 0.5),
    "left": (0.0, 0.85),
    "right": (1.0, 0.2),
    "in": (0.5, 0.0),
    "out": (0.5, 1.0),
    "nozzle": (0.5, 0.0),
    "bottom": (0.5, 1.0),
    "pan": (0.5, 0.0),
    "probe": (0.5, 1.0),
    "port": (0.5, 1.0),
    "thermometer": (0.5, 0.0),
    "vapour in": (0.5, 0.0),
    "vapour out": (1.0, 0.32),
    "water in": (0.0, 0.72),
    "water out": (1.0, 0.28),
}

PORT_KIND: dict[str, str] = {}
for _def in APPARATUS_BY_ID.values():
    for _name, _kind in _def.ports:
        PORT_KIND[f"{_def.id}:{_name}"] = _kind


@dataclass(frozen=True, slots=True)
class PortRef:
    vessel_id: str
    name: str

    def __str__(self) -> str:
        return f"{self.vessel_id}:{self.name}"


@dataclass(slots=True)
class Connection:
    id: str
    a: PortRef
    b: PortRef
    kind: str = "liquid"       # liquid | gas | thermal
    flow: float = 0.0          # mL/s, positive means a -> b

    def other(self, port: PortRef) -> PortRef:
        return self.b if port == self.a else self.a

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "a": [self.a.vessel_id, self.a.name],
            "b": [self.b.vessel_id, self.b.name],
            "kind": self.kind,
            "flow": self.flow,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Connection":
        return cls(
            id=data["id"],
            a=PortRef(data["a"][0], data["a"][1]),
            b=PortRef(data["b"][0], data["b"][1]),
            kind=data.get("kind", "liquid"),
            flow=float(data.get("flow", 0.0)),
        )


def port_anchor(type_id: str, name: str) -> tuple[float, float]:
    anchors = PORT_ANCHORS.get(type_id)
    if anchors and name in anchors:
        return anchors[name]
    return PORT_DEFAULTS.get(name, (0.5, 0.0))


def port_position(x: float, y: float, width: float, height: float, type_id: str, name: str) -> tuple[float, float]:
    fx, fy = port_anchor(type_id, name)
    return (x + fx * width, y + fy * height)


def port_kind(type_id: str, name: str) -> str:
    return PORT_KIND.get(f"{type_id}:{name}", "liquid")


def ports_of(definition: ApparatusDef) -> tuple[str, ...]:
    return tuple(name for name, _kind in definition.ports)


def can_connect(type_id_a: str, port_a: str, type_id_b: str, port_b: str) -> bool:
    ka = port_kind(type_id_a, port_a)
    kb = port_kind(type_id_b, port_b)
    if ka != kb:
        return False
    return ka in ("liquid", "gas")
