"""Chinese display names for the simulator's complete reagent and apparatus catalog."""

from __future__ import annotations

import re

from chemcore.catalog import ApparatusDef, Reagent
from chemcore.elements import ELEMENTS
from chemcore.formula import parse_formula


ELEMENT_ZH = {
    "H": "氢", "He": "氦", "Li": "锂", "Be": "铍", "B": "硼", "C": "碳", "N": "氮", "O": "氧", "F": "氟", "Ne": "氖",
    "Na": "钠", "Mg": "镁", "Al": "铝", "Si": "硅", "P": "磷", "S": "硫", "Cl": "氯", "Ar": "氩", "K": "钾", "Ca": "钙",
    "Sc": "钪", "Ti": "钛", "V": "钒", "Cr": "铬", "Mn": "锰", "Fe": "铁", "Co": "钴", "Ni": "镍", "Cu": "铜", "Zn": "锌",
    "Ga": "镓", "Ge": "锗", "As": "砷", "Se": "硒", "Br": "溴", "Kr": "氪", "Rb": "铷", "Sr": "锶", "Y": "钇", "Zr": "锆",
    "Nb": "铌", "Mo": "钼", "Ru": "钌", "Rh": "铑", "Pd": "钯", "Ag": "银", "Cd": "镉", "In": "铟", "Sn": "锡", "Sb": "锑",
    "Te": "碲", "I": "碘", "Xe": "氙", "Cs": "铯", "Ba": "钡", "La": "镧", "Ce": "铈", "Pr": "镨", "Nd": "钕", "Sm": "钐",
    "Eu": "铕", "Gd": "钆", "Tb": "铽", "Dy": "镝", "Ho": "钬", "Er": "铒", "Tm": "铥", "Yb": "镱", "Lu": "镥", "Hf": "铪",
    "Ta": "钽", "W": "钨", "Re": "铼", "Os": "锇", "Ir": "铱", "Pt": "铂", "Au": "金", "Hg": "汞", "Tl": "铊", "Pb": "铅", "Bi": "铋",
}

ELEMENT_EN_ZH = {
    "hydrogen": "氢", "helium": "氦", "lithium": "锂", "beryllium": "铍", "boron": "硼", "carbon": "碳",
    "nitrogen": "氮", "oxygen": "氧", "fluorine": "氟", "neon": "氖", "sodium": "钠", "magnesium": "镁",
    "aluminium": "铝", "aluminum": "铝", "silicon": "硅", "phosphorus": "磷", "sulfur": "硫", "sulphur": "硫",
    "chlorine": "氯", "argon": "氩", "potassium": "钾", "calcium": "钙", "scandium": "钪", "titanium": "钛",
    "vanadium": "钒", "chromium": "铬", "manganese": "锰", "iron": "铁", "cobalt": "钴", "nickel": "镍",
    "copper": "铜", "zinc": "锌", "gallium": "镓", "germanium": "锗", "arsenic": "砷", "selenium": "硒",
    "bromine": "溴", "krypton": "氪", "rubidium": "铷", "strontium": "锶", "yttrium": "钇", "zirconium": "锆",
    "niobium": "铌", "molybdenum": "钼", "ruthenium": "钌", "rhodium": "铑", "palladium": "钯", "silver": "银",
    "cadmium": "镉", "indium": "铟", "tin": "锡", "antimony": "锑", "tellurium": "碲", "iodine": "碘",
    "xenon": "氙", "cesium": "铯", "caesium": "铯", "barium": "钡", "lanthanum": "镧", "cerium": "铈",
    "praseodymium": "镨", "neodymium": "钕", "samarium": "钐", "europium": "铕", "gadolinium": "钆", "terbium": "铽",
    "dysprosium": "镝", "holmium": "钬", "erbium": "铒", "thulium": "铥", "ytterbium": "镱", "lutetium": "镥",
    "hafnium": "铪", "tantalum": "钽", "tungsten": "钨", "rhenium": "铼", "osmium": "锇", "iridium": "铱",
    "platinum": "铂", "gold": "金", "mercury": "汞", "thallium": "铊", "lead": "铅", "bismuth": "铋",
}
ELEMENT_INFO_EN = {element.name.lower(): element for element in ELEMENTS}

APPARATUS_ZH = {
    "beaker_250": "烧杯 (250 mL)", "erlenmeyer_250": "锥形瓶", "round_flask": "多颈圆底烧瓶",
    "volumetric_flask": "容量瓶 (250 mL)", "grad_cylinder": "量筒 (100 mL)", "burette": "滴定管 (50 mL)",
    "pipette": "刻度移液管 (10 mL)", "test_tube": "试管 (30 mL)", "dewar_flask": "杜瓦真空瓶",
    "condenser": "利比希回流冷凝管", "bunsen": "本生灯", "glass_plug": "磨口玻璃塞", "rubber_plug": "橡胶塞",
    "glass_tube": "弯曲导气管", "pump": "蠕动输液泵", "balance": "分析天平 (0.00 g)", "thermometer": "玻璃温度计",
    "pressure_gauge": "波登压力表", "grinder": "研钵与研杵", "petri_dish": "培养皿 / 表面皿 (40 mL)",
    "filter_funnel": "过滤漏斗与滤纸 (100 mL)", "sep_funnel": "分液漏斗 (150 mL)", "desiccator": "玻璃干燥器 (200 mL)",
    "weigh_bottle": "称量瓶 (30 mL)", "evap_dish": "蒸发皿 (60 mL)", "soxhlet": "索氏提取器 (120 mL)",
    "stopcock_adapter": "聚四氟乙烯旋塞阀", "boiling_tube": "沸腾管 (30 mL)", "florence_flask": "平底烧瓶 (500 mL)",
    "pear_flask": "梨形烧瓶 (100 mL)", "two_neck_flask": "双颈圆底烧瓶 (250 mL)", "watch_glass": "表面皿 (20 mL)",
    "crystallizing_dish": "结晶皿 (150 mL)", "reagent_bottle": "试剂瓶 (250 mL)", "dropping_bottle": "滴瓶 (60 mL)",
    "vol_pipette": "单标线移液管 (10 mL)", "grad_pipette": "刻度移液管 (10 mL)", "pasteur_pipette": "巴斯德吸管 (3 mL)",
    "gas_syringe": "气体注射器 (100 mL)", "addition_funnel": "恒压滴液漏斗 (100 mL)",
    "buchner_funnel": "布氏漏斗 (100 mL)", "thistle_funnel": "长颈漏斗 (35 mL)", "chrom_column": "色谱柱 (25 mL)",
    "gas_washing": "洗气瓶 / 德雷克塞尔瓶 (100 mL)", "crucible": "瓷坩埚 (30 mL)", "crucible_lid": "带盖坩埚 (30 mL)",
    "ceramic_boat": "燃烧舟 / 称量舟", "allihn_condenser": "球形冷凝管", "graham_condenser": "蛇形冷凝管",
    "distillation_head": "蒸馏头", "vacuum_adapter": "真空接引管", "thermometer_adapter": "温度计接头",
    "dean_stark": "迪安-斯塔克水分离器", "glass_retort": "玻璃曲颈甑", "glass_adapter": "磨口玻璃连接接头",
    "drying_tube": "氯化钙干燥管", "retort_frame": "铁架台", "utility_clamp": "三爪万能夹",
    "ring_mat": "铁环与金属丝网", "stir_rod": "玻璃搅拌棒", "probe": "数字温度 / pH / 电导率探头",
    "chromatography_jar": "色谱展开缸", "ampoule": "密封玻璃安瓿瓶", "bell_jar": "玻璃钟罩",
    "cuvette": "分光光度计比色皿", "eudiometer": "量气管 (100 mL)", "fermentation_lock": "发酵水封",
    "gas_bubbler": "气体鼓泡瓶 / 洗气瓶", "glass_aspirator": "玻璃抽气瓶", "hydrometer": "液体密度计",
    "kipp_apparatus": "基普气体发生器", "pycnometer": "比重瓶", "nessler_cylinder": "纳氏比色管",
    "microscope_slide": "载玻片与盖玻片",
}

ACID_ZH = {
    "Hydrochloric Acid": "盐酸", "Sulfuric Acid": "硫酸", "Nitric Acid": "硝酸", "Hydrobromic Acid": "氢溴酸",
    "Hydroiodic Acid": "氢碘酸", "Hydrofluoric Acid": "氢氟酸", "Hydrosulfuric Acid (H2S)": "氢硫酸",
    "Sulfurous Acid": "亚硫酸", "Nitrous Acid": "亚硝酸", "Phosphoric Acid": "磷酸", "Hypochlorous Acid": "次氯酸",
    "Chlorous Acid": "亚氯酸", "Chloric Acid": "氯酸", "Perchloric Acid": "高氯酸", "Hypobromous Acid": "次溴酸",
    "Bromic Acid": "溴酸", "Hypoiodous Acid": "次碘酸", "Iodic Acid": "碘酸", "Selenous Acid": "亚硒酸",
    "Selenic Acid": "硒酸", "Arsenic Acid": "砷酸", "Telluric Acid": "碲酸", "Hydrocyanic Acid": "氢氰酸",
    "Acetic Acid": "乙酸", "Oxalic Acid": "草酸", "Boric Acid": "硼酸", "Chloroauric Acid": "氯金酸",
    "Hexachloroplatinic Acid": "氯铂酸", "Hexachloroiridic Acid": "氯铱酸", "Concentrated Nitric Acid (14 M)": "浓硝酸 (14 M)",
}

EXACT_REAGENT_ZH = {
    "water": "去离子水", "ethanol": "乙醇 (95%)", "nh3": "氨水", "limewater": "石灰水",
    "phenolphthalein": "酚酞", "zinc": "锌粒", "copper": "铜屑", "iron": "铁屑",
    "h2o2": "过氧化氢", "co": "一氧化碳", "co2": "二氧化碳", "so2": "二氧化硫", "so3": "三氧化硫",
    "no": "一氧化氮", "no2": "二氧化氮", "n2o": "一氧化二氮", "o3": "臭氧", "clo2": "二氧化氯",
    "p4o10": "五氧化二磷", "p4o6": "三氧化二磷", "oso4": "四氧化锇", "ruo4": "四氧化钌",
    "fe3o4": "四氧化三铁", "pb3o4": "四氧化三铅", "co3o4": "四氧化三钴", "mn3o4": "四氧化三锰",
    "pr6o11": "十一氧化六镨", "na2o2": "过氧化钠", "fes2": "黄铁矿", "br2_water": "溴水", "cs2": "二硫化碳", "ccl4": "四氯化碳",
    "ch4": "甲烷", "sih4": "硅烷", "ph3": "磷化氢", "ash3": "砷化氢", "h2s": "硫化氢",
    "h2se": "硒化氢", "h2te": "碲化氢", "b2h6": "乙硼烷", "nabh4": "硼氢化钠",
    "bf3": "三氟化硼", "bcl3": "三氯化硼", "sif4": "四氟化硅", "sf6": "六氟化硫",
    "sicl4": "四氯化硅", "gecl4": "四氯化锗", "ticl4": "四氯化钛", "sncl4": "氯化锡(IV)",
    "pcl3": "三氯化磷", "pocl3": "三氯氧磷", "socl2": "亚硫酰氯", "pcl5": "五氯化磷",
    "cac2": "碳化钙", "sic": "碳化硅", "mg3n2": "氮化镁", "krf2": "二氟化氪", "xef2": "二氟化氙",
    "xef4": "四氟化氙", "xef6": "六氟化氙", "ticl4": "四氯化钛", "mno2": "二氧化锰",
    "na3alf6": "六氟铝酸钠", "na2b4o7": "四硼酸钠", "kn3": "叠氮化钾",
    "na2pdcl4": "四氯合钯酸钠", "k2ptcl4": "四氯合铂酸钾", "k2ptcl6": "六氯合铂酸钾",
    "na2ptcl6": "六氯合铂酸钠", "naaucl4": "四氯合金酸钠", "kaucl4": "四氯合金酸钾",
}

ANION_ZH = {
    "dihydrogen phosphate": "磷酸二氢", "hydrogen phosphate": "磷酸氢", "hydrogen sulfate": "硫酸氢",
    "hydrogen sulfite": "亚硫酸氢", "hydrogen carbonate": "碳酸氢", "bicarbonate": "碳酸氢",
    "bisulfate": "硫酸氢", "bisulfite": "亚硫酸氢", "thiosulfate": "硫代硫酸", "dichromate": "重铬酸",
    "permanganate": "高锰酸", "thiocyanate": "硫氰酸", "metavanadate": "偏钒酸", "molybdate": "钼酸",
    "tungstate": "钨酸", "perrhenate": "高铼酸", "persulfate": "过二硫酸", "oxalate": "草酸",
    "carbonate": "碳酸", "sulfate": "硫酸", "sulfite": "亚硫酸", "nitrate": "硝酸", "nitrite": "亚硝酸",
    "phosphate": "磷酸", "chromate": "铬酸", "acetate": "乙酸", "cyanide": "氰化", "fluoride": "氟化",
    "chloride": "氯化", "bromide": "溴化", "iodide": "碘化", "sulfide": "硫化", "selenate": "硒酸",
    "selenite": "亚硒酸", "arsenate": "砷酸", "borate": "硼酸", "silicate": "硅酸", "chlorate": "氯酸",
    "chlorite": "亚氯酸", "perchlorate": "高氯酸", "hypochlorite": "次氯酸", "bromate": "溴酸", "iodate": "碘酸",
    "hydroxide": "氢氧化",
}


def _cation(name: str) -> str | None:
    match = re.fullmatch(r"(.+?)(?:\(([IVX]+(?:,[IVX]+)?)\))?", name.strip(), re.I)
    if not match:
        return None
    base, oxidation = match.groups()
    translated = "铵" if base.lower() == "ammonium" else ELEMENT_EN_ZH.get(base.lower())
    if not translated:
        return None
    return f"{translated}({oxidation})" if oxidation else translated


def _salt_name(name: str) -> str | None:
    for anion in sorted(ANION_ZH, key=len, reverse=True):
        suffix = " " + anion
        if not name.lower().endswith(suffix):
            continue
        prefix = name[: -len(suffix)].strip()
        # "Basic Copper" is a conventional basic salt name rather than a cation.
        if prefix.lower() == "basic copper":
            return "碱式" + ANION_ZH[anion] + "铜"
        translated_cation = _cation(prefix)
        if translated_cation:
            return ANION_ZH[anion] + translated_cation
    return None


def _translate_reagent(reagent: Reagent) -> str:
    name = reagent.name
    if reagent.id in EXACT_REAGENT_ZH:
        return EXACT_REAGENT_ZH[reagent.id]
    if reagent.category == "acid":
        return ACID_ZH.get(name, name)
    if reagent.category == "salt":
        translated = _salt_name(name)
        return translated or f"盐类试剂 ({reagent.formula})"
    if reagent.category == "base":
        if name.startswith("Aqueous Ammonia"):
            return "氨水"
        if name.startswith("Limewater"):
            return "石灰水"
        match = re.fullmatch(r"(.+?) hydroxide", name, re.I)
        if match:
            translated = _cation(match.group(1))
            if translated:
                return f"氢氧化{translated}"
    if reagent.category == "oxide":
        molecular_oxide = re.fullmatch(r"(.+?) (monoxide|dioxide|trioxide|tetroxide|pentoxide|hexoxide|heptoxide|octoxide)", name, re.I)
        if molecular_oxide:
            element = ELEMENT_EN_ZH.get(molecular_oxide.group(1).lower())
            count = {"monoxide": "一", "dioxide": "二", "trioxide": "三", "tetroxide": "四", "pentoxide": "五", "hexoxide": "六", "heptoxide": "七", "octoxide": "八"}[molecular_oxide.group(2).lower()]
            if element:
                return f"{count}氧化{element}"
        if name.lower().endswith(" peroxide"):
            element = ELEMENT_EN_ZH.get(name[:-len(" peroxide")].lower())
            if element:
                return f"过氧化{element}"
        if name.lower().endswith(" superoxide"):
            element = ELEMENT_EN_ZH.get(name[:-len(" superoxide")].lower())
            if element:
                return f"超氧化{element}"
        match = re.fullmatch(r"(.+?) oxide", name, re.I)
        if match:
            prefix = match.group(1)
            roman = re.fullmatch(r"(.+?)\(([IVX]+(?:,[IVX]+)?)\)", prefix, re.I)
            if roman:
                element = ELEMENT_EN_ZH.get(roman.group(1).lower())
                if element:
                    return f"氧化{element}({roman.group(2)})"
            element_info = ELEMENT_INFO_EN.get(prefix.lower())
            if element_info and ("metal" in element_info.category or element_info.category == "metalloid"):
                return f"氧化{ELEMENT_EN_ZH[prefix.lower()]}"
            try:
                counts = parse_formula(reagent.formula)
            except ValueError:
                counts = {}
            non_oxygen = [(symbol, count) for symbol, count in counts.items() if symbol != "O"]
            if len(non_oxygen) == 1 and "O" in counts:
                symbol, atom_count = non_oxygen[0]
                number_words = {1: "一", 2: "二", 3: "三", 4: "四", 5: "五", 6: "六", 7: "七", 8: "八", 9: "九", 10: "十"}
                if symbol in ELEMENT_ZH and counts["O"] in number_words and atom_count in number_words:
                    atom_prefix = number_words[atom_count] if atom_count > 1 else ""
                    return f"{number_words[counts['O']]}氧化{atom_prefix}{ELEMENT_ZH[symbol]}"
        return name
    if reagent.category in ("metal", "metalloid", "nonmetal"):
        match = re.fullmatch(r"(.+?) \(([^)]+)\)", name)
        if match:
            element = ELEMENT_EN_ZH.get(match.group(1).lower())
            state = match.group(2).lower()
            if element:
                if reagent.category == "metalloid":
                    return f"{element}（类金属）"
                labels = {"metal": "金属", "liquid": "液态", "solid": "固体", "gas": "气体", "graphite": "石墨", "red": "红磷", "powder": "粉末"}
                if reagent.category == "nonmetal" and state == "gas":
                    return f"{element}气"
                if reagent.category == "nonmetal" and state in ("graphite", "red"):
                    return labels[state]
                if reagent.category == "nonmetal" and state == "powder":
                    return f"{element}粉"
                return f"{element}（{labels.get(state, state)}）"
    if reagent.category == "hydride":
        match = re.fullmatch(r"(.+?) hydride", name, re.I)
        if match:
            translated = _cation(match.group(1))
            if translated:
                return f"{translated}氢化物"
    if reagent.category == "solvent":
        return {"Carbon Disulfide": "二硫化碳", "Carbon Tetrachloride": "四氯化碳"}.get(name, name)
    return name


def reagent_name(reagent: Reagent) -> str:
    return _translate_reagent(reagent)


def apparatus_name(apparatus: ApparatusDef) -> str:
    if apparatus.id in APPARATUS_ZH:
        return APPARATUS_ZH[apparatus.id]
    return apparatus.name or "器皿"
