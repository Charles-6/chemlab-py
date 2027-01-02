"""Reaction families and substance classes.

Reaction rules are authored as *families* (metal + acid, acid + carbonate,
cation + anion -> sparingly soluble salt, ...).  A family names the classes of
its reactants; ``REACTION_FAMILIES`` is therefore the class-level rule table.
``RULES`` in :mod:`chemcore.reactions` is a compiled cache of concrete
species-level instances used by the fast execution loop.

Substance classes are derived from element metadata, ion charge, solid-meta
codes and a few family property sets.  The same classes are used by the
review/report layer to explain why two substances belong to a reaction class.
"""

from __future__ import annotations

from dataclasses import dataclass

from .elements import ELEMENTS
from .formula import elements_in
from .inorganic import (
    ACID_ION_BY_SYMBOL,
    ACTIVITY_RANK,
    ELEMENT_SPECIES,
    SOLID_META,
    WATER_METALS,
)
from .intensity import ReactionIntensity
from .species import SPECIES, SYSTEMS

# ---------------------------------------------------------------------------
# substance classes
# ---------------------------------------------------------------------------
ELEMENT = "element"
METAL = "metal"
METAL_ION = "metal_ion"
ACID = "acid"
BASE = "base"
WATER = "water"
OXYGEN = "oxygen"
OXIDE = "oxide"
HYDROXIDE = "hydroxide"
CARBONATE = "carbonate"
SULFITE = "sulfite"
SULFIDE = "sulfide"
OXALATE = "oxalate"
PHOSPHATE = "phosphate"
FLUORIDE = "fluoride"
AMPHOTERIC = "amphoteric"
FE3_ION = "fe3_ion"
NITRATE = "nitrate"
HALOGEN = "halogen"
HALIDE = "halide"
FUEL = "fuel"
LIGAND = "ligand"
COMPLEX_SUBSTRATE = "complex_substrate"
UNSTABLE_ACID = "unstable_acid"
CATION = "cation"
ANION = "anion"
CHROMATE = "chromate"
SULFATE = "sulfate"
PEROXIDE = "peroxide"

_METAL_CATEGORIES = frozenset({
    "alkali metal",
    "alkaline earth metal",
    "transition metal",
    "post-transition metal",
    "lanthanide",
    "actinide",
})
_METAL_ELEMENTS = frozenset(element.symbol for element in ELEMENTS if element.category in _METAL_CATEGORIES)
_ELEMENT_BY_SPECIES = {species_id: symbol for symbol, species_id in ELEMENT_SPECIES.items()}

_AMPHOTERIC_SPECIES = frozenset({
    "al2o3(s)", "al(oh)3(s)", "zno(s)", "zn(oh)2(s)", "sio2(s)",
    "al(s)", "zn(s)", "si(s)",
})
_UNSTABLE_ACIDS = frozenset({"h2co3", "h2so3"})
_PEROXIDE_SPECIES = frozenset({"h2o2", "na2o2(s)", "bao2(s)"})
_FUEL_SPECIES = frozenset({
    "c(s)", "s8(s)", "p4(s)", "mg(s)", "al(s)", "fe(s)", "cu(s)",
    "zn(s)", "h2(g)", "ch4(g)",
})
_HALOGEN_SPECIES = frozenset({"cl2(g)", "br2"})
_HALIDE_ELEMENTS = {"f-": "F", "cl-": "Cl", "br-": "Br", "i-": "I"}
_LIGANDS = frozenset({"nh3", "scn-"})
_COMPLEX_SUBSTRATES = frozenset({
    "ag+", "cu2+", "fe3+", "agcl(s)", "agbr(s)", "cu(oh)2(s)",
})
_AMPHOTERIC_ELEMENTS = frozenset({"Al", "Zn", "Si"})

#: Strong/weak proton donors that can act as the "acid" side of a pair.
#: Proton donors accepted by generic acid-family matching. Hydrogen peroxide
#: is omitted here: in metal mixtures its relevant chemistry is redox, and
#: labelling it as a generic metal-acid reaction is misleading.
_ACID_SPECIES = frozenset({"h+"} | {
    system.species[0]
    for system in SYSTEMS
    if system.species and system.species[0] != "h2o2" and "H" in elements_in(SPECIES[system.species[0]].formula)
})

_SOLID_CODE_CLASS = {
    "O": OXIDE,
    "OH": HYDROXIDE,
    "CO3": CARBONATE,
    "SO3": SULFITE,
    "S": SULFIDE,
}


@dataclass(frozen=True, slots=True)
class SubstanceProfile:
    """Class memberships of one species, used for class-level reasoning."""

    id: str
    classes: frozenset[str]
    element: str | None = None
    charge: int = 0
    phase: str = ""

    def has(self, class_name: str) -> bool:
        return class_name in self.classes


def _metal_element(formula: str) -> str | None:
    for symbol in elements_in(formula):
        if symbol in _METAL_ELEMENTS:
            return symbol
    return None


def _solid_formula_class(formula: str) -> set[str]:
    classes: set[str] = set()
    if "C2O4" in formula:
        classes.add(OXALATE)
    if "PO4" in formula:
        classes.add(PHOSPHATE)
    if "CrO4" in formula:
        classes.add(CHROMATE)
    if "SO4" in formula:
        classes.add(SULFATE)
    symbols = elements_in(formula)
    if "F" in symbols:
        classes.add(FLUORIDE)
    return classes


class _ProfileCache:
    def __init__(self) -> None:
        self._cache: dict[str, SubstanceProfile] = {}

    def get(self, species_id: str) -> SubstanceProfile:
        profile = self._cache.get(species_id)
        if profile is not None:
            return profile
        profile = self._build(species_id)
        self._cache[species_id] = profile
        return profile

    @staticmethod
    def _build(species_id: str) -> SubstanceProfile:
        species = SPECIES[species_id]
        classes: set[str] = set()
        element = _ELEMENT_BY_SPECIES.get(species_id)
        phase = species.phase.value
        charge = species.charge

        if species_id in ("h2o",):
            classes.add(WATER)
        if species_id == "o2(g)":
            classes.add(OXYGEN)
        if species_id == "h+":
            classes.add(ACID)
        if species_id == "oh-":
            classes.add(BASE)
        if species_id in {"nh3", "co3", "hco3-"}:
            classes.add(BASE)
        if species_id in _ACID_SPECIES:
            classes.add(ACID)
        if species_id in _UNSTABLE_ACIDS:
            classes.update({UNSTABLE_ACID, ACID})
        if species_id in _PEROXIDE_SPECIES:
            classes.add(PEROXIDE)
        if species_id == "no3-":
            classes.add(NITRATE)
        if species_id in _HALOGEN_SPECIES:
            classes.add(HALOGEN)
        if species_id in _HALIDE_ELEMENTS:
            classes.add(HALIDE)
        if species_id in _LIGANDS:
            classes.add(LIGAND)
        if species_id in _COMPLEX_SUBSTRATES:
            classes.add(COMPLEX_SUBSTRATE)
        if species_id in _FUEL_SPECIES:
            classes.add(FUEL)
        if species_id in _AMPHOTERIC_SPECIES or element in _AMPHOTERIC_ELEMENTS:
            classes.add(AMPHOTERIC)

        if element is not None:
            classes.add(ELEMENT)
            element_info = next((item for item in ELEMENTS if item.symbol == element), None)
            if element_info is not None and element_info.category in _METAL_CATEGORIES:
                classes.add(METAL)

        if element is None and charge > 0:
            element = _metal_element(species.formula)
        if element is not None and charge > 0 and element in _METAL_ELEMENTS:
            classes.update({METAL_ION, CATION})
            if species_id == "fe3+":
                classes.add(FE3_ION)
        elif charge > 0:
            classes.add(CATION)
        elif charge < 0:
            classes.add(ANION)

        # Aqueous oxyanions and halides.
        ion_classes = {
            "co3": CARBONATE,
            "hco3-": CARBONATE,
            "so3": SULFITE,
            "s2-": SULFIDE,
            "c2o4": OXALATE,
            "po4": PHOSPHATE,
            "f-": FLUORIDE,
            "cl-": HALIDE,
            "br-": HALIDE,
            "i-": HALIDE,
            "cro4": CHROMATE,
            "so4": SULFATE,
        }
        if species_id in ion_classes:
            classes.add(ion_classes[species_id])

        if species_id in SOLID_META:
            code = SOLID_META[species_id][3]
            if code in _SOLID_CODE_CLASS:
                classes.add(_SOLID_CODE_CLASS[code])
        elif species.phase.value == "s":
            classes.update(_solid_formula_class(species.formula))

        return SubstanceProfile(
            id=species_id, classes=frozenset(classes), element=element,
            charge=charge, phase=phase,
        )


_PROFILES = _ProfileCache()


def species_profile(species_id: str) -> SubstanceProfile:
    """Return the (cached) class profile of one species."""
    return _PROFILES.get(species_id)


def classify_species(species_id: str) -> frozenset[str]:
    """Shortcut returning just the class set for a species."""
    return species_profile(species_id).classes


# ---------------------------------------------------------------------------
# reaction families
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class ReactionFamily:
    """Chemical reaction family, independent of the engine execution mode."""

    id: str
    label: str
    reactant_classes: tuple[frozenset[str], ...]
    description: str
    default_intensity: ReactionIntensity
    execution_mode: str = "kinetic"


def _family(
    id: str,
    label: str,
    *roles: frozenset[str],
    description: str,
    intensity: ReactionIntensity = ReactionIntensity.MODERATE,
    execution_mode: str = "kinetic",
) -> ReactionFamily:
    return ReactionFamily(
        id=id, label=label, reactant_classes=tuple(roles),
        description=description, default_intensity=intensity, execution_mode=execution_mode,
    )


FAMILY_ORDER: tuple[str, ...] = (
    "metal_acid",
    "metal_water",
    "acid_oxide",
    "acid_hydroxide",
    "neutralization",
    "acid_carbonate",
    "acid_sulfite",
    "acid_sulfide",
    "acid_oxalate",
    "acid_phosphate",
    "acid_fluoride",
    "amphoteric_base",
    "metal_displacement",
    "fe3_oxidation",
    "oxidising_acid",
    "precipitation",
    "halogen_displacement",
    "combustion",
    "complexation",
    "degas",
    "peroxide_hydrolysis",
    "peroxide_decomposition",
)

REACTION_FAMILIES: dict[str, ReactionFamily] = {family.id: family for family in (
    _family(
        "metal_acid", "金属 + 酸", frozenset({METAL}), frozenset({ACID}),
        description="金属位于活动性顺序氢之前时置换酸中的氢",
        intensity=ReactionIntensity.MODERATE,
    ),
    _family(
        "metal_water", "活泼金属 + 水", frozenset({METAL}), frozenset({WATER}),
        description="活泼金属与液态水反应生成碱和氢气",
        intensity=ReactionIntensity.VIGOROUS,
    ),
    _family(
        "acid_oxide", "酸 + 氧化物", frozenset({ACID}), frozenset({OXIDE}),
        description="碱性/两性氧化物被酸溶解",
    ),
    _family(
        "acid_hydroxide", "酸 + 氢氧化物", frozenset({ACID}), frozenset({HYDROXIDE}),
        description="氢氧化物被酸中和",
    ),
    _family(
        "neutralization", "酸 + 碱（溶液中和）", frozenset({ACID}), frozenset({BASE}),
        description="水溶液中的 H+ 与 OH- 形成水，由酸碱平衡层处理",
        execution_mode="equilibrium",
    ),
    _family(
        "acid_carbonate", "酸 + 碳酸盐", frozenset({ACID}), frozenset({CARBONATE}),
        description="碳酸盐被酸分解放出 CO2",
    ),
    _family(
        "acid_sulfite", "酸 + 亚硫酸盐", frozenset({ACID}), frozenset({SULFITE}),
        description="亚硫酸盐被酸分解放出 SO2",
    ),
    _family(
        "acid_sulfide", "酸 + 硫化物", frozenset({ACID}), frozenset({SULFIDE}),
        description="可酸溶硫化物放出 H2S",
    ),
    _family(
        "acid_oxalate", "酸 + 草酸盐", frozenset({ACID}), frozenset({OXALATE}),
        description="草酸盐被酸转化为草酸",
    ),
    _family(
        "acid_phosphate", "酸 + 磷酸盐", frozenset({ACID}), frozenset({PHOSPHATE}),
        description="磷酸盐被酸转化为磷酸二氢盐/磷酸",
    ),
    _family(
        "acid_fluoride", "酸 + 氟化物", frozenset({ACID}), frozenset({FLUORIDE}),
        description="氟化物被酸转化为 HF",
    ),
    _family(
        "amphoteric_base", "两性物质 + 强碱", frozenset({AMPHOTERIC}), frozenset({BASE}),
        description="Al/Zn/Si 的氧化物、氢氧化物或单质溶于强碱",
    ),
    _family(
        "metal_displacement", "金属置换金属离子", frozenset({METAL}), frozenset({METAL_ION}),
        description="较活泼金属把较不活泼金属离子还原为单质",
        intensity=ReactionIntensity.MODERATE,
    ),
    _family(
        "fe3_oxidation", "金属还原 Fe(III)", frozenset({METAL}), frozenset({FE3_ION}),
        description="金属把 Fe3+ 还原为 Fe2+",
    ),
    _family(
        "oxidising_acid", "金属 + 氧化性酸", frozenset({METAL}), frozenset({NITRATE}),
        description="金属与硝酸反应，按浓度和金属活性竞争生成 H2、NO、N2、NH4+ 或 NO2",
    ),
    _family(
        "precipitation", "难溶盐析出", frozenset({METAL_ION}), frozenset({ANION}),
        description="离子积超过 Ksp 时析出固体盐",
        intensity=ReactionIntensity.MILD,
    ),
    _family(
        "halogen_displacement", "卤素置换卤离子", frozenset({HALOGEN}), frozenset({HALIDE}),
        description="较强的卤素单质把较弱卤素离子氧化为单质",
    ),
    _family(
        "combustion", "可燃物 + O2", frozenset({FUEL}), frozenset({OXYGEN}),
        description="加热条件下可燃物在氧气中燃烧",
        intensity=ReactionIntensity.VIGOROUS,
    ),
    _family(
        "complexation", "配体络合", frozenset({COMPLEX_SUBSTRATE}), frozenset({LIGAND}),
        description="金属离子或难溶盐与配体形成可溶配合物",
        intensity=ReactionIntensity.MILD,
    ),
    _family(
        "degas", "不稳定酸脱气", frozenset({UNSTABLE_ACID}),
        description="H2CO3/H2SO3 超过亨利饱和后放出气体",
        intensity=ReactionIntensity.MILD,
    ),
    _family(
        "peroxide_hydrolysis", "过氧化物水解", frozenset({PEROXIDE}), frozenset({WATER}),
        description="过氧化物与水反应，可能放热并生成过氧化氢",
        intensity=ReactionIntensity.VIGOROUS,
    ),
    _family(
        "peroxide_decomposition", "过氧化氢分解", frozenset({PEROXIDE}),
        description="过氧化氢放热分解为水和氧气",
        intensity=ReactionIntensity.VIGOROUS,
    ),
)}

assert set(REACTION_FAMILIES) == set(FAMILY_ORDER)

# Orthogonal reaction axes. A single family can belong to several axes: for
# example, metal displacement is both a single-displacement pattern and redox.
_FAMILY_AXES: dict[str, tuple[str, ...]] = {
    "metal_acid": ("pattern:single_displacement", "redox:yes", "medium:aqueous_solution"),
    "metal_water": ("pattern:single_displacement", "redox:yes", "medium:aqueous_solution"),
    "metal_displacement": ("pattern:single_displacement", "redox:yes", "medium:aqueous_solution"),
    "fe3_oxidation": ("pattern:metal_redox", "redox:yes", "medium:aqueous_solution"),
    "oxidising_acid": ("pattern:oxidising_acid", "redox:yes", "medium:aqueous_solution"),
    "halogen_displacement": ("pattern:single_displacement", "redox:yes", "medium:aqueous_solution"),
    "acid_oxide": ("pattern:neutralization", "driving_force:weak_electrolyte_water", "medium:aqueous_solution"),
    "acid_hydroxide": ("pattern:neutralization", "driving_force:weak_electrolyte_water", "medium:aqueous_solution"),
    "neutralization": ("pattern:neutralization", "driving_force:weak_electrolyte_water", "medium:aqueous_solution"),
    "acid_carbonate": ("pattern:metathesis", "driving_force:gas", "medium:aqueous_solution"),
    "acid_sulfite": ("pattern:metathesis", "driving_force:gas", "medium:aqueous_solution"),
    "acid_sulfide": ("pattern:metathesis", "driving_force:gas", "medium:aqueous_solution"),
    "acid_oxalate": ("pattern:acid_base", "driving_force:weak_electrolyte", "medium:aqueous_solution"),
    "acid_phosphate": ("pattern:acid_base", "driving_force:weak_electrolyte", "medium:aqueous_solution"),
    "acid_fluoride": ("pattern:acid_base", "driving_force:weak_electrolyte", "medium:aqueous_solution"),
    "precipitation": ("pattern:metathesis", "driving_force:precipitate", "medium:aqueous_solution"),
    "amphoteric_base": ("pattern:amphoteric_dissolution", "redox:conditional", "medium:aqueous_solution"),
    "combustion": ("pattern:combustion", "redox:yes", "condition:heat", "medium:aqueous_or_gas"),
    "complexation": ("pattern:complexation", "driving_force:complex_formation", "medium:aqueous_solution"),
    "degas": ("pattern:decomposition", "driving_force:gas", "medium:aqueous_solution"),
    "peroxide_hydrolysis": ("pattern:hydrolysis", "condition:exothermic", "medium:aqueous_solution"),
    "peroxide_decomposition": ("pattern:decomposition", "redox:yes", "redox_process:disproportionation", "driving_force:gas", "condition:exothermic", "medium:aqueous_solution"),
}


def classifications_for_family(family_id: str) -> tuple[str, ...]:
    """Return independent pattern, redox, driving-force and medium tags."""
    tags = _FAMILY_AXES.get(family_id, ("pattern:unclassified", "medium:unspecified"))
    if not any(tag.startswith("redox:") for tag in tags):
        tags = tags + ("redox:no",)
    return tags


REACTION_AXIS_VALUES = {
    "pattern": frozenset({
        "single_displacement", "metathesis", "neutralization", "acid_base",
        "hydrolysis", "decomposition", "combustion", "complexation",
        "amphoteric_dissolution", "metal_redox", "oxidising_acid", "unclassified",
    }),
    "redox": frozenset({"yes", "no", "conditional"}),
    "redox_process": frozenset({"electron_transfer", "disproportionation"}),
    "driving_force": frozenset({
        "gas", "precipitate", "weak_electrolyte", "weak_electrolyte_water",
        "complex_formation",
    }),
    "medium": frozenset({"aqueous_solution", "non_aqueous_solution", "aqueous_or_gas", "unspecified"}),
    "condition": frozenset({"heat", "exothermic"}),
}

#: Constants useful to callers that want to reason about a pair without rules.
ACID_REACTIVE_METALS = frozenset(ACID_ION_BY_SYMBOL)
WATER_REACTIVE_METALS = frozenset(WATER_METALS)
ACTIVITY = ACTIVITY_RANK
