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
from .phenomena import Phenomena, build_phenomena
from .species import SPECIES, Phase

R_GAS = 8.314462618
P_AMBIENT = 101.325
T_REF_K = 295.15
OVERPRESSURE_KPA = 180.0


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
    overpressure: bool
    fill_ratio: float
    ionic_strength: float
    notes: tuple[str, ...]
    equilibrium: Equilibrium
    phenomena: Phenomena

    @property
    def has_liquid(self) -> bool:
        return self.volume_ml > 0

    # Compatibility accessors for older callers/tests.  Visual code should
    # consume ``state.phenomena`` directly; the raw fields remain for scripts.
    @property
    def solid_mass_g(self) -> float:
        return self.phenomena.sediment_mass_g

    @property
    def colour(self) -> tuple[int, int, int]:
        return self.phenomena.colour

    @property
    def opacity(self) -> float:
        return self.phenomena.opacity

    @property
    def effervescing(self) -> bool:
        return self.phenomena.bubbles.active and not self.phenomena.boiling

    @property
    def boiling(self) -> bool:
        return self.phenomena.boiling

    @property
    def reaction_intensity(self):
        return self.phenomena.reaction_intensity

    @property
    def ph_label(self) -> str:
        return f"{self.ph:.2f}" if self.has_liquid else "n/a"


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
def reconcile(vessel, dt: float = 0.0, *, atmosphere: str = "air") -> VesselState:
    """Bring a vessel to equilibrium, optionally advancing kinetics by ``dt``.

    Writes the equilibrium speciation back into ``vessel.contents`` and caches
    the resulting state.  Does not bump ``vessel.revision`` (views read the
    cache; mutations bump it explicitly).
    """
    grind = 2.5 if getattr(vessel, "ground", False) else 1.0
    report = reactions.ReactionReport()

    if dt > 0 and vessel.contents:
        previous = vessel.state
        if previous is not None:
            ph = previous.ph
            capacity = previous.equilibrium.proton_capacity_mol
        else:
            eq = solve(vessel.contents, vessel.volume_ml, vessel.temp_c)
            ph = eq.ph
            capacity = eq.proton_capacity_mol
        report = reactions.apply(
            vessel.contents, vessel.volume_ml, ph, capacity, dt, grind,
            temperature_c=vessel.temp_c,
            headspace_ml=headspace_ml(vessel.volume_ml, vessel.max_volume_ml),
            sealed=vessel.sealed,
            atmosphere=atmosphere,
        )
        if report.heat_j > 0:
            thermal_mass = max(vessel.mass_g, vessel.volume_ml)
            heat_capacity = vessel.definition.heat_capacity_j_per_k + thermal_mass * 4.0
            vessel.temp_c = min(700.0, vessel.temp_c + report.heat_j / max(1.0, heat_capacity))

    equilibrium = solve(vessel.contents, vessel.volume_ml, vessel.temp_c)

    # write the equilibrium speciation back, keeping only meaningful amounts
    vessel.contents = {
        species_id: mol
        for species_id, mol in equilibrium.amounts.items()
        if mol > 1e-12
    }
    # Ksp solids outside the equilibrium solver (BaSO4, PbI2, CaC2O4,
    # Ag2CrO4, ...) precipitate immediately when their ion product is exceeded.
    for _ in range(4):
        events = reactions.precipitate(vessel.contents, vessel.volume_ml)
        if not events:
            break
        report.events.extend(events)
        equilibrium = solve(vessel.contents, vessel.volume_ml, vessel.temp_c)
        vessel.contents = {
            species_id: mol
            for species_id, mol in equilibrium.amounts.items()
            if mol > 1e-12
        }

    gas_mol = sum(
        mol for species_id, mol in vessel.contents.items()
        if SPECIES[species_id].phase is Phase.GAS
    )
    pressure = pressure_kpa(
        gas_mol, vessel.volume_ml, vessel.max_volume_ml, vessel.temp_c, vessel.sealed
    )
    fill = 0.0
    if vessel.max_volume_ml > 0:
        fill = min(1.0, vessel.volume_ml / vessel.max_volume_ml)

    phenomena = build_phenomena(vessel, equilibrium, report)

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
        overpressure=vessel.sealed and pressure >= OVERPRESSURE_KPA,
        fill_ratio=fill,
        ionic_strength=equilibrium.ionic_strength,
        notes=tuple(notes),
        equilibrium=equilibrium,
        phenomena=phenomena,
    )
    vessel.state = state
    vessel.last_events = report.events
    return state


def state_of(vessel) -> VesselState:
    """Return the cached state, reconciling once if needed."""
    if vessel.state is None:
        return reconcile(vessel)
    return vessel.state
