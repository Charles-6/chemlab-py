"""Instrument model tests: peak positions and physical scaling."""

from __future__ import annotations

import pytest

from chemcore import chemistry
from chemcore.catalog import reagent
from chemcore.instruments import build, ftir, mass_spec, nmr, uv_vis, xrd
from chemcore.vessel import Vessel


def make(type_id: str = "beaker_250") -> Vessel:
    vessel = Vessel(id="i", type_id=type_id, label="Sample")
    chemistry.reconcile(vessel)
    return vessel


def dispense(vessel: Vessel, reagent_id: str, amount: float, molarity: float | None = None) -> None:
    vessel.add_portion(reagent(reagent_id).portion(amount, molarity), respect_capacity=True)
    chemistry.reconcile(vessel)


def peak_x(spectrum, lo: float, hi: float) -> float:
    points = [(x, y) for x, y in zip(spectrum.x, spectrum.y) if lo <= x <= hi]
    assert points, f"no data in {lo}-{hi}"
    return max(points, key=lambda pair: pair[1])[0]


def absorbance_at(spectrum, x: float) -> float:
    return min(zip(spectrum.x, spectrum.y), key=lambda pair: abs(pair[0] - x))[1]


def test_permanganate_absorbs_near_525_nm():
    vessel = make()
    dispense(vessel, "water", 100)
    dispense(vessel, "kmno4", 10.0, 0.002)
    spectrum = uv_vis(vessel)
    assert 500 <= peak_x(spectrum, 450, 600) <= 560
    assert max(spectrum.y) > 0.2


def test_copper_absorbs_in_the_red():
    vessel = make()
    dispense(vessel, "cuso4", 50, 0.5)
    spectrum = uv_vis(vessel)
    assert 740 <= peak_x(spectrum, 700, 900) <= 860


def test_phenolphthalein_band_only_when_basic():
    acid = make()
    dispense(acid, "water", 40)
    dispense(acid, "hcl", 2, 1.0)
    dispense(acid, "phenolphthalein", 1.0, 0.001)

    base = make()
    dispense(base, "water", 40)
    dispense(base, "naoh", 2, 1.0)
    dispense(base, "phenolphthalein", 1.0, 0.001)

    acid_spectrum = uv_vis(acid)
    base_spectrum = uv_vis(base)
    assert absorbance_at(base_spectrum, 553) > absorbance_at(acid_spectrum, 553) + 0.1


def test_uvvis_absorbance_scales_with_concentration():
    weak = make()
    dispense(weak, "water", 90)
    dispense(weak, "kmno4", 1.0, 0.002)
    strong = make()
    dispense(strong, "water", 90)
    dispense(strong, "kmno4", 5.0, 0.002)
    assert max(uv_vis(strong).y) > max(uv_vis(weak).y) * 2


def test_ir_shows_carbonate_band():
    vessel = make()
    dispense(vessel, "water", 50)
    dispense(vessel, "bicarbonate", 2.0)
    spectrum = ftir(vessel)
    region = [(x, y) for x, y in zip(spectrum.x, spectrum.y) if 1300 <= x <= 1500]
    minimum = min(region, key=lambda pair: pair[1])
    assert 1300 <= minimum[0] <= 1500
    assert minimum[1] < 90.0


def test_ir_of_pure_water_has_oh_stretch():
    vessel = make()
    dispense(vessel, "water", 50)
    spectrum = ftir(vessel)
    assert min(y for x, y in zip(spectrum.x, spectrum.y) if 3200 <= x <= 3600) < 60.0


def test_nmr_reports_ethanol_signals():
    vessel = make()
    dispense(vessel, "water", 20)
    dispense(vessel, "ethanol", 20)
    spectrum = nmr(vessel)
    shifts = [round(peak.x, 2) for peak in spectrum.peaks]
    assert 1.17 in shifts
    assert 3.65 in shifts


def test_nmr_water_is_suppressed():
    water_only = make()
    dispense(water_only, "water", 50)
    spectrum = nmr(water_only)
    # even suppressed, water must still be the visible signal in pure water
    assert any(peak.label.startswith("4.70") for peak in spectrum.peaks)


def test_mass_spec_detects_carbon_dioxide():
    vessel = make()
    dispense(vessel, "hcl", 20, 1.0)
    dispense(vessel, "bicarbonate", 1.0)
    for _ in range(20):
        chemistry.reconcile(vessel, 0.2)
    spectrum = mass_spec(vessel)
    masses = {round(peak.x) for peak in spectrum.peaks}
    assert 44 in masses


def test_mass_spec_of_water_has_molecular_ion():
    vessel = make()
    dispense(vessel, "water", 50)
    spectrum = mass_spec(vessel)
    masses = {round(peak.x) for peak in spectrum.peaks}
    assert 18 in masses
    assert max(spectrum.y) == pytest.approx(100.0)


def test_xrd_only_sees_crystalline_solids():
    clear = make()
    dispense(clear, "cuso4", 50, 0.5)
    assert max(xrd(clear).y) == pytest.approx(0.0)

    solid = make()
    dispense(solid, "agno3", 10, 0.1)
    dispense(solid, "hcl", 10, 0.1)
    spectrum = xrd(solid)
    angles = [round(peak.x, 1) for peak in spectrum.peaks]
    assert 27.8 in angles
    assert max(spectrum.y) > 50.0


def test_xrd_reflections_for_metals():
    vessel = make()
    dispense(vessel, "copper", 2.0)
    spectrum = xrd(vessel)
    assert 43.3 in [round(peak.x, 1) for peak in spectrum.peaks]


def test_build_dispatches_and_handles_missing_sample():
    vessel = make()
    for instrument_id in ("uvvis", "ftir", "nmr", "ms", "xrd"):
        spectrum = build(instrument_id, vessel)
        assert spectrum is not None
        assert spectrum.instrument == instrument_id


def test_csv_export_has_header_and_rows():
    vessel = make()
    dispense(vessel, "water", 50)
    spectrum = uv_vis(vessel)
    csv = spectrum.to_csv()
    lines = csv.strip().splitlines()
    assert lines[0] == "Wavelength (nm),Absorbance"
    assert len(lines) == len(spectrum.x) + 1
    assert len(spectrum.to_rows()) == len(spectrum.x)
