"""Phenomenon layer: post-reaction state -> observable cues.

Reaction logic decides *whether* and *how much* a reaction proceeds, and tags
each event with a :class:`ReactionIntensity`.  This module turns the resulting
equilibrium + event report into visual phenomena (colour, sediment, bubbles,
steam, surface motion).  The frontend only renders these values; it does not
know about reaction rules or intensity semantics.

``build_phenomena`` is deliberately free of Qt imports so it can be tested
headlessly with the rest of ``chemcore``.
"""

from __future__ import annotations

from dataclasses import dataclass

from .equilibrium import Equilibrium
from .intensity import ReactionIntensity
from .reaction_model import ReactionReport
from .species import SPECIES, Phase

BOILING_C = 99.0
WATER_TINT = (168, 212, 240)
WATER_TINT_ALPHA = 0.42

#: A gas-producing reaction is "visible" above this rate (mol/s).
BUBBLE_RATE_FLOOR = 1e-7
#: Gas rate that counts as a full-strength effervescence signal.
GAS_RATE_REFERENCE = 0.002


@dataclass(frozen=True, slots=True)
class BubbleEffect:
    active: bool
    strength: float
    count: int
    speed: float


@dataclass(frozen=True, slots=True)
class Phenomena:
    colour: tuple[int, int, int]
    opacity: float
    sediment_mass_g: float
    boiling: bool
    bubbles: BubbleEffect
    steam: float
    surface_wobble: float
    reaction_intensity: ReactionIntensity | None
    reaction_strength: float
    sediment_colour: tuple[int, int, int] = (148, 163, 184)
    sediment_luster: float = 0.08
    sediment_roughness: float = 0.92


def colour_of(equilibrium: Equilibrium, *, has_liquid: bool) -> tuple[tuple[int, int, int], float]:
    """Beer-Lambert style blend of every coloured solute.

    Absorbance A = eps * c (1 cm path).  Each solute contributes opacity
    ``1 - 10^-A`` and the colours composite in sequence, so diluting a dye
    fades it instead of averaging it towards grey.
    """
    if not has_liquid:
        return WATER_TINT, 0.0

    colour = WATER_TINT
    alpha = WATER_TINT_ALPHA
    for species_id, concentration in equilibrium.concentrations.items():
        species = SPECIES[species_id]
        if species.color is None or species.epsilon <= 0 or concentration <= 0:
            continue
        absorbance = species.epsilon * concentration
        weight = 1.0 - 10.0 ** (-min(absorbance, 6.0))
        if weight <= 1e-4:
            continue
        red, green, blue = species.color
        colour = (
            int(colour[0] + (red - colour[0]) * weight),
            int(colour[1] + (green - colour[1]) * weight),
            int(colour[2] + (blue - colour[2]) * weight),
        )
        alpha = alpha + (1.0 - alpha) * weight * 0.92
    return colour, min(0.97, alpha)


def bubble_effect(
    *,
    has_liquid: bool,
    gas_rate_mol_s: float,
    boiling: bool,
    intensity: ReactionIntensity | None,
) -> BubbleEffect:
    """Pure bubble model; the reaction intensity scales the visual strength."""
    gas_active = has_liquid and gas_rate_mol_s > BUBBLE_RATE_FLOOR
    active = has_liquid and (boiling or gas_active)
    if not active:
        return BubbleEffect(False, 0.0, 0, 0.0)
    if boiling:
        strength = 1.0
    else:
        reaction_strength = intensity.strength if intensity is not None else 0.0
        flow = min(1.0, (max(0.0, gas_rate_mol_s) / GAS_RATE_REFERENCE) ** 0.5)
        strength = min(1.0, 0.30 + 0.45 * reaction_strength + 0.25 * flow)
    strength = max(0.0, min(1.0, strength))
    count = 4 + round(5.0 * strength)
    speed = 14.0 + 20.0 * strength
    return BubbleEffect(True, strength, count, speed)


def surface_wobble(report: ReactionReport) -> float:
    """Transient wobble caused by a reaction itself (0..1)."""
    if not report.events:
        return 0.0
    return min(1.0, 0.18 + 0.55 * report.intensity_strength)


def build_phenomena(vessel, equilibrium: Equilibrium, report: ReactionReport) -> Phenomena:
    """Combine post-reaction state into the frontend-facing phenomenon object."""
    has_liquid = vessel.volume_ml > 0
    colour, opacity = colour_of(equilibrium, has_liquid=has_liquid)
    sediment_mass = sum(
        mol * SPECIES[species_id].molar_mass
        for species_id, mol in vessel.contents.items()
        if mol > 0 and SPECIES[species_id].phase is Phase.SOLID
    )
    solid_rows = [
        (SPECIES[sid], mol * SPECIES[sid].molar_mass)
        for sid, mol in vessel.contents.items()
        if mol > 0 and SPECIES[sid].phase is Phase.SOLID
    ]
    solid_weight = sum(mass for _species, mass in solid_rows)
    if solid_weight:
        sediment_colour = tuple(round(sum((sp.color or (148, 163, 184))[i] * mass for sp, mass in solid_rows) / solid_weight) for i in range(3))
        sediment_luster = sum(sp.luster * mass for sp, mass in solid_rows) / solid_weight
        sediment_roughness = sum(sp.roughness * mass for sp, mass in solid_rows) / solid_weight
    else:
        sediment_colour, sediment_luster, sediment_roughness = (148, 163, 184), 0.08, 0.92
    boiling = has_liquid and vessel.temp_c >= BOILING_C and not vessel.sealed
    bubbles = bubble_effect(
        has_liquid=has_liquid,
        gas_rate_mol_s=report.gas_rate_mol_s,
        boiling=boiling,
        intensity=report.intensity,
    )
    if not has_liquid:
        steam = 0.0
    elif boiling:
        steam = 1.0
    elif vessel.temp_c >= 70.0:
        steam = 0.55
    else:
        steam = 0.0
    return Phenomena(
        colour=colour,
        opacity=opacity,
        sediment_mass_g=sediment_mass,
        boiling=boiling,
        bubbles=bubbles,
        steam=steam,
        surface_wobble=surface_wobble(report),
        reaction_intensity=report.intensity,
        reaction_strength=report.intensity_strength,
        sediment_colour=sediment_colour,
        sediment_luster=sediment_luster,
        sediment_roughness=sediment_roughness,
    )
