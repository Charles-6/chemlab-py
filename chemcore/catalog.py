"""Reagent and apparatus catalogues: the original TSX set plus the v6/v7 additions.

A ``Reagent`` is a *dispensing recipe*, not a chemical: it says what happens
when you pour N mL of the bottle into a vessel.  Solutions are stored as the
moles of each species they deliver per litre of stock, plus the solvent that
carries the remaining mass, so pouring conserves both mass and volume.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

from .species import SPECIES, Phase
from .inorganic import ELEMENT_REAGENT, ELEMENT_SPECIES, NEW_REAGENTS
from .elemental_visuals import DEFAULT_REAGENT_COLOR, ELEMENT_REAGENT_COLOR, ELEMENT_REAGENT_LUSTER

RGB = tuple[int, int, int]

Kind = Literal["solution", "solid", "gas", "liquid"]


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
    # Reserved normalized surface-reflection hint; the renderer does not use it yet.
    luster: float = 0.0
    roughness: float = 0.72

    @property
    def is_solution(self) -> bool:
        return self.kind == "solution"

    @property
    def is_gas(self) -> bool:
        return self.kind == "gas"

    @property
    def unit(self) -> str:
        if self.kind == "solution":
            return "mL"
        if self.kind == "gas":
            return "mL (gas, 25 C)"
        return "g"

    def portion(self, amount: float, molarity: float | None = None) -> "Portion":
        """Return the material delivered by ``amount`` mL (or g) of this reagent.

        ``molarity`` rescales the solute only; the solvent mass is whatever is
        left of the poured mass.  That keeps ``mass == sum(moles * molar mass)``.
        Gases are dosed in mL at 25 C / 101.325 kPa (molar volume 24.465 L/mol);
        liquid elements such as Br2 and Hg are weighed in grams like solids.
        """
        if self.kind == "gas":
            moles_gas = max(0.0, amount) / 1000.0 / 24.465
            mol = {sp: per_mol * moles_gas for sp, per_mol in self.components}
            return Portion(volume_ml=0.0, mass_g=moles_gas * self.molar_mass, mol=mol)
        if self.kind in ("solid", "liquid"):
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
    necks: int = 1
    material: str = "auto"
    luster: float = 0.72
    roughness: float = 0.18

    def __post_init__(self) -> None:
        if self.material != "auto":
            return
        material = "glass" if self.category in ("glassware", "volumetric") or self.id in {"glass_tube", "glass_plug"} else "metal"
        if self.id == "rubber_plug":
            material = "rubber"
        elif self.id in {"ring_mat"}:
            material = "porcelain"
        elif self.id in {"stir_rod", "microscope_slide"}:
            material = "glass"
        object.__setattr__(self, "material", material)
        object.__setattr__(self, "luster", {"glass": 0.78, "metal": 0.68, "porcelain": 0.24, "rubber": 0.08}[material])
        object.__setattr__(self, "roughness", {"glass": 0.16, "metal": 0.34, "porcelain": 0.62, "rubber": 0.86}[material])

    @property
    def holds_liquid(self) -> bool:
        return self.max_volume_ml > 0


# ---------------------------------------------------------------------------
# base reagents (18, same set as the TSX); generated inorganic reagents are appended below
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

REAGENTS = REAGENTS + tuple(
    Reagent(
        rid, name, formula, category, kind,
        density=density, stock_molarity=stock, components=tuple(components),
        solvent=solvent, color=color, opacity=opacity, hazard=hazard,
        molar_mass=molar_mass or 0.0,
    )
    for (rid, name, formula, category, kind, density, stock, components,
         solvent, color, opacity, hazard, molar_mass) in NEW_REAGENTS
)

# v7.1 supplementary reagents: concentrated nitric acid (for oxidising-acid and
# passivation chemistry) and bromine water (for halogen displacement).
REAGENTS = REAGENTS + (
    Reagent(
        "hno3_conc", "Concentrated Nitric Acid (14 M)", "HNO3", "acid", "solution",
        density=1.42, stock_molarity=14.0, components=(("no3-", 14.0),),
        solvent="h2o", color=(254, 240, 138), opacity=0.28, hazard="oxidizer",
        molar_mass=63.01,
    ),
    Reagent(
        "br2_water", "Bromine Water", "Br2", "other", "solution",
        density=1.0, stock_molarity=0.1, components=(("br2", 0.1),),
        solvent="h2o", color=(198, 83, 30), opacity=0.35, hazard="toxic",
        molar_mass=159.81,
    ),
)

# Use material appearance rather than periodic-table family colors for elemental
# samples, and give unspecified colorless/white reagents a neutral swatch.
_COLORLESS_REAGENTS = {"water", "ethanol", "hcl", "h2so4", "hno3", "naoh", "nh3", "agno3", "phenolphthalein"}
REAGENTS = tuple(
    replace(
        reagent,
        color=(
            ELEMENT_REAGENT_COLOR[reagent.id]
            if reagent.id in ELEMENT_REAGENT_COLOR
            else DEFAULT_REAGENT_COLOR
            if reagent.id in _COLORLESS_REAGENTS or reagent.color is None
            else reagent.color
        ),
        luster=ELEMENT_REAGENT_LUSTER.get(reagent.id, reagent.luster),
    )
    for reagent in REAGENTS
)

REAGENT_BY_ID: dict[str, Reagent] = {r.id: r for r in REAGENTS}

CATEGORIES: tuple[str, ...] = (
    "all", "acid", "base", "salt", "metal", "nonmetal", "metalloid",
    "oxide", "hydride", "solvent", "indicator", "other",
)


# ---------------------------------------------------------------------------
# apparatus (23: the 19 from the TSX plus separating funnel, distillation head,
# a pH meter and a functional drying rack)
# ---------------------------------------------------------------------------
APPARATUS: tuple[ApparatusDef, ...] = (
    ApparatusDef(
        "beaker_250", 'Beaker (250 mL)', "glassware",
        250, 76, 96,
        tare_mass_g=90.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=140,
    ),
    ApparatusDef(
        "erlenmeyer_250", 'Erlenmeyer Flask', "glassware",
        250, 84, 108,
        tare_mass_g=90.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=140,
    ),
    ApparatusDef(
        "round_flask", 'Multi-Neck Flask (1–10)', "glassware",
        500, 98, 112,
        tare_mass_g=90.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=240,
        necks=3,
    ),
    ApparatusDef(
        "volumetric_flask", 'Volumetric Flask (250 mL)', "volumetric",
        250, 78, 128,
        tare_mass_g=70.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=140,
    ),
    ApparatusDef(
        "grad_cylinder", 'Graduated Cylinder (100 mL)', "volumetric",
        100, 42, 136,
        tare_mass_g=70.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=80,
    ),
    ApparatusDef(
        "burette", 'Titration Burette (50 mL)', "volumetric",
        50, 28, 170,
        tare_mass_g=70.0, can_pour=True,
        ports=(("top", "liquid"), ("tip", "liquid")), heat_capacity_j_per_k=60,
        has_stopcock=True,
    ),
    ApparatusDef(
        "pipette", 'Graduated Pipette (10 mL)', "volumetric",
        10, 22, 145,
        tare_mass_g=70.0, can_pour=True,
        ports=(("mouth", "liquid"), ("tip", "liquid")), heat_capacity_j_per_k=44,
    ),
    ApparatusDef(
        "test_tube", 'Test Tube (30 mL)', "glassware",
        30, 28, 108,
        tare_mass_g=90.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=52,
    ),
    ApparatusDef(
        "dewar_flask", 'Dewar Vacuum Flask', "thermal",
        300, 82, 112,
        tare_mass_g=120.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=160,
        insulation=0.05,
    ),
    ApparatusDef(
        "condenser", 'Liebig Reflux Condenser', "thermal",
        40, 38, 132,
        tare_mass_g=120.0, can_pour=False,
        ports=(("vapour in", "gas"), ("vapour out", "gas"), ("water in", "liquid"), ("water out", "liquid")), heat_capacity_j_per_k=56,
    ),
    ApparatusDef(
        "bunsen", 'Bunsen Burner', "thermal",
        0, 58, 74,
        tare_mass_g=120.0, can_pour=False,
        ports=(("flame", "thermal"),), heat_capacity_j_per_k=40, is_heater=True,
    ),
    ApparatusDef(
        "glass_plug", 'Ground-Glass Stopper', "sealing",
        0, 26, 26,
        tare_mass_g=6.0, can_pour=False,
        ports=(), heat_capacity_j_per_k=40,
    ),
    ApparatusDef(
        "rubber_plug", 'Rubber Sealing Bung', "sealing",
        0, 26, 24,
        tare_mass_g=6.0, can_pour=False,
        ports=(), heat_capacity_j_per_k=40,
    ),
    ApparatusDef(
        "glass_tube", 'Bendable Delivery Tube', "transfer",
        15, 92, 56,
        tare_mass_g=60.0, can_pour=False,
        ports=(("left", "gas"), ("right", "gas")), heat_capacity_j_per_k=46,
    ),
    ApparatusDef(
        "pump", 'Peristaltic Transfer Pump', "transfer",
        20, 78, 56,
        tare_mass_g=60.0, can_pour=False,
        ports=(("inlet", "liquid"), ("outlet", "liquid")), heat_capacity_j_per_k=48,
    ),
    ApparatusDef(
        "balance", 'Analytical Balance (0.00g)', "measuring",
        0, 114, 52,
        tare_mass_g=140.0, can_pour=False,
        ports=(("pan", "thermal"),), heat_capacity_j_per_k=40,
    ),
    ApparatusDef(
        "thermometer", 'Glass Thermometer (°C)', "measuring",
        0, 18, 134,
        tare_mass_g=140.0, can_pour=False,
        ports=(("probe", "thermal"),), heat_capacity_j_per_k=40,
    ),
    ApparatusDef(
        "pressure_gauge", 'Bourdon Pressure Gauge', "measuring",
        0, 54, 70,
        tare_mass_g=140.0, can_pour=False,
        ports=(("port", "gas"),), heat_capacity_j_per_k=40,
    ),
    ApparatusDef(
        "grinder", 'Mortar & Pestle Grinder', "prep",
        80, 78, 54,
        tare_mass_g=150.0, can_pour=True,
        ports=(("bowl", "liquid"),), heat_capacity_j_per_k=72,
    ),
    ApparatusDef(
        "petri_dish", 'Petri Dish / Watch Glass (40 mL)', "glassware",
        40, 92, 42,
        tare_mass_g=90.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=56,
    ),
    ApparatusDef(
        "filter_funnel", 'Filter Funnel + Paper (100 mL)', "filtration",
        100, 68, 104,
        tare_mass_g=80.0, can_pour=True,
        ports=(("mouth", "liquid"), ("tip", "liquid")), heat_capacity_j_per_k=80,
    ),
    ApparatusDef(
        "sep_funnel", 'Separatory Funnel (150 mL)', "separation",
        150, 70, 150,
        tare_mass_g=110.0, can_pour=True,
        ports=(("top", "liquid"), ("tip", "liquid")), heat_capacity_j_per_k=100,
        has_stopcock=True,
    ),
    ApparatusDef(
        "desiccator", 'Glass Desiccator (200 mL)', "storage",
        200, 112, 112,
        tare_mass_g=130.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=120,
    ),
    ApparatusDef(
        "weigh_bottle", 'Weighing Bottle (30 mL)', "measuring",
        30, 48, 68,
        tare_mass_g=140.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=52,
    ),
    ApparatusDef(
        "evap_dish", 'Evaporating Dish (60 mL)', "prep",
        60, 96, 44,
        tare_mass_g=150.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=64,
    ),
    ApparatusDef(
        "soxhlet", 'Soxhlet Extractor (120 mL)', "separation",
        120, 70, 164,
        tare_mass_g=110.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=88,
    ),
    ApparatusDef(
        "stopcock_adapter", 'PTFE Stopcock Flow Valve', "transfer",
        20, 56, 60,
        tare_mass_g=60.0, can_pour=False,
        ports=(("in", "gas"), ("out", "gas")), heat_capacity_j_per_k=48,
        has_stopcock=True,
    ),
    ApparatusDef(
        "boiling_tube", 'Boiling Tube (30 mL)', "glassware",
        30, 38, 118,
        tare_mass_g=90.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=52,
    ),
    ApparatusDef(
        "florence_flask", 'Florence / Boiling Flask (500 mL)', "glassware",
        500, 100, 132,
        tare_mass_g=90.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=240,
    ),
    ApparatusDef(
        "pear_flask", 'Pear-Shaped Flask (100 mL)', "glassware",
        100, 76, 116,
        tare_mass_g=90.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=80,
    ),
    ApparatusDef(
        "two_neck_flask", 'Two-Neck Round-Bottom Flask (250 mL)', "glassware",
        250, 108, 132,
        tare_mass_g=90.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=140,
        necks=2,
    ),
    ApparatusDef(
        "watch_glass", 'Watch Glass (20 mL)', "glassware",
        20, 104, 28,
        tare_mass_g=90.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=48,
    ),
    ApparatusDef(
        "crystallizing_dish", 'Crystallizing Dish (150 mL)', "glassware",
        150, 122, 56,
        tare_mass_g=90.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=100,
    ),
    ApparatusDef(
        "reagent_bottle", 'Reagent Storage Bottle (250 mL)', "storage",
        250, 76, 144,
        tare_mass_g=130.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=140,
    ),
    ApparatusDef(
        "dropping_bottle", 'Dropping Bottle (60 mL)', "transfer",
        60, 58, 116,
        tare_mass_g=60.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=64,
    ),
    ApparatusDef(
        "vol_pipette", 'Volumetric Pipette (10 mL)', "volumetric",
        10, 30, 176,
        tare_mass_g=70.0, can_pour=True,
        ports=(("mouth", "liquid"), ("tip", "liquid")), heat_capacity_j_per_k=44,
    ),
    ApparatusDef(
        "grad_pipette", 'Graduated Pipette (10 mL)', "volumetric",
        10, 28, 184,
        tare_mass_g=70.0, can_pour=True,
        ports=(("mouth", "liquid"), ("tip", "liquid")), heat_capacity_j_per_k=44,
    ),
    ApparatusDef(
        "pasteur_pipette", 'Pasteur / Transfer Pipette (3 mL)', "volumetric",
        3, 24, 148,
        tare_mass_g=70.0, can_pour=True,
        ports=(("mouth", "liquid"), ("tip", "liquid")), heat_capacity_j_per_k=41,
    ),
    ApparatusDef(
        "gas_syringe", 'Gas Syringe (100 mL)', "gas_handling",
        100, 142, 54,
        tare_mass_g=140.0, can_pour=False,
        ports=(("nozzle", "gas"),), heat_capacity_j_per_k=80,
    ),
    ApparatusDef(
        "addition_funnel", 'Pressure-Equalizing Addition Funnel (100 mL)', "separation",
        100, 82, 178,
        tare_mass_g=110.0, can_pour=True,
        ports=(("top", "liquid"), ("tip", "liquid")), heat_capacity_j_per_k=80,
        has_stopcock=True,
    ),
    ApparatusDef(
        "buchner_funnel", 'Büchner Funnel (100 mL)', "filtration",
        100, 86, 112,
        tare_mass_g=80.0, can_pour=True,
        ports=(("mouth", "liquid"), ("tip", "liquid")), heat_capacity_j_per_k=80,
    ),
    ApparatusDef(
        "thistle_funnel", 'Thistle Funnel (35 mL)', "transfer",
        35, 52, 144,
        tare_mass_g=60.0, can_pour=True,
        ports=(("mouth", "liquid"), ("tip", "liquid")), heat_capacity_j_per_k=54,
    ),
    ApparatusDef(
        "chrom_column", 'Chromatography Column (25 mL)', "separation",
        25, 42, 194,
        tare_mass_g=110.0, can_pour=True,
        ports=(("top", "liquid"), ("tip", "liquid")), heat_capacity_j_per_k=50,
    ),
    ApparatusDef(
        "gas_washing", 'Gas-Washing Bottle / Drechsel (100 mL)', "gas_handling",
        100, 86, 148,
        tare_mass_g=140.0, can_pour=False,
        ports=(("inlet", "gas"), ("outlet", "gas")), heat_capacity_j_per_k=80,
    ),
    ApparatusDef(
        "crucible", 'Porcelain Crucible (30 mL)', "thermal",
        30, 72, 64,
        tare_mass_g=120.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=52,
    ),
    ApparatusDef(
        "crucible_lid", 'Crucible with Lid (30 mL)', "thermal",
        30, 78, 76,
        tare_mass_g=120.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=52,
    ),
    ApparatusDef(
        "ceramic_boat", 'Combustion / Weighing Boat', "prep",
        12, 90, 32,
        tare_mass_g=150.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=44,
    ),
    ApparatusDef(
        "allihn_condenser", 'Allihn (Bulb) Condenser', "thermal",
        70, 62, 202,
        tare_mass_g=120.0, can_pour=False,
        ports=(("vapour in", "gas"), ("vapour out", "gas"), ("water in", "liquid"), ("water out", "liquid")), heat_capacity_j_per_k=68,
    ),
    ApparatusDef(
        "graham_condenser", 'Graham (Coil) Condenser', "thermal",
        70, 66, 202,
        tare_mass_g=120.0, can_pour=False,
        ports=(("vapour in", "gas"), ("vapour out", "gas"), ("water in", "liquid"), ("water out", "liquid")), heat_capacity_j_per_k=68,
    ),
    ApparatusDef(
        "distillation_head", 'Distillation Head / Still Head', "thermal",
        20, 78, 112,
        tare_mass_g=120.0, can_pour=False,
        ports=(("vapour in", "gas"), ("vapour out", "gas"), ("thermometer", "thermal")), heat_capacity_j_per_k=48,
    ),
    ApparatusDef(
        "vacuum_adapter", 'Vacuum Take-Off Adapter', "thermal",
        10, 66, 86,
        tare_mass_g=120.0, can_pour=False,
        ports=(("in", "gas"), ("out", "gas")), heat_capacity_j_per_k=44,
    ),
    ApparatusDef(
        "thermometer_adapter", 'Thermometer Adapter', "thermal",
        5, 48, 82,
        tare_mass_g=120.0, can_pour=False,
        ports=(("in", "gas"), ("thermometer", "thermal")), heat_capacity_j_per_k=42,
    ),
    ApparatusDef(
        "dean_stark", 'Dean–Stark Water Separator', "thermal",
        35, 76, 168,
        tare_mass_g=120.0, can_pour=False,
        ports=(("vapour in", "gas"), ("vapour out", "gas"), ("water in", "liquid"), ("water out", "liquid")), heat_capacity_j_per_k=54,
    ),
    ApparatusDef(
        "glass_retort", 'Glass Retort', "glassware",
        120, 100, 142,
        tare_mass_g=90.0, can_pour=True,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=88,
    ),
    ApparatusDef(
        "glass_adapter", 'Ground-Glass Connecting Adapter', "thermal",
        8, 68, 78,
        tare_mass_g=120.0, can_pour=False,
        ports=(("in", "gas"), ("out", "gas")), heat_capacity_j_per_k=43,
    ),
    ApparatusDef(
        "drying_tube", 'Calcium-Chloride Drying Tube', "sealing",
        12, 42, 116,
        tare_mass_g=6.0, can_pour=False,
        ports=(("in", "gas"), ("out", "gas")), heat_capacity_j_per_k=44,
    ),
    ApparatusDef(
        "retort_frame", 'Retort Support Frame', "supports",
        0, 120, 230,
        tare_mass_g=420.0, can_pour=False,
        ports=(), heat_capacity_j_per_k=40,
    ),
    ApparatusDef(
        "utility_clamp", '3-Prong Utility Clamp', "supports",
        0, 74, 28,
        tare_mass_g=420.0, can_pour=False,
        ports=(), heat_capacity_j_per_k=40,
    ),
    ApparatusDef(
        "ring_mat", 'Iron Ring + Wire Gauze Mat', "supports",
        0, 96, 30,
        tare_mass_g=420.0, can_pour=False,
        ports=(), heat_capacity_j_per_k=40,
    ),
    ApparatusDef(
        "stir_rod", 'Glass Stirring Rod', "tools",
        0, 14, 140,
        tare_mass_g=20.0, can_pour=False,
        ports=(), heat_capacity_j_per_k=40,
    ),
    ApparatusDef(
        "probe", 'Digital Temperature / pH / EC Probe', "measuring",
        0, 42, 150,
        tare_mass_g=140.0, can_pour=False,
        ports=(("probe", "thermal"),), heat_capacity_j_per_k=40,
    ),
    ApparatusDef(
        "chromatography_jar", 'Chromatography Developing Jar', "separation",
        250, 82, 132,
        tare_mass_g=110.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=140,
    ),
    ApparatusDef(
        "ampoule", 'Sealed Glass Ampoule', "glassware",
        12, 36, 92,
        tare_mass_g=90.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=44,
    ),
    ApparatusDef(
        "bell_jar", 'Bell Jar', "glassware",
        250, 108, 142,
        tare_mass_g=90.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=140,
    ),
    ApparatusDef(
        "cuvette", 'Spectrophotometer Cuvette', "measuring",
        4, 38, 72,
        tare_mass_g=140.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=41,
    ),
    ApparatusDef(
        "eudiometer", 'Eudiometer Tube (100 mL)', "measuring",
        100, 42, 188,
        tare_mass_g=140.0, can_pour=False,
        ports=(("mouth", "gas"), ("bottom", "gas")), heat_capacity_j_per_k=80,
    ),
    ApparatusDef(
        "fermentation_lock", 'Fermentation Airlock', "gas_handling",
        15, 46, 74,
        tare_mass_g=140.0, can_pour=False,
        ports=(("inlet", "gas"), ("outlet", "gas")), heat_capacity_j_per_k=46,
    ),
    ApparatusDef(
        "gas_bubbler", 'Gas Bubbler / Wash Bottle', "gas_handling",
        90, 76, 132,
        tare_mass_g=140.0, can_pour=False,
        ports=(("inlet", "gas"), ("outlet", "gas")), heat_capacity_j_per_k=76,
    ),
    ApparatusDef(
        "glass_aspirator", 'Glass Aspirator Bottle', "gas_handling",
        500, 96, 148,
        tare_mass_g=140.0, can_pour=False,
        ports=(("inlet", "gas"), ("outlet", "gas")), heat_capacity_j_per_k=240,
    ),
    ApparatusDef(
        "hydrometer", 'Hydrometer / Areometer', "measuring",
        0, 30, 174,
        tare_mass_g=140.0, can_pour=False,
        ports=(), heat_capacity_j_per_k=40,
    ),
    ApparatusDef(
        "kipp_apparatus", '', "gas_handling",
        180, 112, 192,
        tare_mass_g=140.0, can_pour=False,
        ports=(("inlet", "gas"), ("outlet", "gas")), heat_capacity_j_per_k=112,
    ),
    ApparatusDef(
        "pycnometer", 'Pycnometer / Specific-Gravity Bottle', "measuring",
        25, 54, 88,
        tare_mass_g=140.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=50,
    ),
    ApparatusDef(
        "nessler_cylinder", 'Nessler Color-Comparison Cylinder', "measuring",
        50, 38, 168,
        tare_mass_g=140.0, can_pour=False,
        ports=(("mouth", "liquid"),), heat_capacity_j_per_k=60,
    ),
    ApparatusDef(
        "microscope_slide", 'Microscope Slide & Cover Slip', "tools",
        1, 96, 24,
        tare_mass_g=20.0, can_pour=False,
        ports=(), heat_capacity_j_per_k=40,
    ),
)

APPARATUS_BY_ID: dict[str, ApparatusDef] = {a.id: a for a in APPARATUS}

PLUG_IDS = frozenset(a.id for a in APPARATUS if a.is_plug)
HEATER_IDS = frozenset(a.id for a in APPARATUS if a.is_heater)
MEASURING_IDS = frozenset(a.id for a in APPARATUS if a.is_measuring)

APPARATUS_CATEGORIES: tuple[str, ...] = (
    "filtration",
    "gas_handling",
    "glassware",
    "measuring",
    "prep",
    "sealing",
    "separation",
    "storage",
    "supports",
    "thermal",
    "tools",
    "transfer",
    "volumetric",
)


REAGENT_BY_FORMULA_KIND: dict[tuple[str, str], Reagent] = {}
for _r in REAGENTS:
    REAGENT_BY_FORMULA_KIND.setdefault((_r.formula, _r.kind), _r)


def reagent(reagent_id: str) -> Reagent:
    return REAGENT_BY_ID[reagent_id]


def reagent_by_formula(formula: str, kind: str = "solid") -> Reagent:
    return REAGENT_BY_FORMULA_KIND[(formula, kind)]


def apparatus(type_id: str) -> ApparatusDef:
    return APPARATUS_BY_ID[type_id]


def reagents_by_category(category: str) -> tuple[Reagent, ...]:
    if category == "all":
        return REAGENTS
    return tuple(r for r in REAGENTS if r.category == category)


# sanity: every component species and element mapping must resolve
for _reagent in REAGENTS:
    for _sp, _ in _reagent.components:
        assert _sp in SPECIES, f"{_reagent.id} -> unknown species {_sp}"
    if _reagent.solvent:
        assert SPECIES[_reagent.solvent].phase is Phase.LIQUID
for _symbol, _rid in ELEMENT_REAGENT.items():
    assert _rid in REAGENT_BY_ID, f"element {_symbol} -> unknown reagent {_rid}"
for _symbol, _sid in ELEMENT_SPECIES.items():
    assert _sid in SPECIES, f"element {_symbol} -> unknown species {_sid}"
