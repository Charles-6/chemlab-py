"""Small in-app English/Simplified Chinese string catalogue."""

from __future__ import annotations

from chemcore.catalog import APPARATUS_BY_ID, REAGENT_BY_ID

from .chem_names_zh import (
    APPARATUS_ZH as COMPLETE_APPARATUS_ZH,
    ELEMENT_ZH as COMPLETE_ELEMENT_ZH,
    apparatus_name as chinese_apparatus_name,
    reagent_name as chinese_reagent_name,
)

LANGUAGE = "en"

TEXT = {
    "ChemLab v7 - Python reconstruction": "ChemLab v7 - Python \u91cd\u6784\u7248",
    "New": "\u65b0\u5efa", "Demo": "\u793a\u4f8b", "Open": "\u6253\u5f00", "Save": "\u4fdd\u5b58",
    "Undo": "\u64a4\u9500", "Redo": "\u91cd\u505a", "Run": "\u8fd0\u884c", "Pause": "\u6682\u505c",
    "Step": "\u5355\u6b65", "Fit": "\u9002\u5e94\u7a97\u53e3", "Focus": "\u805a\u7126\u5668\u76bf",
    "Grid": "\u7f51\u683c", "Ports": "\u7aef\u53e3", "Lab": "\u5b9e\u9a8c\u5ba4",
    "Library": "\u8bd5\u5242\u5e93", "Elements": "\u5143\u7d20", "Instruments": "\u4eea\u5668",
    "Script": "\u811a\u672c", "Screenshot": "\u622a\u56fe", "Empty bench": "\u7a7a\u767d\u5b9e\u9a8c\u53f0",
    "Load the demo bench": "\u8f7d\u5165\u793a\u4f8b\u5b9e\u9a8c\u53f0", "Start/stop the simulation": "\u5f00\u59cb/\u6682\u505c\u6a21\u62df",
    "Advance 0.2 s": "\u63a8\u8fdb 0.2 \u79d2", "Fit the whole lab": "\u663e\u793a\u6574\u4e2a\u5b9e\u9a8c\u53f0",
    "Fit the apparatus only": "\u663e\u793a\u5168\u90e8\u5668\u76bf", "Show/hide the lab fixtures": "\u663e\u793a/\u9690\u85cf\u5b9e\u9a8c\u5ba4\u8bbe\u65bd",
    "Stable elements and isotope data": "\u7a33\u5b9a\u5143\u7d20\u4e0e\u540c\u4f4d\u7d20\u6570\u636e",
    "Open the analytical instruments": "\u6253\u5f00\u5206\u6790\u4eea\u5668", "Run a JSON experiment script": "\u8fd0\u884c JSON \u5b9e\u9a8c\u811a\u672c",
    "PAUSED": "\u5df2\u6682\u505c", "RUNNING": "\u8fd0\u884c\u4e2d", "Language": "\u8bed\u8a00",
    "Switch language": "\u5207\u6362\u8bed\u8a00", "Simplified Chinese": "\u7b80\u4f53\u4e2d\u6587", "Grid on": "\u7f51\u683c\uff1a\u5f00", "Grid off": "\u7f51\u683c\uff1a\u5173",
    "Port markers on": "\u7aef\u53e3\u6807\u8bb0\uff1a\u5f00", "Port markers off": "\u7aef\u53e3\u6807\u8bb0\uff1a\u5173",
    "Library shown": "\u5df2\u663e\u793a\u8bd5\u5242\u5e93", "Library hidden": "\u5df2\u9690\u85cf\u8bd5\u5242\u5e93",
    "Lab environment shown": "\u5df2\u663e\u793a\u5b9e\u9a8c\u5ba4\u73af\u5883", "Lab environment hidden": "\u5df2\u9690\u85cf\u5b9e\u9a8c\u5ba4\u73af\u5883",
    "Atmosphere": "\u5b9e\u9a8c\u6c14\u6c1b", "Air": "\u7a7a\u6c14", "Nitrogen atmosphere": "\u6c2e\u6c14\u6c14\u6c1b",
    "Argon atmosphere": "\u6c29\u6c14\u6c14\u6c1b", "Helium atmosphere": "\u6c26\u6c14\u6c14\u6c1b", "Neon atmosphere": "\u6c16\u6c14\u6c14\u6c1b",
    "Open experiment": "\u6253\u5f00\u5b9e\u9a8c", "Save experiment": "\u4fdd\u5b58\u5b9e\u9a8c", "Could not open": "\u65e0\u6cd5\u6253\u5f00", "Could not save": "\u65e0\u6cd5\u4fdd\u5b58",
    "Select a vessel first, then dispense a reagent.": "\u8bf7\u5148\u9009\u62e9\u5668\u76bf\uff0c\u518d\u52a0\u5165\u8bd5\u5242\u3002",
    "No selection": "\u672a\u9009\u62e9\u5668\u76bf", "Composition": "\u7ec4\u6210", "Species": "\u7269\u79cd",
    "Temperature": "\u6e29\u5ea6", "Liquid volume": "\u6db2\u4f53\u4f53\u79ef", "Pressure": "\u538b\u529b",
    "Contents mass": "\u5185\u5bb9\u7269\u8d28\u91cf", "Dissolved solids": "\u56fa\u4f53\u8d28\u91cf",
    "Seal": "\u5bc6\u5c01", "Unseal": "\u89e3\u5c01", "Empty": "\u5012\u7a7a", "Remove": "\u79fb\u9664",
    "Grind solids": "\u7814\u78e8\u56fa\u4f53", "Experiment history": "\u5b9e\u9a8c\u8bb0\u5f55", "Model notes: ": "\u6a21\u578b\u8bf4\u660e\uff1a", "n/a": "\u4e0d\u9002\u7528",
    "Reagents": "\u8bd5\u5242", "Apparatus": "\u5668\u76bf", "Search reagents...": "\u641c\u7d22\u8bd5\u5242\u2026", "Search apparatus...": "\u641c\u7d22\u5668\u76bf\u2026",
    "All elements": "\u5168\u90e8\u5143\u7d20", "All categories": "\u5168\u90e8\u7c7b\u522b", "Amount": "\u7528\u91cf", "Conc": "\u6d53\u5ea6", "Spawn qty": "\u751f\u6210\u6570\u91cf", "Flask necks": "\u74f6\u9888\u6570",
    "Double-click (or press Enter) to dispense into the selected vessel": "\u53cc\u51fb\u6216\u6309 Enter\uff0c\u5c06\u8bd5\u5242\u52a0\u5165\u5df2\u9009\u5668\u76bf",
    "Double-click a reagent to dispense it. Gas doses are mL at 25 C; solids and liquid elements are weighed (1/5 of the entry).": "\u53cc\u51fb\u8bd5\u5242\u5373\u53ef\u52a0\u5165\u3002\u6c14\u4f53\u6309 25 \u00b0C \u4e0b\u7684 mL \u8ba1\uff1b\u56fa\u4f53\u548c\u6db2\u6001\u5143\u7d20\u6309\u8f93\u5165\u91cf\u7684 1/5 \u79f0\u91cf\u3002",
    "Double-click to place the apparatus in the middle of the bench.": "\u53cc\u51fb\u5c06\u5668\u76bf\u653e\u7f6e\u5728\u5b9e\u9a8c\u53f0\u4e2d\u592e\u3002",
    "Inspector": "\u68c0\u67e5\u5668", "No vessel selected": "\u672a\u9009\u62e9\u5668\u76bf", "Search": "\u641c\u7d22",
    "element name, symbol or category...": "\u5143\u7d20\u540d\u79f0\u3001\u7b26\u53f7\u6216\u7c7b\u522b\u2026", "Select an element to see its isotopes and natural abundances.": "\u9009\u62e9\u5143\u7d20\u67e5\u770b\u540c\u4f4d\u7d20\u548c\u5929\u7136\u4e30\u5ea6\u3002",
    "Show related reagents in library": "\u5728\u8bd5\u5242\u5e93\u4e2d\u7b5b\u9009\u76f8\u5173\u8bd5\u5242", "Close": "\u5173\u95ed", "Elements & stable isotopes": "\u5143\u7d20\u4e0e\u7a33\u5b9a\u540c\u4f4d\u7d20",
    "Export CSV": "\u5bfc\u51fa CSV", "Export PNG": "\u5bfc\u51fa PNG", "Refresh": "\u5237\u65b0", "Export spectrum": "\u5bfc\u51fa\u5149\u8c31", "Export plot": "\u5bfc\u51fa\u56fe\u50cf",
    "Select a vessel on the bench, then reopen the instrument.": "\u8bf7\u5148\u5728\u5b9e\u9a8c\u53f0\u9009\u62e9\u5668\u76bf\uff0c\u518d\u91cd\u65b0\u6253\u5f00\u4eea\u5668\u3002", "Peaks:": "\u5cf0\u6570\uff1a", "Saved ": "\u5df2\u4fdd\u5b58\uff1a",
    "Analytical instruments": "\u5206\u6790\u4eea\u5668", "UV-Vis": "\u7d2b\u5916-\u53ef\u89c1", "FT-IR": "\u5085\u91cc\u53f6\u7ea2\u5916", "1H-NMR": "1H \u6838\u78c1\u5171\u632f", "EI-MS": "\u7535\u5b50\u8f70\u51fb\u8d28\u8c31", "XRD": "\u7c89\u672b X \u5c04\u7ebf\u884d\u5c04",
    "Run a JSON experiment script": "\u8fd0\u884c JSON \u5b9e\u9a8c\u811a\u672c", "Open script...": "\u6253\u5f00\u811a\u672c\u2026", "Run again": "\u91cd\u65b0\u8fd0\u884c", "Open experiment script": "\u6253\u5f00\u5b9e\u9a8c\u811a\u672c", "Load failed": "\u52a0\u8f7d\u5931\u8d25", "PASSED": "\u901a\u8fc7", "FAILED": "\u672a\u901a\u8fc7",
    "Stable isotopes": "\u7a33\u5b9a\u540c\u4f4d\u7d20", "Natural isotopes (NIST, %)": "\u5929\u7136\u540c\u4f4d\u7d20 (NIST, %)", "Natural isotopes": "\u5929\u7136\u540c\u4f4d\u7d20", "Atomic mass": "\u539f\u5b50\u91cf", "Category": "\u7c7b\u522b", "Phase": "\u76f8\u6001", "Name": "\u540d\u79f0", "Symbol": "\u7b26\u53f7",
    "Reaction:": "\\u53cd\\u5e94\\u70c8\\u5ea6\uff1a", "mild": "\\u8f7b\\u5fae", "moderate": "\\u4e2d\\u7b49", "vigorous": "\\u5267\\u70c8", "violent": "\\u66b4\\u70c8", "Experiment script": "\\u5b9e\\u9a8c\\u811a\\u672c", "No sample - select a vessel on the bench.": "\\u65e0\\u6837\\u54c1\uff0c\u8bf7\u5728\u5b9e\\u9a8c\\u53f0\u9009\u62e9\\u5668\\u76bf\u3002",
    "elements with stable isotopes": "\u79cd\u7a33\u5b9a\u5143\u7d20", "stable nuclides": "\u4e2a\u7a33\u5b9a\u6838\u7d20", "Bi added as a primordial, very long-lived extra": "Bi added as a primordial, very long-lived extra",
    "element": "\u5143\u7d20", "acid": "\u9178", "base": "\u78b1", "salt": "\u76d0", "metal": "\u91d1\u5c5e", "nonmetal": "\u975e\u91d1\u5c5e", "metalloid": "\u7c7b\u91d1\u5c5e", "oxide": "\u6c27\u5316\u7269", "hydride": "\u6c22\u5316\u7269", "solvent": "\u6eb6\u5242", "indicator": "\u6307\u793a\u5242", "other": "\u5176\u4ed6", "all": "\u5168\u90e8",
    "filtration": "\u8fc7\u6ee4", "gas_handling": "\u6c14\u4f53\u64cd\u4f5c", "glassware": "\u73bb\u7483\u5668\u76bf", "measuring": "\u8ba1\u91cf", "prep": "\u5236\u5907", "sealing": "\u5bc6\u5c01", "separation": "\u5206\u79bb", "storage": "\u50a8\u5b58", "thermal": "\u70ed\u5b66", "transfer": "\u8f6c\u79fb", "volumetric": "\u5bb9\u91cf\u5668\u5177",
    "Solution": "\u6eb6\u6db2", "Solid": "\u56fa\u4f53", "Gas": "\u6c14\u4f53", "Liquid": "\u6db2\u4f53", "gas": "\u6c14\u4f53", "liquid": "\u6db2\u4f53", "solid": "\u56fa\u4f53", "reagents in": "\u79cd\u8bd5\u5242\uff0c\u7c7b\u522b\uff1a", "apparatus": "\u4ef6\u5668\u76bf", "gas \u00b7 mL at 25 C": "\u6c14\u4f53 \u00b7 25 \u00b0C \u4e0b\u6309 mL \u8ba1", "no reservoir": "\u65e0\u50a8\u6db2\u69fd",
    "reagent count": "{count} \u79cd\u8bd5\u5242 \u00b7 \u7c7b\u522b\uff1a{category}{element}", "apparatus count": "{count} \u4ef6\u5668\u76bf", "Ksp and Kw evaluated at 25 C": "Ksp \u548c Kw \u6309 25 \u00b0C \u8ba1\u7b97", "ideal solution: concentrations used instead of activities": "\u7406\u60f3\u6eb6\u6db2\uff1a\u4f7f\u7528\u6d53\u5ea6\u4ee3\u66ff\u6d3b\u5ea6",
    "GAS": "\u6c14\u4f53", "DI SINK": "\u53bb\u79bb\u5b50\u6c34\u69fd", "REAGENTS": "\u8bd5\u5242", "GAS CYLINDER": "\u6c14\u74f6",
    "Beaker (250 mL)": "\u70e7\u676f (250 mL)", "Erlenmeyer Flask": "\u9525\u5f62\u74f6", "Multi-Neck Flask (1\u201310)": "\u591a\u9888\u70e7\u74f6 (1\u201310 \u9888)", "Volumetric Flask (250 mL)": "\u5bb9\u91cf\u74f6 (250 mL)", "Graduated Cylinder (100 mL)": "\u91cf\u7b52 (100 mL)", "Titration Burette (50 mL)": "\u6ef4\u5b9a\u7ba1 (50 mL)", "Graduated Pipette (10 mL)": "\u523b\u5ea6\u79fb\u6db2\u7ba1 (10 mL)", "Test Tube (30 mL)": "\u8bd5\u7ba1 (30 mL)",
    "Deionized Water": "\u53bb\u79bb\u5b50\u6c34", "Ethanol (95%)": "\u4e59\u9187 (95%)", "Hydrochloric Acid": "\u76d0\u9178", "Sulfuric Acid": "\u786b\u9178", "Nitric Acid": "\u785d\u9178", "Sodium Hydroxide": "\u6c22\u6c27\u5316\u94a0", "Aqueous Ammonia": "\u6c28\u6c34", "Copper(II) Sulfate": "\u786b\u9178\u94dc(II)", "Potassium Permanganate": "\u9ad8\u9530\u9178\u94be", "Silver Nitrate": "\u785d\u9178\u94f6", "Iron(III) Chloride": "\u6c2f\u5316\u94c1(III)", "Phenolphthalein": "\u915a\u916e", "Zinc Granules": "\u950c\u7c92", "Copper Turnings": "\u94dc\u5c51", "Iron Filings": "\u94c1\u5c51", "Sodium Bicarbonate": "\u78b3\u9178\u6c22\u94a0", "Calcium Carbonate": "\u78b3\u9178\u9499", "Manganese Dioxide": "\u4e8c\u6c27\u5316\u9530",
}

CATEGORY_ZH = {key: TEXT[key] for key in ("all", "acid", "base", "salt", "metal", "nonmetal", "metalloid", "oxide", "hydride", "solvent", "indicator", "other")}
ELEMENT_ZH = {symbol: chr(int(codepoint, 16)) for symbol, codepoint in {
    "H":"6c22", "He":"6c26", "Li":"9502", "Be":"94cd", "B":"787c", "C":"78b3", "N":"6c2e", "O":"6c27", "F":"6c1f", "Ne":"6c16",
    "Na":"94a0", "Mg":"9541", "Al":"94dd", "Si":"7845", "P":"78f7", "S":"786b", "Cl":"6c2f", "Ar":"6c29", "K":"94be", "Ca":"9499",
    "Mn":"9530", "Fe":"94c1", "Cu":"94dc", "Zn":"950c", "Ag":"94f6", "Au":"91d1", "Hg":"6c5e", "Pb":"94c5", "Bi":"94cb",
}.items()}
ELEMENT_ZH.update(COMPLETE_ELEMENT_ZH)
REAGENT_ZH = {"water":"\u53bb\u79bb\u5b50\u6c34", "ethanol":"\u4e59\u9187 (95%)", "hcl":"\u76d0\u9178", "h2so4":"\u786b\u9178", "hno3":"\u785d\u9178", "naoh":"\u6c22\u6c27\u5316\u94a0", "nh3":"\u6c28\u6c34", "cuso4":"\u786b\u9178\u94dc(II)", "kmno4":"\u9ad8\u9530\u9178\u94be", "agno3":"\u785d\u9178\u94f6", "fecl3":"\u6c2f\u5316\u94c1(III)", "phenolphthalein":"\u915a\u916e", "zinc":"\u950c\u7c92", "copper":"\u94dc\u5c51", "iron":"\u94c1\u5c51", "bicarbonate":"\u78b3\u9178\u6c22\u94a0", "caco3":"\u78b3\u9178\u9499", "mno2":"\u4e8c\u6c27\u5316\u9530"}
APPARATUS_ZH = {"beaker_250":"\u70e7\u676f (250 mL)", "erlenmeyer_250":"\u9525\u5f62\u74f6", "round_flask":"\u591a\u9888\u70e7\u74f6", "volumetric_flask":"\u5bb9\u91cf\u74f6 (250 mL)", "grad_cylinder":"\u91cf\u7b52 (100 mL)", "burette":"\u6ef4\u5b9a\u7ba1 (50 mL)", "pipette":"\u523b\u5ea6\u79fb\u6db2\u7ba1 (10 mL)", "test_tube":"\u8bd5\u7ba1 (30 mL)"}

def set_language(language: str) -> None:
    global LANGUAGE
    LANGUAGE = "zh" if language == "zh" else "en"

def language() -> str:
    return LANGUAGE

def tr(text: str) -> str:
    return TEXT.get(text, text) if LANGUAGE == "zh" else text

def element_name(symbol: str, english_name: str) -> str:
    chinese = ELEMENT_ZH.get(symbol)
    if LANGUAGE != "zh" or not chinese:
        return f"{symbol} · {english_name}"
    return f"{chinese} · {symbol}"

def reagent_name(reagent_id: str, english_name: str) -> str:
    if LANGUAGE != "zh":
        return english_name
    definition = REAGENT_BY_ID.get(reagent_id)
    return chinese_reagent_name(definition) if definition is not None else REAGENT_ZH.get(reagent_id, english_name)

def apparatus_name(apparatus_id: str, english_name: str) -> str:
    if LANGUAGE != "zh":
        return english_name
    definition = APPARATUS_BY_ID.get(apparatus_id)
    return chinese_apparatus_name(definition) if definition is not None else COMPLETE_APPARATUS_ZH.get(apparatus_id, english_name)

def category_name(category: str) -> str:
    label = category.replace("_", " ").capitalize()
    return CATEGORY_ZH.get(category, label) if LANGUAGE == "zh" else label
