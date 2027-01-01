"""Apparatus catalogue.

``insulation`` replaces the original ``v.type === 'dewar_flask' ? 0.05 : 1.0``
branch: a Dewar cools 20x slower because the data says so.  ``tare_mass``
replaces the hardcoded ``tareMass: 75.0`` every spawned vessel used to get.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ApparatusDef:
    id: str
    name: str
    category: str
    max_vol: float
    width: int
    height: int
    can_pour: bool = True
    necks: int = 1
    insulation: float = 1.0
    has_stopcock: bool = False
    is_plug: bool = False
    tare_mass: float = 85.0

    @property
    def holds_liquid(self) -> bool:
        return self.max_vol > 0


APPARATUS: tuple[ApparatusDef, ...] = (
    # ------------------------------- glassware ------------------------------
    ApparatusDef("beaker_250", "Beaker (250 mL)", "glassware", 250, 76, 96, tare_mass=92.4),
    ApparatusDef("erlenmeyer_250", "Erlenmeyer Flask", "glassware", 250, 84, 108, tare_mass=108.0),
    ApparatusDef("round_flask", "Multi-Neck Flask (1-10)", "glassware", 500, 98, 112, necks=3, tare_mass=145.0),
    ApparatusDef("test_tube", "Test Tube (30 mL)", "glassware", 30, 28, 108, tare_mass=12.0),
    # ------------------------------ volumetric ------------------------------
    ApparatusDef("volumetric_flask", "Volumetric Flask (250 mL)", "volumetric", 250, 78, 128, tare_mass=96.0),
    ApparatusDef("grad_cylinder", "Graduated Cylinder (100 mL)", "volumetric", 100, 42, 136, tare_mass=78.0),
    ApparatusDef("burette", "Titration Burette (50 mL)", "volumetric", 50, 28, 170, has_stopcock=True, tare_mass=64.0),
    ApparatusDef("pipette", "Graduated Pipette (10 mL)", "volumetric", 10, 22, 145, tare_mass=9.0),
    # -------------------------------- thermal -------------------------------
    ApparatusDef("dewar_flask", "Dewar Vacuum Flask", "thermal", 300, 82, 112, insulation=0.05, tare_mass=210.0),
    ApparatusDef("condenser", "Liebig Reflux Condenser", "thermal", 40, 38, 132, can_pour=False, tare_mass=130.0),
    ApparatusDef("bunsen", "Bunsen Burner", "thermal", 0, 58, 74, can_pour=False, tare_mass=240.0),
    # -------------------------------- sealing -------------------------------
    ApparatusDef("glass_plug", "Ground-Glass Stopper", "sealing", 0, 26, 26, can_pour=False, is_plug=True, tare_mass=8.0),
    ApparatusDef("rubber_plug", "Rubber Sealing Bung", "sealing", 0, 26, 24, can_pour=False, is_plug=True, tare_mass=4.0),
    # ------------------------------- transfer -------------------------------
    ApparatusDef("glass_tube", "Bendable Delivery Tube", "transfer", 15, 92, 56, can_pour=False, tare_mass=24.0),
    ApparatusDef("pump", "Peristaltic Transfer Pump", "transfer", 20, 78, 56, can_pour=False, tare_mass=420.0),
    # ------------------------------- measuring ------------------------------
    ApparatusDef("balance", "Analytical Balance (0.00 g)", "measuring", 0, 114, 52, can_pour=False, tare_mass=2100.0),
    ApparatusDef("thermometer", "Glass Thermometer (degC)", "measuring", 0, 18, 134, can_pour=False, tare_mass=14.0),
    ApparatusDef("pressure_gauge", "Bourdon Pressure Gauge", "measuring", 0, 54, 70, can_pour=False, tare_mass=180.0),
    # --------------------------------- prep ---------------------------------
    ApparatusDef("grinder", "Mortar & Pestle Grinder", "prep", 80, 78, 54, tare_mass=260.0),
)

APPARATUS_BY_ID: dict[str, ApparatusDef] = {a.id: a for a in APPARATUS}

APPARATUS_CATEGORIES: tuple[str, ...] = (
    "glassware", "volumetric", "thermal", "sealing", "transfer", "measuring", "prep",
)

PLUG_IDS: frozenset[str] = frozenset(a.id for a in APPARATUS if a.is_plug)


def get_apparatus(type_id: str) -> ApparatusDef | None:
    return APPARATUS_BY_ID.get(type_id)
