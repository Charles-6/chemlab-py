"""Reagent and apparatus catalogues, transcribed from the original TSX.

A ``Reagent`` is a *dispensing recipe*, not a chemical: it says what happens
when you pour N mL of the bottle into a vessel.  Solutions are stored as the
moles of each species they deliver per litre of stock, plus the solvent that
carries the remaining mass, so pouring conserves both mass and volume.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .species import SPECIES, Phase

RGB = tuple[int, int, int]

Kind = Literal["solution", "solid"]


@dataclass(frozen=True, slots=True)
class Reagent:
    id: str
    name: str
    formula: str
    category: str                 # solvent / acid / base / salt / metal / indicator
    kind: Kind
    density: float                # g/mL (solution) or g/cm3 (solid)
    stock_molarity: float         # mol/L for solutions, unused for solids
    # solution: species id -> mol per litre at stock molarity
    # solid:    species id -> mol per gram
    components: tuple[tuple[str, float], ...] = ()
    solvent: str | None = None
    color: RGB | None = None
    opacity: float = 0.35
    hazard: str = ""
    molar_mass: float = 0.0

    @property
    def is_solution(self) -> bool:
        return self.kind == "solution"

    @property
    def unit(self) -> str:
        return "mL" if self.kind == "solution" else "g"

    def portion(self, amount: float, molarity: float | None = None) -> "Portion":
        """Return the material delivered by ``amount`` mL (or g) of this reagent.

        ``molarity`` rescales the solute only; the solvent mass is whatever is
        left of the poured mass.  That keeps ``mass == sum(moles * molar mass)``.
        """
        if self.kind == "solid":
            grams = max(0.0, amount)
            mol = {sp: per_g * grams for sp, per_g in self.components}
            mass = grams
            return Portion(volume_ml=0.0, mass_g=mass, mol=mol)

        volume = max(0.0, amount)
        mass = volume * self.density
        scale = 1.0
        if self.stock_molarity > 0 and molarity is not None:
            scale = max(0.0, molarity) / self.stock_molarity
        mol: dict[str, float] = {}
        solute_mass = 0.0
        for sp, per_litre in self.components:
            m = per_litre * scale * (volume / 1000.0)
            if m <= 0:
                continue
            mol[sp] = mol.get(sp, 0.0) + m
            solute_mass += m * SPECIES[sp].molar_mass
        if self.solvent is not None:
            solvent_mass = max(0.0, mass - solute_mass)
            mol[self.solvent] = mol.get(self.solvent, 0.0) + solvent_mass / SPECIES[self.solvent].molar_mass
        return Portion(volume_ml=volume, mass_g=mass, mol=mol)


@dataclass(frozen=True, slots=True)
class Portion:
    volume_ml: float
    mass_g: float
    mol: dict[str, float]

    @property
    def total_mol(self) -> float:
        return sum(self.mol.values())


@dataclass(frozen=True, slots=True)
class ApparatusDef:
    id: str
    name: str
    category: str
    max_volume_ml: float
    width: int
    height: int
    tare_mass_g: float = 90.0
    #: ports are (name, kind) where kind is 'liquid' | 'gas' | 'electrical' | 'thermal'
    ports: tuple[tuple[str, str], ...] = ()
    can_pour: bool = True
    is_plug: bool = False
    insulation: float = 1.0
    heat_capacity_j_per_k: float = 60.0     # glass + contents base
    has_stopcock: bool = False
    is_heater: bool = False
    is_measuring: bool = False

    @property
    def holds_liquid(self) -> bool:
        return self.max_volume_ml > 0


# ---------------------------------------------------------------------------
# reagents (18, same set as the TSX)
# ---------------------------------------------------------------------------
REAGENTS: tuple[Reagent, ...] = (
    Reagent(
        "water", "Deionized Water", "H2O", "solvent", "solution",
        density=1.000, stock_molarity=55.5, solvent="h2o",
        color=(186, 230, 253), opacity=0.30,
    ),
    Reagent(
        "ethanol", "Ethanol (95%)", "C2H5OH", "solvent", "solution",
        density=0.789, stock_molarity=17.1, solvent="c2h5oh",
        color=(241, 245, 249), opacity=0.25, hazard="flammable",
    ),
    Reagent(
        "hcl", "Hydrochloric Acid", "HCl", "acid", "solution",
        density=1.050, stock_molarity=1.0, solvent="h2o",
        components=(("cl-", 1.0),),
        color=(224, 242, 254), opacity=0.30, hazard="corrosive", molar_mass=36.46,
    ),
    Reagent(
        "h2so4", "Sulfuric Acid", "H2SO4", "acid", "solution",
        density=1.840, stock_molarity=2.0, solvent="h2o",
        components=(("so4", 2.0),),
        color=(254, 249, 195), opacity=0.30, hazard="corrosive", molar_mass=98.08,
    ),
    Reagent(
        "hno3", "Nitric Acid", "HNO3", "acid", "solution",
        density=1.410, stock_molarity=2.0, solvent="h2o",
        components=(("no3-", 2.0),),
        color=(254, 240, 138), opacity=0.28, hazard="oxidizer", molar_mass=63.01,
    ),
    Reagent(
        "naoh", "Sodium Hydroxide", "NaOH", "base", "solution",
        density=1.040, stock_molarity=1.0, solvent="h2o",
        components=(("na+", 1.0),),
        color=(224, 231, 255), opacity=0.28, hazard="corrosive", molar_mass=40.00,
    ),
    Reagent(
        "nh3", "Aqueous Ammonia", "NH3", "base", "solution",
        density=0.910, stock_molarity=1.0, solvent="h2o",
        components=(("nh3", 1.0),),
        color=(209, 250, 229), opacity=0.25, hazard="irritant", molar_mass=17.03,
    ),
    Reagent(
        "cuso4", "Copper(II) Sulfate", "CuSO4", "salt", "solution",
        density=1.120, stock_molarity=0.5, solvent="h2o",
        components=(("cu2+", 0.5), ("so4", 0.5)),
        color=(14, 165, 233), opacity=0.72, hazard="irritant", molar_mass=159.61,
    ),
    Reagent(
        "kmno4", "Potassium Permanganate", "KMnO4", "salt", "solution",
        density=1.080, stock_molarity=0.002, solvent="h2o",
        components=(("k+", 0.002), ("mno4-", 0.002)),
        color=(126, 34, 206), opacity=0.85, hazard="oxidizer", molar_mass=158.03,
    ),
    Reagent(
        "agno3", "Silver Nitrate", "AgNO3", "salt", "solution",
        density=1.150, stock_molarity=0.1, solvent="h2o",
        components=(("ag+", 0.1), ("no3-", 0.1)),
        color=(241, 245, 249), opacity=0.20, hazard="irritant", molar_mass=169.87,
    ),
    Reagent(
        "fecl3", "Iron(III) Chloride", "FeCl3", "salt", "solution",
        density=1.180, stock_molarity=0.5, solvent="h2o",
        components=(("fe3+", 0.5), ("cl-", 1.5)),
        color=(217, 119, 6), opacity=0.72, hazard="irritant", molar_mass=162.20,
    ),
    Reagent(
        "phenolphthalein", "Phenolphthalein", "C20H14O4", "indicator", "solution",
        density=0.950, stock_molarity=0.001, solvent="h2o",
        components=(("hphth", 0.001),),
        color=(248, 250, 252), opacity=0.10, molar_mass=318.32,
    ),
    Reagent(
        "zinc", "Zinc Granules", "Zn", "metal", "solid",
        density=7.14, stock_molarity=0.0,
        components=(("zn(s)", 1.0 / 65.38),),
        color=(148, 163, 184), opacity=1.0, hazard="flammable", molar_mass=65.38,
    ),
    Reagent(
        "copper", "Copper Turnings", "Cu", "metal", "solid",
        density=8.96, stock_molarity=0.0,
        components=(("cu(s)", 1.0 / 63.546),),
        color=(184, 115, 51), opacity=1.0, molar_mass=63.55,
    ),
    Reagent(
        "iron", "Iron Filings", "Fe", "metal", "solid",
        density=7.87, stock_molarity=0.0,
        components=(("fe(s)", 1.0 / 55.845),),
        color=(71, 85, 105), opacity=1.0, hazard="flammable", molar_mass=55.85,
    ),
    Reagent(
        "bicarbonate", "Sodium Bicarbonate", "NaHCO3", "salt", "solid",
        density=2.20, stock_molarity=0.0,
        components=(("na+", 1.0 / 84.007), ("hco3-", 1.0 / 84.007)),
        color=(248, 250, 252), opacity=1.0, molar_mass=84.01,
    ),
    Reagent(
        "caco3", "Calcium Carbonate", "CaCO3", "salt", "solid",
        density=2.71, stock_molarity=0.0,
        components=(("caco3(s)", 1.0 / 100.086),),
        color=(241, 245, 249), opacity=1.0, molar_mass=100.09,
    ),
    Reagent(
        "mno2", "Manganese Dioxide", "MnO2", "salt", "solid",
        density=5.03, stock_molarity=0.0,
        components=(("mno2(s)", 1.0 / 86.937),),
        color=(30, 41, 59), opacity=1.0, hazard="oxidizer", molar_mass=86.94,
    ),
)

REAGENT_BY_ID: dict[str, Reagent] = {r.id: r for r in REAGENTS}

CATEGORIES: tuple[str, ...] = ("all", "acid", "base", "salt", "metal", "solvent", "indicator")


# ---------------------------------------------------------------------------
# apparatus (23: the 19 from the TSX plus separating funnel, distillation head,
# a pH meter and a functional drying rack)
# ---------------------------------------------------------------------------
APPARATUS: tuple[ApparatusDef, ...] = (
    ApparatusDef(
        "beaker_250", "Beaker (250 mL)", "glassware", 250, 76, 96,
        tare_mass_g=92.4, ports=(("mouth", "liquid"),), heat_capacity_j_per_k=105.0,
    ),
    ApparatusDef(
        "erlenmeyer_250", "Erlenmeyer Flask", "glassware", 250, 84, 108,
        tare_mass_g=108.0, ports=(("mouth", "liquid"),), heat_capacity_j_per_k=120.0,
    ),
    ApparatusDef(
        "round_flask", "Multi-Neck Flask (1–10)", "glassware", 500, 98, 112,
        tare_mass_g=145.0, ports=(("neck L", "liquid"), ("neck C", "liquid"), ("neck R", "liquid")),
        heat_capacity_j_per_k=160.0,
    ),
    ApparatusDef(
        "test_tube", "Test Tube (30 mL)", "glassware", 30, 28, 108,
        tare_mass_g=12.0, ports=(("mouth", "liquid"),), heat_capacity_j_per_k=15.0,
    ),
    ApparatusDef(
        "volumetric_flask", "Volumetric Flask (250 mL)", "volumetric", 250, 78, 128,
        tare_mass_g=96.0, ports=(("neck", "liquid"),), heat_capacity_j_per_k=115.0,
    ),
    ApparatusDef(
        "grad_cylinder", "Graduated Cylinder (100 mL)", "volumetric", 100, 42, 136,
        tare_mass_g=78.0, ports=(("mouth", "liquid"),), heat_capacity_j_per_k=70.0,
    ),
    ApparatusDef(
        "burette", "Titration Burette (50 mL)", "volumetric", 50, 28, 170,
        tare_mass_g=64.0, ports=(("top", "liquid"), ("tip", "liquid")),
        heat_capacity_j_per_k=55.0, has_stopcock=True,
    ),
    ApparatusDef(
        "pipette", "Graduated Pipette (10 mL)", "volumetric", 10, 22, 145,
        tare_mass_g=9.0, ports=(("mouth", "liquid"), ("tip", "liquid")),
        heat_capacity_j_per_k=8.0,
    ),
    ApparatusDef(
        "dewar_flask", "Dewar Vacuum Flask", "thermal", 300, 82, 112,
        tare_mass_g=210.0, ports=(("mouth", "liquid"),),
        insulation=0.05, heat_capacity_j_per_k=140.0,
    ),
    ApparatusDef(
        "condenser", "Liebig Reflux Condenser", "thermal", 40, 38, 132,
        tare_mass_g=130.0, can_pour=False,
        ports=(("vapour in", "gas"), ("vapour out", "gas"), ("water in", "liquid"), ("water out", "liquid")),
        heat_capacity_j_per_k=90.0,
    ),
    ApparatusDef(
        "bunsen", "Bunsen Burner", "thermal", 0, 58, 74,
        tare_mass_g=240.0, can_pour=False, is_heater=True,
        ports=(("flame", "thermal"),),
    ),
    ApparatusDef(
        "glass_plug", "Ground-Glass Stopper", "sealing", 0, 26, 26,
        tare_mass_g=8.0, can_pour=False, is_plug=True,
    ),
    ApparatusDef(
        "rubber_plug", "Rubber Sealing Bung", "sealing", 0, 26, 24,
        tare_mass_g=4.0, can_pour=False, is_plug=True,
    ),
    ApparatusDef(
        "glass_tube", "Bendable Delivery Tube", "transfer", 0, 84, 56,
        tare_mass_g=24.0, can_pour=False,
        ports=(("left", "gas"), ("right", "gas")),
    ),
    ApparatusDef(
        "pump", "Peristaltic Transfer Pump", "transfer", 0, 78, 56,
        tare_mass_g=420.0, can_pour=False,
        ports=(("inlet", "liquid"), ("outlet", "liquid")),
    ),
    ApparatusDef(
        "balance", "Analytical Balance (0.00g)", "measuring", 0, 114, 52,
        tare_mass_g=2100.0, can_pour=False, is_measuring=True,
        ports=(("pan", "thermal"),),
    ),
    ApparatusDef(
        "thermometer", "Glass Thermometer (°C)", "measuring", 0, 18, 134,
        tare_mass_g=14.0, can_pour=False, is_measuring=True,
        ports=(("probe", "thermal"),),
    ),
    ApparatusDef(
        "pressure_gauge", "Bourdon Pressure Gauge", "measuring", 0, 54, 70,
        tare_mass_g=180.0, can_pour=False, is_measuring=True,
        ports=(("port", "gas"),),
    ),
    ApparatusDef(
        "grinder", "Mortar & Pestle Grinder", "prep", 80, 78, 54,
        tare_mass_g=260.0, ports=(("bowl", "liquid"),), heat_capacity_j_per_k=220.0,
    ),
    # -------------------------- added in M5 polish --------------------------
    ApparatusDef(
        "sep_funnel", "Separating Funnel (250 mL)", "glassware", 250, 66, 120,
        tare_mass_g=118.0, has_stopcock=True,
        ports=(("top", "liquid"), ("tip", "liquid")), heat_capacity_j_per_k=95.0,
    ),
    ApparatusDef(
        "distillation_head", "Distillation Head", "thermal", 20, 96, 96,
        tare_mass_g=88.0, can_pour=False,
        ports=(("vapour in", "gas"), ("vapour out", "gas"), ("thermometer", "thermal")),
        heat_capacity_j_per_k=70.0,
    ),
    ApparatusDef(
        "ph_meter", "pH Meter", "measuring", 0, 74, 64,
        tare_mass_g=190.0, can_pour=False, is_measuring=True,
        ports=(("probe", "thermal"),),
    ),
    ApparatusDef(
        "drying_rack", "Drying Rack (4 places)", "prep", 0, 320, 132,
        tare_mass_g=150.0, can_pour=False,
    ),
)

#: slot positions on the drying rack, as a fraction of its width
RACK_SLOTS: tuple[float, ...] = (0.125, 0.375, 0.625, 0.875)
#: vertical distance from the rack top to its shelf
RACK_SHELF_OFFSET = 92.0

APPARATUS_BY_ID: dict[str, ApparatusDef] = {a.id: a for a in APPARATUS}

PLUG_IDS = frozenset(a.id for a in APPARATUS if a.is_plug)
HEATER_IDS = frozenset(a.id for a in APPARATUS if a.is_heater)
MEASURING_IDS = frozenset(a.id for a in APPARATUS if a.is_measuring)

APPARATUS_CATEGORIES: tuple[str, ...] = (
    "glassware", "volumetric", "thermal", "sealing", "transfer", "measuring", "prep",
)


def reagent(reagent_id: str) -> Reagent:
    return REAGENT_BY_ID[reagent_id]


def apparatus(type_id: str) -> ApparatusDef:
    return APPARATUS_BY_ID[type_id]


def reagents_by_category(category: str) -> tuple[Reagent, ...]:
    if category == "all":
        return REAGENTS
    return tuple(r for r in REAGENTS if r.category == category)


# sanity: every component species must exist
for _reagent in REAGENTS:
    for _sp, _ in _reagent.components:
        assert _sp in SPECIES, f"{_reagent.id} -> unknown species {_sp}"
    if _reagent.solvent:
        assert SPECIES[_reagent.solvent].phase is Phase.LIQUID
