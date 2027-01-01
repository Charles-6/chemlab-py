"""Vessel / apparatus instance model.

A vessel carries both the geometric state (where it is on the bench) and the
material state (``contents`` in **moles of species**, plus liquid volume and
temperature).  Storing moles rather than concentrations is what makes the
material-balance tests in ``tests/test_balance.py`` exact.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Iterable

from .catalog import APPARATUS_BY_ID, Portion, apparatus
from .species import SPECIES, Phase

if TYPE_CHECKING:  # pragma: no cover
    from .chemistry import VesselState

_ids = itertools.count(1)


def new_id(prefix: str = "v") -> str:
    return f"{prefix}-{next(_ids)}"


@dataclass(slots=True)
class Vessel:
    id: str
    type_id: str
    label: str
    x: float = 0.0
    y: float = 0.0
    # ------------------------------------------------------------ material
    volume_ml: float = 0.0                 # liquid volume
    temp_c: float = 22.0
    contents: dict[str, float] = field(default_factory=dict)   # species -> mol
    sealed: bool = False
    seal_plug: str | None = None
    tared_offset_g: float = 0.0
    # ---------------------------------------------------------------- view
    necks: int = 1
    tube_shape: str = "u_bend"
    pump_flow: int = 0
    ground: bool = False        # mortar/pestle preprocessing increases surface area
    agitation: float = 0.0      # 0..1, decays; drives the wobbling liquid surface
    # ------------------------------------------------------------ transient
    last_events: list = field(default_factory=list, repr=False)
    # ------------------------------------------------------------ computed
    state: "VesselState | None" = field(default=None, repr=False, compare=False)
    revision: int = 0

    # ------------------------------------------------------------- geometry
    @property
    def definition(self):
        return apparatus(self.type_id)

    @property
    def width(self) -> int:
        return self.definition.width

    @property
    def height(self) -> int:
        return self.definition.height

    @property
    def center_x(self) -> float:
        return self.x + self.width / 2.0

    @property
    def bottom(self) -> float:
        return self.y + self.height

    @property
    def max_volume_ml(self) -> float:
        return self.definition.max_volume_ml

    @property
    def holds_liquid(self) -> bool:
        return self.max_volume_ml > 0

    @property
    def ports(self) -> tuple[tuple[str, str], ...]:
        return self.definition.ports

    # -------------------------------------------------------------- material
    @property
    def mass_g(self) -> float:
        """Mass of everything currently inside (not including the tare)."""
        return sum(mol * SPECIES[sp].molar_mass for sp, mol in self.contents.items() if mol > 0)

    @property
    def solid_mass_g(self) -> float:
        return sum(
            mol * SPECIES[sp].molar_mass
            for sp, mol in self.contents.items()
            if mol > 0 and SPECIES[sp].phase is Phase.SOLID
        )

    @property
    def total_mass_g(self) -> float:
        return self.definition.tare_mass_g + self.mass_g

    @property
    def free_volume_ml(self) -> float:
        return max(0.0, self.max_volume_ml - self.volume_ml)

    def mol_of(self, species_id: str) -> float:
        return self.contents.get(species_id, 0.0)

    def add_mol(self, species_id: str, mol: float) -> None:
        if mol == 0:
            return
        self.contents[species_id] = self.contents.get(species_id, 0.0) + mol
        if self.contents[species_id] <= 1e-15:
            self.contents.pop(species_id, None)
        self.touch()

    def take_mol(self, species_id: str, mol: float) -> float:
        """Remove up to ``mol``; return how much was actually removed."""
        current = self.contents.get(species_id, 0.0)
        taken = min(current, max(0.0, mol))
        if taken > 0:
            self.contents[species_id] = current - taken
            if self.contents[species_id] <= 1e-15:
                self.contents.pop(species_id, None)
            self.touch()
        return taken

    def add_portion(self, portion: Portion, *, respect_capacity: bool = False) -> float:
        """Add a dispensed portion; returns the volume actually added (mL).

        For liquids the addition is capped by the vessel's free volume (the
        original TSX truncated silently; here the cap is reported so the caller
        can tell the user).
        """
        volume = portion.volume_ml
        if respect_capacity and volume > 0:
            volume = min(volume, self.free_volume_ml)
            scale = volume / portion.volume_ml if portion.volume_ml > 0 else 0.0
        else:
            scale = 1.0
        if scale <= 0:
            return 0.0
        for species_id, mol in portion.mol.items():
            self.add_mol(species_id, mol * scale)
        if volume > 0:
            self.volume_ml += volume
            self.agitation = min(1.0, self.agitation + 0.8)
            self.touch()
        return volume

    def clear(self) -> None:
        self.contents.clear()
        self.volume_ml = 0.0
        self.temp_c = 22.0
        self.sealed = False
        self.seal_plug = None
        self.tared_offset_g = 0.0
        self.touch()

    def touch(self) -> None:
        self.revision += 1
        self.state = None

    # ------------------------------------------------------------ iteration
    def species_by_phase(self, phase: Phase) -> dict[str, float]:
        return {
            sp: mol
            for sp, mol in self.contents.items()
            if mol > 0 and SPECIES[sp].phase is phase
        }

    def iter_species(self) -> Iterable[tuple[str, float]]:
        for sp, mol in self.contents.items():
            if mol > 0:
                yield sp, mol

    # ------------------------------------------------------------ serialise
    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type_id": self.type_id,
            "label": self.label,
            "x": round(self.x, 2),
            "y": round(self.y, 2),
            "volume_ml": round(self.volume_ml, 6),
            "temp_c": round(self.temp_c, 4),
            "contents": {sp: mol for sp, mol in self.contents.items() if mol > 1e-12},
            "sealed": self.sealed,
            "seal_plug": self.seal_plug,
            "tared_offset_g": round(self.tared_offset_g, 4),
            "necks": self.necks,
            "tube_shape": self.tube_shape,
            "pump_flow": self.pump_flow,
            "ground": self.ground,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Vessel":
        type_id = str(data.get("type_id", "beaker_250"))
        if type_id not in APPARATUS_BY_ID:
            type_id = "beaker_250"
        vessel = cls(
            id=str(data.get("id") or new_id()),
            type_id=type_id,
            label=str(data.get("label", "Vessel")),
            x=float(data.get("x", 0.0)),
            y=float(data.get("y", 0.0)),
            volume_ml=float(data.get("volume_ml", 0.0)),
            temp_c=float(data.get("temp_c", 22.0)),
            contents={
                str(sp): float(mol)
                for sp, mol in dict(data.get("contents", {})).items()
                if float(mol) > 0 and sp in SPECIES
            },
            sealed=bool(data.get("sealed", False)),
            seal_plug=data.get("seal_plug"),
            tared_offset_g=float(data.get("tared_offset_g", 0.0)),
            necks=int(data.get("necks", 1)),
            tube_shape=str(data.get("tube_shape", "u_bend")),
            pump_flow=int(data.get("pump_flow", 0)),
            ground=bool(data.get("ground", False)),
        )
        vessel.revision = 1
        return vessel
