#!/usr/bin/env python
"""Export a human-reviewable snapshot of species, reagents and reaction rules.

The HTML report is a self-contained offline dashboard; the optional Excel
workbook uses openpyxl (available in the bundled review environment).  Both
are generated from the live chemcore data, not from a hand-maintained copy.

    python tools/export_review.py
    python tools/export_review.py --no-excel
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from dataclasses import fields
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemcore.catalog import CATEGORIES, REAGENTS  # noqa: E402
from chemcore.elements import ELEMENTS  # noqa: E402
from chemcore.formula import elements_in, parse_formula  # noqa: E402
from chemcore.intensity import ReactionIntensity  # noqa: E402
from chemcore.reaction_classes import FAMILY_ORDER, REACTION_AXIS_VALUES, REACTION_FAMILIES  # noqa: E402
from chemcore.reactions import RULES, ReactionRule, families_for_pair  # noqa: E402
from chemcore.species import (  # noqa: E402
    SPECIES,
    SYSTEM_BY_ID,
    SYSTEM_MEMBERSHIP,
    SYSTEMS,
)

ELEMENTS_BY_SYMBOL = {element.symbol: element for element in ELEMENTS}

HTML_NAME = "chemlab_v7.1_data_review.html"
XLSX_NAME = "chemlab_v7.1_data_review.xlsx"

PHASE_LABELS = {"aq": "水溶液", "s": "固体", "g": "气体", "l": "液体"}
PHASE_ORDER = ("aq", "s", "g", "l")
CATEGORY_LABELS = {
    "acid": "酸", "base": "碱", "salt": "盐", "metal": "金属",
    "nonmetal": "非金属", "metalloid": "类金属", "oxide": "氧化物",
    "hydride": "氢化物", "solvent": "溶剂", "indicator": "指示剂",
    "other": "其他",
}
KIND_LABELS = {
    "solution": "溶液", "solid": "固体", "gas": "气体", "liquid": "液体",
}
RULE_KIND_LABELS = {
    "metal_acid": "金属+酸",
    "carbonate_acid": "碳酸盐+酸",
    "sulfite_acid": "亚硫酸盐+酸",
    "sulfide_acid": "硫化物+酸",
    "oxide_acid": "氧化物+酸",
    "hydroxide_acid": "氢氧化物+酸",
    "oxalate_acid": "草酸盐+酸",
    "phosphate_acid": "磷酸盐+酸",
    "fluoride_acid": "氟化物+酸",
    "displacement": "共用执行分支（置换/络合）",
    "base": "两性碱溶",
    "metal_water": "金属+水",
    "degas": "脱气",
    "precipitate": "Ksp 沉淀",
    "combustion": "燃烧",
    "hydrolysis": "水解",
    "decomposition": "分解",
}
RULE_KIND_ORDER = (
    "metal_acid", "metal_water", "carbonate_acid", "sulfite_acid",
    "sulfide_acid", "oxide_acid", "hydroxide_acid", "oxalate_acid",
    "phosphate_acid", "fluoride_acid", "base", "displacement", "degas",
    "precipitate", "combustion", "hydrolysis", "decomposition",
)
FAMILY_LABELS = {family.id: family.label for family in REACTION_FAMILIES.values()}
INTENSITY_LABELS = {intensity.value: intensity.label for intensity in ReactionIntensity}
INTENSITY_ORDER = tuple(intensity.value for intensity in ReactionIntensity)
CATEGORY_ORDER = tuple(c for c in CATEGORIES if c != "all")
KIND_ORDER = ("solution", "solid", "gas", "liquid")
FIELD_LABELS = {
    "id": "ID id",
    "name": "名称 name",
    "kind": "执行路径 kind",
    "solid": "固体/燃料 solid",
    "ion": "离子 ion",
    "also": "其他产物 also",
    "gas": "气体 gas",
    "gas_per_mol": "气体系数 gas_per_mol",
    "product_solid": "沉淀产物 product_solid",
    "partner_ion": "消耗离子/配体 partner_ion",
    "h_per_mol": "H⁺ 消耗 h_per_mol",
    "base_per_mol": "OH⁻ 消耗 base_per_mol",
    "max_ph": "pH 上限 max_ph",
    "min_ph": "pH 下限 min_ph",
    "rate": "速率 rate",
    "note": "原始备注 note",
    "ion_coeff": "离子系数 ion_coeff",
    "also_coeff": "其他系数 also_coeff",
    "partner_coeff": "消耗系数 partner_coeff",
    "product_solid_coeff": "沉淀系数 product_solid_coeff",
    "co_ion": "协同产物 co_ion",
    "co_ion_coeff": "协同系数 co_ion_coeff",
    "henry": "亨利常数 henry",
    "partner_min_molarity": "浓度下限 partner_min_molarity",
    "partner_max_molarity": "浓度上限 partner_max_molarity",
    "min_temp_c": "温度下限 °C min_temp_c",
    "ksp": "Ksp ksp",
    "family": "反应家族 family",
    "intensity": "烈度 intensity",
    "classifications": "交叉分类 axes",
    "competition_group": "竞争反应组 competition_group",
    "heat_j_per_mol": "放热参数 J/mol heat_j_per_mol",
}
SUB_DIGITS = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
SUP_DIGITS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def _formula_text(formula: str) -> str:
    return formula.translate(SUB_DIGITS)


def _charge_superscript(charge: int) -> str:
    if charge == 0:
        return ""
    digits = "" if abs(charge) == 1 else str(abs(charge)).translate(SUP_DIGITS)
    return f"{digits}{'⁺' if charge > 0 else '⁻'}"


def _charge_label(charge: int) -> str:
    if charge == 0:
        return "0"
    return f"{charge:+d}"


def _phase_suffix(phase: str) -> str:
    return f"({phase})"


def _species_label(species_id: str, *, phase: bool = True) -> str:
    species = SPECIES[species_id]
    text = f"{_formula_text(species.formula)}{_charge_superscript(species.charge)}"
    if phase:
        text += _phase_suffix(species.phase.value)
    return text


def _coefficient(amount: float) -> str:
    if abs(amount - 1.0) < 1e-12:
        return ""
    return f"{amount:g} "


def _terms(parts: list[tuple[float, str]]) -> str:
    return " + ".join(f"{_coefficient(a)}{label}" for a, label in parts if a > 0)


def _element_list(formula: str) -> list[str]:
    symbols = elements_in(formula)
    order = {element.symbol: element.z for element in ELEMENTS}
    return sorted(symbols, key=lambda s: (order.get(s, 999), s))


def _sci_text(value: float | None) -> str:
    if value is None:
        return "—"
    mantissa, exponent = f"{value:.2e}".split("e")
    mantissa = mantissa.rstrip("0").rstrip(".")
    return f"{mantissa} × 10{str(int(exponent)).translate(SUP_DIGITS)}"


def _color_hex(color) -> str:
    if not color:
        return ""
    r, g, b = color
    return f"#{int(r):02x}{int(g):02x}{int(b):02x}"


def _condition_text(rule: ReactionRule) -> str:
    parts: list[str] = []
    if rule.min_ph is not None and rule.max_ph is not None:
        parts.append(f"pH {rule.min_ph:g}–{rule.max_ph:g}")
    elif rule.max_ph is not None:
        parts.append(f"pH ≤ {rule.max_ph:g}")
    elif rule.min_ph is not None:
        parts.append(f"pH ≥ {rule.min_ph:g}")
    if rule.min_temp_c is not None:
        parts.append(f"T ≥ {rule.min_temp_c:g} °C")
    if rule.partner_min_molarity is not None or rule.partner_max_molarity is not None:
        if rule.partner_ion:
            name = _species_label(rule.partner_ion, phase=False)
            if rule.partner_min_molarity is not None and rule.partner_max_molarity is not None:
                parts.append(f"[{name}] {rule.partner_min_molarity:g}–{rule.partner_max_molarity:g} M")
            elif rule.partner_min_molarity is not None:
                parts.append(f"[{name}] ≥ {rule.partner_min_molarity:g} M")
            else:
                parts.append(f"[{name}] < {rule.partner_max_molarity:g} M")
    return "；".join(parts) if parts else "—"


def _precipitate_equation(rule: ReactionRule) -> str:
    reactants: list[tuple[float, str]] = []
    products: list[tuple[float, str]] = []
    if rule.ion:
        reactants.append((rule.ion_coeff, _species_label(rule.ion)))
    if rule.partner_ion:
        reactants.append((rule.partner_coeff, _species_label(rule.partner_ion)))
    if rule.product_solid:
        products.append((rule.product_solid_coeff, _species_label(rule.product_solid)))
    if not reactants or not products:
        return ""
    return f"{_terms(reactants)} → {_terms(products)}"


def _combustion_equation(rule: ReactionRule) -> str:
    reactants: list[tuple[float, str]] = []
    products: list[tuple[float, str]] = []
    if rule.solid:
        reactants.append((1.0, _species_label(rule.solid)))
    if rule.partner_ion:
        reactants.append((rule.partner_coeff, _species_label(rule.partner_ion)))
    if rule.gas:
        products.append((rule.gas_per_mol, _species_label(rule.gas)))
    if rule.co_ion:
        products.append((rule.co_ion_coeff, _species_label(rule.co_ion)))
    if rule.product_solid:
        products.append((rule.product_solid_coeff, _species_label(rule.product_solid)))
    if not reactants or not products:
        return ""
    return f"{_terms(reactants)} → {_terms(products)}"


def _rule_equation(rule: ReactionRule) -> str:
    note = (rule.note or "").replace("->", "→")
    if "→" in note or "⇌" in note:
        return note
    if rule.kind == "precipitate":
        derived = _precipitate_equation(rule)
        if derived:
            return derived
    if rule.kind == "combustion":
        derived = _combustion_equation(rule)
        if derived:
            return derived
    return note


def _rule_fields(rule: ReactionRule) -> dict:
    return {
        field.name: getattr(rule, field.name)
        for field in fields(ReactionRule)
    }


def _system_label(species_id: str) -> tuple[str, str, str]:
    member = SYSTEM_MEMBERSHIP.get(species_id)
    if not member:
        return "", "", ""
    system_id, _index = member
    system = SYSTEM_BY_ID[system_id]
    system_label = f"{system_id} · pKa " + " / ".join(f"{pka:g}" for pka in system.pka)
    return system_id, system_label, " / ".join(f"{pka:g}" for pka in system.pka)


def _reagent_components_text(reagent) -> str:
    basis = {"solution": "每 L stock", "solid": "每 g", "liquid": "每 g", "gas": "每 mol"}[reagent.kind]
    if not reagent.components:
        return f"{basis}：—"
    parts = []
    for species_id, amount in reagent.components:
        parts.append(f"{_species_label(species_id, phase=False)} × {amount:g}")
    return f"{basis}：" + "；".join(parts)


def _sort_key_category(category: str) -> int:
    try:
        return CATEGORY_ORDER.index(category)
    except ValueError:
        return len(CATEGORY_ORDER)


def _balance_residual(rule: ReactionRule) -> dict[str, float] | None:
    """Return atom/charge residual for rules whose explicit fields are complete.

    Acid/base and degassing pathways intentionally omit solvent/proton species,
    so they are marked for manual review instead of being called unbalanced.
    """
    if rule.kind not in {"precipitate", "combustion", "displacement"}:
        return None
    reactants: list[tuple[str, float]] = []
    products: list[tuple[str, float]] = []
    if rule.kind == "precipitate":
        reactants.extend((sid, coeff) for sid, coeff in (
            (rule.ion, rule.ion_coeff), (rule.partner_ion, rule.partner_coeff)
        ) if sid)
        if rule.product_solid:
            products.append((rule.product_solid, rule.product_solid_coeff))
    else:
        if rule.solid:
            reactants.append((rule.solid, 1.0))
        if rule.partner_ion:
            reactants.append((rule.partner_ion, rule.partner_coeff))
        products.extend((sid, coeff) for sid, coeff in (
            (rule.ion, rule.ion_coeff), (rule.also, rule.also_coeff),
            (rule.gas, rule.gas_per_mol), (rule.product_solid, rule.product_solid_coeff),
            (rule.co_ion, rule.co_ion_coeff),
        ) if sid)

    totals = (defaultdict(float), defaultdict(float))
    for side, terms in enumerate((reactants, products)):
        for species_id, coefficient in terms:
            species = SPECIES[species_id]
            for element, count in parse_formula(species.formula).items():
                totals[side][element] += count * coefficient
            totals[side]["charge"] += species.charge * coefficient
    residual = {
        key: totals[0][key] - totals[1][key]
        for key in set(totals[0]) | set(totals[1])
        if abs(totals[0][key] - totals[1][key]) > 1e-8
    }
    return residual


def _rule_pair(rule: ReactionRule) -> tuple[str, str] | None:
    if rule.family == "metal_acid" and rule.solid:
        return rule.solid, "h+"
    if rule.family == "metal_water" and rule.solid:
        return rule.solid, "h2o"
    if rule.family.startswith("acid_") and rule.solid:
        return "h+", rule.solid
    if rule.family == "amphoteric_base" and rule.solid:
        return rule.solid, "oh-"
    if rule.family == "precipitation" and rule.ion and rule.partner_ion:
        return rule.ion, rule.partner_ion
    if rule.family in {
        "metal_displacement", "fe3_oxidation", "halogen_displacement",
        "combustion", "complexation",
    } and rule.solid and rule.partner_ion:
        return rule.solid, rule.partner_ion
    return None


def _logic_review_rows() -> tuple[list[dict], dict]:
    """Run structural checks and produce explicit manual-review work items."""
    rows: list[dict] = []

    def add(severity: str, area: str, subject: str, finding: str,
            evidence: str = "", rule_id: str = "", source: str = "") -> None:
        rows.append({
            "severity": severity, "area": area, "subject": subject,
            "finding": finding, "evidence": evidence, "rule_id": rule_id,
            "source": source,
        })

    family_ids = set(REACTION_FAMILIES)
    modes = {rule.kind for rule in RULES}
    unknown_refs = 0
    bad_fields = 0
    formula_checked = 0
    component_refs_checked = 0
    explicit_checked = 0
    explicit_balanced = 0
    pair_checked = 0
    pair_aligned = 0
    manual_stoich = 0

    ids = [rule.id for rule in RULES]
    for duplicate in sorted(key for key, count in Counter(ids).items() if count > 1):
        add("error", "注册", duplicate, "规则 ID 重复", "同一 ID 会让筛选和追踪产生歧义", duplicate, "chemcore/reactions.py")
    for mode in sorted(modes):
        families = sorted({rule.family for rule in RULES if rule.kind == mode})
        if len(families) > 1:
            add(
                "review", "分类/执行", mode,
                "一个执行路径承载多个化学家族；逐项检查分派条件是否仍清晰",
                "家族：" + "、".join(FAMILY_LABELS.get(item, item) for item in families),
                source="chemcore/reactions.py",
            )

    for rule in RULES:
        if rule.family not in family_ids:
            add("error", "家族注册", rule.name, "规则引用了未登记家族", rule.family, rule.id, "chemcore/reactions.py")
        refs = [rule.solid, rule.ion, rule.also, rule.gas, rule.product_solid, rule.partner_ion, rule.co_ion]
        missing = [item for item in refs if item and item not in SPECIES]
        if missing:
            unknown_refs += 1
            add("error", "物种引用", rule.name, "规则引用了不存在的物种", ", ".join(missing), rule.id, "chemcore/reactions.py")
        if rule.rate < 0 or (rule.ksp is not None and rule.ksp <= 0):
            bad_fields += 1
            add("error", "参数约束", rule.name, "速率或 Ksp 超出允许范围", f"rate={rule.rate}; Ksp={rule.ksp}", rule.id, "chemcore/reactions.py")
        if rule.min_ph is not None and rule.max_ph is not None and rule.min_ph > rule.max_ph:
            bad_fields += 1
            add("error", "条件约束", rule.name, "pH 下限高于上限", f"{rule.min_ph:g} > {rule.max_ph:g}", rule.id, "chemcore/reactions.py")
        if (rule.partner_min_molarity is not None and rule.partner_max_molarity is not None
                and rule.partner_min_molarity >= rule.partner_max_molarity):
            bad_fields += 1
            add("error", "条件约束", rule.name, "浓度窗口为空或倒置", rule.id, rule.id, "chemcore/reactions.py")

        pair = _rule_pair(rule)
        if pair:
            matched = families_for_pair(*pair)
            pair_checked += 1
            if rule.family in matched:
                pair_aligned += 1
            else:
                add("error", "家族匹配", rule.name, "具体规则与类级配对器不一致",
                    f"pair={pair[0]} + {pair[1]}; returned={matched}", rule.id,
                    "chemcore/reaction_classes.py")

        residual = _balance_residual(rule)
        if residual is None:
            manual_stoich += 1
            add("review", "计量守恒", rule.name,
                "规则字段省略了参与反应的溶剂、H⁺/OH⁻ 或气液平衡物种；需按完整净离子方程人工复核",
                f"mode={rule.kind}; family={rule.family}; note={rule.note}", rule.id,
                "chemcore/reactions.py")
        else:
            explicit_checked += 1
            if not residual:
                explicit_balanced += 1
            else:
                pretty = ", ".join(f"{key}: {value:+g}" for key, value in sorted(residual.items()))
                add("error", "计量守恒", rule.name, "显式反应式元素或电荷不守恒",
                    pretty, rule.id, "chemcore/reactions.py")

    for species in SPECIES.values():
        try:
            calculated_mass = parse_formula(species.formula)
            formula_checked += 1
        except ValueError:
            add("review", "物种数据", species.name, "化学式不是元素组成式，不能自动校验摩尔质量",
                f"formula={species.formula}; 当前列为非化学式/混合物描述需人工确认",
                species.id, "chemcore/species.py")
            continue
        expected_mass = sum(
            ELEMENTS_BY_SYMBOL[symbol].atomic_mass * amount
            for symbol, amount in calculated_mass.items()
        )
        if abs(expected_mass - species.molar_mass) > 0.02:
            add("error", "物种数据", species.name, "登记摩尔质量与化学式计算值不一致",
                f"formula={species.formula}; calculated={expected_mass:.5f}; stored={species.molar_mass:.5f}",
                species.id, "chemcore/species.py; chemcore/elements.py")
        if species.epsilon < 0 or (species.density is not None and species.density <= 0):
            add("error", "物种数据", species.name, "光谱参数或密度超出允许范围",
                f"epsilon={species.epsilon}; density={species.density}", species.id, "chemcore/species.py")

    for reagent in REAGENTS:
        missing_components = [species_id for species_id, _amount in reagent.components if species_id not in SPECIES]
        if missing_components:
            add("error", "试剂组成", reagent.name, "组成引用了未登记物种",
                ", ".join(missing_components), reagent.id, "chemcore/catalog.py")
        else:
            component_refs_checked += len(reagent.components)

    used_families = {rule.family for rule in RULES}
    for family_id in sorted(family_ids - used_families):
        if REACTION_FAMILIES[family_id].execution_mode == "equilibrium":
            continue
        add("review", "家族覆盖", family_id, "有家族定义但没有具体规则", "检查是否是有意预留", source="chemcore/reaction_classes.py")

    # Whole-model checks are shown as rows so the review tab remains auditable.
    rows.extend([
        {"severity": "pass" if explicit_checked == explicit_balanced else "error",
         "area": "汇总校验", "subject": "显式方程守恒",
         "finding": f"{explicit_balanced}/{explicit_checked} 条显式规则通过元素与电荷守恒检查",
         "evidence": "仅检查字段完整表达的沉淀、燃烧及置换/络合规则；其他规则不会被误判为不守恒",
         "rule_id": "", "source": "tools/export_review.py"},
        {"severity": "pass" if pair_checked == pair_aligned else "error",
         "area": "汇总校验", "subject": "家族匹配",
         "finding": f"{pair_aligned}/{pair_checked} 条可配对规则与类级匹配器一致",
         "evidence": "氧化性酸需要金属、H⁺、NO₃⁻ 三方条件；脱气为单物种过程，列作上下文规则",
         "rule_id": "", "source": "tools/export_review.py"},
        {"severity": "review", "area": "模型边界", "subject": "酸碱规则计量式",
         "finding": f"{manual_stoich} 条规则依赖未显式写入规则字段的酸碱/溶剂物种",
         "evidence": "请结合 h_per_mol、base_per_mol、反应备注与 equilibrium 求解核对净离子式",
         "rule_id": "", "source": "chemcore/reactions.py + chemcore/equilibrium.py"},
        {"severity": "review", "area": "模型边界", "subject": "Ksp 求解策略",
         "finding": "Ag(I) 卤化物/拟卤化物与金属氢氧化物由平衡求解；其他多种沉淀按 Ksp 顺序贪心处理",
         "evidence": "共享离子的多固相竞争属于近似；查看 chemistry/equilibrium.py 与 reactions.precipitate()",
         "rule_id": "", "source": "chemcore/equilibrium.py; chemcore/reactions.py"},
        {"severity": "review", "area": "模型边界", "subject": "事件烈度",
         "finding": "规则本征烈度与实际进度速率、温度共同给出可视化事件烈度",
         "evidence": "用于气泡/液面现象，不是反应热或安全性结论",
         "rule_id": "", "source": "chemcore/reaction_model.py; chemcore/phenomena.py"},
    ])
    summary = {
        "checks": len(rows), "errors": sum(row["severity"] == "error" for row in rows),
        "reviews": sum(row["severity"] == "review" for row in rows),
        "explicit_checked": explicit_checked, "explicit_balanced": explicit_balanced,
        "pair_checked": pair_checked, "pair_aligned": pair_aligned,
        "manual_stoich": manual_stoich, "unknown_refs": unknown_refs,
        "bad_fields": bad_fields, "formula_checked": formula_checked,
        "component_refs_checked": component_refs_checked,
    }
    rows.sort(key=lambda row: ({"error": 0, "review": 1, "pass": 2}.get(row["severity"], 3), row["area"], row["subject"]))
    return rows, summary


def build_data() -> dict:
    """Create the normalized dictionary consumed by the HTML and Excel writers."""
    species_rows = []
    for species in SPECIES.values():
        system_id, system_label, system_pka = _system_label(species.id)
        charge_class = "cation" if species.charge > 0 else ("anion" if species.charge < 0 else "neutral")
        search = " ".join(
            str(part) for part in (
                species.id, species.name, species.formula, species.phase.value,
                species.hazard or "", system_id, system_label,
            )
        ).lower()
        species_rows.append({
            "id": species.id,
            "name": species.name,
            "formula": species.formula,
            "formula_fmt": _formula_text(species.formula),
            "charge": species.charge,
            "charge_label": _charge_label(species.charge),
            "charge_sup": _charge_superscript(species.charge),
            "charge_type": charge_class,
            "phase": species.phase.value,
            "phase_label": PHASE_LABELS.get(species.phase.value, species.phase.value),
            "molar_mass": species.molar_mass,
            "color": list(species.color) if species.color else None,
            "color_hex": _color_hex(species.color),
            "epsilon": species.epsilon,
            "density": species.density,
            "hazard": species.hazard,
            "system_id": system_id,
            "system_label": system_label,
            "system_pka": system_pka,
            "elements": _element_list(species.formula),
            "search": search,
        })
    species_rows.sort(key=lambda row: (row["name"].lower(), row["id"]))

    reagent_rows = []
    for reagent in REAGENTS:
        components = [
            {
                "id": species_id,
                "amount": amount,
                "label": _species_label(species_id, phase=False),
            }
            for species_id, amount in reagent.components
        ]
        search = " ".join(
            str(part) for part in (
                reagent.id, reagent.name, reagent.formula, reagent.category,
                reagent.kind, reagent.hazard or "",
                " ".join(item["id"] + " " + item["label"] for item in components),
                reagent.solvent or "",
                " ".join(_element_list(reagent.formula)),
            )
        ).lower()
        reagent_rows.append({
            "id": reagent.id,
            "name": reagent.name,
            "formula": reagent.formula,
            "formula_fmt": _formula_text(reagent.formula),
            "category": reagent.category,
            "category_label": CATEGORY_LABELS.get(reagent.category, reagent.category),
            "kind": reagent.kind,
            "kind_label": KIND_LABELS.get(reagent.kind, reagent.kind),
            "density": reagent.density,
            "stock_molarity": reagent.stock_molarity,
            "stock_text": f"{reagent.stock_molarity:g} M" if reagent.kind == "solution" else "—",
            "components": components,
            "components_text": _reagent_components_text(reagent),
            "solvent": reagent.solvent,
            "solvent_label": _species_label(reagent.solvent, phase=False) if reagent.solvent else "—",
            "color": list(reagent.color) if reagent.color else None,
            "color_hex": _color_hex(reagent.color),
            "opacity": reagent.opacity,
            "hazard": reagent.hazard,
            "molar_mass": reagent.molar_mass,
            "elements": _element_list(reagent.formula),
            "search": search,
        })
    reagent_rows.sort(key=lambda row: (_sort_key_category(row["category"]), row["name"].lower(), row["id"]))

    rule_rows = []
    for rule in RULES:
        fields_dict = _rule_fields(rule)
        referenced = [
            rule.solid, rule.ion, rule.also, rule.gas, rule.product_solid,
            rule.partner_ion, rule.co_ion,
        ]
        rule_elements: set[str] = set()
        rule_species_text: list[str] = []
        for ref in referenced:
            if not ref:
                continue
            rule_elements.update(_element_list(SPECIES[ref].formula))
            rule_species_text.append(_species_label(ref))
        equation = _rule_equation(rule)
        condition = _condition_text(rule)
        search = " ".join(
            str(part) for part in (
                rule.id, rule.name, rule.kind, RULE_KIND_LABELS.get(rule.kind, ""),
                rule.family, FAMILY_LABELS.get(rule.family, ""),
                " ".join(rule.classifications), rule.competition_group or "",
                rule.intensity.value, rule.intensity.label,
                equation, rule.note, condition, " ".join(rule_species_text),
                " ".join(sorted(rule_elements)),
            )
        ).lower()
        rule_rows.append({
            "id": rule.id,
            "name": rule.name,
            "kind": rule.kind,
            "kind_label": RULE_KIND_LABELS.get(rule.kind, rule.kind),
            "family": rule.family,
            "family_label": FAMILY_LABELS.get(rule.family, rule.family),
            "intensity": rule.intensity.value,
            "intensity_label": rule.intensity.label,
            "equation": equation,
            "note": rule.note,
            "condition_text": condition,
            "ksp": rule.ksp,
            "ksp_text": _sci_text(rule.ksp),
            "rate": rule.rate,
            "elements": sorted(
                rule_elements,
                key=lambda symbol: ({e.symbol: e.z for e in ELEMENTS}.get(symbol, 999), symbol),
            ),
            "search": search,
            "fields": fields_dict,
        })
    order = {kind: index for index, kind in enumerate(RULE_KIND_ORDER)}
    rule_rows.sort(key=lambda row: (order.get(row["kind"], 99), row["id"]))

    counts = Counter(rule["kind"] for rule in rule_rows)
    rule_kinds = sorted(
        ({"key": kind, "label": RULE_KIND_LABELS.get(kind, kind), "count": count}
         for kind, count in counts.items()),
        key=lambda item: (-item["count"], item["key"]),
    )
    reagent_category_counts = Counter(row["category"] for row in reagent_rows)
    reagent_kind_counts = Counter(row["kind"] for row in reagent_rows)
    species_phase_counts = Counter(row["phase"] for row in species_rows)
    element_reagent_counts = Counter(
        symbol for row in reagent_rows for symbol in row["elements"]
    )

    counts_meta = {
        "species": len(species_rows),
        "reagents": len(reagent_rows),
        "rules": len(rule_rows),
        "families": len(REACTION_FAMILIES),
        "elements": len(ELEMENTS),
        "stable_nuclides": sum(len(element.stable_isotopes) for element in ELEMENTS),
        "systems": len(SYSTEMS),
        "elements_ge3": sum(1 for element in ELEMENTS if element_reagent_counts[element.symbol] >= 3),
        "precipitate": counts.get("precipitate", 0),
        "combustion": counts.get("combustion", 0),
        "hno3": sum(1 for rule in RULES if rule.kind == "metal_acid" and rule.partner_ion == "no3-"),
        "halogen": sum(1 for rule in RULES if rule.kind == "displacement" and rule.co_ion in {"br2", "i2"}),
        "complex": sum(1 for rule in RULES if rule.kind == "displacement" and rule.partner_ion in {"nh3", "scn-"}),
        "acid_dissolution": sum(
            1 for rule in RULES if rule.kind in {"oxalate_acid", "phosphate_acid", "fluoride_acid"}
        ),
    }
    counts_meta["new_rules"] = (
        counts_meta["precipitate"] + counts_meta["combustion"] + counts_meta["hno3"]
        + counts_meta["halogen"] + counts_meta["complex"] + counts_meta["acid_dissolution"]
    )

    systems = []
    for system in sorted(SYSTEMS, key=lambda item: item.id):
        systems.append({
            "id": system.id,
            "members_text": " / ".join(_species_label(species_id, phase=False) for species_id in system.species),
            "pka_text": " / ".join(f"{pka:g}" for pka in system.pka),
        })

    meta = {
        "title": "ChemLab v7.1 — 物种 / 试剂 / 反应规则审查",
        "subtitle": "chemcore data snapshot",
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "counts": counts_meta,
        "category_labels": CATEGORY_LABELS,
        "kind_labels": KIND_LABELS,
        "phase_labels": PHASE_LABELS,
        "rule_kind_labels": RULE_KIND_LABELS,
        "category_order": list(CATEGORY_ORDER),
        "kind_order": list(KIND_ORDER),
        "phase_order": list(PHASE_ORDER),
        "rule_kind_order": list(RULE_KIND_ORDER),
        "family_labels": FAMILY_LABELS,
        "family_order": list(FAMILY_ORDER),
        "family_execution_modes": {key: family.execution_mode for key, family in REACTION_FAMILIES.items()},
        "reaction_axis_values": {axis: sorted(values) for axis, values in REACTION_AXIS_VALUES.items()},
        "intensity_labels": INTENSITY_LABELS,
        "intensity_order": list(INTENSITY_ORDER),
        "field_labels": FIELD_LABELS,
        "rule_field_order": [field.name for field in fields(ReactionRule)],
    }
    charts = {
        "reagent_categories": [
            {"key": category, "label": CATEGORY_LABELS.get(category, category), "count": count}
            for category, count in sorted(
                reagent_category_counts.items(), key=lambda item: (-item[1], item[0])
            )
        ],
        "reagent_kinds": [
            {"key": kind, "label": KIND_LABELS.get(kind, kind), "count": count}
            for kind, count in sorted(
                reagent_kind_counts.items(), key=lambda item: (-item[1], item[0])
            )
        ],
        "species_phases": [
            {"key": phase, "label": PHASE_LABELS.get(phase, phase), "count": count}
            for phase, count in sorted(
                species_phase_counts.items(), key=lambda item: (-item[1], item[0])
            )
        ],
        "rule_kinds": rule_kinds,
        "rule_families": [
            {
                "key": family_id,
                "label": FAMILY_LABELS.get(family_id, family_id),
                "count": count,
            }
            for family_id, count in sorted(
                Counter(row["family"] for row in rule_rows).items(),
                key=lambda item: (-item[1], item[0]),
            )
        ],
        "rule_intensities": [
            {
                "key": intensity,
                "label": INTENSITY_LABELS.get(intensity, intensity),
                "count": count,
            }
            for intensity, count in sorted(
                Counter(row["intensity"] for row in rule_rows).items(),
                key=lambda item: (-item[1], item[0]),
            )
        ],
    }
    logic_rows, logic_summary = _logic_review_rows()

    assert len(species_rows) == len(SPECIES), "species export is incomplete"
    assert len(reagent_rows) == len(REAGENTS), "reagent export is incomplete"
    assert len(rule_rows) == len(RULES), "rule export is incomplete"
    return {
        "meta": meta,
        "charts": charts,
        "species": species_rows,
        "reagents": reagent_rows,
        "rules": rule_rows,
        "logic_checks": logic_rows,
        "logic_summary": logic_summary,
        "systems": systems,
        "elements": [
            {"symbol": element.symbol, "name": element.name, "z": element.z}
            for element in sorted(ELEMENTS, key=lambda item: item.z)
        ],
    }


def write_html(data: dict, path: Path) -> None:
    template_path = Path(__file__).with_name("review_template.html")
    html = template_path.read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/")
    if "/*__DATA_JSON__*/" not in html:
        raise RuntimeError("review_template.html is missing the data placeholder")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html.replace("/*__DATA_JSON__*/", payload), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(ROOT / "review"), help="output directory (default: review/)")
    parser.add_argument("--no-excel", action="store_true", help="write only the HTML report")
    args = parser.parse_args()

    data = build_data()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    html_path = out / HTML_NAME
    write_html(data, html_path)
    print(f"wrote {html_path}")
    print(
        "data: "
        f"{data['meta']['counts']['species']} species, "
        f"{data['meta']['counts']['reagents']} reagents, "
        f"{data['meta']['counts']['rules']} rules"
    )

    if not args.no_excel:
        try:
            from review_excel import write_workbook
        except ImportError as exc:  # pragma: no cover - depends on the interpreter
            print(f"Excel skipped: openpyxl is not available in this Python ({exc})")
        else:
            xlsx_path = out / XLSX_NAME
            write_workbook(data, xlsx_path)
            print(f"wrote {xlsx_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
