"""Tests for the lab controller: actions, physics tick, undo and persistence."""

from __future__ import annotations

import pytest

from chemlab.model.lab import Lab
from chemlab.model.vessel import Content, Vessel


def fresh_lab() -> Lab:
    lab = Lab()
    lab.bench_bottom = 700.0
    return lab


def add_beaker(lab: Lab, x: float = 100.0, contents=None) -> Vessel:
    vessel = lab.spawn_apparatus("beaker_250", 1, bottom=700.0)[0]
    vessel.x = x
    if contents is not None:
        vessel.contents = contents
    lab.selected_id = vessel.id
    lab.invalidate()
    return vessel


# ---------------------------------------------------------------------------
# reagents
# ---------------------------------------------------------------------------
def test_add_reagent_requires_selection() -> None:
    lab = fresh_lab()
    assert lab.add_reagent("h2o", 10.0, 55.5) is False


def test_add_reagent_respects_capacity() -> None:
    lab = fresh_lab()
    vessel = add_beaker(lab)
    assert lab.add_reagent("h2o", 300.0, 55.5)
    assert lab.metrics(vessel).volume_ml == pytest.approx(250.0)
    assert lab.add_reagent("h2o", 5.0, 55.5) is False


def test_merging_two_concentrations_conserves_moles() -> None:
    lab = fresh_lab()
    vessel = add_beaker(lab)
    lab.add_reagent("hcl", 10.0, 1.0)
    lab.add_reagent("hcl", 10.0, 0.1)
    content = vessel.find("hcl")
    assert content is not None
    moles = (content.amount / 1000.0) * content.molarity
    assert content.amount == pytest.approx(20.0)
    assert moles == pytest.approx(0.011, rel=1e-3)


def test_solid_addition_uses_grams() -> None:
    lab = fresh_lab()
    vessel = add_beaker(lab)
    lab.add_reagent("zn", 2.5)
    assert vessel.find("zn").amount == pytest.approx(2.5)
    assert lab.metrics(vessel).solid_mass_g == pytest.approx(2.5)


# ---------------------------------------------------------------------------
# pouring
# ---------------------------------------------------------------------------
def test_pour_moves_fifteen_ml() -> None:
    lab = fresh_lab()
    source = add_beaker(lab, x=100.0, contents=[Content("h2o", 100.0, 55.5)])
    target = lab.spawn_apparatus("beaker_250", 1, bottom=700.0)[0]
    target.x = 190.0
    lab.selected_id = source.id
    lab.invalidate()

    assert lab.quick_pour()
    assert lab.metrics(source).volume_ml == pytest.approx(85.0)
    assert lab.metrics(target).volume_ml == pytest.approx(15.0)


def test_pour_respects_target_capacity() -> None:
    lab = fresh_lab()
    source = add_beaker(lab, x=100.0, contents=[Content("h2o", 100.0, 55.5)])
    pipette = lab.spawn_apparatus("pipette", 1, bottom=700.0)[0]
    pipette.x = 150.0
    lab.selected_id = source.id
    lab.invalidate()

    assert lab.quick_pour()
    assert lab.metrics(pipette).volume_ml == pytest.approx(10.0)
    assert lab.metrics(source).volume_ml == pytest.approx(90.0)


def test_cannot_pour_from_sealed_vessel() -> None:
    lab = fresh_lab()
    source = add_beaker(lab, x=100.0, contents=[Content("h2o", 50.0, 55.5)])
    source.sealed = True
    target = lab.spawn_apparatus("beaker_250", 1, bottom=700.0)[0]
    target.x = 190.0
    lab.selected_id = source.id
    lab.invalidate()
    assert lab.quick_pour() is False


def test_pour_balances_temperature() -> None:
    lab = fresh_lab()
    source = add_beaker(lab, x=100.0, contents=[Content("h2o", 50.0, 55.5)])
    source.temp = 80.0
    target = lab.spawn_apparatus("beaker_250", 1, bottom=700.0)[0]
    target.x = 190.0
    target.contents = [Content("h2o", 35.0, 55.5)]
    lab.selected_id = source.id
    lab.invalidate()

    before = target.temp
    lab.quick_pour()
    assert target.temp > before


# ---------------------------------------------------------------------------
# sealing
# ---------------------------------------------------------------------------
def test_plug_seals_vessel_and_is_consumed() -> None:
    lab = fresh_lab()
    beaker = add_beaker(lab, x=200.0)
    plug = lab.spawn_apparatus("glass_plug", 1, bottom=700.0)[0]
    plug.x = beaker.center_x - plug.width / 2
    plug.y = beaker.y - 6

    assert lab.settle(plug.id, bottom=700.0) is beaker
    assert beaker.sealed
    assert beaker.seal_plug == "glass_plug"
    assert lab.get(plug.id) is None


def test_unsealing_returns_the_plug() -> None:
    lab = fresh_lab()
    beaker = add_beaker(lab, x=200.0)
    beaker.sealed = True
    beaker.seal_plug = "rubber_plug"

    lab.toggle_seal(beaker.id)
    assert not beaker.sealed
    assert any(v.type_id == "rubber_plug" for v in lab.vessels)


# ---------------------------------------------------------------------------
# physics tick
# ---------------------------------------------------------------------------
def test_burner_heats_only_vessels_with_liquid() -> None:
    lab = fresh_lab()
    burner = lab.spawn_apparatus("bunsen", 1, bottom=700.0)[0]
    empty = lab.spawn_apparatus("beaker_250", 1, bottom=700.0)[0]
    empty.x = burner.center_x - empty.width / 2
    empty.y = burner.y - empty.height + 4
    lab.invalidate()

    for _ in range(120):
        lab.tick(1.0 / 60.0)
    assert empty.temp == pytest.approx(22.0, abs=0.1)

    empty.contents = [Content("h2o", 100.0, 55.5)]
    lab.invalidate()
    for _ in range(120):
        lab.tick(1.0 / 60.0)
    assert empty.temp > 24.0


def test_cooling_returns_to_ambient() -> None:
    lab = fresh_lab()
    beaker = add_beaker(lab, contents=[Content("h2o", 100.0, 55.5)])
    beaker.temp = 60.0
    lab.invalidate()
    for _ in range(60 * 120):
        lab.tick(1.0 / 60.0)
    assert beaker.temp == pytest.approx(22.0, abs=0.2)


def test_dewar_cools_more_slowly() -> None:
    lab = fresh_lab()
    dewar = lab.spawn_apparatus("dewar_flask", 1, bottom=700.0)[0]
    beaker = lab.spawn_apparatus("beaker_250", 1, bottom=700.0)[0]
    for vessel in (dewar, beaker):
        vessel.contents = [Content("h2o", 100.0, 55.5)]
        vessel.temp = 60.0
    lab.invalidate()
    for _ in range(60 * 10):
        lab.tick(1.0 / 60.0)
    assert dewar.temp > beaker.temp


def test_faucet_fills_vessels_near_the_sink() -> None:
    lab = fresh_lab()
    vessel = lab.spawn_apparatus("beaker_250", 1, bottom=700.0)[0]
    vessel.x = 105.0
    lab.settings.faucet_on = True
    lab.settings.safety_mode = True
    lab.invalidate()
    for _ in range(60):
        lab.tick(1.0 / 60.0)
    assert lab.metrics(vessel).volume_ml > 5.0


def test_stopper_pops_under_pressure() -> None:
    lab = fresh_lab()
    vessel = add_beaker(lab)
    vessel.contents = [Content("hcl", 25.0, 1.0), Content("caco3", 2.0)]
    vessel.sealed = True
    vessel.seal_plug = "glass_plug"
    lab.invalidate()
    lab.tick(1.0 / 60.0)
    assert not vessel.sealed
    assert any(v.type_id == "glass_plug" for v in lab.vessels)


def test_pump_moves_liquid() -> None:
    lab = fresh_lab()
    left = add_beaker(lab, x=100.0, contents=[Content("h2o", 100.0, 55.5)])
    pump = lab.spawn_apparatus("pump", 1, bottom=700.0)[0]
    pump.x = 220.0
    right = lab.spawn_apparatus("beaker_250", 1, bottom=700.0)[0]
    right.x = 330.0
    pump.pump_flow = 1
    lab.invalidate()

    for _ in range(60):
        lab.tick(1.0 / 60.0)
    assert lab.metrics(right).volume_ml > 0.5
    assert lab.metrics(left).volume_ml < 100.0


# ---------------------------------------------------------------------------
# undo / persistence
# ---------------------------------------------------------------------------
def test_undo_restores_contents() -> None:
    lab = fresh_lab()
    vessel = add_beaker(lab)
    lab.push_undo()
    lab.add_reagent("h2o", 50.0, 55.5)
    assert lab.metrics(vessel).volume_ml > 0

    assert lab.undo()
    restored = lab.vessels[0]
    assert restored.contents == []
    assert lab.redo()
    assert lab.metrics(lab.vessels[0]).volume_ml > 0


def test_save_load_roundtrip(tmp_path) -> None:
    lab = fresh_lab()
    vessel = add_beaker(lab, contents=[Content("hcl", 12.5, 0.75), Content("zn", 1.25)])
    vessel.temp = 44.0
    vessel.sealed = True
    vessel.seal_plug = "rubber_plug"

    path = tmp_path / "session.json"
    lab.save(path)
    loaded = Lab.load(path)

    assert len(loaded.vessels) == 1
    clone = loaded.vessels[0]
    assert clone.label == vessel.label
    assert clone.temp == pytest.approx(44.0)
    assert clone.sealed is True
    assert clone.seal_plug == "rubber_plug"
    assert clone.find("hcl").amount == pytest.approx(12.5)
    assert clone.find("hcl").molarity == pytest.approx(0.75)
    assert loaded.selected_id == vessel.id


def test_spawn_uses_apparatus_tare_and_bench_bottom() -> None:
    lab = fresh_lab()
    beaker = lab.spawn_apparatus("beaker_250", 1)[0]
    assert beaker.tare_mass == pytest.approx(92.4)
    assert beaker.bottom == pytest.approx(700.0)

    flask = lab.spawn_apparatus("round_flask", 1, necks=5)[0]
    assert flask.necks == 5


def test_settle_snaps_to_countertop() -> None:
    lab = fresh_lab()
    vessel = add_beaker(lab)
    vessel.y = 650.0
    lab.settle(vessel.id, bottom=700.0)
    assert vessel.bottom == pytest.approx(700.0)
