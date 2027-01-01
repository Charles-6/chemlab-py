"""Approximate material colors and reserved surface-luster data for elements."""

from __future__ import annotations

RGB = tuple[int, int, int]

DEFAULT_REAGENT_COLOR: RGB = (244, 247, 250)
METAL_SILVER: RGB = (190, 196, 202)

METAL_SYMBOLS = frozenset(
    "Li Be Na Mg Al K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Rb Sr Y Zr Nb Mo Ru Rh Pd Ag Cd In Sn Cs Ba La Ce Pr Nd Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi".split()
)

ELEMENT_COLOR: dict[str, RGB] = {symbol: METAL_SILVER for symbol in METAL_SYMBOLS}
ELEMENT_COLOR.update({
    # Colorless gases and representative nonmetal solids.
    "H": (247, 249, 252), "He": (247, 249, 252), "N": (247, 249, 252), "O": (247, 249, 252),
    "Ne": (247, 249, 252), "Ar": (247, 249, 252), "Kr": (247, 249, 252), "Xe": (247, 249, 252),
    "F": (235, 231, 181), "Cl": (190, 194, 122), "Br": (151, 54, 35), "I": (56, 44, 68),
    "B": (49, 44, 40), "C": (43, 46, 50), "Si": (91, 96, 101), "Ge": (128, 133, 136),
    "As": (118, 120, 122), "Se": (123, 116, 101), "Sb": (164, 168, 171), "Te": (155, 151, 144),
    "P": (160, 48, 39), "S": (230, 198, 45),
    # Distinctive elemental appearances.
    "Fe": (43, 47, 52),       # nearly black filings
    "Zn": (181, 188, 194),    # silvery granules
    "Cu": (184, 115, 51),     # copper
    "Ag": (207, 210, 214),    # silver
    "Au": (212, 175, 55),     # gold
    "Cs": (190, 177, 125),    # pale golden-silver
    "Hg": (190, 195, 202),    # liquid silver
})

ELEMENT_LUSTER: dict[str, float] = {symbol: 0.82 for symbol in METAL_SYMBOLS}
ELEMENT_LUSTER.update({
    "Fe": 0.18, "Zn": 0.42, "Cu": 0.66, "Ag": 0.95, "Au": 0.90, "Cs": 0.76, "Hg": 0.90,
    "Si": 0.34, "Ge": 0.48, "As": 0.58, "Sb": 0.68, "Te": 0.62, "C": 0.35, "I": 0.42,
})

ELEMENT_REAGENT_COLOR: dict[str, RGB] = {
    "zinc": ELEMENT_COLOR["Zn"], "copper": ELEMENT_COLOR["Cu"], "iron": ELEMENT_COLOR["Fe"],
    "h2": ELEMENT_COLOR["H"], "he": ELEMENT_COLOR["He"], "li": ELEMENT_COLOR["Li"], "be": ELEMENT_COLOR["Be"],
    "b": ELEMENT_COLOR["B"], "c": ELEMENT_COLOR["C"], "n2": ELEMENT_COLOR["N"], "o2": ELEMENT_COLOR["O"],
    "f2": ELEMENT_COLOR["F"], "ne": ELEMENT_COLOR["Ne"], "na": ELEMENT_COLOR["Na"], "mg": ELEMENT_COLOR["Mg"],
    "al": ELEMENT_COLOR["Al"], "si": ELEMENT_COLOR["Si"], "p": ELEMENT_COLOR["P"], "s": ELEMENT_COLOR["S"],
    "cl2": ELEMENT_COLOR["Cl"], "ar": ELEMENT_COLOR["Ar"], "k": ELEMENT_COLOR["K"], "ca": ELEMENT_COLOR["Ca"],
    "sc": ELEMENT_COLOR["Sc"], "ti": ELEMENT_COLOR["Ti"], "v": ELEMENT_COLOR["V"], "cr": ELEMENT_COLOR["Cr"],
    "mn": ELEMENT_COLOR["Mn"], "cobalt": ELEMENT_COLOR["Co"], "ni": ELEMENT_COLOR["Ni"], "ga": ELEMENT_COLOR["Ga"],
    "ge": ELEMENT_COLOR["Ge"], "as": ELEMENT_COLOR["As"], "se": ELEMENT_COLOR["Se"], "br2": ELEMENT_COLOR["Br"],
    "kr": ELEMENT_COLOR["Kr"], "rb": ELEMENT_COLOR["Rb"], "sr": ELEMENT_COLOR["Sr"], "y": ELEMENT_COLOR["Y"],
    "zr": ELEMENT_COLOR["Zr"], "nb": ELEMENT_COLOR["Nb"], "mo": ELEMENT_COLOR["Mo"], "ru": ELEMENT_COLOR["Ru"],
    "rh": ELEMENT_COLOR["Rh"], "pd": ELEMENT_COLOR["Pd"], "ag": ELEMENT_COLOR["Ag"], "cd": ELEMENT_COLOR["Cd"],
    "in": ELEMENT_COLOR["In"], "sn": ELEMENT_COLOR["Sn"], "sb": ELEMENT_COLOR["Sb"], "te": ELEMENT_COLOR["Te"],
    "i2": ELEMENT_COLOR["I"], "xe": ELEMENT_COLOR["Xe"], "cs": ELEMENT_COLOR["Cs"], "ba": ELEMENT_COLOR["Ba"],
    "la": ELEMENT_COLOR["La"], "ce": ELEMENT_COLOR["Ce"], "pr": ELEMENT_COLOR["Pr"], "nd": ELEMENT_COLOR["Nd"],
    "sm": ELEMENT_COLOR["Sm"], "eu": ELEMENT_COLOR["Eu"], "gd": ELEMENT_COLOR["Gd"], "tb": ELEMENT_COLOR["Tb"],
    "dy": ELEMENT_COLOR["Dy"], "ho": ELEMENT_COLOR["Ho"], "er": ELEMENT_COLOR["Er"], "tm": ELEMENT_COLOR["Tm"],
    "yb": ELEMENT_COLOR["Yb"], "lu": ELEMENT_COLOR["Lu"], "hafnium": ELEMENT_COLOR["Hf"], "ta": ELEMENT_COLOR["Ta"],
    "w": ELEMENT_COLOR["W"], "re": ELEMENT_COLOR["Re"], "os": ELEMENT_COLOR["Os"], "ir": ELEMENT_COLOR["Ir"],
    "pt": ELEMENT_COLOR["Pt"], "au": ELEMENT_COLOR["Au"], "hg": ELEMENT_COLOR["Hg"], "tl": ELEMENT_COLOR["Tl"],
    "pb": ELEMENT_COLOR["Pb"], "bi": ELEMENT_COLOR["Bi"],
}

ELEMENT_REAGENT_LUSTER = {
    "zinc": ELEMENT_LUSTER["Zn"], "copper": ELEMENT_LUSTER["Cu"], "iron": ELEMENT_LUSTER["Fe"],
    "li": ELEMENT_LUSTER["Li"], "be": ELEMENT_LUSTER["Be"], "na": ELEMENT_LUSTER["Na"], "mg": ELEMENT_LUSTER["Mg"],
    "al": ELEMENT_LUSTER["Al"], "k": ELEMENT_LUSTER["K"], "ca": ELEMENT_LUSTER["Ca"], "sc": ELEMENT_LUSTER["Sc"],
    "ti": ELEMENT_LUSTER["Ti"], "v": ELEMENT_LUSTER["V"], "cr": ELEMENT_LUSTER["Cr"], "mn": ELEMENT_LUSTER["Mn"],
    "cobalt": ELEMENT_LUSTER["Co"], "ni": ELEMENT_LUSTER["Ni"], "ga": ELEMENT_LUSTER["Ga"], "rb": ELEMENT_LUSTER["Rb"],
    "sr": ELEMENT_LUSTER["Sr"], "y": ELEMENT_LUSTER["Y"], "zr": ELEMENT_LUSTER["Zr"], "nb": ELEMENT_LUSTER["Nb"],
    "mo": ELEMENT_LUSTER["Mo"], "ru": ELEMENT_LUSTER["Ru"], "rh": ELEMENT_LUSTER["Rh"], "pd": ELEMENT_LUSTER["Pd"],
    "ag": ELEMENT_LUSTER["Ag"], "cd": ELEMENT_LUSTER["Cd"], "in": ELEMENT_LUSTER["In"], "sn": ELEMENT_LUSTER["Sn"],
    "cs": ELEMENT_LUSTER["Cs"], "ba": ELEMENT_LUSTER["Ba"], "la": ELEMENT_LUSTER["La"], "ce": ELEMENT_LUSTER["Ce"],
    "pr": ELEMENT_LUSTER["Pr"], "nd": ELEMENT_LUSTER["Nd"], "sm": ELEMENT_LUSTER["Sm"], "eu": ELEMENT_LUSTER["Eu"],
    "gd": ELEMENT_LUSTER["Gd"], "tb": ELEMENT_LUSTER["Tb"], "dy": ELEMENT_LUSTER["Dy"], "ho": ELEMENT_LUSTER["Ho"],
    "er": ELEMENT_LUSTER["Er"], "tm": ELEMENT_LUSTER["Tm"], "yb": ELEMENT_LUSTER["Yb"], "lu": ELEMENT_LUSTER["Lu"],
    "hafnium": ELEMENT_LUSTER["Hf"], "ta": ELEMENT_LUSTER["Ta"], "w": ELEMENT_LUSTER["W"], "re": ELEMENT_LUSTER["Re"],
    "os": ELEMENT_LUSTER["Os"], "ir": ELEMENT_LUSTER["Ir"], "pt": ELEMENT_LUSTER["Pt"], "au": ELEMENT_LUSTER["Au"],
    "hg": ELEMENT_LUSTER["Hg"], "tl": ELEMENT_LUSTER["Tl"], "pb": ELEMENT_LUSTER["Pb"], "bi": ELEMENT_LUSTER["Bi"],
}
