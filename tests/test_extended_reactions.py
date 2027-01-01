"""v7.1 extended precipitation, redox, combustion, halogen and complexation."""

from __future__ import annotations

import pytest

from chemcore import chemistry
from chemcore.catalog import reagent
from chemcore.reactions import PRECIPITATION_RULES
from chemcore.vessel import Vessel


def make() -> Vessel:
    vessel = Vessel(id="test", type_id="beaker_250", label="Test")
    chemistry.reconcile(vessel)
    return vessel


def dispense(vessel: Vessel, reagent_id: str, amount: float, molarity: float | None = None) -> None:
    vessel.add_portion(reagent(reagent_id).portion(amount, molarity), respect_capacity=True)
    chemistry.reconcile(vessel)


def run(vessel: Vessel, seconds: float, dt: float = 0.05) -> chemistry.VesselState:
    state = chemistry.reconcile(vessel)
    for _ in range(max(1, int(seconds / dt))):
        state = chemistry.reconcile(vessel, dt)
    return state


def test_barium_sulfate_precipitates_immediately():
    vessel = make()
    dispense(vessel, "bacl2", 5, 1.0)
    dispense(vessel, "na2so4", 5, 1.0)
    assert vessel.contents["baso4(s)"] == pytest.approx(0.005, rel=0.02)
    assert vessel.contents.get("ba2+", 0.0) < 1e-5


def test_lead_iodide_calcium_oxalate_and_silver_chromate_precipitate():
    vessel = make()
    dispense(vessel, "pb(no3)2", 5, 1.0)
    dispense(vessel, "ki", 5, 1.0)
    # 5 mmol Pb2+ and 5 mmol I- -> 2.5 mmol PbI2, iodide is limiting
    assert vessel.contents["pbi2(s)"] == pytest.approx(0.0025, rel=0.03)

    vessel = make()
    dispense(vessel, "cacl2", 5, 1.0)
    dispense(vessel, "na2c2o4", 5, 1.0)
    assert vessel.contents["cac2o4(s)"] == pytest.approx(0.005, rel=0.02)

    vessel = make()
    dispense(vessel, "agno3", 5, 0.1)
    dispense(vessel, "k2cro4", 5, 1.0)
    assert vessel.contents["ag2cro4(s)"] == pytest.approx(0.00025, rel=0.03)


def test_calcium_oxalate_redissolves_in_acid():
    vessel = make()
    dispense(vessel, "cacl2", 5, 1.0)
    dispense(vessel, "na2c2o4", 5, 1.0)
    assert "cac2o4(s)" in vessel.contents
    dispense(vessel, "hcl", 30, 1.0)
    run(vessel, 90)
    assert vessel.contents.get("cac2o4(s)", 0.0) < 1e-4


def test_calcium_phosphate_precipitates_and_redissolves_in_acid():
    vessel = make()
    dispense(vessel, "cacl2", 5, 1.0)      # 5 mmol Ca2+
    dispense(vessel, "na3po4", 5, 1.0)     # 5 mmol PO4, calcium limiting for Ca3(PO4)2
    assert vessel.contents["ca3(po4)2(s)"] == pytest.approx(0.005 / 3.0, rel=0.05)
    dispense(vessel, "hcl", 30, 1.0)
    run(vessel, 90)
    assert vessel.contents.get("ca3(po4)2(s)", 0.0) < 1e-4


def test_copper_reacts_with_dilute_nitric_acid_to_no():
    vessel = make()
    dispense(vessel, "hno3", 40, 2.0)
    dispense(vessel, "copper", 0.5)
    state = run(vessel, 30)
    # 0.5 g Cu = 7.87 mmol -> 2/3 * 7.87 = 5.25 mmol NO
    assert vessel.contents.get("no(g)", 0.0) == pytest.approx(0.00525, rel=0.06)
    assert vessel.contents.get("h2(g)", 0.0) < 1e-6
    assert state.solid_mass_g < 0.01


def test_copper_reacts_with_concentrated_nitric_acid_to_no2():
    vessel = make()
    dispense(vessel, "hno3_conc", 10, 14.0)
    dispense(vessel, "copper", 0.5)
    state = run(vessel, 30)
    # 7.87 mmol Cu -> 15.7 mmol NO2
    assert vessel.contents.get("no2(g)", 0.0) == pytest.approx(0.0157, rel=0.06)
    assert vessel.contents.get("no(g)", 0.0) < 1e-6
    assert state.solid_mass_g < 0.01


def test_iron_is_passivated_by_concentrated_nitric_acid():
    vessel = make()
    dispense(vessel, "hno3_conc", 10, 14.0)
    dispense(vessel, "iron", 1.0)
    state = run(vessel, 10)
    assert state.gas_mol < 1e-5
    assert vessel.solid_mass_g == pytest.approx(1.0, abs=0.01)

    # dilute HCl still dissolves iron
    vessel = make()
    dispense(vessel, "hcl", 40, 2.0)
    dispense(vessel, "iron", 1.0)
    state = run(vessel, 30)
    assert state.gas_mol > 0.01


def test_carbon_burns_in_oxygen_only_when_hot():
    vessel = make()
    dispense(vessel, "c", 1.0)
    dispense(vessel, "o2", 245)             # ~10 mmol O2
    run(vessel, 2)
    assert vessel.contents.get("co2(g)", 0.0) < 1e-6

    vessel.temp_c = 600.0
    run(vessel, 5, dt=0.1)
    assert vessel.contents.get("co2(g)", 0.0) == pytest.approx(0.010, rel=0.06)
    assert vessel.contents.get("o2(g)", 0.0) < 0.001


def test_chlorine_displaces_bromide_and_bromide_water_displaces_iodide():
    vessel = make()
    dispense(vessel, "kbr", 10, 1.0)         # 10 mmol Br-
    dispense(vessel, "cl2", 245)             # 10 mmol Cl2
    run(vessel, 3)
    assert vessel.contents["br2"] == pytest.approx(0.005, rel=0.06)
    assert vessel.contents.get("cl-", 0.0) == pytest.approx(0.010, rel=0.06)

    vessel = make()
    dispense(vessel, "br2_water", 10, 0.1)   # 1 mmol Br2
    dispense(vessel, "ki", 10, 1.0)          # 10 mmol I-
    run(vessel, 3)
    assert vessel.contents["i2"] == pytest.approx(0.001, rel=0.1)
    assert vessel.contents.get("br-", 0.0) == pytest.approx(0.002, rel=0.1)


def test_iron_forms_red_thiocyanato_complex():
    vessel = make()
    dispense(vessel, "fecl3", 5, 0.5)        # 2.5 mmol Fe3+
    dispense(vessel, "kscn", 5, 1.0)
    run(vessel, 3)
    assert vessel.contents["fescn2+"] == pytest.approx(0.0025, rel=0.05)


def test_copper_ammonia_complex_dissolves_copper_hydroxide():
    vessel = make()
    dispense(vessel, "cuso4", 5, 0.5)
    dispense(vessel, "nh3", 10, 1.0)
    assert vessel.contents.get("cu(oh)2(s)", 0.0) > 0.001
    run(vessel, 5)
    assert vessel.contents.get("cu(oh)2(s)", 0.0) < 0.0001
    assert vessel.contents["cu(nh3)4"] == pytest.approx(0.0025, rel=0.05)


def test_silver_chloride_dissolves_in_ammonia():
    vessel = make()
    dispense(vessel, "agno3", 5, 0.1)        # 0.5 mmol Ag+
    dispense(vessel, "nacl", 5, 1.0)
    assert vessel.contents["agcl(s)"] == pytest.approx(0.0005, rel=0.05)
    dispense(vessel, "nh3", 20, 1.0)
    run(vessel, 5)
    assert vessel.contents.get("agcl(s)", 0.0) < 1e-6
    assert vessel.contents["ag(nh3)2+"] == pytest.approx(0.0005, rel=0.1)


def test_new_precipitation_rules_are_registered():
    ids = {rule.id for rule in PRECIPITATION_RULES}
    for expected in ("baso4(s)_precip", "pbi2(s)_precip", "cac2o4(s)_precip", "ag2cro4(s)_precip"):
        assert expected in ids


def test_bunsen_heats_a_dry_vessel_and_ignites_carbon():
    from chemcore.experiment import Experiment

    experiment = Experiment()
    vessel = Vessel(id="dry", type_id="beaker_250", label="Burn", x=250, y=430)
    experiment.vessels = [vessel]
    experiment.selected_id = vessel.id
    experiment.add_reagent(vessel.id, "c", 1.0)
    experiment.add_reagent(vessel.id, "o2", 245)
    experiment.set_temp(vessel.id, 350.0)
    experiment.spawn_apparatus("bunsen", 260, 520, 1)
    for _ in range(200):
        experiment.step(0.05)
    assert vessel.contents.get("co2(g)", 0.0) > 0.002
    assert vessel.temp_c >= 400.0
