"""Equilibrium engine: charge balance, weak acid/base speciation and Ksp.

This is the piece the planner asked for: "use explicit reaction models and label
approximate calculations".  pH is not ``sum(H+) / V``; it is the root of

    [H+] + sum(z_cat * c) = [OH-] + sum(z_an * c)

where every weak acid/base system is distributed according to its Ka values at
that pH.  Sparingly soluble species are handled *inside* the residual:

* 1:1 salts with two common ions (AgCl) are partitioned analytically from
  ``(A - x)(C - x) = Ksp``;
* metal hydroxides are capped at ``[M] = Ksp / [OH-]^n`` and anything above the
  cap is the solid.  Because the cap is part of the charge balance, adding acid
  dissolves the precipitate and adding base forms it, with no iteration and no
  oscillation.

Approximations that remain (surfaced to the user as notes): ideal solution
(concentrations, not activities), no ion pairing, no activity coefficients,
Ksp/Kw at 25 degC, carbonate/sulfate solids handled by reaction rules rather
than Ksp.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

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

#: 1:1 salts where both ions are tracked explicitly.
SALT_KSP: dict[str, tuple[str, str, float]] = {
    "agcl(s)": ("ag+", "cl-", 1.8e-10),
}

#: metal hydroxides: solid -> (metal system id, charge, apparent Ksp)
#:
#: These are *conditional* constants: the tabulated thermodynamic Ksp values
#: assume no hydrolysis, which would make a 0.05 M FeCl3 solution precipitate at
#: its own pH (~1.6).  The apparent values below reproduce the behaviour a
#: student actually sees - clear salt solutions, precipitation on base addition -
#: and are documented as an approximation in the UI and README.
HYDROXIDE_KSP: dict[str, tuple[str, int, float]] = {
    # tuned so that the stock solutions stay clear (0.5 M CuSO4 at pH ~5,
    # 0.5 M FeCl3 at pH ~1.8) while base addition precipitates them
    "cu(oh)2(s)": ("copper", 2, 5.0e-17),
    "fe(oh)3(s)": ("iron", 3, 2.0e-35),
}

NOTES = (
    "ideal solution: concentrations used instead of activities",
    "Ksp and Kw evaluated at 25 C",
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
    # silver chloride
    silver: float = 0.0
    chloride: float = 0.0
    # hydroxides
    copper: float = 0.0
    iron: float = 0.0

    def metal_total(self, system_id: str) -> float:
        if system_id == "copper":
            return self.copper
        if system_id == "iron":
            return self.iron
        return self.totals.get(system_id, 0.0)


def split_inventory(amounts: dict[str, float]) -> Inventory:
    fixed: dict[str, float] = {}
    totals: dict[str, float] = {}
    solids: dict[str, float] = {}
    gases: dict[str, float] = {}
    silver = chloride = copper = iron = 0.0

    for species_id, mol in amounts.items():
        if mol <= _TINY:
            continue
        species = SPECIES[species_id]
        if species.phase is Phase.SOLID:
            solids[species_id] = solids.get(species_id, 0.0) + mol
            # solids contribute their atoms to the analytical totals
            if species_id == "agcl(s)":
                silver += mol
                chloride += mol
            elif species_id == "cu(oh)2(s)":
                copper += mol
            elif species_id == "fe(oh)3(s)":
                iron += mol
            continue
        if species.phase is Phase.GAS:
            gases[species_id] = gases.get(species_id, 0.0) + mol
            continue
        if species_id in ("h+", "oh-"):
            # H+ / OH- are solved from charge balance and must never enter the
            # fixed inventory.  Water *is* kept - it carries the mass and the
            # colour model ignores it (charge 0, no chromophore).
            continue
        membership = SYSTEM_MEMBERSHIP.get(species_id)
        if membership is not None:
            totals[membership[0]] = totals.get(membership[0], 0.0) + mol
            if membership[0] == "copper":
                copper += mol
            elif membership[0] == "iron":
                iron += mol
        else:
            fixed[species_id] = fixed.get(species_id, 0.0) + mol
            if species_id == "ag+":
                silver += mol
            elif species_id == "cl-":
                chloride += mol

    return Inventory(
        fixed=fixed,
        totals=totals,
        solids=solids,
        gases=gases,
        silver=silver,
        chloride=chloride,
        copper=copper,
        iron=iron,
    )


# ---------------------------------------------------------------------------
# solubility partitions
# ---------------------------------------------------------------------------
def silver_chloride_partition(
    total_ag: float, total_cl: float, volume_l: float
) -> tuple[float, float, float]:
    """Return (dissolved_ag, dissolved_cl, solid_mol) for AgCl at equilibrium.

    Ksp is a *concentration* product, so the quadratic works in moles with
    ``Ksp * V^2`` on the right-hand side.
    """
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


# ---------------------------------------------------------------------------
# charge balance
# ---------------------------------------------------------------------------
def _residual(ph: float, inventory: Inventory, volume_l: float) -> tuple[float, dict]:
    """Charge residual plus the speciation at this pH (both are cheap)."""
    h = 10.0 ** (-ph)
    oh = KW / h

    dissolved_ag, dissolved_cl, agcl_solid = silver_chloride_partition(
        inventory.silver, inventory.chloride, volume_l
    )

    # metal hydroxides: cap the dissolved amount at Ksp/[OH]^n
    copper_total = inventory.copper
    if copper_total > 0:
        copper_total = hydroxide_dissolved(
            copper_total, oh, 2, HYDROXIDE_KSP["cu(oh)2(s)"][2], volume_l
        )
    iron_total = inventory.iron
    if iron_total > 0:
        iron_total = hydroxide_dissolved(
            iron_total, oh, 3, HYDROXIDE_KSP["fe(oh)3(s)"][2], volume_l
        )

    positive = h
    negative = KW / h

    # fixed ions
    for species_id, mol in inventory.fixed.items():
        if species_id == "ag+":
            mol = dissolved_ag
        elif species_id == "cl-":
            mol = dissolved_cl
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

    # acid/base systems
    for system_id, total in inventory.totals.items():
        if system_id == "copper":
            total = copper_total
        elif system_id == "iron":
            total = iron_total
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
        "ag": dissolved_ag,
        "cl": dissolved_cl,
        "agcl": agcl_solid,
        "cu": copper_total,
        "fe": iron_total,
    }
    return positive - negative, speciation


def solve(amounts: dict[str, float], volume_ml: float, temp_c: float = 25.0) -> Equilibrium:
    """Return the equilibrium state of ``amounts`` in ``volume_ml`` of solution.

    ``temp_c`` is accepted so callers stay honest about the temperature, but the
    Ksp/Kw constants are 25 degC values; the state notes say so.
    """
    inventory = split_inventory(amounts)
    solids = dict(inventory.solids)
    gases = dict(inventory.gases)

    if volume_ml <= 0:
        return Equilibrium(
            ph=7.0,
            amounts={sp: mol for sp, mol in amounts.items() if mol > _TINY},
            concentrations={},
            solid_mol=solids,
            gas_mol=gases,
            volume_ml=0.0,
            proton_capacity_mol=0.0,
            ionic_strength=0.0,
            notes=("no liquid phase",),
        )

    volume_l = volume_ml / 1000.0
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

    # 1:1 salt
    ag = speciation["ag"]
    cl = speciation["cl"]
    if inventory.silver > 0:
        dissolved["ag+"] = ag
        concentrations["ag+"] = ag / volume_l
    if inventory.chloride > 0:
        dissolved["cl-"] = cl
        concentrations["cl-"] = cl / volume_l
    if speciation["agcl"] > _TINY:
        solids["agcl(s)"] = speciation["agcl"]

    # hydroxide metals
    if inventory.copper > 0:
        copper = speciation["cu"]
        if copper > _TINY:
            for species_id, fraction in zip(
                SYSTEM_BY_ID["copper"].species, alpha_fractions(SYSTEM_BY_ID["copper"], speciation["h"])
            ):
                value = copper * fraction
                if value > _TINY:
                    dissolved[species_id] = value
                    concentrations[species_id] = value / volume_l
        precipitated = inventory.copper - copper
        if precipitated > 1e-12:
            solids["cu(oh)2(s)"] = precipitated
        else:
            solids.pop("cu(oh)2(s)", None)
    if inventory.iron > 0:
        iron = speciation["fe"]
        if iron > _TINY:
            for species_id, fraction in zip(
                SYSTEM_BY_ID["iron"].species, alpha_fractions(SYSTEM_BY_ID["iron"], speciation["h"])
            ):
                value = iron * fraction
                if value > _TINY:
                    dissolved[species_id] = value
                    concentrations[species_id] = value / volume_l
        precipitated = inventory.iron - iron
        if precipitated > 1e-12:
            solids["fe(oh)3(s)"] = precipitated
        else:
            solids.pop("fe(oh)3(s)", None)

    # remaining fixed ions
    for species_id, mol in inventory.fixed.items():
        if species_id in ("ag+", "cl-"):
            continue
        dissolved[species_id] = dissolved.get(species_id, 0.0) + mol
        concentrations[species_id] = concentrations.get(species_id, 0.0) + mol / volume_l

    # acid/base systems (copper and iron already handled above)
    for system_id, total in inventory.totals.items():
        if system_id in ("copper", "iron"):
            continue
        system = SYSTEM_BY_ID[system_id]
        for species_id, fraction in zip(system.species, alpha_fractions(system, speciation["h"])):
            value = total * fraction
            if value > _TINY:
                dissolved[species_id] = dissolved.get(species_id, 0.0) + value
                concentrations[species_id] = concentrations.get(species_id, 0.0) + value / volume_l

    # rebuild the full inventory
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
    # water contributes to ionic strength through H+/OH-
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
