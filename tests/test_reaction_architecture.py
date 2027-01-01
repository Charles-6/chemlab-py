"""Separation tests: reaction families, intensity tags, phenomena and views."""

from __future__ import annotations

import pytest

from chemcore import chemistry, phenomena, reactions
from chemcore.catalog import reagent
from chemcore.intensity import ReactionIntensity
from chemcore.reaction_classes import (
    FAMILY_ORDER,
    REACTION_FAMILIES,
    classify_species,
    species_profile,
)
from chemcore.reaction_model import ReactionEvent, ReactionReport
from chemcore.vessel import Vessel


def make() -> Vessel:
    vessel = Vessel(id="arch", type_id="beaker_250", label="Architecture")
    chemistry.reconcile(vessel)
    return vessel


def dispense(vessel: Vessel, reagent_id: str, amount: float, molarity: float | None = None) -> None:
    vessel.add_portion(reagent(reagent_id).portion(amount, molarity), respect_capacity=True)
    chemistry.reconcile(vessel)


def test_rules_are_grouped_by_declared_reaction_family():
    assert set(reactions.RULES_BY_FAMILY) == set(FAMILY_ORDER) == set(REACTION_FAMILIES)
    assert sum(len(group) for group in reactions.RULES_BY_FAMILY.values()) == len(reactions.RULES)
    for family_id, group in reactions.RULES_BY_FAMILY.items():
        assert group, f"family {family_id} has no compiled rules"
        assert all(rule.family == family_id for rule in group)
        assert all(isinstance(rule.intensity, ReactionIntensity) for rule in group)


def test_substance_classes_are_derived_from_chemistry_metadata():
    assert {"element", "metal"} <= classify_species("zn(s)")
    assert "carbonate" in classify_species("caco3(s)")
    assert {"acid", "unstable_acid"} <= classify_species("h2so3")
    assert {"metal_ion", "complex_substrate"} <= species_profile("cu2+").classes
    assert {"anion", "halide"} <= classify_species("br-")


def test_pair_matching_uses_classes_and_properties_not_rule_order():
    expectations = {
        ("zn(s)", "h+"): ("metal_acid",),
        ("cu(s)", "h+"): (),
        ("h+", "caco3(s)"): ("acid_carbonate",),
        ("cu2+", "oh-"): ("precipitation",),
        ("ag+", "cl-"): ("precipitation",),
        ("zn(s)", "cu2+"): ("metal_displacement",),
        ("fe(s)", "fe3+"): ("fe3_oxidation",),
        ("cl2(g)", "br-"): ("halogen_displacement",),
        ("c(s)", "o2(g)"): ("combustion",),
        ("ag+", "nh3"): ("complexation",),
        ("h+", "oh-"): (),
    }
    for (left, right), expected in expectations.items():
        assert reactions.families_for_pair(left, right) == expected


def test_intensity_tag_reaches_events_and_report_takes_the_strongest():
    report = ReactionReport()
    report.events.extend([
        ReactionEvent("a", "mild", 0.01, intensity=ReactionIntensity.MILD),
        ReactionEvent("b", "violent", 0.01, intensity=ReactionIntensity.VIOLENT),
        ReactionEvent("c", "moderate", 0.01, intensity=ReactionIntensity.MODERATE),
    ])
    assert report.intensity == ReactionIntensity.VIOLENT
    assert report.intensity_strength == pytest.approx(1.0)
    zinc_rule = next(rule for rule in reactions.RULES if rule.id == "zinc_hcl")
    assert zinc_rule.family == "metal_acid"
    assert zinc_rule.intensity == ReactionIntensity.VIGOROUS


def test_intensity_scales_bubble_phenomena():
    mild = phenomena.bubble_effect(
        has_liquid=True, gas_rate_mol_s=0.002, boiling=False,
        intensity=ReactionIntensity.MILD,
    )
    violent = phenomena.bubble_effect(
        has_liquid=True, gas_rate_mol_s=0.002, boiling=False,
        intensity=ReactionIntensity.VIOLENT,
    )
    assert mild.active and violent.active
    assert violent.strength > mild.strength
    assert violent.count >= mild.count
    assert violent.speed > mild.speed
    assert not phenomena.bubble_effect(
        has_liquid=False, gas_rate_mol_s=0.01, boiling=False,
        intensity=ReactionIntensity.VIOLENT,
    ).active
    assert phenomena.bubble_effect(
        has_liquid=True, gas_rate_mol_s=0.0, boiling=True, intensity=None,
    ).strength == pytest.approx(1.0)


def test_intensity_drives_surface_wobble_even_without_gas():
    quiet = ReactionReport()
    mild = ReactionReport(events=[
        ReactionEvent("m", "mild", 0.01, intensity=ReactionIntensity.MILD),
    ])
    violent = ReactionReport(events=[
        ReactionEvent("v", "violent", 0.01, intensity=ReactionIntensity.VIOLENT),
    ])
    assert phenomena.surface_wobble(quiet) == 0.0
    assert phenomena.surface_wobble(violent) > phenomena.surface_wobble(mild) > 0.0


def test_vessel_state_visual_fields_are_phenomenon_views():
    vessel = make()
    dispense(vessel, "hcl", 20.0, 1.0)
    dispense(vessel, "zinc", 0.5)
    state = chemistry.reconcile(vessel, 0.05)
    assert state.phenomena.bubbles.active
    assert state.phenomena.reaction_intensity == ReactionIntensity.VIGOROUS
    assert state.colour == state.phenomena.colour
    assert state.opacity == state.phenomena.opacity
    assert state.solid_mass_g == state.phenomena.sediment_mass_g
    assert state.boiling == state.phenomena.boiling
    assert state.effervescing == (state.phenomena.bubbles.active and not state.phenomena.boiling)
    event = next(event for event in vessel.last_events if event.rule_id == "zinc_hcl")
    assert event.family == "metal_acid"
    assert event.intensity == ReactionIntensity.VIGOROUS


def test_visual_outputs_use_only_the_phenomenon_layer():
    vessel = make()
    dispense(vessel, "water", 50.0)
    state = chemistry.reconcile(vessel)
    # The frontend-facing object is present even with no reaction.
    assert state.phenomena.reaction_intensity is None
    assert state.phenomena.bubbles.active is False
    assert state.phenomena.surface_wobble == 0.0
    assert state.phenomena.steam == 0.0
