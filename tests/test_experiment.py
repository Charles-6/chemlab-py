"""Material balance, volume conservation and experiment-state tests."""

from __future__ import annotations

import pytest

from chemcore import chemistry
from chemcore.catalog import reagent
from chemcore.experiment import Experiment, transfer_material
from chemcore.vessel import Vessel


def test_dispensing_conserves_mass_and_volume():
    vessel = Vessel(id="v", type_id="beaker_250", label="Beaker")
    chemistry.reconcile(vessel)
    portion = reagent("cuso4").portion(25)
    added = vessel.add_portion(portion)
    assert added == pytest.approx(25.0)
    assert vessel.volume_ml == pytest.approx(25.0)
    assert vessel.mass_g == pytest.approx(portion.mass_g, rel=1e-6)


def test_transfer_conserves_volume_and_mass():
    source = Vessel(id="a", type_id="beaker_250", label="A")
    target = Vessel(id="b", type_id="beaker_250", label="B")
    for vessel in (source, target):
        chemistry.reconcile(vessel)
    source.add_portion(reagent("water").portion(100))
    source.add_portion(reagent("cuso4").portion(25))
    chemistry.reconcile(source)
    chemistry.reconcile(target)

    total_mass = source.mass_g + target.mass_g
    total_volume = source.volume_ml + target.volume_ml
    moved = transfer_material(source, target, 30)

    assert moved == pytest.approx(30.0)
    assert source.volume_ml + target.volume_ml == pytest.approx(total_volume)
    assert source.mass_g + target.mass_g == pytest.approx(total_mass, rel=1e-6)


def test_transfer_respects_target_capacity():
    source = Vessel(id="a", type_id="beaker_250", label="A")
    target = Vessel(id="b", type_id="pipette", label="Pipette")
    for vessel in (source, target):
        chemistry.reconcile(vessel)
    source.add_portion(reagent("water").portion(100))
    chemistry.reconcile(source)
    moved = transfer_material(source, target, 50)
    assert moved == pytest.approx(10.0)   # pipette max volume


def test_transfer_proportionally_moves_solutes():
    source = Vessel(id="a", type_id="beaker_250", label="A")
    target = Vessel(id="b", type_id="beaker_250", label="B")
    for vessel in (source, target):
        chemistry.reconcile(vessel)
    source.add_portion(reagent("water").portion(100))
    source.add_portion(reagent("cuso4").portion(100))
    chemistry.reconcile(source)
    copper_before = source.mol_of("cu2+")
    volume_before = source.volume_ml
    fraction = 50 / volume_before

    transfer_material(source, target, 50)
    assert source.mol_of("cu2+") == pytest.approx(copper_before * (1 - fraction), rel=0.02)
    assert target.mol_of("cu2+") == pytest.approx(copper_before * fraction, rel=0.02)


def test_evaporation_removes_mass_and_volume():
    experiment = Experiment()
    vessel = Vessel(id="v", type_id="beaker_250", label="Beaker", x=300, y=600)
    experiment.vessels = [vessel]
    vessel.add_portion(reagent("water").portion(100))
    chemistry.reconcile(vessel)
    before = (vessel.volume_ml, vessel.mass_g)

    burner = experiment.spawn_apparatus("bunsen", 300, 660, 1)[0]
    vessel.temp_c = 100.0
    for _ in range(50):
        experiment.step(0.05)
    assert vessel.volume_ml < before[0]
    assert vessel.mass_g < before[1]
    assert burner is not None


def test_undo_restores_volume():
    experiment = Experiment.demo()
    beaker = experiment.vessels[0]
    before = beaker.volume_ml
    experiment.add_reagent(beaker.id, "hcl", 10, 1.0)
    assert experiment.vessels[0].volume_ml > before
    experiment.undo()
    assert experiment.vessels[0].volume_ml == pytest.approx(before)
    experiment.redo()
    assert experiment.vessels[0].volume_ml == pytest.approx(before + 10)


def test_save_load_roundtrip(tmp_path):
    experiment = Experiment.demo()
    beaker = experiment.vessels[0]
    experiment.add_reagent(beaker.id, "hcl", 5, 2.0)
    experiment.seal(beaker.id)
    path = tmp_path / "lab.json"
    experiment.save(path)

    loaded = Experiment.load(path)
    assert len(loaded.vessels) == len(experiment.vessels)
    clone = loaded.vessels[0]
    assert clone.sealed
    assert clone.volume_ml == pytest.approx(experiment.vessels[0].volume_ml)
    assert clone.state is not None
    assert clone.state.ph == pytest.approx(experiment.vessels[0].state.ph, abs=0.01)


def test_sealed_vessel_blew_stopper_after_gas_build_up():
    experiment = Experiment()
    vessel = Vessel(id="v", type_id="erlenmeyer_250", label="Sealed flask", x=300, y=600)
    experiment.vessels = [vessel]
    vessel.add_portion(reagent("hcl").portion(25, 1.0))
    vessel.add_portion(reagent("caco3").portion(3.0))
    chemistry.reconcile(vessel)
    experiment.seal(vessel.id)

    for _ in range(200):
        experiment.step(0.05)
        if not experiment.vessels[0].sealed:
            break
    assert not experiment.vessels[0].sealed
    assert experiment.vessels[0].state.pressure_kpa < 180


def test_default_settings_hide_the_grid():
    assert Experiment().settings.show_grid is False


def test_round_flask_neck_count_is_a_command_parameter():
    experiment = Experiment()
    flask = experiment.spawn_apparatus("round_flask", 300, 400, 1, necks=7)[0]
    assert flask.necks == 7
    beaker = experiment.spawn_apparatus("beaker_250", 500, 400, 1, necks=7)[0]
    assert beaker.necks == 1


def test_necks_survive_save_load(tmp_path):
    experiment = Experiment()
    experiment.spawn_apparatus("round_flask", 300, 400, 1, necks=9)
    path = tmp_path / "lab.json"
    experiment.save(path)
    loaded = Experiment.load(path)
    assert loaded.vessels[0].necks == 9


def test_connection_requires_compatible_ports():
    experiment = Experiment.demo()
    left, right = experiment.vessels
    from chemcore.apparatus import PortRef

    experiment.connect(PortRef(left.id, "mouth"), PortRef(right.id, "mouth"))
    assert len(experiment.connections) == 1

    experiment.spawn_apparatus("bunsen", 100, 100, 1)
    burner = experiment.vessels[-1]
    experiment.connect(PortRef(burner.id, "flame"), PortRef(left.id, "mouth"))
    assert len(experiment.connections) == 1   # thermal vs liquid -> rejected


