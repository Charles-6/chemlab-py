"""Reaction registry.

Each rule is data: which solid dissolves, which ions it yields, whether gas is
released, at what pH, and how fast.  The engine turns a rule into an extent
(mol) limited by the solid present, by the acid actually available
(``proton_capacity_mol`` from the equilibrium solver), by the partner ion of a
cementation or by hydroxide for amphoteric dissolution.

Neutralisation, weak-acid speciation, acid-base equilibrium and precipitation of
Ag(I) halides / metal hydroxides are solved in ``chemcore.equilibrium``; this
module covers the kinetically controlled part:

* metal + acid / metal + water
* carbonate / sulfite / sulfide / oxide / hydroxide + acid
* cementation and Fe(III) redox
* amphoteric Al/Zn/Si dissolution in strong base
* CO2 and SO2 degassing from their unstable acids
* v7.1: extra Ksp precipitates (BaSO4, PbI2, CaC2O4, Ag2CrO4, carbonates,
  phosphates, fluorides, ...), oxalate/phosphate/fluoride acid dissolution
* v7.1: Cu/Ag with dilute or concentrated HNO3, passivation of Al/Fe/Cr/Ni in
  concentrated HNO3, combustion in O2, halogen displacement, Ag/Cu/Fe complexes

Rules are class-first: :mod:`chemcore.reaction_classes` defines the reaction
families (metal + acid, acid + carbonate, cation + anion -> Ksp salt, ...) and
the substance classes.  ``RULES`` below is the compiled cache consumed by this
module's execution loop; every rule carries its ``family`` and an ``intensity``
tag.  The phenomenon layer (``chemcore.phenomena``) consumes the event tags;
``ui/`` only renders the resulting phenomena.
"""

from __future__ import annotations

from dataclasses import replace

from . import atmosphere as atmosphere_model
from .intensity import ReactionIntensity
from .reaction_model import (
    HENRY_CO2,
    HENRY_SO2,
    ReactionEvent,
    ReactionReport,
    ReactionRule,
    effective_intensity,
)
from .reaction_classes import (
    ANION,
    FE3_ION,
    FUEL,
    HALIDE,
    HALOGEN,
    LIGAND,
    METAL,
    METAL_ION,
    OXYGEN,
    REACTION_FAMILIES,
    FAMILY_ORDER,
    COMPLEX_SUBSTRATE,
    species_profile,
    classifications_for_family,
)
from .inorganic import (
    ACID_ION_BY_SYMBOL,
    ACTIVITY_ORDER,
    ELEMENT_SPECIES,
    HYDROXIDE_KSP,
    SALT_1TO1,
    SOLID_META,
    WATER_METALS,
    ACTIVITY_RANK,
    aqueous_metal_displaces,
    metal_ahead_of_hydrogen,
)
from .species import SPECIES, SYSTEM_BY_ID

# ---------------------------------------------------------------------------
# original six rules (kept with their ids for existing saves/tests)
# ---------------------------------------------------------------------------
_BASE_RULES: tuple[ReactionRule, ...] = (
    ReactionRule(
        "zinc_hcl", "Zinc in acid", "metal_acid",
        solid="zn(s)", ion="zn2+", gas="h2(g)", h_per_mol=2.0, gas_per_mol=1.0, max_ph=4.5,
        rate=0.030, note="Zn + 2 H+ -> Zn2+ + H2",
        family="metal_acid", intensity=ReactionIntensity.VIGOROUS,
    ),
    ReactionRule(
        "iron_hcl", "Iron in acid", "metal_acid",
        solid="fe(s)", ion="fe2+", gas="h2(g)", h_per_mol=2.0, gas_per_mol=1.0, max_ph=4.5,
        rate=0.022, note="Fe + 2 H+ -> Fe2+ + H2",
        family="metal_acid", intensity=ReactionIntensity.MODERATE,
    ),
    ReactionRule(
        "calcite_hcl", "Carbonate attacked by acid", "carbonate_acid",
        solid="caco3(s)", ion="ca2+", gas="co2(g)", gas_per_mol=1.0,
        h_per_mol=2.0, max_ph=5.8,
        rate=0.030, note="CaCO3 + 2 H+ -> Ca2+ + CO2 + H2O",
        family="acid_carbonate", intensity=ReactionIntensity.MODERATE,
    ),
    ReactionRule(
        "zinc_cementation", "Zinc displaces copper", "displacement",
        solid="zn(s)", ion="zn2+", partner_ion="cu2+", product_solid="cu(s)",
        rate=0.020, note="Zn + Cu2+ -> Zn2+ + Cu",
        family="metal_displacement", intensity=ReactionIntensity.MODERATE,
    ),
    ReactionRule(
        "iron_cementation", "Iron displaces copper", "displacement",
        solid="fe(s)", ion="fe2+", partner_ion="cu2+", product_solid="cu(s)",
        rate=0.012, note="Fe + Cu2+ -> Fe2+ + Cu",
        family="metal_displacement", intensity=ReactionIntensity.MODERATE,
    ),
    ReactionRule(
        "co2_degas", "Carbon dioxide evolution", "degas",
        also="h2co3", gas="co2(g)", rate=8.0, henry=HENRY_CO2,
        note="H2CO3 -> CO2(g) + H2O (Henry oversaturation)",
        family="degas", intensity=ReactionIntensity.MILD,
    ),
)


def _surface(solid_mol: float, grind_factor: float) -> float:
    """Reactive surface proxy: mass^(2/3), increased by grinding."""
    return max(0.0, solid_mol) ** (2.0 / 3.0) * grind_factor


_ACID_KINDS = {
    "metal_acid",
    "carbonate_acid",
    "sulfite_acid",
    "sulfide_acid",
    "oxide_acid",
    "hydroxide_acid",
    "oxalate_acid",
    "phosphate_acid",
    "fluoride_acid",
}

#: Metals that passivate in concentrated nitric acid.  The check is a teaching
#: heuristic (see the note in README): nitrate molarity >= 10 M and pH < 1.
_PASSIVATED_SOLIDS = frozenset(
    sid for sid in (ELEMENT_SPECIES.get(s) for s in ("Al", "Fe", "Cr", "Ni"))
    if sid is not None
)
_NITRIC_COMPETITIVE_METALS = frozenset(
    ELEMENT_SPECIES[symbol]
    for symbol in ACTIVITY_ORDER[:ACTIVITY_ORDER.index("H")]
    if symbol in ELEMENT_SPECIES and symbol in ACID_ION_BY_SYMBOL
)


def _extent(
    rule: ReactionRule,
    *,
    solid_mol: float,
    ph: float,
    proton_capacity: float,
    hydroxide_mol: float,
    partner_mol: float,
    grind_factor: float,
    dt: float,
    temperature_c: float = 25.0,
    partner_molarity: float = 0.0,
    nitrate_molarity: float = 0.0,
) -> float:
    if dt <= 0:
        return 0.0
    if rule.execution_mode == "precipitate":
        return 0.0
    if rule.execution_mode == "degas":
        return solid_mol  # handled by the caller with volume

    if rule.min_temp_c is not None and temperature_c < rule.min_temp_c:
        return 0.0
    if rule.partner_min_molarity is not None and partner_molarity < rule.partner_min_molarity:
        return 0.0
    if rule.partner_max_molarity is not None and partner_molarity >= rule.partner_max_molarity:
        return 0.0
    if (
        rule.execution_mode in {"metal_acid", "metal_water"}
        and rule.solid in _PASSIVATED_SOLIDS
        and nitrate_molarity >= 10.0
        and ph < 1.0
    ):
        # Al/Fe/Cr/Ni are passivated by concentrated nitric acid.
        return 0.0

    # Active metals have explicit competing nitric-acid branches below. Do not
    # also run the generic non-oxidising-acid hydrogen rule for those metals.
    if rule.family == "metal_acid" and rule.solid in _NITRIC_COMPETITIVE_METALS and nitrate_molarity > 1e-8:
        return 0.0

    if rule.max_ph is not None and ph > rule.max_ph:
        return 0.0
    if rule.min_ph is not None and ph < rule.min_ph:
        return 0.0
    if solid_mol <= 0:
        return 0.0

    limit = solid_mol
    if rule.execution_mode in _ACID_KINDS:
        if rule.h_per_mol <= 0:
            return 0.0
        acid = max(0.0, proton_capacity) / rule.h_per_mol
        limit = min(limit, acid)
        if rule.partner_ion is not None and rule.partner_coeff > 0:
            limit = min(limit, max(0.0, partner_mol) / rule.partner_coeff)
    elif rule.execution_mode == "displacement":
        if rule.partner_coeff <= 0:
            return 0.0
        limit = min(limit, max(0.0, partner_mol) / rule.partner_coeff)
    elif rule.execution_mode == "base":
        if rule.base_per_mol <= 0:
            return 0.0
        limit = min(limit, max(0.0, hydroxide_mol) / rule.base_per_mol)
    elif rule.execution_mode in {"metal_water", "hydrolysis", "decomposition"}:
        pass
    elif rule.execution_mode == "combustion":
        if rule.partner_coeff <= 0:
            return 0.0
        limit = min(limit, max(0.0, partner_mol) / rule.partner_coeff)
    else:
        return 0.0

    rate = rule.rate * _surface(solid_mol, grind_factor) * dt
    return max(0.0, min(limit, rate))


def apply(
    contents: dict[str, float],
    volume_ml: float,
    ph: float,
    proton_capacity: float,
    dt: float,
    grind_factor: float = 1.0,
    temperature_c: float = 25.0,
    headspace_ml: float | None = None,
    sealed: bool = False,
    atmosphere: str = "air",
) -> ReactionReport:
    """Advance every applicable rule by ``dt`` seconds.

    Mutates ``contents`` in place and returns what happened.
    """
    report = ReactionReport()
    if dt <= 0:
        return report

    volume_l = max(0.0, volume_ml) / 1000.0
    ambient_available = {}
    if not sealed and headspace_ml:
        ambient_available = {
            species_id: atmosphere_model.gas_moles_in_volume(
                species_id, atmosphere, headspace_ml, temperature_c,
            )
            for species_id, _fraction in atmosphere_model.composition(atmosphere)
        }
    hydroxide_mol = (10.0 ** (ph - 14.0)) * volume_l if volume_l > 0 else 0.0
    acid_left = max(0.0, proton_capacity)
    base_left = hydroxide_mol
    nitrate_molarity = contents.get("no3-", 0.0) / volume_l if volume_l > 0 else 0.0
    # Competitive branches are proposed from one common snapshot and then
    # scaled together against shared metal, proton and nitrate inventories.
    grouped: dict[str, list[ReactionRule]] = {}
    for candidate in RULES:
        if candidate.competition_group:
            grouped.setdefault(candidate.competition_group, []).append(candidate)
    proposed: dict[str, float] = {}
    for candidates in grouped.values():
        for candidate in candidates:
            metal_mol = contents.get(candidate.solid or "", 0.0)
            partner_mol = contents.get(candidate.partner_ion or "", 0.0)
            proposed[candidate.id] = _extent(
                candidate, solid_mol=metal_mol, ph=ph,
                proton_capacity=acid_left, hydroxide_mol=base_left,
                partner_mol=partner_mol, grind_factor=grind_factor, dt=dt,
                temperature_c=temperature_c,
                partner_molarity=partner_mol / volume_l if volume_l else 0.0,
                nitrate_molarity=nitrate_molarity,
            )
        amount = sum(proposed[c.id] for c in candidates)
        metal_available = max((contents.get(c.solid or "", 0.0) for c in candidates), default=0.0)
        if amount > metal_available and amount > 0:
            factor = metal_available / amount
            for c in candidates:
                proposed[c.id] *= factor
    total_h = sum(proposed[c.id] * c.h_per_mol for cs in grouped.values() for c in cs)
    total_nitrate = sum(proposed[c.id] * c.partner_coeff for cs in grouped.values() for c in cs if c.partner_ion == "no3-")
    shared_factor = 1.0
    if total_h > acid_left and total_h > 0:
        shared_factor = min(shared_factor, acid_left / total_h)
    nitrate_available = max(0.0, contents.get("no3-", 0.0))
    if total_nitrate > nitrate_available and total_nitrate > 0:
        shared_factor = min(shared_factor, nitrate_available / total_nitrate)
    if shared_factor < 1.0:
        proposed = {rule_id: extent * shared_factor for rule_id, extent in proposed.items()}
    for rule in RULES:
        if rule.execution_mode == "precipitate":
            continue
        if rule.execution_mode == "degas":
            if volume_l <= 0:
                continue
            dissolved = contents.get(rule.also or "", 0.0)
            if dissolved <= 1e-9:
                continue
            henry = rule.henry or HENRY_CO2
            p_gas = (dissolved / volume_l) / henry
            ambient_partial_pressure = atmosphere_model.partial_pressure_kpa(rule.gas or "", atmosphere)
            if rule.gas == "so2(g)":
                ambient_partial_pressure = max(ambient_partial_pressure, 1e-6)
            if sealed and headspace_ml and headspace_ml > 0:
                gas_moles = contents.get(rule.gas or "", 0.0)
                existing_pressure = gas_moles * 8.314462618 * (temperature_c + 273.15) / (headspace_ml / 1000.0)
                ambient_partial_pressure = max(ambient_partial_pressure, existing_pressure)
            if p_gas <= ambient_partial_pressure:
                continue
            excess_fraction = 1.0 - ambient_partial_pressure / p_gas
            extent = dissolved * excess_fraction * min(1.0, rule.rate * dt)
            if extent <= 1e-12:
                continue
            contents[rule.also] = dissolved - extent
            if contents[rule.also] <= 1e-15:
                contents.pop(rule.also, None)
            contents[rule.gas or ""] = contents.get(rule.gas or "", 0.0) + extent * rule.gas_per_mol
            report.events.append(
                ReactionEvent(
                    rule.id, rule.name, extent, gas=rule.gas, note=rule.note,
                    intensity=effective_intensity(
                        rule.intensity, extent_mol=extent, dt=dt,
                        temperature_c=temperature_c,
                    ),
                    intrinsic_intensity=rule.intensity, family=rule.family,
                    classifications=rule.classifications,
                )
            )
            report.gas_rate_mol_s += extent * rule.gas_per_mol / dt
            continue

        if volume_l <= 0 and rule.execution_mode != "combustion":
            continue
        solid_mol = contents.get(rule.solid or "", 0.0)
        partner_mol = contents.get(rule.partner_ion or "", 0.0) + ambient_available.get(rule.partner_ion or "", 0.0)
        partner_molarity = partner_mol / volume_l if volume_l > 0 else 0.0
        extent = proposed.get(rule.id) if rule.competition_group else _extent(
            rule,
            solid_mol=solid_mol,
            ph=ph,
            proton_capacity=acid_left,
            hydroxide_mol=base_left,
            partner_mol=partner_mol,
            grind_factor=grind_factor,
            dt=dt,
            temperature_c=temperature_c,
            partner_molarity=partner_molarity,
            nitrate_molarity=nitrate_molarity,
        )
        if rule.competition_group:
            extent = min(extent, solid_mol)
            if rule.h_per_mol > 0:
                extent = min(extent, acid_left / rule.h_per_mol)
            if rule.partner_ion and rule.partner_coeff > 0:
                extent = min(extent, partner_mol / rule.partner_coeff)
        if extent <= 1e-12:
            continue

        # Every reaction in this step shares the same finite acid/base pool.
        if rule.h_per_mol > 0:
            acid_left = max(0.0, acid_left - extent * rule.h_per_mol)
        if rule.base_per_mol > 0:
            base_left = max(0.0, base_left - extent * rule.base_per_mol)

        contents[rule.solid] = solid_mol - extent
        if contents[rule.solid] <= 1e-15:
            contents.pop(rule.solid, None)

        if rule.ion:
            contents[rule.ion] = contents.get(rule.ion, 0.0) + extent * rule.ion_coeff
        if rule.also:
            contents[rule.also] = contents.get(rule.also, 0.0) + extent * rule.also_coeff
        if rule.partner_ion:
            consumed = extent * rule.partner_coeff
            stored = contents.get(rule.partner_ion, 0.0)
            stored_consumed = min(stored, consumed)
            remaining = stored - stored_consumed
            ambient_available[rule.partner_ion] = max(
                0.0, ambient_available.get(rule.partner_ion, 0.0) - (consumed - stored_consumed),
            )
            if remaining > 1e-15:
                contents[rule.partner_ion] = remaining
            else:
                contents.pop(rule.partner_ion, None)
        if rule.co_ion:
            contents[rule.co_ion] = contents.get(rule.co_ion, 0.0) + extent * rule.co_ion_coeff
        if rule.product_solid:
            contents[rule.product_solid] = (
                contents.get(rule.product_solid, 0.0) + extent * rule.product_solid_coeff
            )
        if rule.gas:
            gas_mol = extent * rule.gas_per_mol
            contents[rule.gas] = contents.get(rule.gas, 0.0) + gas_mol
            report.gas_rate_mol_s += gas_mol / dt
        report.heat_j += max(0.0, -rule.heat_j_per_mol) * extent

        report.events.append(
            ReactionEvent(
                rule.id, rule.name, extent, gas=rule.gas, note=rule.note,
                intensity=effective_intensity(
                    rule.intensity, extent_mol=extent, dt=dt,
                    temperature_c=temperature_c,
                ),
                intrinsic_intensity=rule.intensity, family=rule.family,
                classifications=rule.classifications,
            )
        )

    return report


def precipitate(contents: dict[str, float], volume_ml: float) -> list[ReactionEvent]:
    """Precipitate oversaturated solids, one greedy pass, in Ksp order.

    The caller re-solves the equilibrium and repeats until no event occurs.
    Solids are not redissolved here; acid dissolution remains a kinetic rule.
    """
    events: list[ReactionEvent] = []
    if volume_ml <= 0:
        return events
    volume_l = volume_ml / 1000.0
    for rule in PRECIPITATION_RULES:
        if rule.ksp is None or rule.ion is None or rule.partner_ion is None:
            continue
        a = rule.ion_coeff
        b = rule.partner_coeff
        if a <= 0 or b <= 0:
            continue
        cation_mol = contents.get(rule.ion, 0.0)
        anion_mol = contents.get(rule.partner_ion, 0.0)
        if cation_mol <= 1e-15 or anion_mol <= 1e-15:
            continue

        def q_at(extent: float) -> float:
            c = (cation_mol - a * extent) / volume_l
            d = (anion_mol - b * extent) / volume_l
            if c <= 0 or d <= 0:
                return 0.0
            return (c ** a) * (d ** b)

        if q_at(0.0) <= rule.ksp:
            continue
        x_max = min(cation_mol / a, anion_mol / b)
        lo, hi = 0.0, x_max
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            if q_at(mid) > rule.ksp:
                lo = mid
            else:
                hi = mid
        extent = 0.5 * (lo + hi)
        if extent <= 1e-15:
            continue

        remaining_cation = cation_mol - a * extent
        remaining_anion = anion_mol - b * extent
        if remaining_cation > 1e-15:
            contents[rule.ion] = remaining_cation
        else:
            contents.pop(rule.ion, None)
        if remaining_anion > 1e-15:
            contents[rule.partner_ion] = remaining_anion
        else:
            contents.pop(rule.partner_ion, None)
        if rule.product_solid:
            contents[rule.product_solid] = (
                contents.get(rule.product_solid, 0.0) + extent * rule.product_solid_coeff
            )
        events.append(
            ReactionEvent(
                rule.id, rule.name, extent, note=rule.note,
                intensity=rule.intensity, intrinsic_intensity=rule.intensity,
                family=rule.family,
                classifications=rule.classifications,
            )
        )
    return events


def describe(rule_id: str) -> str:
    for rule in RULES:
        if rule.id == rule_id:
            return rule.note or rule.name
    return rule_id


# ---------------------------------------------------------------------------
# generated rules for the expanded element catalogue
# ---------------------------------------------------------------------------
def _generated_rules() -> list[ReactionRule]:
    rules: list[ReactionRule] = []
    rank = ACTIVITY_RANK
    skip_pairs = {("Zn", "cu2+"), ("Fe", "cu2+")}

    # metal + acid (skip Zn/Fe: the original rules above cover them)
    for symbol, ion_id in ACID_ION_BY_SYMBOL.items():
        if symbol in ("Zn", "Fe"):
            continue
        if not metal_ahead_of_hydrogen(symbol):
            continue
        solid_id = ELEMENT_SPECIES.get(symbol)
        if solid_id is None or ion_id not in SPECIES:
            continue
        charge = SPECIES[ion_id].charge
        fast = rank[symbol] < rank.get("Mg", len(rank))
        rules.append(
            ReactionRule(
                f"{symbol.lower()}_acid",
                f"{symbol} in acid",
                "metal_acid",
                solid=solid_id,
                ion=ion_id,
                gas="h2(g)",
                gas_per_mol=charge / 2.0,
                h_per_mol=float(charge),
                max_ph=4.5,
                rate=0.050 if fast else 0.022,
                note=f"{symbol} + {charge} H+ -> {symbol}{'' if charge == 1 else charge}+ + {charge // 2 if charge % 2 == 0 else charge / 2} H2",
                family="metal_acid",
                intensity=ReactionIntensity.VIGOROUS if fast else ReactionIntensity.MODERATE,
            )
        )

    # very active metals + water
    for symbol in WATER_METALS:
        solid_id = ELEMENT_SPECIES.get(symbol)
        ion_id = ACID_ION_BY_SYMBOL.get(symbol)
        if solid_id is None or ion_id is None:
            continue
        charge = SPECIES[ion_id].charge
        rules.append(
            ReactionRule(
                f"{symbol.lower()}_water",
                f"{symbol} reacts with water",
                "metal_water",
                solid=solid_id,
                ion=ion_id,
                gas="h2(g)",
                gas_per_mol=charge / 2.0,
                h_per_mol=0.0,
                min_ph=6.0,
                rate=0.080 if symbol in {"Na", "K", "Li", "Rb", "Cs"} else 0.050,
                note=f"{symbol} + H2O -> {symbol}{'' if charge == 1 else charge}+ + OH- + H2",
                family="metal_water",
                intensity=(
                    ReactionIntensity.VIOLENT
                    if symbol in {"Na", "K", "Li", "Rb", "Cs"}
                    else ReactionIntensity.VIGOROUS
                ),
            )
        )

    # acid dissolution of oxides, hydroxides, carbonates, sulfites and sulfides
    soluble_sulfides = {
        "li+", "na+", "k+", "rb+", "cs+", "mg2+", "ca2+", "sr2+", "ba2+",
        "mn2+", "fe2+", "zn2+", "al3+",
    }
    for solid_id, (sid, cation, c_count, code, a_count, name, formula) in SOLID_META.items():
        if solid_id not in SPECIES:
            continue
        if code == "O":
            h_per = 2.0 * a_count
            rules.append(
                ReactionRule(
                    f"{formula.lower()}_acid",
                    f"{name} + acid",
                    "oxide_acid",
                    solid=solid_id, ion=cation, ion_coeff=float(c_count),
                    h_per_mol=h_per, max_ph=4.5, rate=0.020,
                    note=f"{formula} + {h_per:g} H+ -> {c_count} cation + water",
                    family="acid_oxide", intensity=ReactionIntensity.MODERATE,
                )
            )
        elif code == "OH":
            if solid_id in {"mg(oh)2(s)", "al(oh)3(s)", "cr(oh)3(s)", "mn(oh)2(s)",
                            "fe(oh)2(s)", "fe(oh)3(s)", "co(oh)2(s)", "ni(oh)2(s)",
                            "cu(oh)2(s)", "zn(oh)2(s)", "cd(oh)2(s)", "sn(oh)2(s)",
                            "pb(oh)2(s)", "be(oh)2(s)"}:
                continue
            rules.append(
                ReactionRule(
                    f"{formula.lower()}_acid",
                    f"{name} + acid",
                    "hydroxide_acid",
                    solid=solid_id, ion=cation, ion_coeff=float(c_count),
                    h_per_mol=float(a_count), max_ph=6.0, rate=0.020,
                    note=f"{formula} + {a_count} H+ -> {c_count} cation + water",
                    family="acid_hydroxide", intensity=ReactionIntensity.MODERATE,
                )
            )
        elif code == "CO3":
            if solid_id == "caco3(s)":
                continue
            rules.append(
                ReactionRule(
                    f"{formula.lower()}_acid",
                    f"{name} + acid",
                    "carbonate_acid",
                    solid=solid_id, ion=cation, ion_coeff=float(c_count),
                    gas="co2(g)", gas_per_mol=float(a_count),
                    h_per_mol=2.0 * a_count, max_ph=5.8, rate=0.030,
                    note=f"{formula} + {2 * a_count} H+ -> {c_count} cation + {a_count} CO2 + {a_count} H2O",
                    family="acid_carbonate", intensity=ReactionIntensity.MODERATE,
                )
            )
        elif code == "SO3":
            rules.append(
                ReactionRule(
                    f"{formula.lower()}_acid",
                    f"{name} + acid",
                    "sulfite_acid",
                    solid=solid_id, ion=cation, ion_coeff=float(c_count),
                    also="h2so3", also_coeff=float(a_count),
                    h_per_mol=2.0 * a_count, max_ph=4.5, rate=0.025,
                    note=f"{formula} + {2 * a_count} H+ -> {c_count} cation + H2SO3",
                    family="acid_sulfite", intensity=ReactionIntensity.MODERATE,
                )
            )
        elif code == "S":
            if cation not in soluble_sulfides:
                continue
            rules.append(
                ReactionRule(
                    f"{formula.lower()}_acid",
                    f"{name} + acid",
                    "sulfide_acid",
                    solid=solid_id, ion=cation, ion_coeff=float(c_count),
                    gas="h2s(g)", gas_per_mol=float(a_count),
                    h_per_mol=2.0 * a_count, max_ph=4.5, rate=0.020,
                    note=f"{formula} + {2 * a_count} H+ -> {c_count} cation + H2S",
                    family="acid_sulfide", intensity=ReactionIntensity.MODERATE,
                )
            )

    # SO2 degassing of sulfurous acid (H2SO3 -> SO2 + H2O)
    rules.append(
        ReactionRule(
            "h2so3_degas", "Sulfur dioxide evolution", "degas",
            also="h2so3", gas="so2(g)", rate=8.0, henry=HENRY_SO2,
            note="H2SO3 -> SO2(g) + H2O (Henry oversaturation)",
            family="degas", intensity=ReactionIntensity.MILD,
        )
    )

    # amphoteric oxides/hydroxides and Al/Zn/Si metals in strong base
    amphoteric = (
        ("al2o3(s)", "al(oh)4-", 2.0, 2.0, 0.010, 0.0),
        ("al(oh)3(s)", "al(oh)4-", 1.0, 1.0, 0.010, 0.0),
        ("zno(s)", "zn(oh)4", 1.0, 2.0, 0.010, 0.0),
        ("zn(oh)2(s)", "zn(oh)4", 1.0, 2.0, 0.010, 0.0),
        ("sio2(s)", "sio3", 1.0, 2.0, 0.004, 0.0),
        ("al(s)", "al(oh)4-", 1.0, 1.0, 0.020, 1.5),
        ("zn(s)", "zn(oh)4", 1.0, 2.0, 0.020, 1.0),
        ("si(s)", "sio3", 1.0, 2.0, 0.010, 2.0),
    )
    for solid_id, ion_id, ion_coeff, base_per_mol, rate, h2 in amphoteric:
        if solid_id not in SPECIES or ion_id not in SPECIES:
            continue
        rules.append(
            ReactionRule(
                f"{solid_id.split('(')[0]}_base",
                f"{solid_id.split('(')[0]} dissolves in base",
                "base",
                solid=solid_id, ion=ion_id, ion_coeff=ion_coeff,
                base_per_mol=base_per_mol, min_ph=10.0, rate=rate,
                gas="h2(g)" if h2 else None, gas_per_mol=h2 if h2 else 1.0,
                note=f"{solid_id} + {base_per_mol:g} OH- -> {ion_id}",
                family="amphoteric_base",
                intensity=ReactionIntensity.VIGOROUS if h2 else ReactionIntensity.MODERATE,
            )
        )

    # cementation (skip the two original Zn/Fe + Cu2+ rules)
    ion_element = {
        ion_id: symbol for symbol, ion_id in ACID_ION_BY_SYMBOL.items()
        if ion_id in SPECIES and symbol in rank and symbol in ELEMENT_SPECIES
    }
    aqueous_metals = (
        symbol for symbol in ACTIVITY_ORDER
        if symbol != "H" and symbol not in WATER_METALS
    )
    for metal in aqueous_metals:
        ion_id = ACID_ION_BY_SYMBOL.get(metal, "cu2+" if metal == "Cu" else None)
        if ion_id is None or ion_id not in SPECIES or metal not in rank:
            continue
        charge_m = SPECIES[ion_id].charge
        solid_m = ELEMENT_SPECIES.get(metal)
        if solid_m is None:
            continue
        for partner_id, target in ion_element.items():
            if target is None or partner_id not in SPECIES or target not in rank:
                continue
            if (metal, partner_id) in skip_pairs:
                continue
            if not aqueous_metal_displaces(metal, target):
                continue
            charge_x = SPECIES[partner_id].charge
            coeff = charge_m / charge_x
            solid_x = ELEMENT_SPECIES.get(target)
            if solid_x is None:
                continue
            rules.append(
                ReactionRule(
                    f"{metal.lower()}_displaces_{target.lower()}",
                    f"{metal} displaces {target}",
                    "displacement",
                    solid=solid_m, ion=ion_id, partner_ion=partner_id,
                    partner_coeff=coeff, product_solid=solid_x,
                    product_solid_coeff=coeff, rate=0.015,
                    note=f"{metal} + {coeff:g} {partner_id} -> {metal} ion + {target}",
                    family="metal_displacement", intensity=ReactionIntensity.MODERATE,
                )
            )

    # Fe(III) redox: M + n Fe3+ -> M^n+ + n Fe2+
    for metal in ACTIVITY_ORDER[:rank.get("Cu", len(ACTIVITY_ORDER)) + 1]:
        if metal == "H" or metal in WATER_METALS:
            continue
        ion_id = ACID_ION_BY_SYMBOL.get(metal, "cu2+" if metal == "Cu" else None)
        solid_id = ELEMENT_SPECIES.get(metal)
        if ion_id is None or solid_id is None or "fe3+" not in SPECIES:
            continue
        charge = SPECIES[ion_id].charge
        rules.append(
            ReactionRule(
                f"{metal.lower()}_fe3",
                f"{metal} reduces iron(III)",
                "displacement",
                solid=solid_id, ion=ion_id, ion_coeff=1.0,
                partner_ion="fe3+", partner_coeff=float(charge),
                co_ion="fe2+", co_ion_coeff=float(charge),
                rate=0.015,
                note=f"{metal} + {charge} Fe3+ -> {metal} ion + {charge} Fe2+",
                family="fe3_oxidation", intensity=ReactionIntensity.MODERATE,
            )
        )

    return rules


def _supplement_rules() -> list[ReactionRule]:
    """v7.1: Ksp precipitates plus redox, combustion and complexation."""
    rules: list[ReactionRule] = []

    # -- additional Ksp solids (BaSO4/PbI2/CaC2O4/Ag2CrO4 and many more) ----
    precip_data = (
        # solid, cation, cat_coeff, anion, an_coeff, Ksp, label
        ("baso4(s)", "ba2+", 1.0, "so4", 1.0, 1.1e-10, "Barium sulfate"),
        ("srso4(s)", "sr2+", 1.0, "so4", 1.0, 3.2e-7, "Strontium sulfate"),
        ("caso4(s)", "ca2+", 1.0, "so4", 1.0, 2.4e-5, "Calcium sulfate"),
        ("pbso4(s)", "pb2+", 1.0, "so4", 1.0, 1.6e-8, "Lead(II) sulfate"),
        ("ag2so4(s)", "ag+", 2.0, "so4", 1.0, 1.2e-5, "Silver sulfate"),
        ("baco3(s)", "ba2+", 1.0, "co3", 1.0, 2.6e-9, "Barium carbonate"),
        ("srco3(s)", "sr2+", 1.0, "co3", 1.0, 5.6e-10, "Strontium carbonate"),
        ("caco3(s)", "ca2+", 1.0, "co3", 1.0, 3.3e-9, "Calcium carbonate"),
        ("mgco3(s)", "mg2+", 1.0, "co3", 1.0, 6.8e-6, "Magnesium carbonate"),
        ("pbco3(s)", "pb2+", 1.0, "co3", 1.0, 7.4e-14, "Lead(II) carbonate"),
        ("ag2co3(s)", "ag+", 2.0, "co3", 1.0, 8.5e-12, "Silver carbonate"),
        ("znco3(s)", "zn2+", 1.0, "co3", 1.0, 1.5e-10, "Zinc carbonate"),
        ("mnco3(s)", "mn2+", 1.0, "co3", 1.0, 2.2e-11, "Manganese(II) carbonate"),
        ("feco3(s)", "fe2+", 1.0, "co3", 1.0, 3.1e-11, "Iron(II) carbonate"),
        ("coco3(s)", "co2+", 1.0, "co3", 1.0, 1.4e-13, "Cobalt(II) carbonate"),
        ("nico3(s)", "ni2+", 1.0, "co3", 1.0, 1.4e-7, "Nickel(II) carbonate"),
        ("cdco3(s)", "cd2+", 1.0, "co3", 1.0, 1.0e-12, "Cadmium carbonate"),
        ("cac2o4(s)", "ca2+", 1.0, "c2o4", 1.0, 2.3e-9, "Calcium oxalate"),
        ("ag2c2o4(s)", "ag+", 2.0, "c2o4", 1.0, 5.4e-12, "Silver oxalate"),
        ("ag2cro4(s)", "ag+", 2.0, "cro4", 1.0, 1.1e-12, "Silver chromate"),
        ("pbcro4(s)", "pb2+", 1.0, "cro4", 1.0, 1.8e-14, "Lead(II) chromate"),
        ("bacro4(s)", "ba2+", 1.0, "cro4", 1.0, 2.1e-10, "Barium chromate"),
        ("pbcl2(s)", "pb2+", 1.0, "cl-", 2.0, 1.7e-5, "Lead(II) chloride"),
        ("pbbr2(s)", "pb2+", 1.0, "br-", 2.0, 6.6e-6, "Lead(II) bromide"),
        ("pbi2(s)", "pb2+", 1.0, "i-", 2.0, 8.3e-9, "Lead(II) iodide"),
        ("hgi2(s)", "hg2+", 1.0, "i-", 2.0, 2.9e-29, "Mercury(II) iodide"),
        ("cui(s)", "cu+", 1.0, "i-", 1.0, 1.1e-12, "Copper(I) iodide"),
        ("cubr(s)", "cu+", 1.0, "br-", 1.0, 6.3e-9, "Copper(I) bromide"),
        ("cucl(s)", "cu+", 1.0, "cl-", 1.0, 1.7e-7, "Copper(I) chloride"),
        ("hg2cl2(s)", "hg2 2+", 1.0, "cl-", 2.0, 1.3e-18, "Mercury(I) chloride"),
        ("hg2br2(s)", "hg2 2+", 1.0, "br-", 2.0, 5.6e-23, "Mercury(I) bromide"),
        ("hg2i2(s)", "hg2 2+", 1.0, "i-", 2.0, 4.5e-29, "Mercury(I) iodide"),
        ("ca3(po4)2(s)", "ca2+", 3.0, "po4", 2.0, 2.1e-33, "Calcium phosphate"),
        ("ba3(po4)2(s)", "ba2+", 3.0, "po4", 2.0, 1.2e-29, "Barium phosphate"),
        ("mg3(po4)2(s)", "mg2+", 3.0, "po4", 2.0, 1.0e-24, "Magnesium phosphate"),
        ("ag3po4(s)", "ag+", 3.0, "po4", 1.0, 8.9e-17, "Silver phosphate"),
        ("alpo4(s)", "al3+", 1.0, "po4", 1.0, 9.8e-21, "Aluminium phosphate"),
        ("fe3(po4)2(s)", "fe2+", 3.0, "po4", 2.0, 1.0e-36, "Iron(II) phosphate"),
        ("caf2(s)", "ca2+", 1.0, "f-", 2.0, 3.9e-11, "Calcium fluoride"),
        ("mgf2(s)", "mg2+", 1.0, "f-", 2.0, 6.4e-9, "Magnesium fluoride"),
        ("baf2(s)", "ba2+", 1.0, "f-", 2.0, 2.4e-5, "Barium fluoride"),
    )
    for solid, cation, a, anion, b, ksp, label in precip_data:
        if solid not in SPECIES or cation not in SPECIES or anion not in SPECIES:
            continue
        rules.append(
            ReactionRule(
                f"{solid}_precip", f"{label} precipitation", "precipitate",
                ion=cation, ion_coeff=a, partner_ion=anion, partner_coeff=b,
                product_solid=solid, product_solid_coeff=1.0, ksp=ksp,
                h_per_mol=0.0, rate=0.0,
                note=f"{label}: ion product exceeds Ksp and the solid precipitates",
                family="precipitation", intensity=ReactionIntensity.MILD,
            )
        )

    # -- acid dissolution of the newly precipitated oxalates/phosphate/fluorides
    acid_data = (
        # solid, kind, cation, cat_coeff, acid, acid_coeff, H+ per solid, max pH, label
        ("cac2o4(s)", "oxalate_acid", "ca2+", 1.0, "h2c2o4", 1.0, 2.0, 4.0, "Calcium oxalate"),
        ("ag2c2o4(s)", "oxalate_acid", "ag+", 2.0, "h2c2o4", 1.0, 2.0, 4.0, "Silver oxalate"),
        ("ca3(po4)2(s)", "phosphate_acid", "ca2+", 3.0, "h3po4", 2.0, 6.0, 3.0, "Calcium phosphate"),
        ("ba3(po4)2(s)", "phosphate_acid", "ba2+", 3.0, "h3po4", 2.0, 6.0, 3.0, "Barium phosphate"),
        ("mg3(po4)2(s)", "phosphate_acid", "mg2+", 3.0, "h3po4", 2.0, 6.0, 3.0, "Magnesium phosphate"),
        ("fe3(po4)2(s)", "phosphate_acid", "fe2+", 3.0, "h3po4", 2.0, 6.0, 3.0, "Iron(II) phosphate"),
        ("ag3po4(s)", "phosphate_acid", "ag+", 3.0, "h3po4", 1.0, 3.0, 3.0, "Silver phosphate"),
        ("alpo4(s)", "phosphate_acid", "al3+", 1.0, "h3po4", 1.0, 3.0, 3.0, "Aluminium phosphate"),
        ("caf2(s)", "fluoride_acid", "ca2+", 1.0, "hf", 2.0, 2.0, 2.0, "Calcium fluoride"),
        ("mgf2(s)", "fluoride_acid", "mg2+", 1.0, "hf", 2.0, 2.0, 2.0, "Magnesium fluoride"),
        ("baf2(s)", "fluoride_acid", "ba2+", 1.0, "hf", 2.0, 2.0, 2.0, "Barium fluoride"),
    )
    acid_family = {
        "oxalate_acid": "acid_oxalate",
        "phosphate_acid": "acid_phosphate",
        "fluoride_acid": "acid_fluoride",
    }
    for solid, kind, cation, c_coeff, acid, a_coeff, h_per, max_ph, label in acid_data:
        if solid not in SPECIES or cation not in SPECIES or acid not in SPECIES:
            continue
        rules.append(
            ReactionRule(
                f"{solid}_acid", f"{label} + acid", kind,
                solid=solid, ion=cation, ion_coeff=c_coeff,
                also=acid, also_coeff=a_coeff, h_per_mol=h_per, max_ph=max_ph,
                rate=0.020,
                note=f"{label} + {h_per:g} H+ -> {c_coeff:g} cation + {a_coeff:g} {acid}",
                family=acid_family[kind], intensity=ReactionIntensity.MODERATE,
            )
        )

    # -- oxidising acid: Cu/Ag in dilute or concentrated HNO3 ---------------
    oxidizing = (
        # id, name, solid, ion, partner_coeff, gas, gas_per, H+ per metal,
        # max pH, min nitrate, max nitrate, rate, equation
        ("cu_hno3_dilute", "Copper in dilute nitric acid", "cu(s)", "cu2+",
         2.0 / 3.0, "no(g)", 2.0 / 3.0, 8.0 / 3.0, 3.0, None, 4.0, 0.020,
         "3 Cu + 8 H+ + 2 NO3- -> 3 Cu2+ + 2 NO + 4 H2O"),
        ("cu_hno3_conc", "Copper in concentrated nitric acid", "cu(s)", "cu2+",
         2.0, "no2(g)", 2.0, 4.0, 2.0, 4.0, None, 0.030,
         "Cu + 4 H+ + 2 NO3- -> Cu2+ + 2 NO2 + 2 H2O"),
        ("ag_hno3_dilute", "Silver in dilute nitric acid", "ag(s)", "ag+",
         1.0 / 3.0, "no(g)", 1.0 / 3.0, 4.0 / 3.0, 3.0, None, 4.0, 0.020,
         "3 Ag + 4 H+ + NO3- -> 3 Ag+ + NO + 2 H2O"),
        ("ag_hno3_conc", "Silver in concentrated nitric acid", "ag(s)", "ag+",
         1.0, "no2(g)", 1.0, 2.0, 2.0, 4.0, None, 0.030,
         "Ag + 2 H+ + NO3- -> Ag+ + NO2 + H2O"),
    )
    for (rid, name, solid, ion, p_coeff, gas, g_per, h_per, max_ph,
         p_min, p_max, rate, eq) in oxidizing:
        if solid not in SPECIES or ion not in SPECIES or "no3-" not in SPECIES or gas not in SPECIES:
            continue
        rules.append(
            ReactionRule(
                rid, name, "metal_acid", solid=solid, ion=ion,
                partner_ion="no3-", partner_coeff=p_coeff,
                gas=gas, gas_per_mol=g_per, h_per_mol=h_per, max_ph=max_ph,
                partner_min_molarity=p_min, partner_max_molarity=p_max,
                rate=rate, note=eq,
                family="oxidising_acid",
                intensity=ReactionIntensity.VIOLENT if rid.endswith("_conc") else ReactionIntensity.VIGOROUS,
            )
        )

    # Dilute nitric acid has competing reduction products.  These branches
    # share one metal/proton/nitrate pool and are allocated together in apply.
    nitric_products = (
        ("h2", "Hydrogen", "h2(g)", 0.0, 1.0, None, 0.0, 2.0, 0.022),
        ("no", "Nitric oxide", "no(g)", 1.0 / 3.0, 1.0 / 3.0, None, 0.0, 4.0 / 3.0, 0.018),
        ("n2", "Nitrogen", "n2(g)", 1.0 / 5.0, 1.0 / 10.0, None, 0.0, 6.0 / 5.0, 0.006),
        ("nh4", "Ammonium", None, 1.0 / 8.0, 0.0, "nh4+", 1.0 / 8.0, 10.0 / 8.0, 0.004),
    )
    nitric_metals = (
        symbol for symbol in ACTIVITY_ORDER[:ACTIVITY_ORDER.index("H")]
        if symbol in ELEMENT_SPECIES and symbol in ACID_ION_BY_SYMBOL
    )
    for symbol in nitric_metals:
        solid = ELEMENT_SPECIES.get(symbol)
        ion = ACID_ION_BY_SYMBOL.get(symbol)
        if solid is None or ion is None or ion not in SPECIES:
            continue
        charge = SPECIES[ion].charge
        for product_id, label, gas, nitrate_per_metal, gas_per_metal, co_ion, co_coeff, h_per_metal, rate in nitric_products:
            if gas is not None and gas not in SPECIES:
                continue
            rules.append(ReactionRule(
                f"{symbol.lower()}_dilute_hno3_{product_id}",
                f"{symbol} + dilute nitric acid -> {label}",
                "metal_acid", solid=solid, ion=ion,
                partner_ion="no3-", partner_coeff=nitrate_per_metal * charge / 2.0,
                partner_min_molarity=0.01, partner_max_molarity=1.5,
                gas=gas, gas_per_mol=gas_per_metal * charge / 2.0,
                co_ion=co_ion, co_ion_coeff=co_coeff * charge / 2.0,
                h_per_mol=h_per_metal * charge / 2.0, max_ph=4.5,
                rate=rate, competition_group=f"{symbol.lower()}_dilute_hno3",
                note=f"Competing dilute HNO3 reduction branch: {label}",
                family="oxidising_acid", intensity=ReactionIntensity.VIGOROUS,
            ))

    # Sequential peroxide chemistry: hydrolysis releases heat and H2O2;
    # the product then decomposes faster as temperature rises.
    rules.append(ReactionRule(
        "sodium_peroxide_hydrolysis", "Sodium peroxide hydrolysis", "hydrolysis",
        solid="na2o2(s)", ion="na+", ion_coeff=2.0,
        also="h2o2", also_coeff=1.0, co_ion="oh-", co_ion_coeff=2.0,
        rate=0.045, heat_j_per_mol=-45000.0,
        note="Na2O2 + 2 H2O -> 2 Na+ + 2 OH- + H2O2",
        family="peroxide_hydrolysis", intensity=ReactionIntensity.VIGOROUS,
    ))
    rules.append(ReactionRule(
        "hydrogen_peroxide_decomposition", "Hydrogen peroxide decomposition", "decomposition",
        solid="h2o2", gas="o2(g)", gas_per_mol=0.5,
        min_temp_c=30.0, rate=0.035, heat_j_per_mol=-98000.0,
        note="2 H2O2 -> 2 H2O + O2",
        family="peroxide_decomposition", intensity=ReactionIntensity.VIGOROUS,
    ))

    # -- combustion in oxygen (requires heating) ---------------------------
    combustion = (
        # id, name, fuel, O2 per fuel, gas product, gas per fuel,
        # solid product, solid coeff, min temp, rate, co_ion, co_ion coeff
        ("carbon_burn", "Carbon burns in oxygen", "c(s)", 1.0, "co2(g)", 1.0,
         None, 1.0, 400.0, 0.050, None, 1.0),
        ("sulfur_burn", "Sulfur burns in oxygen", "s8(s)", 8.0, "so2(g)", 8.0,
         None, 1.0, 250.0, 0.050, None, 1.0),
        ("phosphorus_burn", "Phosphorus burns in oxygen", "p4(s)", 5.0, None, 1.0,
         "p4o10(s)", 1.0, 250.0, 0.040, None, 1.0),
        ("magnesium_burn", "Magnesium burns in oxygen", "mg(s)", 0.5, None, 1.0,
         "mgo(s)", 1.0, 500.0, 0.060, None, 1.0),
        ("aluminium_burn", "Aluminium burns in oxygen", "al(s)", 0.75, None, 1.0,
         "al2o3(s)", 0.5, 600.0, 0.050, None, 1.0),
        ("iron_burn", "Iron burns in oxygen", "fe(s)", 0.75, None, 1.0,
         "fe2o3(s)", 0.5, 500.0, 0.040, None, 1.0),
        ("copper_burn", "Copper burns in oxygen", "cu(s)", 0.5, None, 1.0,
         "cuo(s)", 1.0, 400.0, 0.030, None, 1.0),
        ("zinc_burn", "Zinc burns in oxygen", "zn(s)", 0.5, None, 1.0,
         "zno(s)", 1.0, 500.0, 0.050, None, 1.0),
        ("hydrogen_burn", "Hydrogen burns in oxygen", "h2(g)", 0.5, "h2o(g)", 1.0,
         None, 1.0, 300.0, 0.100, None, 1.0),
        ("methane_burn", "Methane burns in oxygen", "ch4(g)", 2.0, "co2(g)", 1.0,
         None, 1.0, 500.0, 0.050, "h2o(g)", 2.0),
    )
    for (rid, name, fuel, o2, gas, g_per, solid, s_coeff, temp, rate,
         co_ion, co_coeff) in combustion:
        if fuel not in SPECIES or "o2(g)" not in SPECIES:
            continue
        if gas is not None and gas not in SPECIES:
            continue
        if solid is not None and solid not in SPECIES:
            continue
        rules.append(
            ReactionRule(
                rid, name, "combustion", solid=fuel, partner_ion="o2(g)",
                partner_coeff=o2, gas=gas, gas_per_mol=g_per,
                product_solid=solid, product_solid_coeff=s_coeff,
                h_per_mol=0.0, min_temp_c=temp, rate=rate,
                co_ion=co_ion, co_ion_coeff=co_coeff,
                note=f"{name} at elevated temperature",
                family="combustion",
                intensity=(
                    ReactionIntensity.VIOLENT
                    if rid in {
                        "phosphorus_burn", "magnesium_burn", "aluminium_burn",
                        "hydrogen_burn", "methane_burn",
                    }
                    else ReactionIntensity.VIGOROUS
                ),
            )
        )

    # -- halogen displacement ---------------------------------------------
    halogen = (
        ("cl2_br_displacement", "Chlorine displaces bromine", "cl2(g)",
         "cl-", "br-", "br2", 2.0, 5.0),
        ("cl2_i_displacement", "Chlorine displaces iodine", "cl2(g)",
         "cl-", "i-", "i2", 2.0, 8.0),
        ("br2_i_displacement", "Bromine displaces iodine", "br2",
         "br-", "i-", "i2", 2.0, 5.0),
    )
    for rid, name, halogen_id, halide_product, halide_reactant, halogen_product, coeff, rate in halogen:
        if halogen_id not in SPECIES or halide_product not in SPECIES or halide_reactant not in SPECIES:
            continue
        rules.append(
            ReactionRule(
                rid, name, "displacement",
                solid=halogen_id, ion=halide_product, ion_coeff=coeff,
                partner_ion=halide_reactant, partner_coeff=coeff,
                co_ion=halogen_product, co_ion_coeff=1.0,
                h_per_mol=0.0, rate=rate,
                note=f"{halogen_id} + {coeff:g} {halide_reactant} -> {coeff:g} {halide_product} + {halogen_product}",
                family="halogen_displacement", intensity=ReactionIntensity.MODERATE,
            )
        )

    # -- complexation ------------------------------------------------------
    complexes = (
        # id, name, consumed species, its coeff, ligand, ligand coeff,
        # complex product, co-product, co-product coeff, rate
        ("ag_ammonia", "Silver forms diamminesilver(I)", "ag+", 1.0, "nh3", 2.0,
         "ag(nh3)2+", None, 1.0, 5.0),
        ("cu_ammonia", "Copper(II) forms tetraamminecopper(II)", "cu2+", 1.0, "nh3", 4.0,
         "cu(nh3)4", None, 1.0, 5.0),
        ("cuoh2_ammonia", "Copper(II) hydroxide dissolves in ammonia", "cu(oh)2(s)", 1.0,
         "nh3", 4.0, "cu(nh3)4", "oh-", 2.0, 0.20),
        ("fe_scn_complex", "Iron(III) forms thiocyanatoiron(III)", "fe3+", 1.0, "scn-", 1.0,
         "fescn2+", None, 1.0, 5.0),
        ("agcl_ammonia", "Silver chloride dissolves in ammonia", "agcl(s)", 1.0, "nh3", 2.0,
         "ag(nh3)2+", "cl-", 1.0, 0.30),
        ("agbr_ammonia", "Silver bromide dissolves in ammonia", "agbr(s)", 1.0, "nh3", 2.0,
         "ag(nh3)2+", "br-", 1.0, 0.05),
    )
    for rid, name, consumed, c_coeff, ligand, l_coeff, product, co, co_coeff, rate in complexes:
        if consumed not in SPECIES or ligand not in SPECIES or product not in SPECIES:
            continue
        if co is not None and co not in SPECIES:
            continue
        rules.append(
            ReactionRule(
                rid, name, "displacement",
                solid=consumed, ion=product, ion_coeff=1.0,
                partner_ion=ligand, partner_coeff=l_coeff,
                co_ion=co, co_ion_coeff=co_coeff,
                h_per_mol=0.0, rate=rate,
                note=f"{consumed} + {l_coeff:g} {ligand} -> {product}",
                family="complexation", intensity=ReactionIntensity.MILD,
            )
        )

    return rules


_SUPPLEMENT_RULES = tuple(_supplement_rules())
RULES: tuple[ReactionRule, ...] = tuple(
    replace(rule, classifications=classifications_for_family(rule.family))
    for rule in (_BASE_RULES + tuple(_generated_rules()) + _SUPPLEMENT_RULES)
)
PRECIPITATION_RULES: tuple[ReactionRule, ...] = tuple(
    sorted(
        (rule for rule in RULES if rule.execution_mode == "precipitate"),
        key=lambda rule: rule.ksp if rule.ksp is not None else 0.0,
    )
)
RULES_BY_FAMILY: dict[str, tuple[ReactionRule, ...]] = {
    family: tuple(rule for rule in RULES if rule.family == family)
    for family in FAMILY_ORDER
}

# sanity: every species referenced by a rule exists
for _rule in RULES:
    assert _rule.family in REACTION_FAMILIES, f"{_rule.id}: unknown family {_rule.family}"
    for _ref in (
        _rule.solid, _rule.ion, _rule.also, _rule.gas, _rule.product_solid,
        _rule.partner_ion, _rule.co_ion,
    ):
        if _ref is not None:
            assert _ref in SPECIES, f"{_rule.id}: unknown species {_ref}"


# ---------------------------------------------------------------------------
# class-level pairwise decision
# ---------------------------------------------------------------------------
# The pair API below answers "which reaction family can this species pair
# belong to?" using substance classes, then applies the family's property
# constraint (activity order, Ksp pair, exact allowed ligand/combustible pair).
# This is intentionally independent of the enumeration order in RULES.
def _family_field(rule: ReactionRule, field: str) -> str | None:
    return getattr(rule, field)


def _elements_in_family(family_id: str, *, field: str = "solid") -> frozenset[str]:
    elements: set[str] = set()
    for rule in RULES_BY_FAMILY.get(family_id, ()):
        species_id = _family_field(rule, field)
        if not species_id:
            continue
        profile = species_profile(species_id)
        if profile.element:
            elements.add(profile.element)
    return frozenset(elements)


_METAL_ACID_ELEMENTS = _elements_in_family("metal_acid")
_METAL_WATER_ELEMENTS = _elements_in_family("metal_water")
_FE3_REDUCIBLE_ELEMENTS = _elements_in_family("fe3_oxidation")
_DISPLACEMENT_PAIRS = frozenset(
    (species_profile(rule.solid).element, rule.partner_ion)
    for rule in RULES_BY_FAMILY.get("metal_displacement", ())
    if rule.solid and rule.partner_ion
)
_HALOGEN_PAIRS = frozenset(
    (rule.solid, rule.partner_ion)
    for rule in RULES_BY_FAMILY.get("halogen_displacement", ())
    if rule.solid and rule.partner_ion
)
_COMBUSTION_PAIRS = frozenset(
    (rule.solid, rule.partner_ion)
    for rule in RULES_BY_FAMILY.get("combustion", ())
    if rule.solid and rule.partner_ion
)
_COMPLEX_PAIRS = frozenset(
    (rule.solid, rule.partner_ion)
    for rule in RULES_BY_FAMILY.get("complexation", ())
    if rule.solid and rule.partner_ion
)
_PRECIPITATION_PAIRS = {
    (rule.ion, rule.partner_ion)
    for rule in RULES_BY_FAMILY.get("precipitation", ())
    if rule.ion and rule.partner_ion
}
_PRECIPITATION_PAIRS.update(
    (cation, anion) for _solid, cation, anion, _ksp in SALT_1TO1
)
for _solid, _system_id, _charge, _ksp in HYDROXIDE_KSP:
    _system = SYSTEM_BY_ID.get(_system_id)
    if _system is not None and _system.species:
        _PRECIPITATION_PAIRS.add((_system.species[0], "oh-"))
_PRECIPITATION_PAIRS = frozenset(_PRECIPITATION_PAIRS)


def _pick(profile_a, profile_b, class_name: str):
    if class_name in profile_a.classes:
        return profile_a
    if class_name in profile_b.classes:
        return profile_b
    return None


def families_for_pair(left_species: str, right_species: str) -> tuple[str, ...]:
    """Return kinetic reaction families for a pair of *species*.

    The species may be any ids from ``SPECIES``; for example an acid reaction
    is expressed as ``"h+"`` plus the other species, while metal + acid is
    ``"zn(s)"`` + ``"h+"``.  The answer is class-first: the family's reactant
    classes must match, then its chemical property constraint is checked
    (activity order, Ksp pair, allowed oxidizer/fuel/ligand pair).

    Equilibrium acid/base neutralisation is not a kinetic family and is
    intentionally not returned here.  ``oxidising_acid`` needs H+ and NO3-
    together, so it is not returned by a two-species call.
    """
    left = species_profile(left_species)
    right = species_profile(right_species)
    found: list[str] = []
    for family_id in FAMILY_ORDER:
        family = REACTION_FAMILIES[family_id]
        roles = family.reactant_classes
        if len(roles) != 2:
            continue
        role_a, role_b = roles
        if not (
            (role_a <= left.classes and role_b <= right.classes)
            or (role_a <= right.classes and role_b <= left.classes)
        ):
            continue

        if family_id == "metal_acid":
            metal = _pick(left, right, METAL)
            valid = metal is not None and metal.element in _METAL_ACID_ELEMENTS
        elif family_id == "metal_water":
            metal = _pick(left, right, METAL)
            valid = metal is not None and metal.element in _METAL_WATER_ELEMENTS
        elif family_id == "amphoteric_base":
            valid = True
        elif family_id == "peroxide_hydrolysis":
            valid = ("peroxide" in left.classes and "water" in right.classes) or (
                "peroxide" in right.classes and "water" in left.classes
            )
        elif family_id == "neutralization":
            valid = True  # Equilibrium acid/base chemistry, not a kinetic rule.
        elif family_id.startswith("acid_"):
            valid = True
        elif family_id == "metal_displacement":
            metal = _pick(left, right, METAL)
            ion = _pick(left, right, METAL_ION)
            valid = metal is not None and ion is not None and (
                metal.element, ion.id
            ) in _DISPLACEMENT_PAIRS
        elif family_id == "fe3_oxidation":
            metal = _pick(left, right, METAL)
            ion = _pick(left, right, FE3_ION)
            valid = (
                metal is not None
                and ion is not None
                and metal.element in _FE3_REDUCIBLE_ELEMENTS
            )
        elif family_id == "precipitation":
            ion = _pick(left, right, METAL_ION)
            anion = _pick(left, right, ANION)
            valid = ion is not None and anion is not None and (
                ion.id, anion.id
            ) in _PRECIPITATION_PAIRS
        elif family_id == "halogen_displacement":
            halogen = _pick(left, right, HALOGEN)
            halide = _pick(left, right, HALIDE)
            valid = halogen is not None and halide is not None and (
                halogen.id, halide.id
            ) in _HALOGEN_PAIRS
        elif family_id == "combustion":
            fuel = _pick(left, right, FUEL)
            oxygen = _pick(left, right, OXYGEN)
            valid = fuel is not None and oxygen is not None and (
                fuel.id, oxygen.id
            ) in _COMBUSTION_PAIRS
        elif family_id == "complexation":
            substrate = _pick(left, right, COMPLEX_SUBSTRATE)
            ligand = _pick(left, right, LIGAND)
            valid = substrate is not None and ligand is not None and (
                substrate.id, ligand.id
            ) in _COMPLEX_PAIRS
        else:
            # oxidising_acid requires an acidic nitrate medium; degas is
            # unimolecular and therefore not a pair family.
            valid = False
        if valid:
            found.append(family_id)
    return tuple(found)


def family_label(family_id: str) -> str:
    family = REACTION_FAMILIES.get(family_id)
    return family.label if family else family_id
