"""Simulation engine: heat, flow and pressure relief.

Kept separate from ``chemistry`` (which answers "what is the state?") because
this module answers "what changes with time?": burner input, ambient losses,
boiling, liquid moving through connections and pumps, and stoppers letting go.
"""

from __future__ import annotations

from . import chemistry
from .species import SPECIES, Phase

AMBIENT_C = 22.0
BURNER_WATTS = 320.0
LOSS_W_PER_K = 1.1
CONTENT_HEAT_CAPACITY = 4.0        # J/(g*K), dilute aqueous
BOILING_C = 99.5
EVAPORATION_ML_PER_S = 0.35
PUMP_ML_PER_S = 4.0
HYDROSTATIC_ML_PER_S = 18.0


def step(experiment, dt: float) -> None:
    if dt <= 0:
        return
    for vessel in experiment.vessels:
        if vessel.agitation > 0.0:
            vessel.agitation = max(0.0, vessel.agitation - dt * 1.8)
    _heat(experiment, dt)
    _flow(experiment, dt)
    _relieve(experiment)
    for vessel in experiment.vessels:
        chemistry.reconcile(vessel, dt, atmosphere=experiment.settings.atmosphere)


# ---------------------------------------------------------------------------
# heat
# ---------------------------------------------------------------------------
def _in_flame(vessel, burner) -> bool:
    return (
        abs(vessel.center_x - burner.center_x) < 46
        and (burner.y - 40) <= vessel.bottom <= (burner.y + 14)
    )


def heat_capacity(experiment, vessel) -> float:
    content = vessel.state.mass_g if vessel.state else 0.0
    return vessel.definition.heat_capacity_j_per_k + content * CONTENT_HEAT_CAPACITY


def _heat(experiment, dt: float) -> None:
    burners = [v for v in experiment.vessels if v.definition.is_heater]
    for vessel in experiment.vessels:
        if not vessel.contents:
            continue
        has_liquid = vessel.holds_liquid and vessel.volume_ml > 0
        watts = 0.0
        if burners and not vessel.sealed:
            for burner in burners:
                if _in_flame(vessel, burner):
                    watts += BURNER_WATTS
                    break
        if not has_liquid:
            # A dry vessel with solid/gas contents can be heated much hotter
            # than water; this is what makes combustion experiments possible.
            watts *= 5.0
        capacity = max(1.0, heat_capacity(experiment, vessel))
        loss = LOSS_W_PER_K * vessel.definition.insulation * (vessel.temp_c - AMBIENT_C)
        delta = (watts - loss) * dt / capacity
        if has_liquid or vessel.sealed:
            ceiling = 100.0 if not vessel.sealed else 135.0
        else:
            ceiling = 700.0
        vessel.temp_c = max(AMBIENT_C, min(ceiling, vessel.temp_c + delta))

        if vessel.temp_c >= BOILING_C and not vessel.sealed:
            _evaporate(vessel, dt)


def _evaporate(vessel, dt: float) -> None:
    """Boiling removes water (mass and volume) and puts it in the headspace.

    In an open vessel the vapour leaves the system, so the mass drops; a sealed
    vessel keeps it as ``h2o(g)`` and the pressure rises instead.
    """
    water = vessel.contents.get("h2o", 0.0)
    if water <= 0 or vessel.volume_ml <= 0:
        return
    evaporated_ml = min(vessel.volume_ml, EVAPORATION_ML_PER_S * dt)
    evaporated_mol = min(water, evaporated_ml / 18.015)
    if evaporated_mol <= 0:
        return
    vessel.contents["h2o"] = water - evaporated_mol
    if vessel.contents["h2o"] <= 1e-15:
        vessel.contents.pop("h2o", None)
    if vessel.sealed:
        vessel.contents["h2o(g)"] = vessel.contents.get("h2o(g)", 0.0) + evaporated_mol
    vessel.volume_ml = max(0.0, vessel.volume_ml - evaporated_ml)


# ---------------------------------------------------------------------------
# flow
# ---------------------------------------------------------------------------
def _flow(experiment, dt: float) -> None:
    # 1. pumps push liquid between the vessels attached to their ports
    for pump in experiment.vessels:
        if pump.type_id != "pump" or pump.pump_flow == 0:
            continue
        _pump_transfer(experiment, pump, dt)

    # 2. connected vessels equalise hydrostatically
    for connection in experiment.connections:
        if connection.kind != "liquid":
            continue
        a = experiment.get(connection.a.vessel_id)
        b = experiment.get(connection.b.vessel_id)
        if a is None or b is None or a is b:
            continue
        if not (a.holds_liquid and b.holds_liquid):
            continue
        level_a = a.volume_ml / max(1.0, a.max_volume_ml)
        level_b = b.volume_ml / max(1.0, b.max_volume_ml)
        difference = level_a - level_b
        if abs(difference) < 0.02:
            continue
        source, target = (a, b) if difference > 0 else (b, a)
        volume = abs(difference) * HYDROSTATIC_ML_PER_S * dt
        _transfer(experiment, source, target, volume)


def _pump_transfer(experiment, pump, dt: float) -> None:

    inlet = None
    outlet = None
    for connection in experiment.connections:
        if connection.a.vessel_id == pump.id:
            port = connection.a.name
            other = connection.b
        elif connection.b.vessel_id == pump.id:
            port = connection.b.name
            other = connection.a
        else:
            continue
        if port == "inlet":
            inlet = other
        elif port == "outlet":
            outlet = other
    if inlet is None or outlet is None:
        return
    source = experiment.get(inlet.vessel_id)
    target = experiment.get(outlet.vessel_id)
    if source is None or target is None or source is target:
        return
    if pump.pump_flow < 0:
        source, target = target, source
    _transfer(experiment, source, target, PUMP_ML_PER_S * dt)


def _transfer(experiment, source, target, volume_ml: float) -> None:
    from .experiment import transfer_material

    stayed = transfer_material(source, target, volume_ml)
    if stayed > 0:
        chemistry.reconcile(source, atmosphere=experiment.settings.atmosphere)
        chemistry.reconcile(target, atmosphere=experiment.settings.atmosphere)


# ---------------------------------------------------------------------------
# pressure relief
# ---------------------------------------------------------------------------
def _relieve(experiment) -> None:
    for vessel in list(experiment.vessels):
        state = vessel.state
        if state is None or not vessel.sealed or not state.overpressure:
            continue
        vessel.sealed = False
        vented = sum(
            mol for species_id, mol in vessel.contents.items()
            if SPECIES[species_id].phase is Phase.GAS and species_id != "air"
        )
        for species_id in [s for s in vessel.contents if SPECIES[s].phase is Phase.GAS and s != "air"]:
            vessel.contents[species_id] = 0.0
        vessel.contents = {s: m for s, m in vessel.contents.items() if m > 1e-15}
        chemistry.reconcile(vessel, atmosphere=experiment.settings.atmosphere)
        experiment.say(
            f"Pressure in {vessel.label} blew the stopper off ({state.pressure_kpa:.0f} kPa)."
        )
        experiment.emit_event("relief", vessel_id=vessel.id)
        experiment.add_log("relief", f"{vessel.label}: stopper released, {vented * 1000:.1f} mmol vented")


# ---------------------------------------------------------------------------
# helpers used by the UI
# ---------------------------------------------------------------------------
def flash_point_kpa(vessel) -> float:
    if vessel.state is None:
        return chemistry.P_AMBIENT
    return vessel.state.pressure_kpa


def dew_point_c(vessel) -> float:
    """Temperature at which the current vapour pressure would reach 1 atm."""
    if vessel.state is None or vessel.volume_ml <= 0:
        return 100.0
    return 100.0
