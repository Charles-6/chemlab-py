"""Chemistry facade: turn a vessel's inventory into a displayable state.

``reconcile`` is the single entry point the UI and the simulation call.  It
advances the kinetic rules, re-solves the equilibrium and caches a
``VesselState`` on the vessel.  Everything is deterministic for a given
``(contents, volume, temperature, dt)``.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import reactions
from .equilibrium import Equilibrium, solve
from .species import SPECIES, Phase

R_GAS = 8.314462618
P_AMBIENT = 101.325
T_REF_K = 295.15
OVERPRESSURE_KPA = 180.0
BOILING_C = 99.0

#: faint blue tint that makes an aqueous column readable on a light bench
WATER_TINT = (168, 212, 240)
WATER_TINT_ALPHA = 0.42


def water_vapour_kpa(temp_c: float) -> float:
    """Antoine equation for water, 1-100 degC."""
    t = max(-10.0, min(100.0, temp_c))
    mmhg = 10.0 ** (8.07131 - 1730.63 / (233.426 + t))
    return mmhg * 0.133322


def headspace_ml(volume_ml: float, max_volume_ml: float) -> float:
    return max(5.0, max_volume_ml - volume_ml)


@dataclass(frozen=True, slots=True)
class VesselState:
    volume_ml: float
    mass_g: float
    temp_c: float
    ph: float
    pressure_kpa: float
    gas_mol: float
    solid_mass_g: float
    colour: tuple[int, int, int]
    opacity: float
    effervescing: bool
    boiling: bool
    overpressure: bool
    fill_ratio: float
    ionic_strength: float
    notes: tuple[str, ...]
    equilibrium: Equilibrium

    @property
    def has_liquid(self) -> bool:
        return self.volume_ml > 0

    @property
    def ph_label(self) -> str:
        return f"{self.ph:.2f}" if self.has_liquid else "n/a"


# ---------------------------------------------------------------------------
# colour
# ---------------------------------------------------------------------------
def colour_of(equilibrium: Equilibrium, *, has_liquid: bool) -> tuple[tuple[int, int, int], float]:
    """Beer-Lambert style blend of every coloured solute.

    Absorbance A = eps * c (1 cm path).  Each solute contributes opacity
    ``1 - 10^-A`` and the colours composite in sequence, so diluting a dye
    fades it instead of averaging it towards grey.
    """
    if not has_liquid:
        return (WATER_TINT), 0.0

    colour = WATER_TINT
    alpha = WATER_TINT_ALPHA
    for species_id, c in equilibrium.concentrations.items():
        species = SPECIES[species_id]
        if species.color is None or species.epsilon <= 0 or c <= 0:
            continue
        absorbance = species.epsilon * c
        weight = 1.0 - 10.0 ** (-min(absorbance, 6.0))
        if weight <= 1e-4:
            continue
        r, g, b = species.color
        colour = (
            int(colour[0] + (r - colour[0]) * weight),
            int(colour[1] + (g - colour[1]) * weight),
            int(colour[2] + (b - colour[2]) * weight),
        )
        alpha = alpha + (1.0 - alpha) * weight * 0.92
    return colour, min(0.97, alpha)


# ---------------------------------------------------------------------------
# pressure
# ---------------------------------------------------------------------------
def pressure_kpa(gas_mol: float, volume_ml: float, max_volume_ml: float, temp_c: float, sealed: bool) -> float:
    if not sealed:
        return P_AMBIENT
    t_k = max(1.0, temp_c + 273.15)
    head_l = headspace_ml(volume_ml, max_volume_ml) / 1000.0
    p_air = P_AMBIENT * t_k / T_REF_K
    p_gas = R_GAS * t_k * gas_mol / head_l
    p_vap = water_vapour_kpa(temp_c) if volume_ml > 0 else 0.0
    return max(P_AMBIENT, min(800.0, p_air + p_gas + p_vap))


# ---------------------------------------------------------------------------
# reconcile
# ---------------------------------------------------------------------------
def reconcile(vessel, dt: float = 0.0) -> VesselState:
    """Bring a vessel to equilibrium, optionally advancing kinetics by ``dt``.

    Writes the equilibrium speciation back into ``vessel.contents`` and caches
    the resulting state.  Does not bump ``vessel.revision`` (views read the
    cache; mutations bump it explicitly).
    """
    grind = 2.5 if getattr(vessel, "ground", False) else 1.0
    report = reactions.ReactionReport()

    if dt > 0 and vessel.volume_ml > 0 and vessel.contents:
        previous = vessel.state
        if previous is not None:
            ph = previous.ph
            capacity = previous.equilibrium.proton_capacity_mol
        else:
            eq = solve(vessel.contents, vessel.volume_ml, vessel.temp_c)
            ph = eq.ph
            capacity = eq.proton_capacity_mol
        report = reactions.apply(
            vessel.contents, vessel.volume_ml, ph, capacity, dt, grind
        )

    equilibrium = solve(vessel.contents, vessel.volume_ml, vessel.temp_c)

    # write the equilibrium speciation back, keeping only meaningful amounts
    vessel.contents = {
        species_id: mol
        for species_id, mol in equilibrium.amounts.items()
        if mol > 1e-12
    }

    gas_mol = sum(
        mol for species_id, mol in vessel.contents.items()
        if SPECIES[species_id].phase is Phase.GAS
    )
    solid_mass = sum(
        mol * SPECIES[species_id].molar_mass
        for species_id, mol in vessel.contents.items()
        if SPECIES[species_id].phase is Phase.SOLID
    )
    colour, opacity = colour_of(equilibrium, has_liquid=vessel.volume_ml > 0)
    pressure = pressure_kpa(
        gas_mol, vessel.volume_ml, vessel.max_volume_ml, vessel.temp_c, vessel.sealed
    )
    fill = 0.0
    if vessel.max_volume_ml > 0:
        fill = min(1.0, vessel.volume_ml / vessel.max_volume_ml)

    effervescing = report.gas_rate_mol_s > 1e-7 and vessel.volume_ml > 0
    boiling = vessel.volume_ml > 0 and vessel.temp_c >= BOILING_C and not vessel.sealed

    notes = list(equilibrium.notes)
    if gas_mol > 0:
        notes.append("gas phase: ideal gas, no CO2 re-dissolution after venting")

    state = VesselState(
        volume_ml=vessel.volume_ml,
        mass_g=vessel.mass_g,
        temp_c=vessel.temp_c,
        ph=equilibrium.ph,
        pressure_kpa=pressure,
        gas_mol=gas_mol,
        solid_mass_g=solid_mass,
        colour=colour,
        opacity=opacity,
        effervescing=effervescing,
        boiling=boiling,
        overpressure=vessel.sealed and pressure >= OVERPRESSURE_KPA,
        fill_ratio=fill,
        ionic_strength=equilibrium.ionic_strength,
        notes=tuple(notes),
        equilibrium=equilibrium,
    )
    vessel.state = state
    vessel.last_events = report.events
    return state


def state_of(vessel) -> VesselState:
    """Return the cached state, reconciling once if needed."""
    if vessel.state is None:
        return reconcile(vessel)
    return vessel.state
