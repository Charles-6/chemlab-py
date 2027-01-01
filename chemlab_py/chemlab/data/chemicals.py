"""Reagent catalogue.

Every number the simulation needs lives in this table so the engine never has
to special-case a chemical id (the original TSX did: ``chem.id === 'h2so4' ? 2
: 1``, ``['nahco3', 'caco3', 'zn', 'fe'].includes(...)``).  Adding a reagent is
now a data edit, not a code edit.

Fields
------
color / alpha   sRGB tint and opacity used to render solutions.
density         g/mL for liquids, g/cm3 for solids.
ph              nominal pH of the undiluted stock (display metadata only -
                the true pH is computed from the equilibrium model).
molarity        nominal stock concentration, mol/L.
molar_mass      g/mol - converts weighed solids into moles.
h_per_mol       strong-acid equivalents per formula unit (also used to size
                the acid + carbonate reaction).
oh_per_mol      strong-base hydroxide equivalents per formula unit.
acidity         stepwise Ka values.  Empty tuple + h_per_mol means "strong
                acid"; (Ka1, Ka2, ...) means the equilibrium solver handles the
                partial dissociation (H2SO4: Ka2 = 0.012).
basicity        Kb for a weak base (NH3: 1.8e-5).  Zero means strong base.
h_per_gas       H+ consumed per gas molecule released (0 = no gas with acid).
indicator_*     pKa and colour of the basic form for pH indicators.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Kind = Literal["liquid", "solid"]


@dataclass(frozen=True, slots=True)
class Chemical:
    id: str
    name: str
    formula: str
    kind: Kind
    category: str
    color: tuple[int, int, int]
    alpha: float
    density: float
    ph: float
    molarity: float
    molar_mass: float
    h_per_mol: float = 0.0
    oh_per_mol: float = 0.0
    acidity: tuple[float, ...] = ()
    basicity: float = 0.0
    h_per_gas: float = 0.0
    indicator_pka: float | None = None
    indicator_colour: tuple[int, int, int] = (236, 72, 153)
    hazard: str = ""

    @property
    def is_liquid(self) -> bool:
        return self.kind == "liquid"

    @property
    def unit(self) -> str:
        return "mL" if self.kind == "liquid" else "g"

    @property
    def is_acid(self) -> bool:
        return bool(self.acidity) or self.h_per_mol > 0

    @property
    def is_base(self) -> bool:
        return self.oh_per_mol > 0 or self.basicity > 0

    @property
    def base_equivalents(self) -> float:
        """Nominal OH- equivalents per formula unit (1 for NH3 as well)."""
        if self.oh_per_mol > 0:
            return self.oh_per_mol
        return 1.0 if self.basicity > 0 else 0.0

    @property
    def is_indicator(self) -> bool:
        return self.indicator_pka is not None


_L = "liquid"
_S = "solid"

CHEMICALS: tuple[Chemical, ...] = (
    # ------------------------------- solvents -------------------------------
    Chemical(
        "h2o", "Deionized Water", "H2O", _L, "solvent",
        (186, 230, 253), 0.35, 1.00, 7.0, 55.5, 18.02,
    ),
    Chemical(
        "ethanol", "Ethanol (95%)", "C2H5OH", _L, "solvent",
        (241, 245, 249), 0.32, 0.79, 7.0, 16.3, 46.07,
        hazard="flammable",
    ),
    # --------------------------------- acids --------------------------------
    Chemical(
        "hcl", "Hydrochloric Acid", "HCl", _L, "acid",
        (224, 242, 254), 0.42, 1.05, 0.5, 1.0, 36.46,
        h_per_mol=1.0, hazard="corrosive",
    ),
    Chemical(
        "h2so4", "Sulfuric Acid", "H2SO4", _L, "acid",
        (254, 249, 195), 0.48, 1.84, 0.1, 2.0, 98.08,
        # Diprotic: first proton strong, second one weak (Ka2 = 0.012).
        h_per_mol=2.0, acidity=(1.0e3, 0.012), hazard="corrosive",
    ),
    Chemical(
        "hno3", "Nitric Acid", "HNO3", _L, "acid",
        (254, 240, 138), 0.45, 1.41, 0.3, 2.0, 63.01,
        h_per_mol=1.0, hazard="oxidizer",
    ),
    # --------------------------------- bases --------------------------------
    Chemical(
        "naoh", "Sodium Hydroxide", "NaOH", _L, "base",
        (224, 231, 255), 0.40, 1.04, 13.8, 1.0, 40.00,
        oh_per_mol=1.0, hazard="corrosive",
    ),
    Chemical(
        "nh3", "Aqueous Ammonia", "NH3.H2O", _L, "base",
        (209, 250, 229), 0.38, 0.91, 11.4, 1.0, 35.05,
        # Weak base: Kb = 1.8e-5 (pKa of NH4+ = 9.25).
        basicity=1.8e-5, hazard="irritant",
    ),
    # --------------------------------- salts --------------------------------
    Chemical(
        "cuso4", "Copper(II) Sulfate", "CuSO4", _L, "salt",
        (14, 165, 233), 0.72, 1.12, 4.5, 0.5, 159.61,
        hazard="irritant",
    ),
    Chemical(
        "kmno4", "Potassium Permanganate", "KMnO4", _L, "salt",
        (126, 34, 206), 0.85, 1.08, 7.2, 0.2, 158.03,
        hazard="oxidizer",
    ),
    Chemical(
        "agno3", "Silver Nitrate", "AgNO3", _L, "salt",
        (241, 245, 249), 0.40, 1.15, 5.8, 0.5, 169.87,
        hazard="irritant",
    ),
    Chemical(
        "fecl3", "Iron(III) Chloride", "FeCl3", _L, "salt",
        (217, 119, 6), 0.72, 1.18, 2.2, 0.5, 162.20,
        hazard="irritant",
    ),
    # ------------------------------- indicators -----------------------------
    Chemical(
        "phenolphthalein", "Phenolphthalein", "C20H14O4", _L, "indicator",
        (248, 250, 252), 0.35, 0.95, 7.0, 0.05, 318.32,
        indicator_pka=9.4, indicator_colour=(236, 72, 153),
    ),
    # -------------------------------- solids --------------------------------
    Chemical(
        "zn", "Zinc Granules", "Zn", _S, "metal",
        (148, 163, 184), 1.0, 7.14, 7.0, 0.0, 65.38,
        h_per_gas=2.0, hazard="flammable",
    ),
    Chemical(
        "cu", "Copper Turnings", "Cu", _S, "metal",
        (217, 119, 6), 1.0, 8.96, 7.0, 0.0, 63.55,
        # Copper does not displace H+ from non-oxidising acids.
        h_per_gas=0.0,
    ),
    Chemical(
        "fe", "Iron Filings", "Fe", _S, "metal",
        (71, 85, 105), 1.0, 7.87, 7.0, 0.0, 55.85,
        h_per_gas=2.0, hazard="flammable",
    ),
    Chemical(
        "nahco3", "Sodium Bicarbonate", "NaHCO3", _S, "salt",
        (248, 250, 252), 1.0, 2.20, 8.3, 0.0, 84.01,
        h_per_gas=1.0,
    ),
    Chemical(
        "caco3", "Calcium Carbonate", "CaCO3", _S, "salt",
        (241, 245, 249), 1.0, 2.71, 9.0, 0.0, 100.09,
        h_per_gas=2.0,
    ),
    Chemical(
        "mno2", "Manganese Dioxide", "MnO2", _S, "salt",
        (30, 41, 59), 1.0, 5.03, 7.0, 0.0, 86.94,
        hazard="oxidizer",
    ),
)

CHEMICAL_BY_ID: dict[str, Chemical] = {c.id: c for c in CHEMICALS}

CATEGORIES: tuple[str, ...] = (
    "all", "acid", "base", "salt", "metal", "solvent", "indicator",
)


def get_chemical(chem_id: str) -> Chemical | None:
    """Look up a reagent, tolerating stale ids from save files."""
    return CHEMICAL_BY_ID.get(chem_id)


def by_category(category: str) -> tuple[Chemical, ...]:
    if category == "all":
        return CHEMICALS
    return tuple(c for c in CHEMICALS if c.category == category)
