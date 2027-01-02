"""Selectable laboratory atmospheres and gas partial-pressure helpers."""

from __future__ import annotations

from .species import AIR_COMPOSITION

ATMOSPHERES: dict[str, tuple[tuple[str, float], ...]] = {
    "air": AIR_COMPOSITION,
    "nitrogen": (("n2(g)", 1.0),),
    "argon": (("ar(g)", 1.0),),
    "helium": (("he(g)", 1.0),),
    "neon": (("ne(g)", 1.0),),
}

ATMOSPHERE_LABELS = {
    "air": "Air",
    "nitrogen": "Nitrogen",
    "argon": "Argon",
    "helium": "Helium",
    "neon": "Neon",
}

AMBIENT_PRESSURE_KPA = 101.325
GAS_CONSTANT_KPA_L = 8.314462618


def composition(atmosphere: str) -> tuple[tuple[str, float], ...]:
    return ATMOSPHERES.get(atmosphere, ATMOSPHERES["air"])


def partial_pressure_kpa(gas_id: str, atmosphere: str) -> float:
    fraction = next((fraction for species_id, fraction in composition(atmosphere) if species_id == gas_id), 0.0)
    return AMBIENT_PRESSURE_KPA * fraction


def gas_moles_in_volume(gas_id: str, atmosphere: str, volume_ml: float, temp_c: float) -> float:
    """Moles of an atmospheric component in an open headspace at ambient P."""
    if volume_ml <= 0:
        return 0.0
    pressure = partial_pressure_kpa(gas_id, atmosphere)
    return pressure * (volume_ml / 1000.0) / (GAS_CONSTANT_KPA_L * (temp_c + 273.15))
