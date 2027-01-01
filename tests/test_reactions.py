"""Reaction registry tests: stoichiometry, limiting reagents and selectivity."""

from __future__ import annotations

import pytest

from chemcore import chemistry, reactions
from chemcore.catalog import reagent
from chemcore.vessel import Vessel


def make(type_id: str = "beaker_250") -> Vessel:
    vessel = Vessel(id="test", type_id=type_id, label="Test")
    chemistry.reconcile(vessel)
    return vessel


def dispense(vessel: Vessel, reagent_id: str, amount: float, molarity: float | None = None) -> None:
    vessel.add_portion(reagent(reagent_id).portion(amount, molarity), respect_capacity=True)
    chemistry.reconcile(vessel)


def run(vessel: Vessel, seconds: float, dt: float = 0.05) -> chemistry.VesselState:
    state = chemistry.reconcile(vessel)
    steps = max(1, int(seconds / dt))
    for _ in range(steps):
        state = chemistry.reconcile(vessel, dt)
    return state


def test_zinc_dissolves_in_acid_and_releases_hydrogen():
    vessel = make()
    dispense(vessel, "hcl", 40, 1.0)
    dispense(vessel, "zinc", 1.0)
    state = run(vessel, 30)
    assert vessel.solid_mass_g < 0.02
    # 1 g Zn = 15.3 mmol -> 15.3 mmol H2
    assert state.gas_mol == pytest.approx(1.0 / 65.38, rel=0.05)
    assert state.ph > 0.5


def test_copper_does_not_react_with_hydrochloric_acid():
    vessel = make()
    dispense(vessel, "hcl", 40, 1.0)
    dispense(vessel, "copper", 1.0)
    state = run(vessel, 20)
    assert state.gas_mol == 0.0
    assert vessel.solid_mass_g == pytest.approx(1.0, abs=0.01)


def test_carbonate_is_limited_by_the_acid():
    vessel = make()
    dispense(vessel, "hcl", 10, 1.0)     # 10 mmol H+ -> max 5 mmol CaCO3
    dispense(vessel, "caco3", 2.0)       # 20 mmol
    state = run(vessel, 60)
    dissolved = 2.0 - vessel.solid_mass_g
    assert dissolved == pytest.approx(5 * 100.086 / 1000, rel=0.1)
    assert state.ph > 2.0


def test_bicarbonate_fizzes_and_raises_ph():
    vessel = make()
    dispense(vessel, "hcl", 20, 1.0)
    before = vessel.state.ph
    dispense(vessel, "bicarbonate", 1.0)
    state = run(vessel, 15)
    assert state.ph > before
    assert state.gas_mol > 0.005


def test_degassing_stops_at_saturation():
    vessel = make()
    dispense(vessel, "water", 100)
    dispense(vessel, "hcl", 10, 1.0)
    dispense(vessel, "bicarbonate", 0.5)  # 6 mmol
    state = run(vessel, 40)
    # CO2 solubility at 1 atm is ~0.034 M; the rest must be in the gas phase
    dissolved = sum(
        mol for sp, mol in vessel.contents.items()
        if sp in ("h2co3", "hco3-", "co3")
    )
    assert state.gas_mol > 0.001
    assert dissolved / (vessel.volume_ml / 1000) <= 0.05


def test_zinc_cementation_deposits_copper():
    vessel = make()
    dispense(vessel, "cuso4", 20, 0.5)
    dispense(vessel, "zinc", 0.2)
    run(vessel, 30)
    assert vessel.mol_of("cu(s)") > 0.002
    assert vessel.mol_of("zn2+") > 0.002
    assert vessel.mol_of("cu2+") < 0.008


def test_grinding_speeds_up_dissolution():
    fast = make()
    dispense(fast, "hcl", 40, 1.0)
    dispense(fast, "caco3", 1.0)
    fast.ground = True
    state_fast = run(fast, 2.0)

    slow = make()
    dispense(slow, "hcl", 40, 1.0)
    dispense(slow, "caco3", 1.0)
    state_slow = run(slow, 2.0)

    assert state_fast.gas_mol > state_slow.gas_mol


def test_reaction_registry_is_data_driven():
    ids = {rule.id for rule in reactions.RULES}
    assert {"zinc_hcl", "calcite_hcl", "co2_degas"} <= ids
    # every rule must name existing species
    from chemcore.species import SPECIES

    for rule in reactions.RULES:
        for ref in (rule.solid, rule.ion, rule.also, rule.gas, rule.product_solid, rule.partner_ion):
            if ref:
                assert ref in SPECIES
