"""Vessel model.

A ``Vessel`` is a plain dataclass so it can be serialised to JSON, diffed and
unit-tested without pygame.  Geometry (x/y/width/height) is expressed in
bench-local coordinates; the view adds the bench origin when drawing.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any, Iterator

from ..data.apparatus import get_apparatus

_id_counter = itertools.count(1)


def new_id(prefix: str = "v") -> str:
    return f"{prefix}-{next(_id_counter)}"


@dataclass(slots=True)
class Content:
    """One reagent inside a vessel.

    ``molarity`` is the concentration of *this* portion (mol/L).  When a second
    portion of the same reagent is added with a different concentration the
    value is blended by volume, because moles - not molarity - are conserved.
    """

    chem_id: str
    amount: float
    molarity: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"chem_id": self.chem_id, "amount": self.amount, "molarity": self.molarity}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Content":
        return cls(
            chem_id=str(d.get("chem_id", "")),
            amount=float(d.get("amount", 0.0)),
            molarity=None if d.get("molarity") is None else float(d["molarity"]),
        )


@dataclass(slots=True)
class Vessel:
    id: str
    type_id: str
    label: str
    x: float
    y: float
    width: int
    height: int
    max_vol: float
    temp: float = 22.0
    tare_mass: float = 85.0
    tared_offset: float = 0.0
    sealed: bool = False
    seal_plug: str | None = None
    necks: int = 1
    tube_shape: str = "u_bend"
    pump_flow: int = 0
    contents: list[Content] = field(default_factory=list)

    # ------------------------------------------------------------------ geo
    @property
    def rect(self) -> tuple[float, float, float, float]:
        return (self.x, self.y, self.width, self.height)

    @property
    def center_x(self) -> float:
        return self.x + self.width / 2.0

    @property
    def bottom(self) -> float:
        return self.y + self.height

    @property
    def holds_liquid(self) -> bool:
        return self.max_vol > 0

    @property
    def insulation(self) -> float:
        definition = get_apparatus(self.type_id)
        return definition.insulation if definition else 1.0

    @property
    def can_pour(self) -> bool:
        definition = get_apparatus(self.type_id)
        return bool(definition and definition.can_pour)

    # ------------------------------------------------------------- contents
    def find(self, chem_id: str) -> Content | None:
        for item in self.contents:
            if item.chem_id == chem_id:
                return item
        return None

    def add(self, chem_id: str, amount: float, molarity: float | None = None) -> None:
        """Add reagent, merging with an existing portion of the same id.

        Moles are conserved: two portions at different concentrations merge to
        the volume-weighted mean concentration.  Amounts are rounded to 0.01 to
        mirror the original UI and to keep save files readable.
        """
        if amount <= 0:
            return
        existing = self.find(chem_id)
        if existing is None:
            self.contents.append(Content(chem_id, round(amount, 2), molarity))
            return

        total = existing.amount + amount
        if molarity is not None and existing.molarity is not None and total > 0:
            existing.molarity = (
                existing.amount * existing.molarity + amount * molarity
            ) / total
        elif molarity is not None:
            existing.molarity = molarity
        existing.amount = round(total, 2)

    def clear(self) -> None:
        self.contents.clear()
        self.temp = 22.0
        self.sealed = False
        self.seal_plug = None
        self.tared_offset = 0.0

    def iter_chemicals(self) -> Iterator[tuple[Content, Any]]:
        from ..data.chemicals import get_chemical

        for item in self.contents:
            chem = get_chemical(item.chem_id)
            if chem is not None:
                yield item, chem

    # ------------------------------------------------------------ serialize
    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type_id": self.type_id,
            "label": self.label,
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "max_vol": self.max_vol,
            "temp": self.temp,
            "tare_mass": self.tare_mass,
            "tared_offset": self.tared_offset,
            "sealed": self.sealed,
            "seal_plug": self.seal_plug,
            "necks": self.necks,
            "tube_shape": self.tube_shape,
            "pump_flow": self.pump_flow,
            "contents": [c.to_dict() for c in self.contents],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Vessel":
        return cls(
            id=str(d.get("id", new_id())),
            type_id=str(d.get("type_id", "beaker_250")),
            label=str(d.get("label", "Vessel")),
            x=float(d.get("x", 100.0)),
            y=float(d.get("y", 300.0)),
            width=int(d.get("width", 76)),
            height=int(d.get("height", 96)),
            max_vol=float(d.get("max_vol", 250.0)),
            temp=float(d.get("temp", 22.0)),
            tare_mass=float(d.get("tare_mass", 85.0)),
            tared_offset=float(d.get("tared_offset", 0.0)),
            sealed=bool(d.get("sealed", False)),
            seal_plug=d.get("seal_plug"),
            necks=int(d.get("necks", 1)),
            tube_shape=str(d.get("tube_shape", "u_bend")),
            pump_flow=int(d.get("pump_flow", 0)),
            contents=[Content.from_dict(c) for c in d.get("contents", [])],
        )
