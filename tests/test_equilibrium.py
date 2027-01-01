"""Equilibrium engine tests: pH against textbook values, Ksp, charge balance."""

from __future__ import annotations


import pytest

from chemcore.equilibrium import solve

WATER_55M_PER_L = 55.5


def eq(amounts, volume_ml=100.0):
    return solve(amounts, volume_ml)


def test_pure_water_is_neutral():
    result = eq({"h2o": 5.55}, 100)
    assert result.ph == pytest.approx(7.0, abs=0.02)


def test_strong_acid_matches_concentration():
    # 0.1 mol of chloride in 1 L means [H+] = 0.1 M
    result = eq({"cl-": 0.1, "h2o": 55.5}, 1000)
    assert result.ph == pytest.approx(1.0, abs=0.02)


def test_strong_base_matches_concentration():
    result = eq({"na+": 0.1, "h2o": 55.5}, 1000)
    assert result.ph == pytest.approx(13.0, abs=0.02)


def test_weak_base_not_treated_as_strong():
    result = eq({"nh3": 0.001, "h2o": 0.55}, 10)
    assert 10.9 < result.ph < 11.3


def test_diprotic_acid_second_proton():
    result = eq({"so4": 0.001, "h2o": 0.55}, 10)
    assert 0.85 < result.ph < 1.05


def test_amphiprotic_bicarbonate():
    result = eq({"na+": 0.001, "hco3-": 0.001, "h2o": 0.55}, 10)
    assert 8.2 < result.ph < 8.5


def test_neutralisation_reaches_neutral():
    result = eq({"cl-": 0.001, "na+": 0.001, "h2o": 0.55}, 10)
    assert result.ph == pytest.approx(7.0, abs=0.05)


def test_sulfate_buffers_added_acid():
    plain = eq({"cl-": 0.001, "h2o": 0.55}, 10)
    buffered = eq({"cl-": 0.001, "cu2+": 0.0005, "so4": 0.0005, "h2o": 0.55}, 10)
    assert buffered.ph > plain.ph + 0.15


def test_charge_balance_is_satisfied():
    result = eq({"cl-": 0.001, "na+": 0.0004, "cu2+": 0.0002, "so4": 0.0005, "h2o": 0.55}, 10)
    h = 10 ** (-result.ph)
    oh = 1e-14 / h
    positive = h
    negative = oh
    for species_id, c in result.concentrations.items():
        from chemcore.species import SPECIES

        charge = SPECIES[species_id].charge
        if charge > 0:
            positive += charge * c
        elif charge < 0:
            negative += -charge * c
    assert positive == pytest.approx(negative, rel=1e-6, abs=1e-9)


def test_silver_chloride_precipitates():
    result = eq({"ag+": 0.001, "cl-": 0.001, "h2o": 0.55}, 10)
    assert result.solid_mol.get("agcl(s)", 0) == pytest.approx(0.001, rel=1e-3)
    # the solubility product must hold in the remaining solution
    ag = result.concentrations.get("ag+", 0.0)
    cl = result.concentrations.get("cl-", 0.0)
    assert ag * cl == pytest.approx(1.8e-10, rel=0.02)


def test_copper_hydroxide_forms_on_base_and_redissolves_on_acid():
    base = eq({"cu2+": 0.0005, "so4": 0.0005, "na+": 0.001, "h2o": 0.55}, 10)
    assert base.solid_mol.get("cu(oh)2(s)", 0.0) > 0.0004

    acid = eq({"cu2+": 0.0005, "so4": 0.0005, "na+": 0.001, "cl-": 0.004, "h2o": 0.55}, 10)
    assert acid.solid_mol.get("cu(oh)2(s)", 0.0) < base.solid_mol.get("cu(oh)2(s)", 1.0)


def test_iron_salt_stays_clear_but_precipitates_on_base():
    clear = eq({"fe3+": 0.0005, "cl-": 0.0015, "h2o": 0.55}, 10)
    assert clear.solid_mol.get("fe(oh)3(s)", 0.0) < 1e-6
    basic = eq({"fe3+": 0.0005, "cl-": 0.0015, "na+": 0.0015, "h2o": 0.55}, 10)
    assert basic.solid_mol.get("fe(oh)3(s)", 0.0) > 0.0004


def test_proton_capacity_signs():
    acid = eq({"cl-": 0.001, "h2o": 0.55}, 10)
    base = eq({"na+": 0.001, "h2o": 0.55}, 10)
    assert acid.proton_capacity_mol > 0
    assert base.proton_capacity_mol < 0


def test_ionic_strength_of_hcl():
    result = eq({"cl-": 0.01, "h2o": 0.55}, 100)
    assert result.ionic_strength == pytest.approx(0.1, rel=0.02)


def test_no_liquid_phase_is_handled():
    result = eq({"caco3(s)": 0.01}, 0)
    assert result.ph == 7.0
    assert not result.has_solution
