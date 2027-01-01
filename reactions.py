"""Reaction registry.

The planner asked for "a reaction registry rather than hardcoded reaction
conditions".  Each rule is data: which solid dissolves, which ion it yields,
whether gas is released, at what pH, and how fast.  The engine turns a rule into
an extent (mol) limited by the solid present, by the acid actually available
(``proton_capacity_mol`` from the equilibrium solver) and by a surface-area based
rate.

What is deliberately *not* a rule: neutralisation, indicator colour and
precipitation.  Those are equilibria and are solved exactly by
``chemcore.equilibrium``.  Rules cover what is kinetically controlled: metal and
carbonate dissolution, cementation (displacement) and CO2 degassing.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .species import SPECIES

#: Henry constant for CO2 in water at 25 C, mol / (L * kPa)
HENRY_CO2 = 3.4e-4
P_ATM = 101.325


@dataclass(frozen=True, slots=True)
class ReactionRule:
    id: str
    name: str
    kind: str                       # metal_acid | carbonate_acid | displacement | degas
    solid: str | None = None
    ion: str | None = None          # dissolved product ion
    also: str | None = None         # second dissolved/neutral product (h2co3)
    gas: str | None = None
    gas_per_mol: float = 1.0
    product_solid: str | None = None
    partner_ion: str | None = None  # for displacement
    h_per_mol: float = 2.0
    max_ph: float | None = None
    min_ph: float | None = None
    rate: float = 0.02              # mol/(s * mol^(2/3))
    note: str = ""


RULES: tuple[ReactionRule, ...] = (
    ReactionRule(
        "zinc_hcl", "Zinc in acid", "metal_acid",
        solid="zn(s)", ion="zn2+", gas="h2(g)", h_per_mol=2.0, max_ph=4.5,
        rate=0.030, note="Zn + 2 H+ -> Zn2+ + H2",
    ),
    ReactionRule(
        "iron_hcl", "Iron in acid", "metal_acid",
        solid="fe(s)", ion="fe2+", gas="h2(g)", h_per_mol=2.0, max_ph=4.5,
        rate=0.022, note="Fe + 2 H+ -> Fe2+ + H2",
    ),
    ReactionRule(
        "calcite_hcl", "Carbonate attacked by acid", "carbonate_acid",
        solid="caco3(s)", ion="ca2+", also="h2co3", h_per_mol=2.0, max_ph=5.8,
        rate=0.030, note="CaCO3 + 2 H+ -> Ca2+ + H2CO3 -> CO2 + H2O",
    ),
    ReactionRule(
        "zinc_cementation", "Zinc displaces copper", "displacement",
        solid="zn(s)", ion="zn2+", partner_ion="cu2+", product_solid="cu(s)",
        rate=0.020, note="Zn + Cu2+ -> Zn2+ + Cu",
    ),
    ReactionRule(
        "iron_cementation", "Iron displaces copper", "displacement",
        solid="fe(s)", ion="fe2+", partner_ion="cu2+", product_solid="cu(s)",
        rate=0.012, note="Fe + Cu2+ -> Fe2+ + Cu",
    ),
    ReactionRule(
        "co2_degas", "Carbon dioxide evolution", "degas",
        also="h2co3", gas="co2(g)", rate=8.0,
        note="H2CO3 -> CO2(g) + H2O (Henry oversaturation)",
    ),
)


@dataclass(slots=True)
class ReactionEvent:
    rule_id: str
    name: str
    extent_mol: float
    gas: str | None = None
    note: str = ""

    @property
    def progress(self) -> str:
        return f"{self.name}: {self.extent_mol * 1000:.2f} mmol"


@dataclass(slots=True)
class ReactionReport:
    events: list[ReactionEvent] = field(default_factory=list)
    gas_rate_mol_s: float = 0.0

    @property
    def active(self) -> bool:
        return bool(self.events)


def _surface(solid_mol: float, grind_factor: float) -> float:
    """Reactive surface proxy: mass^(2/3), increased by grinding."""
    return max(0.0, solid_mol) ** (2.0 / 3.0) * grind_factor


def _extent(
    rule: ReactionRule,
    *,
    solid_mol: float,
    ph: float,
    proton_capacity: float,
    partner_mol: float,
    grind_factor: float,
    dt: float,
) -> float:
    if dt <= 0:
        return 0.0

    if rule.kind == "degas":
        # driven by CO2 supersaturation in the liquid
        liquid_mol = solid_mol  # for degas, "solid_mol" is the dissolved h2co3
        return liquid_mol  # handled by the caller with volume

    if rule.max_ph is not None and ph > rule.max_ph:
        return 0.0
    if rule.min_ph is not None and ph < rule.min_ph:
        return 0.0
    if solid_mol <= 0:
        return 0.0

    limit = solid_mol
    if rule.kind in ("metal_acid", "carbonate_acid"):
        acid = max(0.0, proton_capacity) / max(1e-9, rule.h_per_mol)
        limit = min(limit, acid)
    elif rule.kind == "displacement":
        limit = min(limit, max(0.0, partner_mol))

    rate = rule.rate * _surface(solid_mol, grind_factor) * dt
    return max(0.0, min(limit, rate))


def apply(
    contents: dict[str, float],
    volume_ml: float,
    ph: float,
    proton_capacity: float,
    dt: float,
    grind_factor: float = 1.0,
) -> ReactionReport:
    """Advance every applicable rule by ``dt`` seconds.

    Mutates ``contents`` in place and returns what happened.
    """
    report = ReactionReport()
    if volume_ml <= 0 or dt <= 0:
        return report

    volume_l = volume_ml / 1000.0
    for rule in RULES:
        if rule.kind == "degas":
            dissolved = contents.get(rule.also or "", 0.0)
            if dissolved <= 1e-9:
                continue
            p_co2 = (dissolved / volume_l) / HENRY_CO2
            if p_co2 <= P_ATM:
                continue
            excess_fraction = 1.0 - P_ATM / p_co2
            # rate is per second; cap so we never overshoot the saturation point
            extent = dissolved * excess_fraction * min(1.0, rule.rate * dt)
            if extent <= 1e-12:
                continue
            contents[rule.also] = dissolved - extent
            if contents[rule.also] <= 1e-15:
                contents.pop(rule.also, None)
            contents[rule.gas] = contents.get(rule.gas, 0.0) + extent
            report.events.append(
                ReactionEvent(rule.id, rule.name, extent, gas=rule.gas, note=rule.note)
            )
            report.gas_rate_mol_s += extent / dt
            continue

        solid_mol = contents.get(rule.solid or "", 0.0)
        partner_mol = contents.get(rule.partner_ion or "", 0.0)
        extent = _extent(
            rule,
            solid_mol=solid_mol,
            ph=ph,
            proton_capacity=proton_capacity,
            partner_mol=partner_mol,
            grind_factor=grind_factor,
            dt=dt,
        )
        if extent <= 1e-12:
            continue

        contents[rule.solid] = solid_mol - extent
        if contents[rule.solid] <= 1e-15:
            contents.pop(rule.solid, None)

        if rule.ion:
            contents[rule.ion] = contents.get(rule.ion, 0.0) + extent
        if rule.also:
            contents[rule.also] = contents.get(rule.also, 0.0) + extent
        if rule.partner_ion:
            remaining = contents.get(rule.partner_ion, 0.0) - extent
            if remaining > 1e-15:
                contents[rule.partner_ion] = remaining
            else:
                contents.pop(rule.partner_ion, None)
        if rule.product_solid:
            contents[rule.product_solid] = contents.get(rule.product_solid, 0.0) + extent
        if rule.gas:
            gas_mol = extent * rule.gas_per_mol
            contents[rule.gas] = contents.get(rule.gas, 0.0) + gas_mol
            report.gas_rate_mol_s += gas_mol / dt

        report.events.append(
            ReactionEvent(rule.id, rule.name, extent, gas=rule.gas, note=rule.note)
        )

    return report


def describe(rule_id: str) -> str:
    for rule in RULES:
        if rule.id == rule_id:
            return rule.note or rule.name
    return rule_id


# sanity: every species referenced by a rule exists
for _rule in RULES:
    for _ref in (_rule.solid, _rule.ion, _rule.also, _rule.gas, _rule.product_solid, _rule.partner_ion):
        if _ref is not None:
            assert _ref in SPECIES, f"{_rule.id}: unknown species {_ref}"
