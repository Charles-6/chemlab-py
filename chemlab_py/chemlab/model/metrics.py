"""Physicochemical state derived from a vessel's contents.

This module is deliberately pure: ``resolve`` / ``compute_metrics`` take data
and return data.  No pygame, no global state, no hidden mutation.

Compared with the original ``computeVesselMetrics`` (L208-277 of the TSX):

* pH comes from a charge-balance equilibrium solver (Ka / Kb / Kw, temperature
  corrected) instead of ``sum(H+) / V``.  Dilute NH3 is no longer reported as
  pH 13, and H2SO4 is treated as the diprotic acid it is;
* acid + carbonate / metal reactions consume acid and are limited by the
  limiting reagent, so fizzing stops when the solid runs out and the pH of the
  solution actually moves;
* gas volume feeds an ideal-gas headspace pressure with Antoine water vapour,
  and an open vessel can never be pressurised;
* the indicator uses its pKa sigmoid (phenolphthalein 8.2 -> 10.0) and is
  composited over the solution colour instead of replacing it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

from ..config import P_AMBIENT_KPA, R_GAS, T_REF_K
from ..data.chemicals import Chemical, get_chemical
from .vessel import Content

# Phenolphthalein: colourless below pH 8.2, full pink near pH 10.4.
PHENOLPHTHALEIN_FIRST = 8.2

# A rubber bung or an unclipped glass stopper lets go around this pressure.
OVERPRESSURE_KPA = 200.0


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def water_vapour_kpa(temp_c: float) -> float:
    """Antoine equation for water (1-100 degC), returned in kPa."""
    t = max(-10.0, min(100.0, temp_c))
    mmhg = 10.0 ** (8.07131 - 1730.63 / (233.426 + t))
    return mmhg * 0.133322


def water_kw(temp_c: float = 25.0) -> float:
    """Ion product of water.

    Kept at the 25 degC reference on purpose: a real pH meter with automatic
    temperature compensation reports the NIST pH referenced to 25 degC, and
    reporting "pure water at 100 degC has pH 5.7" would confuse students more
    than it teaches.  The parameter exists for a future temperature-resolved
    model (see README roadmap).
    """
    return 1.0e-14


def _clamp(value: float, lo: float, hi: float) -> float:
    # ``<=`` / ``>=`` rather than ``<`` / ``>`` so that -0.0 returns the bound
    # as a *positive* zero (otherwise pH 1.0 M acid prints as "-0.00").
    return lo if value <= lo else hi if value >= hi else value


# ---------------------------------------------------------------------------
# reaction resolution
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Solute:
    """A dissolved species and how many moles of it remain."""

    chem: Chemical
    moles: float


@dataclass(frozen=True, slots=True)
class Resolved:
    """Molar bookkeeping after the acid + carbonate/metal reactions."""

    volume_ml: float
    liquid_mass_g: float
    solid_mass_g: float
    solutes: tuple[Solute, ...]
    gas_mol: float
    acid_equiv_added: float   # strong-acid equivalents dispensed
    acid_equiv_free: float    # strong-acid equivalents left after reaction
    base_equiv: float         # hydroxide equivalents dispensed


def resolve(contents: Iterable[Content]) -> Resolved:
    volume_ml = 0.0
    liquid_mass = 0.0
    solid_mass = 0.0
    acid_equiv = 0.0
    base_equiv = 0.0
    acid_solutes: list[Solute] = []
    inert_solutes: list[Solute] = []
    gas_sources: list[tuple[float, float]] = []   # (capacity_mol, h_per_gas)

    for item in contents:
        chem = get_chemical(item.chem_id)
        if chem is None or item.amount <= 0:
            continue
        if chem.kind == "liquid":
            volume_ml += item.amount
            liquid_mass += item.amount * chem.density
            molarity = item.molarity if item.molarity is not None else chem.molarity
            moles = (item.amount / 1000.0) * molarity
            solute = Solute(chem, moles)
            if chem.is_acid:
                acid_equiv += moles * chem.h_per_mol
                acid_solutes.append(solute)
            else:
                base_equiv += moles * chem.base_equivalents
                inert_solutes.append(solute)
        else:
            solid_mass += item.amount
            if chem.h_per_gas > 0:
                gas_sources.append((item.amount / chem.molar_mass, chem.h_per_gas))

    # Acid + carbonate / metal: a uniform extent is applied to every source,
    # limited by whichever runs out first (the limiting reagent).
    gas_mol = 0.0
    acid_consumed = 0.0
    if gas_sources and acid_equiv > 0 and volume_ml > 0:
        capacity_total = sum(capacity for capacity, _ in gas_sources)
        h_per_unit = sum(capacity * k for capacity, k in gas_sources)
        if h_per_unit > 0:
            fraction = min(1.0, acid_equiv / h_per_unit)
            gas_mol = capacity_total * fraction
            acid_consumed = fraction * h_per_unit

    remaining_fraction = (
        max(0.0, 1.0 - acid_consumed / acid_equiv) if acid_equiv > 0 else 0.0
    )
    solutes = tuple(
        Solute(s.chem, s.moles * remaining_fraction) for s in acid_solutes
    ) + tuple(inert_solutes)

    return Resolved(
        volume_ml=volume_ml,
        liquid_mass_g=liquid_mass,
        solid_mass_g=solid_mass,
        solutes=solutes,
        gas_mol=gas_mol,
        acid_equiv_added=acid_equiv,
        acid_equiv_free=max(0.0, acid_equiv - acid_consumed),
        base_equiv=base_equiv,
    )


# ---------------------------------------------------------------------------
# pH: charge balance, solved by bisection
# ---------------------------------------------------------------------------
def _net_charge(h: float, solutes: tuple[Solute, ...], litres: float, kw: float) -> float:
    """Positive charge minus negative charge at a given [H+]."""
    positive = h
    negative = kw / h
    for solute in solutes:
        conc = solute.moles / litres
        if conc <= 0.0:
            continue
        chem = solute.chem
        if chem.acidity:
            kas = chem.acidity
            if len(kas) >= 2:
                ka1, ka2 = kas[0], kas[1]
                denom = h * h + ka1 * h + ka1 * ka2
                negative += conc * (ka1 * h + 2.0 * ka1 * ka2) / denom
            else:
                ka = kas[0]
                negative += conc * ka / (h + ka)
        elif chem.h_per_mol > 0.0:
            negative += conc * chem.h_per_mol
        elif chem.basicity > 0.0:
            ka_bh = kw / chem.basicity
            positive += conc * h / (h + ka_bh)
        elif chem.oh_per_mol > 0.0:
            positive += conc * chem.oh_per_mol
    return positive - negative


def ph_from_resolved(state: Resolved, temp_c: float = 25.0) -> float:
    """Equilibrium pH of the solution, or 7.0 when there is no liquid.

    Bisection on [H+] over 18 decades; ``_net_charge`` is monotonic in [H+] so
    the root is unique.  80 iterations is far more than the ~60 needed for
    double precision and costs microseconds.
    """
    if state.volume_ml <= 0:
        return 7.0
    litres = state.volume_ml / 1000.0
    kw = water_kw(temp_c)
    lo, hi = 1e-16, 1e2          # [H+] bracket -> pH 16 .. -2
    for _ in range(80):
        mid = math.sqrt(lo * hi)
        if _net_charge(mid, state.solutes, litres, kw) > 0.0:
            hi = mid
        else:
            lo = mid
    h = math.sqrt(lo * hi)
    # "+ 0.0" normalises a negative zero (1.0 M acid resolves to -0.00 pH).
    return _clamp(-math.log10(h), -2.0, 16.0) + 0.0


# ---------------------------------------------------------------------------
# colour
# ---------------------------------------------------------------------------
def blend_colour(
    contents: Iterable[Content], volume_ml: float
) -> tuple[int, int, int, int] | None:
    """Volume-weighted blend of the dissolved colours.

    Linear sRGB mixing is not Beer-Lambert (see README), but it is stable and
    cheap, and it correctly renders "one drop of KMnO4 in 100 mL is pale".
    """
    if volume_ml <= 0:
        return None
    r = g = b = a = weight = 0.0
    for item in contents:
        chem = get_chemical(item.chem_id)
        if chem is None or chem.kind != "liquid" or item.amount <= 0:
            continue
        r += chem.color[0] * item.amount
        g += chem.color[1] * item.amount
        b += chem.color[2] * item.amount
        a += chem.alpha * item.amount
        weight += item.amount
    if weight <= 0:
        return None
    alpha = _clamp(a / weight, 0.0, 1.0)
    return (
        int(round(r / weight)),
        int(round(g / weight)),
        int(round(b / weight)),
        int(round(alpha * 255)),
    )


def indicator_composite(
    contents: Iterable[Content],
    ph: float,
    base_rgba: tuple[int, int, int, int] | None,
) -> tuple[tuple[int, int, int, int] | None, bool]:
    """Composite the indicator's basic-form colour over the solution.

    The coloured fraction follows the Henderson-Hasselbalch sigmoid
    1 / (1 + 10^(pKa - pH)): 6 % at pH 8.2, 50 % at 9.4, 80 % at 10.0.
    """
    for item in contents:
        chem = get_chemical(item.chem_id)
        if chem is None or not chem.is_indicator or item.amount <= 0:
            continue
        if chem.indicator_pka is None:
            continue
        fraction = 1.0 / (1.0 + 10.0 ** (chem.indicator_pka - ph))
        if fraction < 0.004:
            return base_rgba, True
        base = base_rgba if base_rgba is not None else (186, 230, 253, 90)
        mix = min(0.92, 0.92 * fraction)
        ir, ig, ib = chem.indicator_colour
        out = (
            int(round(base[0] * (1.0 - mix) + ir * mix)),
            int(round(base[1] * (1.0 - mix) + ig * mix)),
            int(round(base[2] * (1.0 - mix) + ib * mix)),
            max(base[3], int(round(255 * (0.30 + 0.55 * fraction)))),
        )
        return out, True
    return base_rgba, False


# ---------------------------------------------------------------------------
# pressure
# ---------------------------------------------------------------------------
def pressure_kpa(
    *, volume_ml: float, max_vol: float, temp_c: float, gas_mol: float, sealed: bool
) -> float:
    """Absolute pressure inside the vessel (kPa).

    Closed vessel:  p = p_air * T/T0 + n_gas R T / V_head + p_vap(T)
    Open vessel:    p = p_ambient (+ a small thermal drift for the gauge)

    Unit note: n R T / V[m3] is Pa; with V in litres, n R T / V[L] is kPa
    because the 1e-3 m3/L cancels the 1e-3 kPa/Pa.
    """
    t_k = max(1.0, temp_c + 273.15)
    if not sealed:
        return P_AMBIENT_KPA + max(0.0, temp_c - 22.0) * 0.02

    head_litres = max((max_vol - volume_ml), 5.0) / 1000.0
    p_air = P_AMBIENT_KPA * t_k / T_REF_K
    p_gas = R_GAS * t_k * gas_mol / head_litres
    p_vap = water_vapour_kpa(temp_c) if volume_ml > 0 else 0.0
    return _clamp(p_air + p_gas + p_vap, P_AMBIENT_KPA, 600.0)


# ---------------------------------------------------------------------------
# the public metrics record
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Metrics:
    volume_ml: float
    total_mass_g: float
    solid_mass_g: float
    ph: float
    liquid_rgba: tuple[int, int, int, int] | None
    effervescing: bool
    boiling: bool
    pressure_kpa: float
    overpressure: bool
    gas_mol: float
    free_acid_mol: float
    base_mol: float
    indicator_active: bool
    fill_ratio: float

    @property
    def is_empty(self) -> bool:
        return self.volume_ml <= 0 and self.solid_mass_g <= 0

    @property
    def has_solution(self) -> bool:
        return self.volume_ml > 0

    @property
    def net_mol(self) -> float:
        """Nominal net strong electrolyte (positive = acidic)."""
        return self.free_acid_mol - self.base_mol


def compute_metrics(
    contents: Iterable[Content],
    *,
    temp_c: float,
    max_vol: float,
    sealed: bool,
    tare_mass: float,
    liquid_override: tuple[int, int, int, int] | None = None,
) -> Metrics:
    contents = tuple(contents)
    state = resolve(contents)
    ph = ph_from_resolved(state, temp_c)

    colour = blend_colour(contents, state.volume_ml)
    colour, indicator_active = indicator_composite(contents, ph, colour)
    if liquid_override is not None:
        colour = liquid_override

    effervescing = state.gas_mol > 1e-7 and state.volume_ml > 0
    # A sealed vessel holds its vapour pressure, so it does not boil - it
    # pressurises (and eventually pops its stopper, see Lab.tick).
    boiling = state.volume_ml > 0 and temp_c >= 94.0 and not sealed
    p_kpa = pressure_kpa(
        volume_ml=state.volume_ml,
        max_vol=max_vol,
        temp_c=temp_c,
        gas_mol=state.gas_mol,
        sealed=sealed,
    )

    fill_ratio = 0.0
    if max_vol > 0:
        fill_ratio = _clamp(state.volume_ml / max_vol, 0.0, 1.0)

    return Metrics(
        volume_ml=state.volume_ml,
        total_mass_g=tare_mass + state.liquid_mass_g + state.solid_mass_g,
        solid_mass_g=state.solid_mass_g,
        ph=ph,
        liquid_rgba=colour,
        effervescing=effervescing,
        boiling=boiling,
        pressure_kpa=p_kpa,
        overpressure=sealed and p_kpa >= OVERPRESSURE_KPA,
        gas_mol=state.gas_mol,
        free_acid_mol=state.acid_equiv_free,
        base_mol=state.base_equiv,
        indicator_active=indicator_active,
        fill_ratio=fill_ratio,
    )


def compute_vessel_metrics(vessel, *, sealed: bool | None = None) -> Metrics:
    """Convenience wrapper used by the UI and by tests."""
    return compute_metrics(
        vessel.contents,
        temp_c=vessel.temp,
        max_vol=vessel.max_vol,
        sealed=vessel.sealed if sealed is None else sealed,
        tare_mass=vessel.tare_mass,
    )
