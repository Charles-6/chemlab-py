"""Instrument models: UV-Vis, FT-IR, 1H-NMR, EI-MS and powder XRD.

Each model reads the *equilibrium speciation* of a vessel (concentrations of
dissolved species, amounts of precipitates, headspace gases) and returns a
``Spectrum``: sampled points, labelled peaks and a caption that states the
assumptions.  Nothing here draws - the Qt dialog consumes the data.

Honesty notes that appear in the captions:

* UV-Vis/IR intensities are linear in concentration but use a 1 cm (UV) or
  thin-film (IR) path and no activity corrections;
* IR is qualitative: functional-group identification, not quantitation;
* NMR applies water suppression (otherwise 55 M H2O swamps every spectrum);
* MS is nominal-mass EI with unit resolution and no isotope pattern beyond the
  listed peaks;
* XRD only sees crystalline solids - dissolved ions are amorphous to X-rays.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .species import SPECIES
from .spectra import (
    IR_BANDS,
    MS_PEAKS,
    NMR_LINES,
    UV_BANDS,
    XRD_PEAKS,
    molecular_ion,
)

#: water suppression factor for 1H-NMR
WATER_SUPPRESSION = 0.02


@dataclass(frozen=True, slots=True)
class Peak:
    x: float
    y: float
    label: str


@dataclass(frozen=True, slots=True)
class Spectrum:
    instrument: str
    title: str
    x_label: str
    y_label: str
    kind: str                       # "line" | "bars"
    x: tuple[float, ...]
    y: tuple[float, ...]
    peaks: tuple[Peak, ...]
    caption: str
    x_range: tuple[float, float]
    y_range: tuple[float, float]

    def to_csv(self) -> str:
        lines = [f"{self.x_label},{self.y_label}"]
        for x, y in zip(self.x, self.y):
            lines.append(f"{x:.4f},{y:.6f}")
        return "\n".join(lines) + "\n"

    def to_rows(self) -> list[tuple[float, float]]:
        return list(zip(self.x, self.y))


INSTRUMENTS: tuple[tuple[str, str], ...] = (
    ("uvvis", "UV-Vis"),
    ("ftir", "FT-IR"),
    ("nmr", "1H-NMR"),
    ("ms", "EI-MS"),
    ("xrd", "XRD"),
)

INSTRUMENT_LABELS = dict(INSTRUMENTS)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _gauss(x: float, centre: float, width: float) -> float:
    return math.exp(-((x - centre) ** 2) / (2.0 * width * width))


def _lorentz(x: float, centre: float, width: float) -> float:
    return (width * width) / ((x - centre) ** 2 + width * width)


def _sample(eq) -> tuple[dict[str, float], float]:
    """(concentration map, litres) with every species above a tiny threshold."""
    litres = max(1e-9, eq.volume_ml / 1000.0)
    return eq.concentrations, litres


def _no_liquid(instrument: str, name: str) -> Spectrum:
    return Spectrum(
        instrument=instrument,
        title=name,
        x_label="",
        y_label="",
        kind="line",
        x=(),
        y=(),
        peaks=(),
        caption="No liquid sample: add solution to the selected vessel.",
        x_range=(0.0, 1.0),
        y_range=(0.0, 1.0),
    )


# ---------------------------------------------------------------------------
# UV-Vis
# ---------------------------------------------------------------------------
def uv_vis(vessel) -> Spectrum:
    if vessel.state is None or vessel.volume_ml <= 0:
        return _no_liquid("uvvis", "UV-Vis")
    eq = vessel.state.equilibrium
    concentrations = eq.concentrations

    xs = tuple(200.0 + 4.0 * i for i in range(201))
    contributions: dict[str, list[float]] = {}
    totals: list[float] = []
    for x in xs:
        absorbance = 0.015
        for species_id, c in concentrations.items():
            bands = UV_BANDS.get(species_id, ())
            if not bands or c <= 0:
                continue
            value = 0.0
            for centre, width, epsilon in bands:
                value += epsilon * c * _gauss(x, centre, width)
            absorbance += value
            contributions.setdefault(species_id, []).append(value)
        totals.append(min(4.0, absorbance))

    peaks: list[Peak] = []
    for species_id, values in contributions.items():
        best = max(values)
        if best < 0.05:
            continue
        index = values.index(best)
        species = SPECIES[species_id]
        peaks.append(Peak(xs[index], values[index], species.formula))
    peaks.sort(key=lambda peak: peak.x)

    caption = (
        "Beer-Lambert, 1 cm path, water blank subtracted, ideal solution. "
        "Absorbance is additive over the species in the equilibrium solver."
    )
    # auto-scale to the sample but keep a common floor so weak spectra are still
    # recognisable rather than a flat line at the bottom of a 0-4 axis
    top = max(0.5, min(4.0, max(totals) * 1.15)) if totals else 1.0
    top = math.ceil(top * 10.0) / 10.0
    return Spectrum(
        instrument="uvvis",
        title="UV-Vis absorption",
        x_label="Wavelength (nm)",
        y_label="Absorbance",
        kind="line",
        x=xs,
        y=tuple(totals),
        peaks=tuple(peaks),
        caption=caption,
        x_range=(200.0, 1000.0),
        y_range=(0.0, top),
    )


# ---------------------------------------------------------------------------
# FT-IR
# ---------------------------------------------------------------------------
def ftir(vessel) -> Spectrum:
    if vessel.state is None or vessel.volume_ml <= 0:
        return _no_liquid("ftir", "FT-IR")
    eq = vessel.state.equilibrium
    concentrations = eq.concentrations

    xs = tuple(4000.0 - 4.0 * i for i in range(901))   # 4000 -> 400 cm-1
    active = {
        species_id: c
        for species_id, c in concentrations.items()
        if species_id in IR_BANDS and c > 0
    }
    # saturation weighting keeps trace solutes visible without pretending to be
    # quantitative - the caption says so
    weights = {species_id: 1.0 - math.exp(-c / 0.35) for species_id, c in active.items()}

    ys: list[float] = []
    for x in xs:
        absorbance = 0.0
        for species_id, weight in weights.items():
            for centre, width, intensity in IR_BANDS[species_id]:
                absorbance += intensity * weight * _gauss(x, centre, width)
        transmittance = 10.0 ** (-min(1.6, absorbance))
        ys.append(max(0.0, min(100.0, transmittance * 100.0)))

    peaks: list[Peak] = []
    for species_id, weight in weights.items():
        for centre, width, intensity in IR_BANDS[species_id]:
            if intensity * weight < 0.18:
                continue
            peaks.append(Peak(centre, (1.0 - intensity * weight) * 100.0, SPECIES[species_id].formula))
    peaks.sort(key=lambda peak: -peak.x)

    caption = (
        "Thin-film transmission, water background subtracted, concentration-"
        "weighted: use for functional-group identification, not quantitation."
    )
    return Spectrum(
        instrument="ftir",
        title="FT-IR transmission",
        x_label="Wavenumber (cm-1)",
        y_label="Transmittance (%)",
        kind="line",
        x=xs,
        y=tuple(ys),
        peaks=tuple(peaks[:8]),
        caption=caption,
        x_range=(400.0, 4000.0),
        y_range=(0.0, 100.0),
    )


# ---------------------------------------------------------------------------
# 1H-NMR
# ---------------------------------------------------------------------------
def nmr(vessel) -> Spectrum:
    if vessel.state is None or vessel.volume_ml <= 0:
        return _no_liquid("nmr", "1H-NMR")
    eq = vessel.state.equilibrium
    amounts = eq.amounts

    entries: list[tuple[float, float, str]] = []   # shift, area, label
    for species_id, mol in amounts.items():
        lines = NMR_LINES.get(species_id)
        if not lines or mol <= 0:
            continue
        suppression = WATER_SUPPRESSION if species_id == "h2o" else 1.0
        for shift, protons, label in lines:
            area = mol * protons * suppression
            if area <= 1e-9:
                continue
            entries.append((shift, area, label))
    if not entries:
        return _no_liquid("nmr", "1H-NMR")

    largest = max(area for _shift, area, _label in entries)
    xs = tuple(12.0 - 0.02 * i for i in range(601))
    ys: list[float] = []
    for x in xs:
        signal = 0.0
        for shift, area, _label in entries:
            signal += (area / largest) * _lorentz(x, shift, 0.030)
        ys.append(signal)

    peaks: list[Peak] = []
    for shift, area, label in entries:
        peaks.append(Peak(shift, area / largest, f"{shift:.2f} {label}"))
    peaks.sort(key=lambda peak: -peak.x)

    caption = (
        "400 MHz 1H, D2O reference, water suppressed (factor 0.02), "
        "Lorentzian lines, areas proportional to protons."
    )
    return Spectrum(
        instrument="nmr",
        title="1H-NMR spectrum",
        x_label="Chemical shift (ppm)",
        y_label="Intensity",
        kind="line",
        x=xs,
        y=tuple(ys),
        peaks=tuple(peaks[:10]),
        caption=caption,
        x_range=(0.0, 12.0),
        y_range=(0.0, 1.1),
    )


# ---------------------------------------------------------------------------
# EI-MS
# ---------------------------------------------------------------------------
def mass_spec(vessel) -> Spectrum:
    if vessel.state is None or not vessel.contents:
        return _no_liquid("ms", "EI-MS")
    eq = vessel.state.equilibrium
    amounts = eq.amounts

    intensities: dict[float, float] = {}
    labels: dict[float, str] = {}
    for species_id, mol in amounts.items():
        if mol <= 1e-9:
            continue
        species = SPECIES[species_id]
        table = MS_PEAKS.get(species_id)
        if table is None:
            mass = molecular_ion(species_id, species.formula)
            if mass <= 0:
                continue
            table = ((mass, 100.0),)
        # Saturating weight: a 1 mol/L solvent and a 10 mmol/L solute must both
        # be visible; EI intensities of a mixture are not linear in liquid moles.
        weight = mol / (mol + 0.03)
        for mz, intensity in table:
            intensities[mz] = intensities.get(mz, 0.0) + intensity * weight
            labels.setdefault(mz, f"{species.formula}")

    if not intensities:
        return _no_liquid("ms", "EI-MS")
    top = max(intensities.values())
    peaks = tuple(
        Peak(mz, value / top * 100.0, labels.get(mz, ""))
        for mz, value in sorted(intensities.items())
        if value / top * 100.0 >= 0.5
    )
    caption = (
        "70 eV electron impact, nominal mass, unit resolution. Bar heights are "
        "qualitative: saturating weights so trace solutes stay visible."
    )
    return Spectrum(
        instrument="ms",
        title="EI mass spectrum",
        x_label="m/z",
        y_label="Relative intensity (%)",
        kind="bars",
        x=tuple(peak.x for peak in peaks),
        y=tuple(peak.y for peak in peaks),
        peaks=peaks,
        caption=caption,
        x_range=(0.0, max(180.0, max((peak.x for peak in peaks), default=0.0) + 20.0)),
        y_range=(0.0, 105.0),
    )


# ---------------------------------------------------------------------------
# XRD
# ---------------------------------------------------------------------------
def xrd(vessel) -> Spectrum:
    solids = {}
    if vessel.state is not None:
        for species_id, mol in vessel.state.equilibrium.solid_mol.items():
            if mol > 1e-9 and species_id in XRD_PEAKS:
                solids[species_id] = mol * SPECIES[species_id].molar_mass

    xs = tuple(10.0 + 0.1 * i for i in range(701))   # 10 -> 80 deg
    ys: list[float] = []
    for x in xs:
        counts = 0.0
        for species_id, mass in solids.items():
            for angle, intensity in XRD_PEAKS[species_id]:
                counts += intensity * _gauss(x, angle, 0.16) * (0.4 + min(1.0, mass / 0.2))
        ys.append(counts)
    top = max(ys) if ys else 0.0
    if top > 0:
        ys = [value / top * 100.0 for value in ys]

    peaks: list[Peak] = []
    for species_id in solids:
        for angle, intensity in XRD_PEAKS[species_id]:
            peaks.append(Peak(angle, intensity, SPECIES[species_id].formula))
    peaks.sort(key=lambda peak: peak.x)

    if not solids:
        caption = "No crystalline phase: dissolved ions and liquids are amorphous to X-rays."
    else:
        caption = (
            "Cu K-alpha (1.5406 A), 10-80 deg 2 theta. Only crystalline solids "
            "diffract; peak positions identify the phase."
        )
    return Spectrum(
        instrument="xrd",
        title="Powder X-ray diffraction",
        x_label="2 theta (degrees)",
        y_label="Intensity (norm.)",
        kind="line",
        x=xs,
        y=tuple(ys),
        peaks=tuple(peaks[:14]),
        caption=caption,
        x_range=(10.0, 80.0),
        y_range=(0.0, 105.0),
    )


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------
BUILDERS = {
    "uvvis": uv_vis,
    "ftir": ftir,
    "nmr": nmr,
    "ms": mass_spec,
    "xrd": xrd,
}


def build(instrument_id: str, vessel) -> Spectrum:
    builder = BUILDERS.get(instrument_id, uv_vis)
    return builder(vessel)


def sample_summary(vessel) -> str:
    if vessel is None or vessel.state is None:
        return "No sample"
    state = vessel.state
    volume = f"{state.volume_ml:.1f} mL"
    return f"{vessel.label}   {volume}   pH {state.ph_label}   {state.temp_c:.1f} C"
