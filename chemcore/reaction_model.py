"""Reaction data model: rule, event and report.

The rule model lives apart from the engine so class/family compilers can build
rules without importing the execution loop.  ``family`` is the reaction class
(metal_acid, acid_carbonate, precipitation, ...); ``intensity`` is the tag
consumed by the phenomenon layer.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .intensity import ReactionIntensity

#: Henry constants (mol / (L * kPa)) at 25 C for dissolved-gas partitioning.
HENRY_CO2 = 3.4e-4
HENRY_SO2 = 1.2e-2
P_ATM = 101.325


@dataclass(frozen=True, slots=True)
class ReactionRule:
    id: str
    name: str
    kind: str                       # execution shape: metal_acid | ... | degas
    solid: str | None = None
    ion: str | None = None          # dissolved product / precipitation cation
    also: str | None = None         # second product / degassing precursor
    gas: str | None = None
    gas_per_mol: float = 1.0
    product_solid: str | None = None
    partner_ion: str | None = None  # consumed ion (cementation / oxide)
    h_per_mol: float = 2.0          # H+ consumed per extent
    base_per_mol: float = 0.0       # OH- consumed per extent
    max_ph: float | None = None
    min_ph: float | None = None
    rate: float = 0.02              # mol/(s * mol^(2/3))
    note: str = ""
    ion_coeff: float = 1.0
    also_coeff: float = 1.0
    partner_coeff: float = 1.0
    product_solid_coeff: float = 1.0
    co_ion: str | None = None
    co_ion_coeff: float = 1.0
    henry: float | None = None      # for degas rules
    # v7.1: concentration / temperature gating and Ksp precipitation
    partner_min_molarity: float | None = None
    partner_max_molarity: float | None = None
    min_temp_c: float | None = None
    ksp: float | None = None
    # v7.2: class-based family and severity tag
    family: str = "generic"
    intensity: ReactionIntensity = ReactionIntensity.MODERATE


@dataclass(slots=True)
class ReactionEvent:
    rule_id: str
    name: str
    extent_mol: float
    gas: str | None = None
    note: str = ""
    intensity: ReactionIntensity = ReactionIntensity.MODERATE
    family: str = "generic"

    @property
    def progress(self) -> str:
        return f"{self.name}: {self.extent_mol * 1000:.2f} mmol"

    @property
    def intensity_label(self) -> str:
        return self.intensity.label


@dataclass(slots=True)
class ReactionReport:
    events: list[ReactionEvent] = field(default_factory=list)
    gas_rate_mol_s: float = 0.0

    @property
    def active(self) -> bool:
        return bool(self.events)

    @property
    def intensity(self) -> ReactionIntensity | None:
        """Strongest event tag in this report (None when nothing happened)."""
        if not self.events:
            return None
        return max(self.events, key=lambda event: event.intensity.strength).intensity

    @property
    def intensity_strength(self) -> float:
        return self.intensity.strength if self.intensity is not None else 0.0
