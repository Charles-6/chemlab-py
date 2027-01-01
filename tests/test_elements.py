"""Element/isotope database and expanded inorganic catalogue tests."""

from __future__ import annotations

import pytest

from chemcore.catalog import (
    ELEMENT_REAGENT,
    ELEMENT_SPECIES,
    REAGENTS,
    reagent,
    reagent_by_formula,
)
from chemcore.elements import ELEMENT_BY_SYMBOL, ELEMENTS, STABLE_ELEMENTS
from chemcore.formula import elements_in, molar_mass, parse_formula
from chemcore.species import SPECIES


def test_element_database_covers_all_stable_elements_plus_bismuth():
    assert len(ELEMENTS) == 81
    assert len(STABLE_ELEMENTS) == 80
    symbols = {element.symbol for element in ELEMENTS}
    assert "Tc" not in symbols and "Pm" not in symbols
    assert "Pb" in symbols and "Bi" in symbols
    assert ELEMENT_BY_SYMBOL["Bi"].stable is False
    assert ELEMENT_BY_SYMBOL["Fe"].stable is True


def test_251_observationally_stable_nuclides():
    assert sum(len(element.stable_isotopes) for element in ELEMENTS) == 251
    assert ELEMENT_BY_SYMBOL["H"].stable_isotopes == (1, 2)
    assert ELEMENT_BY_SYMBOL["Fe"].stable_isotopes == (54, 56, 57, 58)
    assert ELEMENT_BY_SYMBOL["Ta"].stable_isotopes == (180, 181)
    assert ELEMENT_BY_SYMBOL["Bi"].stable_isotopes == ()


def test_natural_isotope_compositions_are_loaded():
    assert sum(len(element.natural_isotopes) for element in ELEMENTS) == 283
    hydrogen = dict(ELEMENT_BY_SYMBOL["H"].natural_isotopes)
    assert hydrogen[1] == pytest.approx(0.999885, abs=1e-6)
    assert hydrogen[2] == pytest.approx(0.000115, abs=1e-6)


def test_every_element_has_an_elemental_substance_and_species():
    for element in ELEMENTS:
        assert element.symbol in ELEMENT_REAGENT
        assert element.symbol in ELEMENT_SPECIES
        substance = reagent(ELEMENT_REAGENT[element.symbol])
        assert substance.formula
        assert substance.kind in {"solid", "liquid", "gas"}
        assert ELEMENT_SPECIES[element.symbol] in SPECIES


def test_every_element_has_related_common_reagents():
    coverage = {
        element.symbol: sum(
            1 for item in REAGENTS if element.symbol in elements_in(item.formula)
        )
        for element in ELEMENTS
    }
    assert min(coverage.values()) >= 1
    assert sum(1 for value in coverage.values() if value >= 3) == 77
    # noble gases have few compounds but the element itself is present
    assert coverage["He"] == coverage["Ne"] == coverage["Ar"] == 1
    assert coverage["Xe"] >= 4


def test_formula_parser_handles_groups_and_hydrates():
    assert parse_formula("Fe2(SO4)3") == {"Fe": 2, "S": 3, "O": 12}
    assert parse_formula("Ca(OH)2") == {"Ca": 1, "O": 2, "H": 2}
    assert parse_formula("Na2B4O7\u00b710H2O") == {"Na": 2, "B": 4, "O": 17, "H": 20}


def test_molar_masses():
    assert molar_mass("H2O") == pytest.approx(18.015, abs=0.002)
    assert molar_mass("NaCl") == pytest.approx(58.44, abs=0.02)
    assert molar_mass("H2SO4") == pytest.approx(98.08, abs=0.05)
    assert molar_mass("Ca(OH)2") == pytest.approx(74.09, abs=0.05)
    assert molar_mass("Fe2(SO4)3") == pytest.approx(399.86, abs=0.1)
    assert molar_mass("CuSO4") == pytest.approx(159.61, abs=0.05)


def test_representative_compounds_are_present():
    expected = [
        ("NaCl", "solution"), ("H2SO4", "solution"), ("Ca(OH)2", "solid"),
        ("Al2O3", "solid"), ("Fe2(SO4)3", "solution"), ("K2Cr2O7", "solution"),
        ("KMnO4", "solution"), ("CO2", "gas"), ("H2S", "gas"),
        ("H2S", "solution"), ("Na2CO3", "solution"), ("BaCO3", "solid"),
        ("FeS", "solid"), ("MgSO4", "solution"), ("Al(OH)3", "solid"),
        ("H3PO4", "solution"), ("CH3COOH", "solution"), ("CuO", "solid"),
    ]
    for formula, kind in expected:
        item = reagent_by_formula(formula, kind)
        assert item.formula == formula
        assert item.kind == kind


def test_reagent_and_species_ids_are_unique_and_valid():
    assert len({r.id for r in REAGENTS}) == len(REAGENTS)
    assert len({r.name for r in REAGENTS}) == len(REAGENTS)
    for item in REAGENTS:
        for species_id, _amount in item.components:
            assert species_id in SPECIES
        if item.solvent:
            assert item.solvent in SPECIES


def test_gas_reagents_are_dosed_with_the_gas_molar_volume():
    gas = reagent_by_formula("CO2", "gas")
    portion = gas.portion(245.0)          # 245 mL at 25 C ~ 0.010 mol
    assert sum(portion.mol.values()) == pytest.approx(0.010, rel=0.01)
    assert portion.volume_ml == 0.0
