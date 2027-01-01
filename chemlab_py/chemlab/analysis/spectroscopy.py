"""Analytical instrument simulations.

Each instrument turns the current vessel contents into a ``Spectrum`` (data the
view can plot) or a ``Micrograph`` (particles the view can draw).  Keeping the
data generation separate from the drawing means the physics can be tested and
the plot style can change without touching the science.
"""

from __future__ import annotations

import math
import zlib
from dataclasses import dataclass
from typing import Iterable, Literal

from ..model.metrics import Metrics

Kind = Literal["curve", "bars", "micrograph"]


@dataclass(frozen=True, slots=True)
class Peak:
    x: float
    height: float
    label: str


@dataclass(frozen=True, slots=True)
class Spectrum:
    kind: Kind
    xs: tuple[float, ...]
    ys: tuple[float, ...]
    x_label: str
    x_axis: tuple[float, float]
    y_label: str
    peaks: tuple[Peak, ...] = ()
    caption: str = ""


@dataclass(frozen=True, slots=True)
class Grain:
    x: float          # 0..1 in the frame
    y: float
    radius: float     # 0..1 relative to frame height
    sides: int
    rgb: tuple[int, int, int]
    alpha: int


@dataclass(frozen=True, slots=True)
class Micrograph:
    grains: tuple[Grain, ...]
    scale_label: str
    caption: str


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _present(contents: Iterable, *chem_ids: str) -> bool:
    ids = set(chem_ids)
    for item in contents:
        if item.chem_id in ids and item.amount > 0:
            return True
    return False


def _amount(contents: Iterable, chem_id: str) -> float:
    for item in contents:
        if item.chem_id == chem_id:
            return item.amount
    return 0.0


def _gauss(x: float, centre: float, sigma: float) -> float:
    return math.exp(-((x - centre) ** 2) / (2.0 * sigma ** 2))


def _lorentz(x: float, centre: float, width: float) -> float:
    return (width ** 2) / ((x - centre) ** 2 + width ** 2)


def _normalise(values: list[float]) -> tuple[float, ...]:
    top = max(values) if values else 1.0
    if top <= 0:
        return tuple(0.0 for _ in values)
    return tuple(min(1.0, v / top) for v in values)


def _seed_for(contents: Iterable) -> int:
    key = "|".join(sorted(f"{c.chem_id}:{c.amount:.2f}" for c in contents))
    return zlib.crc32(key.encode("utf-8")) & 0xFFFFFFFF


# ---------------------------------------------------------------------------
# UV-Vis
# ---------------------------------------------------------------------------
def uvvis(contents, metrics: Metrics) -> Spectrum:
    """Absorbance spectrum, 200-1000 nm, Beer-Lambert style chromophore bands."""
    bands: list[tuple[float, float, float]] = []  # centre, sigma, amplitude

    if _present(contents, "kmno4"):
        scale = min(1.0, _amount(contents, "kmno4") / 25.0 + 0.35)
        bands.append((525.0, 42.0, 0.92 * scale))
        bands.append((310.0, 26.0, 0.35 * scale))
    if _present(contents, "cuso4"):
        scale = min(1.0, _amount(contents, "cuso4") / 25.0 + 0.30)
        bands.append((800.0, 78.0, 0.72 * scale))
    if _present(contents, "fecl3"):
        bands.append((340.0, 48.0, 0.66))
        bands.append((470.0, 60.0, 0.20))
    if _present(contents, "phenolphthalein") and metrics.ph >= 8.2:
        bands.append((553.0, 24.0, 0.85))
    if _present(contents, "agno3"):
        bands.append((250.0, 18.0, 0.18))

    xs = tuple(200.0 + 5.0 * i for i in range(161))  # 200..1000 nm
    ys: list[float] = []
    for x in xs:
        a = 0.02 + 0.006 * math.sin(x * 0.05)
        for centre, sigma, amp in bands:
            a += amp * _gauss(x, centre, sigma)
        ys.append(a)

    peaks = tuple(
        Peak(centre, min(1.0, amp), f"{centre:.0f} nm")
        for centre, _sigma, amp in bands
    )
    return Spectrum(
        kind="curve",
        xs=xs,
        ys=_normalise(ys),
        x_label="Wavelength (nm)",
        x_axis=(200.0, 1000.0),
        y_label="Absorbance",
        peaks=peaks,
        caption="UV-Vis absorption, 1 cm path length, solvent blank subtracted.",
    )


# ---------------------------------------------------------------------------
# NMR
# ---------------------------------------------------------------------------
def nmr(contents, metrics: Metrics) -> Spectrum:
    """400 MHz 1H-NMR: Lorentzian lines on a 12 -> 0 ppm axis."""
    lines: list[tuple[float, float, str]] = []  # shift, relative area, label

    if metrics.volume_ml > 0:
        lines.append((4.70, 1.0, "HDO (residual)"))
    if _present(contents, "ethanol"):
        lines.append((1.17, 3.0, "CH3 triplet"))
        lines.append((3.65, 2.0, "CH2 quartet"))
        lines.append((2.60, 0.6, "OH (br)"))
    if _present(contents, "phenolphthalein"):
        for shift, label in ((7.85, "Ar-H"), (7.55, "Ar-H"), (7.30, "Ar-H"), (7.05, "Ar-H")):
            lines.append((shift, 1.0, label))
    if _present(contents, "h2so4"):
        lines.append((11.40, 0.8, "RSO3H (br)"))

    xs = tuple(12.0 - 0.02 * i for i in range(601))  # 12 -> 0 ppm
    ys: list[float] = []
    for x in xs:
        signal = 0.0
        for shift, area, _label in lines:
            signal += area * _lorentz(x, shift, 0.035)
        ys.append(signal)

    peaks = tuple(
        Peak(shift, 1.0, label) for shift, _area, label in sorted(lines, reverse=True)
    )
    return Spectrum(
        kind="curve",
        xs=xs,
        ys=_normalise(ys),
        x_label="Chemical shift (ppm)",
        x_axis=(12.0, 0.0),
        y_label="Intensity",
        peaks=peaks,
        caption="1H-NMR, 400 MHz, D2O/H2O, chemical shifts referenced to TMS.",
    )


# ---------------------------------------------------------------------------
# XRD
# ---------------------------------------------------------------------------
def xrd(contents, metrics: Metrics) -> Spectrum:
    """Powder diffraction, Cu Ka radiation, 10-80 deg 2theta."""
    reflections: list[tuple[float, float, str]] = []  # 2theta, intensity, phase

    if _present(contents, "cu"):
        reflections += [
            (43.3, 1.00, "Cu (111)"),
            (50.4, 0.52, "Cu (200)"),
            (74.1, 0.28, "Cu (220)"),
        ]
    if _present(contents, "zn"):
        reflections += [
            (36.3, 0.86, "Zn (002)"),
            (43.0, 0.62, "Zn (101)"),
            (54.3, 0.40, "Zn (102)"),
        ]
    if _present(contents, "caco3"):
        reflections += [
            (29.4, 0.95, "CaCO3 (104)"),
            (39.4, 0.34, "CaCO3 (113)"),
            (48.5, 0.26, "CaCO3 (116)"),
        ]
    if _present(contents, "mno2"):
        reflections += [(28.7, 0.60, "MnO2 (110)"), (37.3, 0.42, "MnO2 (101)")]
    if _present(contents, "agno3"):
        reflections += [(29.9, 0.70, "AgNO3 (111)"), (33.4, 0.30, "AgNO3 (200)")]

    xs = tuple(10.0 + 0.2 * i for i in range(351))
    ys = [0.02 + 0.008 * math.sin(x * 1.7) for x in xs]
    for x_index, x in enumerate(xs):
        for angle, intensity, _phase in reflections:
            ys[x_index] += intensity * _gauss(x, angle, 0.16)

    peaks = tuple(Peak(angle, intensity, phase) for angle, intensity, phase in reflections)
    caption = (
        "Powder XRD, Cu K-alpha (1.5406 A), crystalline phases only "
        "(dissolved ions are amorphous to X-rays)."
    )
    return Spectrum(
        kind="curve",
        xs=xs,
        ys=_normalise(ys),
        x_label="2 theta (degrees)",
        x_axis=(10.0, 80.0),
        y_label="Counts (norm.)",
        peaks=peaks,
        caption=caption,
    )


# ---------------------------------------------------------------------------
# Mass spectrometry
# ---------------------------------------------------------------------------
def mass_spec(contents, metrics: Metrics) -> Spectrum:
    """Nominal-mass bar spectrum of the dominant ion fragments."""
    peaks: list[Peak] = []

    def add(mz: float, intensity: float, label: str) -> None:
        if intensity <= 0.03:
            return
        peaks.append(Peak(mz, min(1.0, intensity), label))

    water = 0.95 if metrics.volume_ml > 0 else 0.10
    add(18.0, water, "18 H2O+")
    add(17.0, water * 0.22, "17 OH+")

    if _present(contents, "nahco3", "caco3"):
        add(44.0, 0.78, "44 CO2+")
    if _present(contents, "ethanol"):
        add(46.0, 0.84, "46 C2H5OH+")
        add(31.0, 0.40, "31 CH2OH+")
    if _present(contents, "cuso4", "cu"):
        add(63.0, 0.68, "63 Cu+")
        add(65.0, 0.31, "65 Cu+")
    if _present(contents, "h2so4"):
        add(98.0, 0.72, "98 H2SO4+")
    if _present(contents, "kmno4"):
        add(158.0, 0.55, "158 KMnO4+")
    if _present(contents, "agno3"):
        add(107.0, 0.60, "107 Ag+")
        add(109.0, 0.56, "109 Ag+")

    peaks.sort(key=lambda p: p.x)
    return Spectrum(
        kind="bars",
        xs=tuple(p.x for p in peaks),
        ys=tuple(p.height for p in peaks),
        x_label="m/z",
        x_axis=(0.0, max(180.0, max((p.x for p in peaks), default=0.0) + 20.0)),
        y_label="Rel. abundance",
        peaks=tuple(peaks),
        caption="EI-MS, 70 eV, nominal mass (unit resolution).",
    )


# ---------------------------------------------------------------------------
# Micrographs (optical / SEM / STM)
# ---------------------------------------------------------------------------
def micrograph(contents, metrics: Metrics, mode: str) -> Micrograph:
    """Deterministic pseudo-image of the sample surface."""
    seed = _seed_for(contents) ^ zlib.crc32(mode.encode())
    rng = _Rng(seed)

    colour = metrics.liquid_rgba or (56, 189, 248, 140)
    base_rgb = colour[:3]

    grains: list[Grain] = []
    if mode == "stm":
        # Close-packed atomic lattice: 7 rows, offset every other row.
        for row in range(7):
            for col in range(13):
                grains.append(
                    Grain(
                        x=0.09 + col * 0.065 + (row % 2) * 0.0325,
                        y=0.12 + row * 0.125,
                        radius=0.028,
                        sides=12,
                        rgb=(251, 191, 36),
                        alpha=185,
                    )
                )
        scale = "Scale: 2.0 nm"
        caption = "STM constant-current topograph of a close-packed surface lattice."
    else:
        solid = metrics.solid_mass_g > 0
        for _ in range(26 if mode == "sem" else 20):
            radius = 0.035 + rng.random() * 0.075
            rgb = base_rgb
            alpha = 150
            sides = 3 + int(rng.random() * 4)
            if mode == "sem":
                rgb = (203, 213, 225)
                alpha = 90 + int(rng.random() * 110)
            elif solid:
                rgb = base_rgb
                alpha = 190
            grains.append(
                Grain(
                    x=0.06 + rng.random() * 0.88,
                    y=0.10 + rng.random() * 0.80,
                    radius=radius,
                    sides=sides,
                    rgb=rgb,
                    alpha=alpha,
                )
            )
        scale = "Scale: 500 nm (25k x)" if mode == "sem" else "Scale: 50 um (400 x)"
        caption = (
            "SEM, secondary electrons, 15 kV - surface morphology."
            if mode == "sem"
            else "Optical bright field, 400x - particle size and habit."
        )

    return Micrograph(grains=tuple(grains), scale_label=scale, caption=caption)


class _Rng:
    """Tiny deterministic LCG so the same sample always looks the same."""

    __slots__ = ("_state",)

    def __init__(self, seed: int) -> None:
        self._state = seed or 1

    def random(self) -> float:
        self._state = (1103515245 * self._state + 12345) & 0x7FFFFFFF
        return self._state / 0x7FFFFFFF


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Instrument:
    id: str
    label: str
    short: str


INSTRUMENTS: tuple[Instrument, ...] = (
    Instrument("uvvis", "UV-Vis / FT-IR", "UV"),
    Instrument("ms", "Mass Spec (MS)", "MS"),
    Instrument("nmr", "400 MHz 1H-NMR", "NMR"),
    Instrument("xrd", "X-Ray Diffraction", "XRD"),
    Instrument("optic", "Optical Microscope", "OPT"),
    Instrument("sem", "Electron Beam (SEM)", "SEM"),
    Instrument("stm", "Atomic STM", "STM"),
)

INSTRUMENT_BY_ID = {i.id: i for i in INSTRUMENTS}


def build(instrument_id: str, contents, metrics: Metrics) -> Spectrum | Micrograph:
    if instrument_id == "uvvis":
        return uvvis(contents, metrics)
    if instrument_id == "ms":
        return mass_spec(contents, metrics)
    if instrument_id == "nmr":
        return nmr(contents, metrics)
    if instrument_id == "xrd":
        return xrd(contents, metrics)
    if instrument_id in ("optic", "sem", "stm"):
        return micrograph(contents, metrics, instrument_id)
    return uvvis(contents, metrics)
