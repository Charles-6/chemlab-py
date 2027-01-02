"""Chemical species and acid/base systems.

The chemistry engine works on *moles of species*, never on "volume x molarity".
That is what makes material balance testable and what lets precipitation,
gas evolution and neutralisation run through one code path.

A species is a real phase-tagged entity: ``na+`` is aqueous, ``agcl(s)`` is a
precipitate, ``co2(g)`` lives in the headspace.  Acid/base behaviour is not a
property of one species but of an *acid/base system* (a conjugate chain), which
is what the equilibrium solver distributes over.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum

RGB = tuple[int, int, int]


class Phase(str, Enum):
    AQ = "aq"
    LIQUID = "l"
    SOLID = "s"
    GAS = "g"


@dataclass(frozen=True, slots=True)
class Species:
    """One chemical entity, in one phase."""

    id: str
    formula: str            # ASCII; digits become subscripts when rendered
    name: str
    molar_mass: float       # g/mol
    charge: int = 0
    phase: Phase = Phase.AQ
    color: RGB | None = None
    # Absorptivity used by the colour model (Beer-Lambert-ish).  ~1 for a
    # strong chromophore, 0 for a colourless ion.
    epsilon: float = 0.0
    density: float | None = None    # g/mL for pure condensed phases
    hazard: str = ""
    # Reserved normalized surface-reflection hint; not rendered yet.
    luster: float = 0.0
    roughness: float = 0.72

    @property
    def is_ion(self) -> bool:
        return self.charge != 0

    @property
    def is_solid(self) -> bool:
        return self.phase is Phase.SOLID

    @property
    def is_gas(self) -> bool:
        return self.phase is Phase.GAS

    @property
    def charge_label(self) -> str:
        if self.charge == 0:
            return ""
        magnitude = abs(self.charge)
        return ("+" if self.charge > 0 else "-") if magnitude == 1 else f"{magnitude}{'+' if self.charge > 0 else '-'}"


@dataclass(frozen=True, slots=True)
class AcidBaseSystem:
    """A conjugate chain: protonated form first, fully deprotonated last."""

    id: str
    species: tuple[str, ...]
    pka: tuple[float, ...]

    def __post_init__(self) -> None:
        if len(self.species) != len(self.pka) + 1:
            raise ValueError(f"{self.id}: need len(pka) == len(species) - 1")


# ---------------------------------------------------------------------------
# species table
# ---------------------------------------------------------------------------
_SPECIES: tuple[Species, ...] = (
    # ------------------------------- solvent --------------------------------
    Species("h2o", "H2O", "Water", 18.015, 0, Phase.LIQUID, density=1.0),
    # ------------------------------ ions ------------------------------------
    Species("h+", "H", "Proton", 1.008, +1),
    Species("oh-", "OH", "Hydroxide", 17.007, -1, hazard="corrosive"),
    Species("na+", "Na", "Sodium ion", 22.990, +1),
    Species("k+", "K", "Potassium ion", 39.098, +1),
    Species("cl-", "Cl", "Chloride", 35.45, -1),
    Species("no3-", "NO3", "Nitrate", 62.004, -1, hazard="oxidizer"),
    Species("hso4-", "HSO4", "Hydrogen sulfate", 97.07, -1),
    Species("so4", "SO4", "Sulfate", 96.06, -2),
    Species("nh4+", "NH4", "Ammonium", 18.039, +1),
    Species("nh3", "NH3", "Ammonia", 17.031, 0, hazard="irritant"),
    Species("cu2+", "Cu", "Copper(II)", 63.546, +2, color=(14, 165, 233), epsilon=3.0),
    Species("cuoh+", "CuOH", "Copper(II) hydroxo", 80.553, +1, color=(14, 165, 233), epsilon=2.0),
    Species("fe3+", "Fe", "Iron(III)", 55.845, +3, color=(217, 119, 6), epsilon=8.0),
    Species("fe2+", "Fe", "Iron(II)", 55.845, +2, color=(132, 204, 22), epsilon=0.6),
    Species("feoh2+", "FeOH", "Iron(III) hydroxo", 72.852, +2, color=(217, 119, 6), epsilon=6.0),
    Species("ag+", "Ag", "Silver ion", 107.868, +1),
    Species("ca2+", "Ca", "Calcium ion", 40.078, +2),
    Species("zn2+", "Zn", "Zinc ion", 65.38, +2),
    Species("mn2+", "Mn", "Manganese(II)", 54.938, +2, color=(248, 200, 220), epsilon=6.0),
    Species("co3", "CO3", "Carbonate", 60.009, -2),
    Species("hco3-", "HCO3", "Bicarbonate", 61.017, -1),
    Species("h2co3", "H2CO3", "Carbonic acid", 62.025, 0),
    Species("mno4-", "MnO4", "Permanganate", 118.936, -1, color=(126, 34, 206), epsilon=2200.0, hazard="oxidizer"),
    # ---------------------------- organics ---------------------------------
    Species("c2h5oh", "C2H5OH", "Ethanol", 46.069, 0, Phase.LIQUID, density=0.789),
    Species("hphth", "C20H14O4", "Phenolphthalein (acid form)", 318.32, 0),
    Species("phth-", "C20H13O4", "Phenolphthalein (anion)", 317.31, -1, color=(236, 72, 153), epsilon=16000.0),
    # ------------------------------ solids ----------------------------------
    Species("zn(s)", "Zn", "Zinc metal", 65.38, 0, Phase.SOLID, color=(148, 163, 184), density=7.14, hazard="flammable"),
    Species("cu(s)", "Cu", "Copper metal", 63.546, 0, Phase.SOLID, color=(184, 115, 51), density=8.96),
    Species("fe(s)", "Fe", "Iron metal", 55.845, 0, Phase.SOLID, color=(71, 85, 105), density=7.87),
    Species("caco3(s)", "CaCO3", "Calcium carbonate", 100.086, 0, Phase.SOLID, color=(241, 245, 249), density=2.71),
    Species("mno2(s)", "MnO2", "Manganese dioxide", 86.937, 0, Phase.SOLID, color=(30, 41, 59), density=5.03, hazard="oxidizer"),
    Species("agcl(s)", "AgCl", "Silver chloride", 143.318, 0, Phase.SOLID, color=(248, 250, 252), density=5.56),
    Species("cu(oh)2(s)", "Cu(OH)2", "Copper(II) hydroxide", 97.561, 0, Phase.SOLID, color=(56, 189, 248), density=3.37),
    Species("fe(oh)3(s)", "Fe(OH)3", "Iron(III) hydroxide", 106.867, 0, Phase.SOLID, color=(180, 83, 9), density=3.4),
    Species("caso4(s)", "CaSO4", "Calcium sulfate", 136.14, 0, Phase.SOLID, color=(248, 250, 252), density=2.32),
    # ------------------------------- gases ----------------------------------
    Species("co2(g)", "CO2", "Carbon dioxide", 44.009, 0, Phase.GAS),
    Species("h2(g)", "H2", "Hydrogen", 2.016, 0, Phase.GAS, hazard="flammable"),
    Species("h2o(g)", "H2O", "Water vapour", 18.015, 0, Phase.GAS),
    Species("n2(g)", "N2", "Nitrogen", 28.014, 0, Phase.GAS),
    Species("o2(g)", "O2", "Oxygen", 31.998, 0, Phase.GAS),
    # Kept as a pressure-bearing mixture species for compatibility with the
    # headspace model; its representative composition is declared below.
    Species("air", "N2/O2/H2O/CO2", "Humid air (simplified mixture)", 28.65, 0, Phase.GAS),
)

SPECIES: dict[str, Species] = {s.id: s for s in _SPECIES}

# ---------------------------------------------------------------------------
# acid/base systems (conjugate chains)
# ---------------------------------------------------------------------------
SYSTEMS: tuple[AcidBaseSystem, ...] = (
    # carbonate: H2CO3 / HCO3- / CO3^2-
    AcidBaseSystem("carbonate", ("h2co3", "hco3-", "co3"), (6.35, 10.33)),
    # sulfate second proton
    AcidBaseSystem("sulfate", ("hso4-", "so4"), (1.99,)),
    # ammonia / ammonium
    AcidBaseSystem("ammonium", ("nh4+", "nh3"), (9.25,)),
    # Cu2+ hydrolysis (this is why copper sulfate solutions are acidic)
    AcidBaseSystem("copper", ("cu2+", "cuoh+"), (8.0,)),
    # Fe3+ hydrolysis
    AcidBaseSystem("iron", ("fe3+", "feoh2+"), (2.20,)),
    # phenolphthalein
    AcidBaseSystem("phenolphthalein", ("hphth", "phth-"), (9.40,)),
)

SYSTEM_BY_ID: dict[str, AcidBaseSystem] = {s.id: s for s in SYSTEMS}

# species id -> (system id, index in chain)
SYSTEM_MEMBERSHIP: dict[str, tuple[str, int]] = {}
for _system in SYSTEMS:
    for _index, _species_id in enumerate(_system.species):
        SYSTEM_MEMBERSHIP[_species_id] = (_system.id, _index)

# ---------------------------------------------------------------------------
# solubility equilibria: solid <-> dissolved ions
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Solubility:
    solid: str
    ions: tuple[tuple[str, int], ...]   # species id, stoichiometric coefficient
    ksp: float

    @property
    def charge_release(self) -> int:
        return sum(SPECIES[ion].charge * count for ion, count in self.ions)


SOLUBILITIES: tuple[Solubility, ...] = (
    Solubility("agcl(s)", (("ag+", 1), ("cl-", 1)), 1.8e-10),
    Solubility("cu(oh)2(s)", (("cu2+", 1), ("oh-", 2)), 2.2e-20),
    Solubility("fe(oh)3(s)", (("fe3+", 1), ("oh-", 3)), 2.8e-39),
    Solubility("caco3(s)", (("ca2+", 1), ("co3", 1)), 3.3e-9),
    Solubility("caso4(s)", (("ca2+", 1), ("so4", 1)), 4.93e-5),
)

SOLUBILITY_BY_SOLID: dict[str, Solubility] = {s.solid: s for s in SOLUBILITIES}

# Species that the engine treats as strong (fully dissociated) electrolytes:
# their ions are added directly, so no acid/base system is needed for them.
STRONG_IONS = frozenset({"na+", "k+", "cl-", "no3-", "mno4-", "ag+", "ca2+", "zn2+", "mn2+"})

# Gases that can be in the headspace and (partly) in solution.
GASES = frozenset({"co2(g)", "h2(g)", "h2o(g)", "n2(g)", "o2(g)", "air"})

# Representative humid air at 25 °C and about 50% relative humidity.  This
# is a deliberately simplified mixture: argon and other trace gases are
# folded into nitrogen/oxygen.  Values are mole fractions and sum to one.
AIR_COMPOSITION: tuple[tuple[str, float], ...] = (
    ("n2(g)", 0.7775),
    ("o2(g)", 0.2063),
    ("h2o(g)", 0.0158),
    ("co2(g)", 0.0004),
)

# Henry constants, mol/(L * kPa) at 25 degC for dissolved-gas partitioning.
HENRY: dict[str, float] = {
    "co2": 3.4e-4,
    "h2": 7.8e-6,
}

# colourless default
NO_COLOR: RGB = (200, 220, 235)


def species(species_id: str) -> Species:
    return SPECIES[species_id]


def formula(species_id: str) -> str:
    return SPECIES[species_id].formula


def charge(species_id: str) -> int:
    return SPECIES[species_id].charge


# ---------------------------------------------------------------------------
# generated inorganic data (v7): 80 stable elements + common compounds
# ---------------------------------------------------------------------------
from .formula import molar_mass as _formula_mass  # noqa: E402
from .inorganic import ELEMENT_SPECIES, NEW_ACID_SYSTEMS, NEW_SPECIES  # noqa: E402
from .elemental_visuals import ELEMENT_COLOR, ELEMENT_LUSTER  # noqa: E402

_PHASE_BY_TAG = {"aq": Phase.AQ, "s": Phase.SOLID, "l": Phase.LIQUID, "g": Phase.GAS}

for _record in NEW_SPECIES:
    (_sid, _formula, _name, _tag, _charge, _color, _epsilon, _density, _hazard) = _record
    if _sid in SPECIES:
        continue
    SPECIES[_sid] = Species(
        _sid, _formula, _name, _formula_mass(_formula), _charge,
        _PHASE_BY_TAG[_tag], _color, _epsilon, _density, _hazard,
    )

# Pure element appearance data is kept separate from periodic-table category
# colors. Luster is prepared for a later renderer pass and has no visual effect yet.
for _symbol, _species_id in ELEMENT_SPECIES.items():
    _species = SPECIES[_species_id]
    SPECIES[_species_id] = replace(
        _species,
        color=ELEMENT_COLOR.get(_symbol, _species.color),
        luster=ELEMENT_LUSTER.get(_symbol, _species.luster),
    )

SYSTEMS = SYSTEMS + tuple(
    AcidBaseSystem(_system_id, tuple(_species_ids), tuple(_pka))
    for _system_id, _species_ids, _pka in NEW_ACID_SYSTEMS
)
SYSTEM_BY_ID = {s.id: s for s in SYSTEMS}
SYSTEM_MEMBERSHIP = {}
for _system in SYSTEMS:
    for _index, _species_id in enumerate(_system.species):
        SYSTEM_MEMBERSHIP[_species_id] = (_system.id, _index)

GASES = frozenset(sid for sid, sp in SPECIES.items() if sp.phase is Phase.GAS)
HENRY.update({
    "co2": 3.4e-4,
    "h2": 7.8e-6,
    "o2": 1.3e-5,
    "n2": 6.4e-6,
    "so2": 1.2e-2,
    "h2s": 1.0e-3,
    "nh3": 5.8e-4,
    "cl2": 9.0e-4,
})

# ---------------------------------------------------------------------------
# v7.1 additions: aqueous halogens and complex ions used by the reaction rules
# ---------------------------------------------------------------------------
_EXTRA_SPECIES = (
    ("br2", "Br2", "Bromine (aq)", 0, (198, 83, 30), 2.0),
    ("i2", "I2", "Iodine (aq)", 0, (120, 40, 130), 8.0),
    ("ag(nh3)2+", "Ag(NH3)2", "Silver diammine", 1, None, 0.0),
    ("cu(nh3)4", "Cu(NH3)4", "Tetraamminecopper(II)", 2, (25, 80, 180), 400.0),
    ("fescn2+", "FeSCN", "Thiocyanatoiron(III)", 2, (200, 30, 30), 1500.0),
)
for _sid, _formula, _name, _charge, _color, _epsilon in _EXTRA_SPECIES:
    SPECIES[_sid] = Species(
        _sid, _formula, _name, _formula_mass(_formula), _charge, Phase.AQ,
        _color, _epsilon,
    )
