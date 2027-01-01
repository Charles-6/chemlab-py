"""Tests for the analytical instrument simulations."""

from __future__ import annotations


from chemlab.analysis.spectroscopy import build, micrograph, mass_spec, nmr, uvvis, xrd
from chemlab.model.metrics import compute_metrics
from chemlab.model.vessel import Content


def metrics(contents, *, temp=25.0, max_vol=250.0, sealed=False):
    return compute_metrics(contents, temp_c=temp, max_vol=max_vol, sealed=sealed, tare_mass=90.0)


def test_permanganate_absorbs_near_525_nm() -> None:
    contents = [Content("h2o", 100.0, 55.5), Content("kmno4", 2.0, 0.2)]
    spectrum = uvvis(contents, metrics(contents))
    assert spectrum.kind == "curve"
    peak = max(zip(spectrum.xs, spectrum.ys), key=lambda pair: pair[1])
    assert 500 <= peak[0] <= 560


def test_copper_absorbs_in_the_red() -> None:
    contents = [Content("cuso4", 50.0, 0.5)]
    spectrum = uvvis(contents, metrics(contents))
    peak = max(zip(spectrum.xs, spectrum.ys), key=lambda pair: pair[1])
    assert 740 <= peak[0] <= 860


def test_uvvis_reports_phenolphthalein_band_only_when_pink() -> None:
    acid = [Content("hcl", 100.0, 0.01), Content("phenolphthalein", 1.0, 0.05)]
    base = [Content("naoh", 100.0, 0.01), Content("phenolphthalein", 1.0, 0.05)]
    acid_peaks = {round(p.x) for p in uvvis(acid, metrics(acid)).peaks}
    base_peaks = {round(p.x) for p in uvvis(base, metrics(base)).peaks}
    assert 553 in base_peaks
    assert 553 not in acid_peaks


def test_mass_spec_detects_carbon_dioxide() -> None:
    contents = [Content("hcl", 20.0, 1.0), Content("nahco3", 2.0)]
    spectrum = mass_spec(contents, metrics(contents))
    masses = {round(peak.x) for peak in spectrum.peaks}
    assert 44 in masses


def test_mass_spec_water_only_has_water_peaks() -> None:
    contents = [Content("h2o", 50.0, 55.5)]
    spectrum = mass_spec(contents, metrics(contents))
    masses = {round(peak.x) for peak in spectrum.peaks}
    assert masses.issubset({17, 18})


def test_nmr_reports_ethanol_signals() -> None:
    contents = [Content("ethanol", 20.0, 16.3)]
    spectrum = nmr(contents, metrics(contents))
    shifts = [round(peak.x, 2) for peak in spectrum.peaks]
    assert 1.17 in shifts
    assert 3.65 in shifts
    assert spectrum.x_axis == (12.0, 0.0)


def test_xrd_only_sees_crystalline_solids() -> None:
    solid = [Content("cu", 5.0)]
    dissolved = [Content("cuso4", 50.0, 0.5)]
    solid_angles = {round(p.x, 1) for p in xrd(solid, metrics(solid)).peaks}
    dissolved_angles = {round(p.x, 1) for p in xrd(dissolved, metrics(dissolved)).peaks}
    assert 43.3 in solid_angles
    assert not dissolved_angles


def test_micrograph_is_deterministic() -> None:
    contents = [Content("h2o", 50.0, 55.5), Content("cuso4", 10.0, 0.5)]
    first = micrograph(contents, metrics(contents), "optic")
    second = micrograph(contents, metrics(contents), "optic")
    assert first.grains == second.grains
    assert first.scale_label


def test_build_dispatches_every_instrument() -> None:
    contents = [Content("h2o", 50.0, 55.5)]
    m = metrics(contents)
    for name in ("uvvis", "ms", "nmr", "xrd", "optic", "sem", "stm"):
        result = build(name, contents, m)
        assert result is not None
