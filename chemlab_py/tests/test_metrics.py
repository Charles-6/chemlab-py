"""Tests for the equilibrium / stoichiometry engine (no pygame needed)."""

from __future__ import annotations

import math

import pytest

from chemlab.model.metrics import (
    OVERPRESSURE_KPA,
    compute_metrics,
    indicator_composite,
    pressure_kpa,
    water_vapour_kpa,
)
from chemlab.model.vessel import Content


def metrics(contents, *, temp=25.0, sealed=False, max_vol=250.0, tare=90.0):
    return compute_metrics(
        contents, temp_c=temp, max_vol=max_vol, sealed=sealed, tare_mass=tare
    )


# ---------------------------------------------------------------------------
# pH
# ---------------------------------------------------------------------------
def test_pure_water_is_neutral() -> None:
    m = metrics([Content("h2o", 100.0, 55.5)])
    assert m.ph == pytest.approx(7.0, abs=0.01)
    assert m.has_solution


def test_strong_acid_ph_matches_concentration() -> None:
    m = metrics([Content("hcl", 10.0, 0.1)])
    assert m.ph == pytest.approx(1.0, abs=0.02)


def test_strong_base_ph_matches_concentration() -> None:
    m = metrics([Content("naoh", 10.0, 0.1)])
    assert m.ph == pytest.approx(13.0, abs=0.02)


def test_stoichiometric_neutralisation() -> None:
    m = metrics([Content("hcl", 10.0, 1.0), Content("naoh", 10.0, 1.0)])
    assert m.ph == pytest.approx(7.0, abs=0.05)


def test_excess_acid_after_neutralisation() -> None:
    m = metrics([Content("hcl", 10.0, 1.0), Content("naoh", 5.0, 1.0)])
    # 5 mmol H+ left in 15 mL -> 0.33 M
    assert m.ph == pytest.approx(-math.log10(0.005 / 0.015), abs=0.03)


def test_weak_base_is_not_treated_as_strong() -> None:
    """0.1 M NH3 is pH ~11.1, not 13.0 (the original's bug)."""
    m = metrics([Content("nh3", 10.0, 0.1)])
    assert 10.8 < m.ph < 11.4


def test_sulfuric_acid_is_diprotic_but_not_fully() -> None:
    """0.1 M H2SO4 is pH ~0.96, not 0.70."""
    m = metrics([Content("h2so4", 10.0, 0.1)])
    assert 0.85 < m.ph < 1.05


def test_empty_vessel_has_no_ph() -> None:
    m = metrics([])
    assert not m.has_solution
    assert m.volume_ml == 0.0


# ---------------------------------------------------------------------------
# indicator
# ---------------------------------------------------------------------------
def test_indicator_is_colourless_in_acid() -> None:
    m = metrics([Content("h2o", 50.0, 55.5), Content("phenolphthalein", 1.0, 0.05)])
    assert m.indicator_active
    assert m.ph < 8.2
    assert m.liquid_rgba is not None
    red, green, blue, _alpha = m.liquid_rgba
    assert red < 210  # not the magenta basic form


def test_indicator_is_pink_in_base() -> None:
    m = metrics([Content("naoh", 40.0, 1.0), Content("phenolphthalein", 1.0, 0.05)])
    assert m.ph > 12
    assert m.liquid_rgba is not None
    red, green, blue, alpha = m.liquid_rgba
    assert red > 200 and green < 120 and blue < 200
    assert alpha > 180


def test_indicator_composites_over_solution_colour() -> None:
    base = (14, 165, 233, 190)  # copper sulfate
    out, active = indicator_composite(
        [Content("phenolphthalein", 1.0, 0.05)], 12.0, base
    )
    assert active
    assert out is not None
    assert out != base


# ---------------------------------------------------------------------------
# acid + carbonate / metal
# ---------------------------------------------------------------------------
def test_bicarbonate_consumes_acid_and_raises_ph() -> None:
    acid_only = metrics([Content("hcl", 10.0, 1.0)])
    with_bicarb = metrics([Content("hcl", 10.0, 1.0), Content("nahco3", 0.5)])
    assert with_bicarb.ph > acid_only.ph
    assert with_bicarb.gas_mol == pytest.approx(0.5 / 84.01, rel=0.02)
    assert with_bicarb.effervescing


def test_limiting_reagent_caps_gas() -> None:
    # 1 g CaCO3 needs 20 mmol H+; only 5 mmol available.
    m = metrics([Content("hcl", 5.0, 1.0), Content("caco3", 1.0)])
    assert m.gas_mol == pytest.approx(0.0025, rel=0.02)
    assert m.free_acid_mol == pytest.approx(0.0, abs=1e-9)


def test_copper_does_not_generate_hydrogen() -> None:
    m = metrics([Content("hcl", 20.0, 1.0), Content("cu", 5.0)])
    assert not m.effervescing
    assert m.gas_mol == 0.0


def test_zinc_does_generate_hydrogen() -> None:
    m = metrics([Content("hcl", 20.0, 1.0), Content("zn", 0.5)])
    assert m.effervescing
    assert m.gas_mol == pytest.approx(0.5 / 65.38, rel=0.02)


def test_dry_carbonate_does_not_effervesce() -> None:
    m = metrics([Content("caco3", 5.0)])
    assert not m.effervescing


# ---------------------------------------------------------------------------
# pressure
# ---------------------------------------------------------------------------
def test_open_vessel_is_never_pressurised() -> None:
    m = metrics([Content("hcl", 50.0, 1.0), Content("caco3", 5.0)], sealed=False)
    assert m.pressure_kpa < 103.0
    assert not m.overpressure


def test_sealed_gas_builds_pressure() -> None:
    m = metrics([Content("hcl", 25.0, 1.0), Content("caco3", 1.0)], sealed=True, max_vol=250.0)
    assert m.pressure_kpa > 150.0
    assert m.overpressure


def test_sealed_heating_raises_pressure() -> None:
    cold = pressure_kpa(volume_ml=100, max_vol=250, temp_c=22, gas_mol=0, sealed=True)
    hot = pressure_kpa(volume_ml=100, max_vol=250, temp_c=90, gas_mol=0, sealed=True)
    assert hot > cold
    assert hot > 150.0


def test_water_vapour_pressure_reference_points() -> None:
    assert water_vapour_kpa(100.0) == pytest.approx(101.3, abs=2.0)
    assert water_vapour_kpa(22.0) == pytest.approx(2.6, abs=0.4)


def test_overpressure_only_when_sealed() -> None:
    m = metrics([Content("hcl", 25.0, 1.0), Content("caco3", 2.0)], sealed=False)
    assert not m.overpressure
    assert m.pressure_kpa < OVERPRESSURE_KPA


# ---------------------------------------------------------------------------
# mass / volume bookkeeping
# ---------------------------------------------------------------------------
def test_mass_and_volume_add_up() -> None:
    m = metrics([Content("h2o", 80.0, 55.5), Content("cuso4", 25.0, 0.5), Content("zn", 3.0)])
    assert m.volume_ml == pytest.approx(105.0)
    assert m.solid_mass_g == pytest.approx(3.0)
    expected = 90.0 + 80.0 * 1.0 + 25.0 * 1.12 + 3.0
    assert m.total_mass_g == pytest.approx(expected, rel=1e-6)


def test_fill_ratio_is_clamped() -> None:
    m = metrics([Content("h2o", 400.0, 55.5)], max_vol=250.0)
    assert m.fill_ratio == 1.0


def test_boiling_requires_open_vessel() -> None:
    open_m = metrics([Content("h2o", 100.0, 55.5)], temp=99.0, sealed=False)
    sealed_m = metrics([Content("h2o", 100.0, 55.5)], temp=99.0, sealed=True)
    assert open_m.boiling
    assert not sealed_m.boiling
