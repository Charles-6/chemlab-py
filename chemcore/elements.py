"""Stable-element database generated from the periodic table + NIST/Wikipedia data.

80 elements have at least one observationally stable isotope (251 stable nuclides).
Bismuth (Z=83) is included as a primordial, very long-lived extra; it has no
stable isotope.  `natural_isotopes` are NIST natural-abundance compositions
(which also include long-lived primordial radionuclides); `stable_isotopes`
are the 251 observationally stable nuclides from the Wikipedia/NUBASE table.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Element:
    z: int
    symbol: str
    name: str
    atomic_mass: float
    category: str
    phase: str                      # solid / liquid / gas at 25 C
    group: int | None
    period: int
    stable: bool
    stable_isotopes: tuple[int, ...]
    natural_isotopes: tuple[tuple[int, float], ...]
    cpk: str
    note: str = ''


ELEMENTS: tuple[Element, ...] = (
    Element(
        1, "H", 'Hydrogen', 1.008,
        'nonmetal', 'gas', 1, 1,
        True, (1, 2),
        ((1, 0.999885), (2, 0.000115)),
        '#ffffff', '',
    ),
    Element(
        2, "He", 'Helium', 4.0026022,
        'noble gas', 'gas', 18, 1,
        True, (3, 4),
        ((3, 1.34e-06), (4, 0.99999866)),
        '#d9ffff', '',
    ),
    Element(
        3, "Li", 'Lithium', 6.94,
        'alkali metal', 'solid', 1, 2,
        True, (6, 7),
        ((6, 0.0759), (7, 0.9241)),
        '#cc80ff', '',
    ),
    Element(
        4, "Be", 'Beryllium', 9.01218315,
        'alkaline earth metal', 'solid', 2, 2,
        True, (9,),
        ((9, 1.0),),
        '#c2ff00', '',
    ),
    Element(
        5, "B", 'Boron', 10.81,
        'metalloid', 'solid', 13, 2,
        True, (10, 11),
        ((10, 0.199), (11, 0.801)),
        '#ffb5b5', '',
    ),
    Element(
        6, "C", 'Carbon', 12.011,
        'nonmetal', 'solid', 14, 2,
        True, (12, 13),
        ((12, 0.9893), (13, 0.0107)),
        '#909090', '',
    ),
    Element(
        7, "N", 'Nitrogen', 14.007,
        'nonmetal', 'gas', 15, 2,
        True, (14, 15),
        ((14, 0.99636), (15, 0.00364)),
        '#3050f8', '',
    ),
    Element(
        8, "O", 'Oxygen', 15.999,
        'nonmetal', 'gas', 16, 2,
        True, (16, 17, 18),
        ((16, 0.99757), (17, 0.00038), (18, 0.00205)),
        '#ff0d0d', '',
    ),
    Element(
        9, "F", 'Fluorine', 18.9984031636,
        'nonmetal', 'gas', 17, 2,
        True, (19,),
        ((19, 1.0),),
        '#90e050', '',
    ),
    Element(
        10, "Ne", 'Neon', 20.17976,
        'noble gas', 'gas', 18, 2,
        True, (20, 21, 22),
        ((20, 0.9048), (21, 0.0027), (22, 0.0925)),
        '#b3e3f5', '',
    ),
    Element(
        11, "Na", 'Sodium', 22.989769282,
        'alkali metal', 'solid', 1, 3,
        True, (23,),
        ((23, 1.0),),
        '#ab5cf2', '',
    ),
    Element(
        12, "Mg", 'Magnesium', 24.305,
        'alkaline earth metal', 'solid', 2, 3,
        True, (24, 25, 26),
        ((24, 0.7899), (25, 0.1), (26, 0.1101)),
        '#8aff00', '',
    ),
    Element(
        13, "Al", 'Aluminium', 26.98153857,
        'post-transition metal', 'solid', 13, 3,
        True, (27,),
        ((27, 1.0),),
        '#bfa6a6', '',
    ),
    Element(
        14, "Si", 'Silicon', 28.085,
        'metalloid', 'solid', 14, 3,
        True, (28, 29, 30),
        ((28, 0.92223), (29, 0.04685), (30, 0.03092)),
        '#f0c8a0', '',
    ),
    Element(
        15, "P", 'Phosphorus', 30.9737619985,
        'nonmetal', 'solid', 15, 3,
        True, (31,),
        ((31, 1.0),),
        '#ff8000', '',
    ),
    Element(
        16, "S", 'Sulfur', 32.06,
        'nonmetal', 'solid', 16, 3,
        True, (32, 33, 34, 36),
        ((32, 0.9499), (33, 0.0075), (34, 0.0425), (36, 0.0001)),
        '#ffff30', '',
    ),
    Element(
        17, "Cl", 'Chlorine', 35.45,
        'nonmetal', 'gas', 17, 3,
        True, (35, 37),
        ((35, 0.7576), (37, 0.2424)),
        '#1ff01f', '',
    ),
    Element(
        18, "Ar", 'Argon', 39.9481,
        'noble gas', 'gas', 18, 3,
        True, (36, 38, 40),
        ((36, 0.003336), (38, 0.000629), (40, 0.996035)),
        '#80d1e3', '',
    ),
    Element(
        19, "K", 'Potassium', 39.09831,
        'alkali metal', 'solid', 1, 4,
        True, (39, 41),
        ((39, 0.932581), (40, 0.000117), (41, 0.067302)),
        '#8f40d4', '',
    ),
    Element(
        20, "Ca", 'Calcium', 40.0784,
        'alkaline earth metal', 'solid', 2, 4,
        True, (40, 42, 43, 44, 46),
        ((40, 0.96941), (42, 0.00647), (43, 0.00135), (44, 0.02086), (46, 4e-05), (48, 0.00187)),
        '#3dff00', '',
    ),
    Element(
        21, "Sc", 'Scandium', 44.9559085,
        'transition metal', 'solid', 3, 4,
        True, (45,),
        ((45, 1.0),),
        '#e6e6e6', '',
    ),
    Element(
        22, "Ti", 'Titanium', 47.8671,
        'transition metal', 'solid', 4, 4,
        True, (46, 47, 48, 49, 50),
        ((46, 0.0825), (47, 0.0744), (48, 0.7372), (49, 0.0541), (50, 0.0518)),
        '#bfc2c7', '',
    ),
    Element(
        23, "V", 'Vanadium', 50.94151,
        'transition metal', 'solid', 5, 4,
        True, (51,),
        ((50, 0.0025), (51, 0.9975)),
        '#a6a6ab', '',
    ),
    Element(
        24, "Cr", 'Chromium', 51.99616,
        'transition metal', 'solid', 6, 4,
        True, (50, 52, 53, 54),
        ((50, 0.04345), (52, 0.83789), (53, 0.09501), (54, 0.02365)),
        '#8a99c7', '',
    ),
    Element(
        25, "Mn", 'Manganese', 54.9380443,
        'transition metal', 'solid', 7, 4,
        True, (55,),
        ((55, 1.0),),
        '#9c7ac7', '',
    ),
    Element(
        26, "Fe", 'Iron', 55.8452,
        'transition metal', 'solid', 8, 4,
        True, (54, 56, 57, 58),
        ((54, 0.05845), (56, 0.91754), (57, 0.02119), (58, 0.00282)),
        '#e06633', '',
    ),
    Element(
        27, "Co", 'Cobalt', 58.9331944,
        'transition metal', 'solid', 9, 4,
        True, (59,),
        ((59, 1.0),),
        '#f090a0', '',
    ),
    Element(
        28, "Ni", 'Nickel', 58.69344,
        'transition metal', 'solid', 10, 4,
        True, (58, 60, 61, 62, 64),
        ((58, 0.68077), (60, 0.26223), (61, 0.011399), (62, 0.036346), (64, 0.009255)),
        '#50d050', '',
    ),
    Element(
        29, "Cu", 'Copper', 63.5463,
        'transition metal', 'solid', 11, 4,
        True, (63, 65),
        ((63, 0.6915), (65, 0.3085)),
        '#c88033', '',
    ),
    Element(
        30, "Zn", 'Zinc', 65.382,
        'transition metal', 'solid', 12, 4,
        True, (64, 66, 67, 68, 70),
        ((64, 0.4917), (66, 0.2773), (67, 0.0404), (68, 0.1845), (70, 0.0061)),
        '#7d80b0', '',
    ),
    Element(
        31, "Ga", 'Gallium', 69.7231,
        'post-transition metal', 'solid', 13, 4,
        True, (69, 71),
        ((69, 0.60108), (71, 0.39892)),
        '#c28f8f', '',
    ),
    Element(
        32, "Ge", 'Germanium', 72.6308,
        'metalloid', 'solid', 14, 4,
        True, (70, 72, 73, 74),
        ((70, 0.2057), (72, 0.2745), (73, 0.0775), (74, 0.365), (76, 0.0773)),
        '#668f8f', '',
    ),
    Element(
        33, "As", 'Arsenic', 74.9215956,
        'metalloid', 'solid', 15, 4,
        True, (75,),
        ((75, 1.0),),
        '#bd80e3', '',
    ),
    Element(
        34, "Se", 'Selenium', 78.9718,
        'nonmetal', 'solid', 16, 4,
        True, (74, 76, 77, 78, 80),
        ((74, 0.0089), (76, 0.0937), (77, 0.0763), (78, 0.2377), (80, 0.4961), (82, 0.0873)),
        '#ffa100', '',
    ),
    Element(
        35, "Br", 'Bromine', 79.904,
        'nonmetal', 'liquid', 17, 4,
        True, (79, 81),
        ((79, 0.5069), (81, 0.4931)),
        '#a62929', '',
    ),
    Element(
        36, "Kr", 'Krypton', 83.7982,
        'noble gas', 'gas', 18, 4,
        True, (80, 82, 83, 84, 86),
        ((78, 0.00355), (80, 0.02286), (82, 0.11593), (83, 0.115), (84, 0.56987), (86, 0.17279)),
        '#5cb8d1', '',
    ),
    Element(
        37, "Rb", 'Rubidium', 85.46783,
        'alkali metal', 'solid', 1, 5,
        True, (85,),
        ((85, 0.7217), (87, 0.2783)),
        '#702eb0', '',
    ),
    Element(
        38, "Sr", 'Strontium', 87.621,
        'alkaline earth metal', 'solid', 2, 5,
        True, (84, 86, 87, 88),
        ((84, 0.0056), (86, 0.0986), (87, 0.07), (88, 0.8258)),
        '#00ff00', '',
    ),
    Element(
        39, "Y", 'Yttrium', 88.905842,
        'transition metal', 'solid', 3, 5,
        True, (89,),
        ((89, 1.0),),
        '#94ffff', '',
    ),
    Element(
        40, "Zr", 'Zirconium', 91.2242,
        'transition metal', 'solid', 4, 5,
        True, (90, 91, 92, 94),
        ((90, 0.5145), (91, 0.1122), (92, 0.1715), (94, 0.1738), (96, 0.028)),
        '#94e0e0', '',
    ),
    Element(
        41, "Nb", 'Niobium', 92.906372,
        'transition metal', 'solid', 5, 5,
        True, (93,),
        ((93, 1.0),),
        '#73c2c9', '',
    ),
    Element(
        42, "Mo", 'Molybdenum', 95.951,
        'transition metal', 'solid', 6, 5,
        True, (92, 94, 95, 96, 97, 98),
        ((92, 0.1453), (94, 0.0915), (95, 0.1584), (96, 0.1667), (97, 0.096), (98, 0.2439), (100, 0.0982)),
        '#54b5b5', '',
    ),
    Element(
        44, "Ru", 'Ruthenium', 101.072,
        'transition metal', 'solid', 8, 5,
        True, (96, 98, 99, 100, 101, 102, 104),
        ((96, 0.0554), (98, 0.0187), (99, 0.1276), (100, 0.126), (101, 0.1706), (102, 0.3155), (104, 0.1862)),
        '#248f8f', '',
    ),
    Element(
        45, "Rh", 'Rhodium', 102.905502,
        'transition metal', 'solid', 9, 5,
        True, (103,),
        ((103, 1.0),),
        '#0a7d8c', '',
    ),
    Element(
        46, "Pd", 'Palladium', 106.421,
        'transition metal', 'solid', 10, 5,
        True, (102, 104, 105, 106, 108, 110),
        ((102, 0.0102), (104, 0.1114), (105, 0.2233), (106, 0.2733), (108, 0.2646), (110, 0.1172)),
        '#006985', '',
    ),
    Element(
        47, "Ag", 'Silver', 107.86822,
        'transition metal', 'solid', 11, 5,
        True, (107, 109),
        ((107, 0.51839), (109, 0.48161)),
        '#c0c0c0', '',
    ),
    Element(
        48, "Cd", 'Cadmium', 112.4144,
        'transition metal', 'solid', 12, 5,
        True, (106, 108, 110, 111, 112, 114),
        ((106, 0.0125), (108, 0.0089), (110, 0.1249), (111, 0.128), (112, 0.2413), (113, 0.1222), (114, 0.2873), (116, 0.0749)),
        '#ffd98f', '',
    ),
    Element(
        49, "In", 'Indium', 114.8181,
        'post-transition metal', 'solid', 13, 5,
        True, (113,),
        ((113, 0.0429), (115, 0.9571)),
        '#a67573', '',
    ),
    Element(
        50, "Sn", 'Tin', 118.7107,
        'post-transition metal', 'solid', 14, 5,
        True, (112, 114, 115, 116, 117, 118, 119, 120, 122, 124),
        ((112, 0.0097), (114, 0.0066), (115, 0.0034), (116, 0.1454), (117, 0.0768), (118, 0.2422), (119, 0.0859), (120, 0.3258), (122, 0.0463), (124, 0.0579)),
        '#668080', '',
    ),
    Element(
        51, "Sb", 'Antimony', 121.7601,
        'metalloid', 'solid', 15, 5,
        True, (121, 123),
        ((121, 0.5721), (123, 0.4279)),
        '#9e63b5', '',
    ),
    Element(
        52, "Te", 'Tellurium', 127.603,
        'metalloid', 'solid', 16, 5,
        True, (120, 122, 123, 124, 125, 126),
        ((120, 0.0009), (122, 0.0255), (123, 0.0089), (124, 0.0474), (125, 0.0707), (126, 0.1884), (128, 0.3174), (130, 0.3408)),
        '#d47a00', '',
    ),
    Element(
        53, "I", 'Iodine', 126.904473,
        'nonmetal', 'solid', 17, 5,
        True, (127,),
        ((127, 1.0),),
        '#940094', '',
    ),
    Element(
        54, "Xe", 'Xenon', 131.2936,
        'noble gas', 'gas', 18, 5,
        True, (126, 128, 129, 130, 131, 132, 134),
        ((124, 0.000952), (126, 0.00089), (128, 0.019102), (129, 0.264006), (130, 0.04071), (131, 0.212324), (132, 0.269086), (134, 0.104357), (136, 0.088573)),
        '#429eb0', '',
    ),
    Element(
        55, "Cs", 'Cesium', 132.905451966,
        'alkali metal', 'solid', 1, 6,
        True, (133,),
        ((133, 1.0),),
        '#57178f', '',
    ),
    Element(
        56, "Ba", 'Barium', 137.3277,
        'alkaline earth metal', 'solid', 2, 6,
        True, (132, 134, 135, 136, 137, 138),
        ((130, 0.00106), (132, 0.00101), (134, 0.02417), (135, 0.06592), (136, 0.07854), (137, 0.11232), (138, 0.71698)),
        '#00c900', '',
    ),
    Element(
        57, "La", 'Lanthanum', 138.905477,
        'lanthanide', 'solid', 3, 6,
        True, (139,),
        ((138, 0.0008881), (139, 0.9991119)),
        '#70d4ff', '',
    ),
    Element(
        58, "Ce", 'Cerium', 140.1161,
        'lanthanide', 'solid', 3, 6,
        True, (136, 138, 140, 142),
        ((136, 0.00185), (138, 0.00251), (140, 0.8845), (142, 0.11114)),
        '#ffffc7', '',
    ),
    Element(
        59, "Pr", 'Praseodymium', 140.907662,
        'lanthanide', 'solid', 3, 6,
        True, (141,),
        ((141, 1.0),),
        '#d9ffc7', '',
    ),
    Element(
        60, "Nd", 'Neodymium', 144.2423,
        'lanthanide', 'solid', 3, 6,
        True, (142, 143, 145, 146, 148),
        ((142, 0.27152), (143, 0.12174), (144, 0.23798), (145, 0.08293), (146, 0.17189), (148, 0.05756), (150, 0.05638)),
        '#c7ffc7', '',
    ),
    Element(
        62, "Sm", 'Samarium', 150.362,
        'lanthanide', 'solid', 3, 6,
        True, (144, 149, 150, 152, 154),
        ((144, 0.0307), (147, 0.1499), (148, 0.1124), (149, 0.1382), (150, 0.0738), (152, 0.2675), (154, 0.2275)),
        '#8fffc7', '',
    ),
    Element(
        63, "Eu", 'Europium', 151.9641,
        'lanthanide', 'solid', 3, 6,
        True, (153,),
        ((151, 0.4781), (153, 0.5219)),
        '#61ffc7', '',
    ),
    Element(
        64, "Gd", 'Gadolinium', 157.253,
        'lanthanide', 'solid', 3, 6,
        True, (154, 155, 156, 157, 158, 160),
        ((152, 0.002), (154, 0.0218), (155, 0.148), (156, 0.2047), (157, 0.1565), (158, 0.2484), (160, 0.2186)),
        '#45ffc7', '',
    ),
    Element(
        65, "Tb", 'Terbium', 158.925352,
        'lanthanide', 'solid', 3, 6,
        True, (159,),
        ((159, 1.0),),
        '#30ffc7', '',
    ),
    Element(
        66, "Dy", 'Dysprosium', 162.5001,
        'lanthanide', 'solid', 3, 6,
        True, (156, 158, 160, 161, 162, 163, 164),
        ((156, 0.00056), (158, 0.00095), (160, 0.02329), (161, 0.18889), (162, 0.25475), (163, 0.24896), (164, 0.2826)),
        '#1fffc7', '',
    ),
    Element(
        67, "Ho", 'Holmium', 164.930332,
        'lanthanide', 'solid', 3, 6,
        True, (165,),
        ((165, 1.0),),
        '#00ff9c', '',
    ),
    Element(
        68, "Er", 'Erbium', 167.2593,
        'lanthanide', 'solid', 3, 6,
        True, (162, 164, 166, 167, 168, 170),
        ((162, 0.00139), (164, 0.01601), (166, 0.33503), (167, 0.22869), (168, 0.26978), (170, 0.1491)),
        '#00e675', '',
    ),
    Element(
        69, "Tm", 'Thulium', 168.934222,
        'lanthanide', 'solid', 3, 6,
        True, (169,),
        ((169, 1.0),),
        '#00d452', '',
    ),
    Element(
        70, "Yb", 'Ytterbium', 173.0451,
        'lanthanide', 'solid', 3, 6,
        True, (168, 170, 171, 172, 173, 174, 176),
        ((168, 0.00123), (170, 0.02982), (171, 0.1409), (172, 0.2168), (173, 0.16103), (174, 0.32026), (176, 0.12996)),
        '#00bf38', '',
    ),
    Element(
        71, "Lu", 'Lutetium', 174.96681,
        'lanthanide', 'solid', 3, 6,
        True, (175,),
        ((175, 0.97401), (176, 0.02599)),
        '#00ab24', '',
    ),
    Element(
        72, "Hf", 'Hafnium', 178.492,
        'transition metal', 'solid', 4, 6,
        True, (176, 177, 178, 179, 180),
        ((174, 0.0016), (176, 0.0526), (177, 0.186), (178, 0.2728), (179, 0.1362), (180, 0.3508)),
        '#4dc2ff', '',
    ),
    Element(
        73, "Ta", 'Tantalum', 180.947882,
        'transition metal', 'solid', 5, 6,
        True, (180, 181),
        ((180, 0.0001201), (181, 0.9998799)),
        '#4da6ff', '',
    ),
    Element(
        74, "W", 'Tungsten', 183.841,
        'transition metal', 'solid', 6, 6,
        True, (182, 183, 184, 186),
        ((180, 0.0012), (182, 0.265), (183, 0.1431), (184, 0.3064), (186, 0.2843)),
        '#2194d6', '',
    ),
    Element(
        75, "Re", 'Rhenium', 186.2071,
        'transition metal', 'solid', 7, 6,
        True, (185,),
        ((185, 0.374), (187, 0.626)),
        '#267dab', '',
    ),
    Element(
        76, "Os", 'Osmium', 190.233,
        'transition metal', 'solid', 8, 6,
        True, (187, 188, 189, 190, 192),
        ((184, 0.0002), (186, 0.0159), (187, 0.0196), (188, 0.1324), (189, 0.1615), (190, 0.2626), (192, 0.4078)),
        '#266696', '',
    ),
    Element(
        77, "Ir", 'Iridium', 192.2173,
        'transition metal', 'solid', 9, 6,
        True, (191, 193),
        ((191, 0.373), (193, 0.627)),
        '#175487', '',
    ),
    Element(
        78, "Pt", 'Platinum', 195.0849,
        'transition metal', 'solid', 10, 6,
        True, (192, 194, 195, 196, 198),
        ((190, 0.00012), (192, 0.00782), (194, 0.3286), (195, 0.3378), (196, 0.2521), (198, 0.07356)),
        '#d0d0e0', '',
    ),
    Element(
        79, "Au", 'Gold', 196.9665695,
        'transition metal', 'solid', 11, 6,
        True, (197,),
        ((197, 1.0),),
        '#ffd123', '',
    ),
    Element(
        80, "Hg", 'Mercury', 200.5923,
        'transition metal', 'liquid', 12, 6,
        True, (196, 198, 199, 200, 201, 202, 204),
        ((196, 0.0015), (198, 0.0997), (199, 0.1687), (200, 0.231), (201, 0.1318), (202, 0.2986), (204, 0.0687)),
        '#b8b8d0', '',
    ),
    Element(
        81, "Tl", 'Thallium', 204.38,
        'post-transition metal', 'solid', 13, 6,
        True, (203, 205),
        ((203, 0.2952), (205, 0.7048)),
        '#a6544d', '',
    ),
    Element(
        82, "Pb", 'Lead', 207.21,
        'post-transition metal', 'solid', 14, 6,
        True, (204, 206, 207, 208),
        ((204, 0.014), (206, 0.241), (207, 0.221), (208, 0.524)),
        '#575961', '',
    ),
    Element(
        83, "Bi", 'Bismuth', 208.980401,
        'post-transition metal', 'solid', 15, 6,
        False, (),
        ((209, 1.0),),
        '#9e4fb5', 'Bi-209 is primordial but alpha-radioactive (t1/2 ~ 2.01e19 y)',
    ),
)

ELEMENT_BY_SYMBOL: dict[str, Element] = {e.symbol: e for e in ELEMENTS}
ELEMENT_BY_Z: dict[int, Element] = {e.z: e for e in ELEMENTS}
STABLE_ELEMENTS: tuple[Element, ...] = tuple(e for e in ELEMENTS if e.stable)


def element(symbol: str) -> Element:
    return ELEMENT_BY_SYMBOL[symbol]
