"""Equilibrium engine: charge balance, weak acid/base speciation and Ksp.

pH is the root of

    [H+] + sum(z_cat * c) = [OH-] + sum(z_an * c)

where every weak acid/base system is distributed according to its Ka values at
that pH, and sparingly soluble salts are capped inside the same residual:

* 1:1 silver salts (AgCl, AgBr, AgI, AgSCN) are solved together from their
  Ksp and the mass balance of Ag+ and the halides;
* metal hydroxides M(OH)n are capped at ``[M] = Ksp / [OH-]^n``.  The metal is
  carried through a hydrolysis system (M^n+ / MOH^(n-1)+) so base addition
  precipitates it and acid dissolves it without iteration.

Approximations that remain (surfaced in the UI): ideal solution (concentrations,
not activities), no ion pairing, no activity coefficients, Ksp/Kw at 25 degC.
This module solves Ag(I) halides/pseudohalides and metal hydroxides as
equilibrium Ksp constraints.  Other sparingly soluble salts (BaSO4, PbI2,
CaC2O4, Ag2CrO4, ...) precipitate in the reaction layer (chemcore.reactions)
and are then re-solved here.  Oxidising acids, combustion, halogen displacement
and complexation are likewise kinetic rules; organic chemistry remains limited.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .inorganic import HYDROXIDE_KSP as _HYDROXIDE_ROWS
from .inorganic import SALT_1TO1 as _SALT_ROWS
from .species import (
    SPECIES,
    SYSTEM_BY_ID,
    SYSTEM_MEMBERSHIP,
    AcidBaseSystem,
    Phase,
)

KW = 1.0e-14
PH_MIN = -2.0
PH_MAX = 16.0
_TINY = 1e-15

#: solid -> (metal system id, charge, apparent Ksp)
HYDROXIDE_KSP: dict[str, tuple[str, int, float]] = {
    solid: (system, charge, ksp) for solid, system, charge, ksp in _HYDROXIDE_ROWS
}
HYDROXIDE_BY_SYSTEM: dict[str, tuple[str, int, float]] = {
    system: (solid, charge, ksp) for solid, (system, charge, ksp) in HYDROXIDE_KSP.items()
}

#: 1:1 silver salts: solid -> (cation, anion, Ksp)
SALT_1TO1: dict[str, tuple[str, str, float]] = {
    solid: (cation, anion, ksp) for solid, cation, anion, ksp in _SALT_ROWS
}
SALT_ION_IDS: frozenset[str] = frozenset(
    ion for cation, anion, _ksp in SALT_1TO1.values() for ion in (cation, anion)
)

NOTES = (
    "ideal solution: concentrations used instead of activities",
    "Ksp and Kw evaluated at 25 C",
    "AgX/hydroxide Ksp is solved; other Ksp solids precipitate via the reaction layer",
)


@dataclass(slots=True)
class Equilibrium:
    ph: float
    amounts: dict[str, float]              # mol per species, after precipitation
    concentrations: dict[str, float]       # mol/L for dissolved species
    solid_mol: dict[str, float]
    gas_mol: dict[str, float]
    volume_ml: float
    proton_capacity_mol: float
    ionic_strength: float
    notes: tuple[str, ...] = ()

    @property
    def has_solution(self) -> bool:
        return self.volume_ml > 0

    def concentration(self, species_id: str) -> float:
        return self.concentrations.get(species_id, 0.0)


# ---------------------------------------------------------------------------
# acid/base speciation
# ---------------------------------------------------------------------------
def alpha_fractions(system: AcidBaseSystem, h: float) -> tuple[float, ...]:
    """Fraction of the analytical total in each protonation state.

    ``system.species[0]`` is the most protonated form.  Numerators follow
    ``h**(n-1-i) * prod(Ka_0..Ka_{i-1})``; the denominator normalises them.
    """
    n = len(system.species)
    ka = [10.0 ** (-p) for p in system.pka]
    numerators: list[float] = []
    prefix = 1.0
    for i in range(n):
        exponents = n - 1 - i
        numerators.append(prefix * (h ** exponents))
        if i < len(ka):
            prefix *= ka[i]
    total = sum(numerators)
    if total <= 0 or not math.isfinite(total):
        return tuple([1.0] + [0.0] * (n - 1))
    return tuple(value / total for value in numerators)


# ---------------------------------------------------------------------------
# inventory -> totals
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class Inventory:
    fixed: dict[str, float]
    totals: dict[str, float]
    solids: dict[str, float]
    gases: dict[str, float]
    hydroxide_totals: dict[str, float] = field(default_factory=dict)
    salt_ion_totals: dict[str, float] = field(default_factory=dict)
    salt_dissolved: dict[str, float] = field(default_factory=dict)
    salt_solids: dict[str, float] = field(default_factory=dict)


def split_inventory(amounts: dict[str, float]) -> Inventory:
    fixed: dict[str, float] = {}
    totals: dict[str, float] = {}
    solids: dict[str, float] = {}
    gases: dict[str, float] = {}
    hydroxide_totals: dict[str, float] = {}
    salt_solid_ions: dict[str, float] = {}

    for species_id, mol in amounts.items():
        if mol <= _TINY:
            continue
        species = SPECIES[species_id]
        if species.phase is Phase.SOLID:
            solids[species_id] = solids.get(species_id, 0.0) + mol
            row = HYDROXIDE_KSP.get(species_id)
            if row is not None:
                hydroxide_totals[row[0]] = hydroxide_totals.get(row[0], 0.0) + mol
            row = SALT_1TO1.get(species_id)
            if row is not None:
                for ion in row[:2]:
                    salt_solid_ions[ion] = salt_solid_ions.get(ion, 0.0) + mol
            continue
        if species.phase is Phase.GAS:
            gases[species_id] = gases.get(species_id, 0.0) + mol
            continue
        if species_id in ("h+", "oh-"):
            continue
        membership = SYSTEM_MEMBERSHIP.get(species_id)
        if membership is not None:
            totals[membership[0]] = totals.get(membership[0], 0.0) + mol
        else:
            fixed[species_id] = fixed.get(species_id, 0.0) + mol

    salt_ion_totals: dict[str, float] = {}
    for ion in SALT_ION_IDS:
        total = fixed.get(ion, 0.0) + salt_solid_ions.get(ion, 0.0)
        if total > 0:
            salt_ion_totals[ion] = total

    return Inventory(
        fixed=fixed,
        totals=totals,
        solids=solids,
        gases=gases,
        hydroxide_totals=hydroxide_totals,
        salt_ion_totals=salt_ion_totals,
    )


# ---------------------------------------------------------------------------
# solubility partitions
# ---------------------------------------------------------------------------
def silver_chloride_partition(
    total_ag: float, total_cl: float, volume_l: float
) -> tuple[float, float, float]:
    """Single-salt helper kept for callers that want AgCl on its own."""
    ksp = 1.8e-10
    if total_ag <= 0 or total_cl <= 0 or volume_l <= 0:
        return total_ag, total_cl, 0.0
    ksp_mol2 = ksp * volume_l * volume_l
    if total_ag * total_cl <= ksp_mol2:
        return total_ag, total_cl, 0.0
    b = total_ag + total_cl
    discriminant = max(0.0, b * b - 4.0 * (total_ag * total_cl - ksp_mol2))
    x = 0.5 * (b - math.sqrt(discriminant))
    x = min(x, total_ag, total_cl)
    return total_ag - x, total_cl - x, x


def hydroxide_dissolved(
    total_metal_mol: float, oh: float, charge: int, ksp: float, volume_l: float
) -> float:
    """Dissolved metal (mol) allowed by ``[M] = Ksp / [OH-]^n``."""
    if total_metal_mol <= 0:
        return 0.0
    if oh <= 0 or volume_l <= 0:
        return total_metal_mol
    limit_mol = (ksp / (oh ** charge)) * volume_l
    return min(total_metal_mol, limit_mol)


def _salt_partition(inventory: Inventory, volume_l: float) -> None:
    """Solve all 1:1 silver salts together and store the result on inventory.

    All currently modelled salts share the Ag+ cation, so for an active set S:

        [Ag+] + sum_{i in S} [X_i-] = total_Ag - sum_{i in S} total_Xi

    with [Ag+][X_i-] = Ksp_i.  The equation reduces to a quadratic in free Ag+.
    """
    dissolved = {ion: inventory.salt_ion_totals.get(ion, 0.0) for ion in SALT_ION_IDS}
    solids = {solid: 0.0 for solid in SALT_1TO1}
    cations = {row[0] for row in SALT_1TO1.values()}
    for cation in cations:
        salts = [
            (solid, anion, ksp)
            for solid, (cat, anion, ksp) in SALT_1TO1.items()
            if cat == cation
        ]
        total_cat = inventory.salt_ion_totals.get(cation, 0.0)
        totals_an = {anion: inventory.salt_ion_totals.get(anion, 0.0) for _s, anion, _k in salts}
        if total_cat <= 0:
            dissolved[cation] = 0.0
            for anion in totals_an:
                dissolved[anion] = totals_an[anion]
            continue

        active = {solid: ksp * volume_l * volume_l for solid, _anion, ksp in salts}
        while True:
            sum_k = sum(active.values())
            sum_anions = sum(
                totals_an[anion]
                for solid, anion, _ksp in salts
                if solid in active
            )
            c_value = total_cat - sum_anions
            free_cat = 0.5 * (c_value + math.sqrt(max(0.0, c_value * c_value + 4.0 * sum_k)))
            if free_cat <= 0:
                free_cat = math.sqrt(sum_k) if sum_k > 0 else 0.0
            removed = False
            for solid, anion, _ksp in salts:
                if solid not in active:
                    continue
                excess = (
                    totals_an[anion] - active[solid] / free_cat
                    if free_cat > 0
                    else totals_an[anion]
                )
                if excess < -1e-15:
                    active.pop(solid)
                    removed = True
                    break
            if removed:
                continue
            added = False
            for solid, anion, ksp in salts:
                if solid in active:
                    continue
                if (
                    totals_an[anion] > 0
                    and free_cat * totals_an[anion] / (volume_l * volume_l) > ksp
                ):
                    active[solid] = ksp * volume_l * volume_l
                    added = True
            if added:
                continue
            break

        dissolved[cation] = free_cat
        for solid, anion, _ksp in salts:
            if solid in active and free_cat > 0:
                free_anion = active[solid] / free_cat
                dissolved[anion] = free_anion
                solids[solid] = max(0.0, totals_an[anion] - free_anion)
            else:
                dissolved[anion] = totals_an[anion]
                solids[solid] = 0.0
    inventory.salt_dissolved = dissolved
    inventory.salt_solids = solids


# ---------------------------------------------------------------------------
# charge balance
# ---------------------------------------------------------------------------
def _residual(ph: float, inventory: Inventory, volume_l: float) -> tuple[float, dict]:
    """Charge residual plus the speciation at this pH (both are cheap)."""
    h = 10.0 ** (-ph)
    oh = KW / h

    hydroxide_dissolved_totals: dict[str, float] = {}
    hydroxide_analytical: dict[str, float] = {}
    for system_id, (_solid, charge, ksp) in HYDROXIDE_BY_SYSTEM.items():
        total = inventory.totals.get(system_id, 0.0) + inventory.hydroxide_totals.get(
            system_id, 0.0
        )
        hydroxide_analytical[system_id] = total
        hydroxide_dissolved_totals[system_id] = hydroxide_dissolved(
            total, oh, charge, ksp, volume_l
        )

    positive = h
    negative = oh

    for species_id, mol in inventory.fixed.items():
        if species_id in SALT_ION_IDS:
            mol = inventory.salt_dissolved.get(species_id, 0.0)
        if mol <= 0:
            continue
        charge = SPECIES[species_id].charge
        if charge == 0:
            continue
        c = mol / volume_l
        if charge > 0:
            positive += charge * c
        else:
            negative += -charge * c

    system_ids = set(inventory.totals) | set(HYDROXIDE_BY_SYSTEM)
    for system_id in system_ids:
        total = inventory.totals.get(system_id, 0.0)
        if system_id in HYDROXIDE_BY_SYSTEM:
            total = hydroxide_dissolved_totals.get(system_id, 0.0)
        if total <= 0:
            continue
        system = SYSTEM_BY_ID[system_id]
        for species_id, fraction in zip(system.species, alpha_fractions(system, h)):
            charge = SPECIES[species_id].charge
            if charge == 0 or fraction <= 0:
                continue
            c = total * fraction / volume_l
            if charge > 0:
                positive += charge * c
            else:
                negative += -charge * c

    speciation = {
        "h": h,
        "oh": oh,
        "hydroxide_dissolved": hydroxide_dissolved_totals,
        "hydroxide_analytical": hydroxide_analytical,
        "salt_dissolved": inventory.salt_dissolved,
        "salt_solids": inventory.salt_solids,
    }
    return positive - negative, speciation


def solve(amounts: dict[str, float], volume_ml: float, temp_c: float = 25.0) -> Equilibrium:
    """Return the equilibrium state of ``amounts`` in ``volume_ml`` of solution.

    ``temp_c`` is accepted so callers stay honest about the temperature, but the
    Ksp/Kw constants are 25 degC values; the state notes say so.
    """
    inventory = split_inventory(amounts)
    gases = dict(inventory.gases)

    if volume_ml <= 0:
        return Equilibrium(
            ph=7.0,
            amounts={sp: mol for sp, mol in amounts.items() if mol > _TINY},
            concentrations={},
            solid_mol=dict(inventory.solids),
            gas_mol=gases,
            volume_ml=0.0,
            proton_capacity_mol=0.0,
            ionic_strength=0.0,
            notes=("no liquid phase",),
        )

    volume_l = volume_ml / 1000.0
    _salt_partition(inventory, volume_l)

    lo, hi = PH_MIN, PH_MAX
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        value, _speciation = _residual(mid, inventory, volume_l)
        if value > 0.0:
            lo = mid
        else:
            hi = mid
    ph = 0.5 * (lo + hi)
    _value, speciation = _residual(ph, inventory, volume_l)

    dissolved: dict[str, float] = {}
    concentrations: dict[str, float] = {}

    # silver salts (dissolved ions are shared by all salts)
    for ion in SALT_ION_IDS:
        mol = speciation["salt_dissolved"].get(ion, 0.0)
        if mol > _TINY:
            dissolved[ion] = mol
            concentrations[ion] = mol / volume_l

    # remaining fixed ions
    for species_id, mol in inventory.fixed.items():
        if species_id in SALT_ION_IDS:
            continue
        dissolved[species_id] = dissolved.get(species_id, 0.0) + mol
        concentrations[species_id] = concentrations.get(species_id, 0.0) + mol / volume_l

    # acid/base systems, including the hydroxide systems
    system_ids = set(inventory.totals) | set(HYDROXIDE_BY_SYSTEM)
    for system_id in system_ids:
        total = inventory.totals.get(system_id, 0.0)
        if system_id in HYDROXIDE_BY_SYSTEM:
            total = speciation["hydroxide_dissolved"].get(system_id, 0.0)
        if total <= 0:
            continue
        system = SYSTEM_BY_ID[system_id]
        for species_id, fraction in zip(system.species, alpha_fractions(system, speciation["h"])):
            value = total * fraction
            if value > _TINY:
                dissolved[species_id] = dissolved.get(species_id, 0.0) + value
                concentrations[species_id] = concentrations.get(species_id, 0.0) + value / volume_l

    # solids: keep unmodelled input solids, recompute the modelled ones
    modelled = set(HYDROXIDE_KSP) | set(SALT_1TO1)
    solids = {solid: mol for solid, mol in inventory.solids.items() if solid not in modelled}
    for system_id, (solid, _charge, _ksp) in HYDROXIDE_BY_SYSTEM.items():
        total = inventory.totals.get(system_id, 0.0) + inventory.hydroxide_totals.get(
            system_id, 0.0
        )
        if total <= 0:
            continue
        precipitated = total - speciation["hydroxide_dissolved"].get(system_id, 0.0)
        if precipitated > 1e-12:
            solids[solid] = precipitated
    for solid, mol in speciation["salt_solids"].items():
        if mol > 1e-12:
            solids[solid] = mol

    resolved: dict[str, float] = {}
    for species_id, mol in dissolved.items():
        if mol > _TINY:
            resolved[species_id] = resolved.get(species_id, 0.0) + mol
    for species_id, mol in solids.items():
        if mol > _TINY:
            resolved[species_id] = resolved.get(species_id, 0.0) + mol
    for species_id, mol in gases.items():
        if mol > _TINY:
            resolved[species_id] = resolved.get(species_id, 0.0) + mol

    capacity = 0.0
    strength = 0.0
    for species_id, mol in resolved.items():
        species = SPECIES[species_id]
        if species.phase is not Phase.AQ or species_id in ("h+", "oh-", "h2o"):
            continue
        capacity += -species.charge * mol
        c = mol / volume_l
        strength += 0.5 * c * species.charge * species.charge
    strength += 0.5 * (speciation["h"] + speciation["oh"])

    return Equilibrium(
        ph=ph,
        amounts=resolved,
        concentrations=concentrations,
        solid_mol={sp: mol for sp, mol in solids.items() if mol > _TINY},
        gas_mol={sp: mol for sp, mol in gases.items() if mol > _TINY},
        volume_ml=volume_ml,
        proton_capacity_mol=capacity,
        ionic_strength=strength,
        notes=NOTES,
    )


def ph_of(amounts: dict[str, float], volume_ml: float) -> float:
    return solve(amounts, volume_ml).ph
