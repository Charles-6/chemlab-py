"""The catalogue must stay aligned with the original TSX (plus the additions)."""

from __future__ import annotations

from chemcore.catalog import APPARATUS, CATEGORIES, REAGENTS

#: the 18 reagents of the original single-file React app
ORIGINAL_REAGENTS = {
    "Deionized Water",
    "Ethanol (95%)",
    "Hydrochloric Acid",
    "Sulfuric Acid",
    "Nitric Acid",
    "Sodium Hydroxide",
    "Aqueous Ammonia",
    "Copper(II) Sulfate",
    "Potassium Permanganate",
    "Silver Nitrate",
    "Iron(III) Chloride",
    "Phenolphthalein",
    "Zinc Granules",
    "Copper Turnings",
    "Iron Filings",
    "Sodium Bicarbonate",
    "Calcium Carbonate",
    "Manganese Dioxide",
}

#: the 19 apparatus of the original single-file React app
ORIGINAL_APPARATUS = {
    "Beaker (250 mL)",
    "Erlenmeyer Flask",
    "Multi-Neck Flask (1\u201310)",
    "Volumetric Flask (250 mL)",
    "Graduated Cylinder (100 mL)",
    "Titration Burette (50 mL)",
    "Graduated Pipette (10 mL)",
    "Test Tube (30 mL)",
    "Dewar Vacuum Flask",
    "Liebig Reflux Condenser",
    "Bunsen Burner",
    "Ground-Glass Stopper",
    "Rubber Sealing Bung",
    "Bendable Delivery Tube",
    "Peristaltic Transfer Pump",
    "Analytical Balance (0.00g)",
    "Glass Thermometer (\u00b0C)",
    "Bourdon Pressure Gauge",
    "Mortar & Pestle Grinder",
}

#: the v6 catalogue expands the bench from 19 to 74 pieces
V6_APPARATUS = 74


def test_all_original_reagents_are_present():
    names = {reagent.name for reagent in REAGENTS}
    assert ORIGINAL_REAGENTS <= names
    assert len(REAGENTS) == 686


def test_all_original_apparatus_are_present():
    names = {definition.name for definition in APPARATUS}
    assert ORIGINAL_APPARATUS <= names
    assert len(APPARATUS) == V6_APPARATUS


def test_v6_categories_and_new_pieces_are_present():
    by_id = {definition.id: definition for definition in APPARATUS}
    for type_id in (
        "petri_dish", "filter_funnel", "desiccator", "weigh_bottle",
        "soxhlet", "gas_syringe", "buchner_funnel", "chrom_column",
        "retort_frame", "ring_mat", "hydrometer", "eudiometer",
        "bell_jar", "kipp_apparatus", "microscope_slide",
    ):
        assert type_id in by_id
    categories = {definition.category for definition in APPARATUS}
    assert {"filtration", "separation", "storage", "supports", "tools", "gas_handling"} <= categories


def test_every_reagent_has_a_known_category():
    for reagent in REAGENTS:
        assert reagent.category in CATEGORIES


def test_ids_are_unique():
    reagent_ids = [reagent.id for reagent in REAGENTS]
    apparatus_ids = [definition.id for definition in APPARATUS]
    assert len(reagent_ids) == len(set(reagent_ids))
    assert len(apparatus_ids) == len(set(apparatus_ids))
