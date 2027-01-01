"""Reaction logic for the expanded element/compound catalogue."""

from __future__ import annotations

import pytest

from chemcore import chemistry, reactions
from chemcore.catalog import reagent, reagent_by_formula
from chemcore.vessel import Vessel


def make() -> Vessel:
    vessel = Vessel(id="test", type_id="beaker_250", label="Test")
    chemistry.reconcile(vessel)
    return vessel


def dispense(vessel: Vessel, reagent_id: str, amount: float, molarity: float | None = None) -> None:
    vessel.add_portion(reagent(reagent_id).portion(amount, molarity), respect_capacity=True)
    chemistry.reconcile(vessel)


def run(vessel: Vessel, seconds: float, dt: float = 0.1) -> chemistry.VesselState:
    state = chemistry.reconcile(vessel)
    for _ in range(max(1, int(seconds / dt))):
        state = chemistry.reconcile(vessel, dt)
    return state


def rid(formula: str, kind: str = "solution") -> str:
    return reagent_by_formula(formula, kind).id


def test_magnesium_dissolves_in_acid():
    vessel = make()
    dispense(vessel, rid("HCl"), 40, 1.0)
    dispense(vessel, rid("Mg", "solid"), 0.5)
    state = run(vessel, 30)
    assert state.gas_mol == pytest.approx(0.020, rel=0.05)
    assert vessel.mol_of("mg2+") == pytest.approx(0.020, rel=0.05)
    assert state.solid_mass_g < 0.05


def test_sodium_reacts_with_water():
    vessel = make()
    dispense(vessel, "water", 100)
    dispense(vessel, rid("Na", "solid"), 0.1)
    state = run(vessel, 20)
    assert state.gas_mol == pytest.approx(2.175e-3, rel=0.05)
    assert state.ph > 12.0
    assert vessel.mol_of("na+") == pytest.approx(4.35e-3, rel=0.05)


def test_aluminium_is_amphoteric_in_strong_base():
    vessel = make()
    dispense(vessel, rid("NaOH"), 50, 1.0)
    dispense(vessel, rid("Al", "solid"), 0.1)
    state = run(vessel, 30)
    assert state.gas_mol == pytest.approx(5.56e-3, rel=0.08)
    assert vessel.mol_of("al(oh)4-") == pytest.approx(3.706e-3, rel=0.08)
    assert state.ph > 12.0


def test_metal_oxide_carbonate_and_sulfide_with_acid():
    oxide = make()
    dispense(oxide, rid("H2SO4"), 20, 1.0)
    dispense(oxide, rid("CuO", "solid"), 1.0)
    state = run(oxide, 30)
    assert oxide.mol_of("cu2+") == pytest.approx(12.57e-3, rel=0.05)
    assert state.solid_mass_g < 0.05

    carbonate = make()
    dispense(carbonate, rid("HCl"), 40, 1.0)
    dispense(carbonate, rid("BaCO3", "solid"), 1.0)
    state = run(carbonate, 40)
    assert carbonate.mol_of("ba2+") == pytest.approx(5.07e-3, rel=0.05)
    assert state.gas_mol > 0.003

    sulfide = make()
    dispense(sulfide, rid("HCl"), 30, 1.0)
    dispense(sulfide, rid("FeS", "solid"), 1.0)
    state = run(sulfide, 40)
    assert vessel_h2s(sulfide) > 0.008
    assert sulfide.mol_of("fe2+") > 0.008


def vessel_h2s(vessel: Vessel) -> float:
    return vessel.mol_of("h2s(g)")


def test_metal_displacement_and_iron_three_redox():
    vessel = make()
    dispense(vessel, rid("FeSO4"), 20, 1.0)
    dispense(vessel, rid("Mg", "solid"), 0.1)
    run(vessel, 20)
    assert vessel.mol_of("fe(s)") == pytest.approx(4.11e-3, rel=0.08)
    assert vessel.mol_of("mg2+") == pytest.approx(4.11e-3, rel=0.08)

    redox = make()
    dispense(redox, rid("FeCl3"), 20, 0.5)
    dispense(redox, rid("Cu", "solid"), 0.2)
    run(redox, 30)
    assert redox.mol_of("cu2+") == pytest.approx(3.15e-3, rel=0.08)
    assert redox.mol_of("fe2+") == pytest.approx(6.30e-3, rel=0.08)
    assert redox.mol_of("fe3+") < 0.004


def test_silver_bromide_precipitates():
    vessel = make()
    dispense(vessel, rid("AgNO3"), 10, 0.1)
    dispense(vessel, rid("KBr"), 5, 1.0)
    state = chemistry.reconcile(vessel)
    assert state.equilibrium.solid_mol.get("agbr(s)", 0.0) == pytest.approx(0.001, rel=1e-3)
    assert vessel.mol_of("ag+") < 1e-6
    assert vessel.mol_of("br-") == pytest.approx(0.004, rel=0.01)


def test_amphoteric_hydroxide_dissolves_in_acid_and_base():
    acid = make()
    dispense(acid, rid("HCl"), 40, 1.0)
    dispense(acid, rid("Al(OH)3", "solid"), 0.5)
    acid_state = run(acid, 20)
    assert acid.mol_of("al3+") == pytest.approx(6.41e-3, rel=0.05)
    assert acid_state.solid_mass_g < 0.02

    base = make()
    dispense(base, rid("NaOH"), 50, 1.0)
    dispense(base, rid("Al(OH)3", "solid"), 0.5)
    run(base, 40)
    assert base.mol_of("al(oh)4-") > 0.004


def test_rule_registry_now_covers_the_expanded_catalogue():
    ids = {rule.id for rule in reactions.RULES}
    assert {"mg_acid", "na_water", "al_base", "cuo_acid", "baco3_acid", "fes_acid"} <= ids
    assert len(reactions.RULES) > 200
    # every rule references existing species
    for rule in reactions.RULES:
        for ref in (
            rule.solid, rule.ion, rule.also, rule.gas, rule.product_solid,
            rule.partner_ion, rule.co_ion,
        ):
            if ref is not None:
                from chemcore.species import SPECIES

                assert ref in SPECIES


def test_gas_reagent_dosing_reaches_the_headspace():
    from chemcore.experiment import Experiment

    experiment = Experiment.demo()
    vessel = experiment.selected
    assert vessel is not None
    experiment.add_reagent(vessel.id, "co2", 245.0)
    assert vessel.mol_of("co2(g)") == pytest.approx(0.010, rel=0.01)
    experiment.seal(vessel.id)
    chemistry.reconcile(vessel)
    assert vessel.state.pressure_kpa > 101.3
