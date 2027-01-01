"""Header, reagent/apparatus shelves and the vessel inspector."""

from __future__ import annotations

import pygame

from ..config import APP_NAME, APP_SUBTITLE, APP_VERSION
from ..data.apparatus import APPARATUS, get_apparatus
from ..data.chemicals import CATEGORIES, CHEMICALS, by_category, get_chemical
from ..model.lab import Lab
from . import shapes
from . import theme as T
from .widgets import UI

SIDEBAR_PAD = 12
CARD_H = 44
CARD_GAP = 6


class Panels:
    """View state that is not part of the saved lab (shelf selections, modal)."""

    def __init__(self) -> None:
        self.tab: str = "reagents"
        self.category: str = "all"
        self.qty: float = 5.0
        self.molarity: float = 1.0
        self.serial: int = 1
        self.necks: int = 3
        self.show_instruments: bool = False
        self.instrument: str = "uvvis"
        self.apparatus_category: str = "all"


# ---------------------------------------------------------------------------
# header
# ---------------------------------------------------------------------------
def draw_header(ui: UI, lab: Lab, panels: Panels) -> None:
    screen = ui.screen
    rect = pygame.Rect(0, 0, screen.get_width(), 56)
    pygame.draw.rect(screen, (15, 23, 42), rect)
    pygame.draw.line(screen, T.BORDER, (0, 55), (rect.width, 55))

    logo = pygame.Rect(16, 12, 32, 32)
    pygame.draw.rect(screen, (8, 47, 73), logo, border_radius=8)
    pygame.draw.rect(screen, (14, 116, 144), logo, width=1, border_radius=8)
    _draw_flask_glyph(ui, logo)

    ui.label(APP_NAME, (58, 14), 14, T.WHITE, bold=True)
    ui.label(f"{APP_SUBTITLE}  v{APP_VERSION}", (58, 33), 10, T.TEXT_FAINT)

    # right-hand controls, laid out from the right edge
    x = rect.width - 16
    instruments_w = 210
    instruments = pygame.Rect(x - instruments_w, 12, instruments_w, 32)
    x = instruments.left - 8

    wash_w = 96
    wash = pygame.Rect(x - wash_w, 12, wash_w, 32)
    x = wash.left - 6

    tap_w = 108
    tap = pygame.Rect(x - tap_w, 12, tap_w, 32)
    x = tap.left - 6

    hood_w = 96
    hood = pygame.Rect(x - hood_w, 12, hood_w, 32)
    x = hood.left - 6

    safety_w = 158
    safety = pygame.Rect(x - safety_w, 12, safety_w, 32)
    x = safety.left - 8

    undo_w = 34
    undo = pygame.Rect(x - undo_w, 12, undo_w, 32)
    x = undo.left - 4
    redo = pygame.Rect(x - undo_w, 12, undo_w, 32)

    if ui.button(undo, "U", variant="ghost", enabled=lab.can_undo, size=12, bold=True):
        lab.undo()
    if ui.hovered(undo):
        ui.tooltip("Undo (Ctrl+Z)")
    if ui.button(redo, "R", variant="ghost", enabled=lab.can_redo, size=12, bold=True):
        lab.redo()
    if ui.hovered(redo):
        ui.tooltip("Redo (Ctrl+Y)")

    safety_active = lab.settings.safety_mode
    if ui.button(
        safety,
        "Safety Lab: ON" if safety_active else "Core Bench",
        variant="success" if safety_active else "ghost",
        active=safety_active, size=11, bold=True,
    ):
        lab.settings.safety_mode = not lab.settings.safety_mode
        lab.say("Safety lab fixtures " + ("enabled." if lab.settings.safety_mode else "hidden."))

    if safety_active:
        if ui.button(
            hood, f"Hood {'ON' if lab.settings.hood_on else 'OFF'}",
            variant="sky" if lab.settings.hood_on else "ghost", size=11,
        ):
            lab.settings.hood_on = not lab.settings.hood_on
        if ui.button(
            tap, f"DI tap {'open' if lab.settings.faucet_on else 'closed'}",
            variant="sky" if lab.settings.faucet_on else "ghost", size=11,
        ):
            lab.settings.faucet_on = not lab.settings.faucet_on
        if ui.button(wash, "Eye wash", variant="warning", size=11):
            lab.start_eye_wash()

    if ui.button(instruments, "Instruments  UV/IR/MS/NMR/XRD", variant="indigo", size=11, bold=True):
        panels.show_instruments = True


def _draw_flask_glyph(ui: UI, rect: pygame.Rect) -> None:
    cx, top = rect.centerx, rect.top + 7
    pygame.draw.line(ui.screen, T.SKY, (cx, top), (cx, top + 7), 2)
    pygame.draw.line(ui.screen, T.SKY, (cx - 4, top), (cx + 4, top), 2)
    pygame.draw.polygon(
        ui.screen, T.SKY,
        [(cx - 2, top + 7), (cx + 2, top + 7), (cx + 8, rect.bottom - 7), (cx - 8, rect.bottom - 7)],
        2,
    )


# ---------------------------------------------------------------------------
# sidebar
# ---------------------------------------------------------------------------
def draw_sidebar(ui: UI, lab: Lab, panels: Panels, rect: pygame.Rect) -> None:
    pygame.draw.rect(ui.screen, (12, 19, 34), rect)
    pygame.draw.line(ui.screen, T.BORDER, (rect.right - 1, rect.top), (rect.right - 1, rect.bottom))

    half = rect.width // 2
    reagents_tab = pygame.Rect(rect.left, rect.top, half, 38)
    apparatus_tab = pygame.Rect(rect.left + half, rect.top, rect.width - half, 38)

    for tab_rect, key, text in (
        (reagents_tab, "reagents", f"Reagents ({len(CHEMICALS)})"),
        (apparatus_tab, "apparatus", f"Apparatus ({len(APPARATUS)})"),
    ):
        active = panels.tab == key
        pygame.draw.rect(ui.screen, (30, 41, 59) if active else (12, 19, 34), tab_rect)
        colour = T.SKY if active else T.TEXT_DIM
        ui.label(text.upper(), tab_rect.center, 10, colour, bold=True, align="center")
        if active:
            pygame.draw.line(ui.screen, T.SKY, (tab_rect.left, tab_rect.bottom - 2), (tab_rect.right, tab_rect.bottom - 2), 2)
        if ui.clicked(tab_rect):
            panels.tab = key
    pygame.draw.line(ui.screen, T.BORDER, (rect.left, rect.top + 38), (rect.right, rect.top + 38))

    body = pygame.Rect(rect.left + SIDEBAR_PAD, rect.top + 50, rect.width - SIDEBAR_PAD * 2, rect.height - 62)
    if panels.tab == "reagents":
        _draw_reagent_shelf(ui, lab, panels, body)
    else:
        _draw_apparatus_shelf(ui, lab, panels, body)


def _draw_reagent_shelf(ui: UI, lab: Lab, panels: Panels, rect: pygame.Rect) -> None:
    controls = pygame.Rect(rect.left, rect.top, rect.width, 142)
    ui.panel(controls, fill=(10, 15, 27), border=T.BORDER_SOFT, radius=10)

    ui.label("Dispense quantity", (controls.left + 10, controls.top + 13), 10, T.TEXT_DIM)
    ui.label(
        "mL for liquids - g for solids",
        (controls.right - 10, controls.top + 13), 9, T.TEXT_FAINT, align="right",
    )

    qty_rect = pygame.Rect(controls.left + 10, controls.top + 25, 92, 26)
    panels.qty = ui.number_field(
        "qty", qty_rect, panels.qty, step=0.25, lo=0.01, hi=1000.0, decimals=2, size=12
    )
    mol_rect = pygame.Rect(qty_rect.right + 8, controls.top + 25, 92, 26)
    panels.molarity = ui.number_field(
        "mol", mol_rect, panels.molarity, step=0.1, lo=0.1, hi=20.0, decimals=2, suffix="M", size=12
    )
    hint = pygame.Rect(mol_rect.right + 8, controls.top + 25, controls.right - mol_rect.right - 18, 26)
    pygame.draw.rect(ui.screen, (15, 23, 42), hint, border_radius=6)
    ui.label("mL / g", hint.center, 9, T.TEXT_FAINT, align="center")

    preset_x = controls.left + 10
    for preset in (0.05, 1.0, 10.0, 25.0):
        chip = pygame.Rect(preset_x, controls.top + 58, 46, 20)
        if ui.chip(chip, f"{preset:g}", active=abs(panels.qty - preset) < 1e-9, size=10):
            panels.qty = preset
        preset_x = chip.right + 5

    chips_top = controls.top + 86
    x, y = controls.left + 10, chips_top
    for category in CATEGORIES:
        width = ui.fonts.width(category, 10) + 16
        if x + width > controls.right - 10:
            x = controls.left + 10
            y += 22
        chip = pygame.Rect(x, y, width, 20)
        if ui.chip(chip, category, active=panels.category == category, size=10):
            panels.category = category
        x = chip.right + 5
    ui.label(
        f"{len(by_category(panels.category))} reagents shown",
        (controls.right - 10, controls.bottom - 10), 9, T.TEXT_FAINT, align="right",
    )

    list_rect = pygame.Rect(rect.left, controls.bottom + 10, rect.width, rect.bottom - controls.bottom - 10)
    items = by_category(panels.category)
    content_h = len(items) * (CARD_H + CARD_GAP)
    offset = ui.begin_scroll("reagents", list_rect, content_h)

    for index, chem in enumerate(items):
        card = pygame.Rect(
            list_rect.left, list_rect.top + index * (CARD_H + CARD_GAP) - int(offset),
            list_rect.width - 6, CARD_H,
        )
        if card.bottom < list_rect.top - CARD_H or card.top > list_rect.bottom + CARD_H:
            continue
        if _reagent_card(ui, chem, card, panels):
            lab.push_undo()
            lab.add_reagent(chem.id, panels.qty, panels.molarity if chem.is_liquid else None)
    ui.end_scroll(list_rect, content_h, offset)


def _reagent_card(ui: UI, chem, card: pygame.Rect, panels: Panels) -> bool:
    hovered = ui.hovered(card)
    pygame.draw.rect(ui.screen, (30, 41, 59) if hovered else (23, 33, 54), card, border_radius=9)
    pygame.draw.rect(ui.screen, T.BORDER if hovered else (36, 48, 68), card, width=1, border_radius=9)

    swatch = pygame.Rect(card.left + 8, card.top + 8, 28, 28)
    _draw_reagent_icon(ui, chem, swatch)

    ui.formula(
        chem.formula, (swatch.right + 10, card.top + 10), 12,
        T.WHITE if hovered else T.TEXT, bold=True,
    )
    ui.label(chem.name, (swatch.right + 10, card.top + 28), 9, T.TEXT_DIM)
    ui.label(
        f"{chem.unit}  {chem.molarity:g} M" if chem.is_liquid else f"{chem.unit}  solid",
        (card.right - 8, card.top + 12), 9, T.TEXT_FAINT, mono=True, align="right",
    )
    if chem.hazard:
        ui.label(chem.hazard, (card.right - 8, card.top + 30), 8, T.AMBER, align="right")
    ui.label("+", (card.right - 12, card.centery + 4), 14, T.SKY if hovered else T.TEXT_FAINT, bold=True, align="right")
    if hovered:
        ui.tooltip(f"{chem.name} - click to add {panels.qty:g} {chem.unit} to the selected vessel")
    return ui.clicked(card)


def _draw_reagent_icon(ui: UI, chem, rect: pygame.Rect) -> None:
    pygame.draw.rect(ui.screen, (10, 15, 27), rect, border_radius=6)
    pygame.draw.rect(ui.screen, (36, 48, 68), rect, width=1, border_radius=6)
    neck = pygame.Rect(rect.centerx - 4, rect.top + 3, 8, 4)
    pygame.draw.rect(ui.screen, (71, 85, 105), neck, border_radius=1)
    body = pygame.Rect(rect.left + 5, rect.top + 7, rect.width - 10, rect.height - 10)
    pygame.draw.rect(ui.screen, (51, 65, 85), body, width=1, border_radius=2)

    inner = body.inflate(-2, -2)
    if chem.is_liquid:
        fill = pygame.Rect(inner.left, inner.top + inner.height // 2, inner.width, inner.height // 2)
        pygame.draw.rect(ui.screen, (*chem.color, int(chem.alpha * 255)), fill)
        pygame.draw.rect(ui.screen, T.lighten(chem.color, 0.35), (fill.left, fill.top, fill.width, 1))
    else:
        fill = pygame.Rect(inner.left, inner.bottom - inner.height // 2, inner.width, inner.height // 2)
        pygame.draw.rect(ui.screen, chem.color, fill)
        pygame.draw.circle(ui.screen, T.lighten(chem.color, 0.2), (fill.left + 3, fill.top + 2), 1)


def _draw_apparatus_shelf(ui: UI, lab: Lab, panels: Panels, rect: pygame.Rect) -> None:
    controls = pygame.Rect(rect.left, rect.top, rect.width, 78)
    ui.panel(controls, fill=(10, 15, 27), border=T.BORDER_SOFT, radius=10)

    ui.label("Spawn qty", (controls.left + 10, controls.top + 14), 10, T.TEXT_DIM)
    x = controls.left + 80
    for count in (1, 2, 5, 10):
        chip = pygame.Rect(x, controls.top + 6, 36, 18)
        if ui.chip(chip, f"{count}x", active=panels.serial == count, size=9):
            panels.serial = count
        x = chip.right + 4

    ui.label("Flask necks", (controls.left + 10, controls.top + 44), 10, T.TEXT_DIM)
    slider = pygame.Rect(controls.left + 84, controls.top + 44, 150, 16)
    panels.necks = int(round(ui.slider("necks", slider, panels.necks, 1, 10, step=1)))
    ui.label(str(panels.necks), (slider.right + 10, controls.top + 44), 10, T.SKY, mono=True)

    ui.label("Click to place on the bench", (controls.right - 10, controls.top + 60), 9, T.TEXT_FAINT, align="right")

    list_top = controls.bottom + 12
    list_rect = pygame.Rect(rect.left, list_top, rect.width, rect.bottom - list_top)
    content_h = len(APPARATUS) * (CARD_H + CARD_GAP)
    offset = ui.begin_scroll("apparatus", list_rect, content_h)

    for index, definition in enumerate(APPARATUS):
        card = pygame.Rect(
            list_rect.left, list_rect.top + index * (CARD_H + CARD_GAP) - int(offset),
            list_rect.width - 6, CARD_H,
        )
        if card.bottom < list_rect.top - CARD_H or card.top > list_rect.bottom + CARD_H:
            continue
        hovered = ui.hovered(card)
        pygame.draw.rect(ui.screen, (30, 41, 59) if hovered else (23, 33, 54), card, border_radius=9)
        pygame.draw.rect(ui.screen, T.BORDER if hovered else (36, 48, 68), card, width=1, border_radius=9)
        icon = pygame.Rect(card.left + 8, card.top + 10, 26, 24)
        _draw_apparatus_icon(ui, definition.id, icon, T.SKY if hovered else T.TEXT_DIM)
        ui.label(definition.name, (icon.right + 10, card.top + 13), 10, T.TEXT)
        ui.label(
            f"{definition.category}  {definition.max_vol:g} mL" if definition.max_vol else definition.category,
            (icon.right + 10, card.top + 28), 9, T.TEXT_FAINT,
        )
        ui.label(f"+{panels.serial}", (card.right - 8, card.centery), 10, T.SKY, mono=True, align="right")
        if ui.clicked(card):
            lab.push_undo()
            lab.spawn_apparatus(definition.id, panels.serial, necks=panels.necks)
        if hovered:
            ui.tooltip(definition.name)
    ui.end_scroll(list_rect, content_h, offset)


def _draw_apparatus_icon(ui: UI, type_id: str, rect: pygame.Rect, colour: tuple[int, int, int]) -> None:
    if type_id in shapes._BUILDERS:
        w, h = rect.width, rect.height
        mask = shapes.body_mask(type_id, w, h)
        tint = pygame.Surface((w, h), pygame.SRCALPHA)
        tint.fill((*colour, 55))
        tint.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        ui.screen.blit(tint, rect.topleft)
        points = shapes.body_outline(type_id, w, h)
        if len(points) > 2:
            pygame.draw.lines(ui.screen, colour, True, [(rect.x + x, rect.y + y) for x, y in points], 1)
        return

    screen = ui.screen
    c = colour
    if type_id == "bunsen":
        pygame.draw.line(screen, c, (rect.centerx, rect.bottom - 4), (rect.centerx, rect.top + 10), 2)
        pygame.draw.polygon(screen, T.AMBER, [(rect.centerx, rect.top + 2), (rect.centerx + 3, rect.top + 9), (rect.centerx - 3, rect.top + 9)])
        pygame.draw.line(screen, c, (rect.left + 4, rect.bottom - 3), (rect.right - 4, rect.bottom - 3), 2)
    elif type_id == "balance":
        pygame.draw.line(screen, c, (rect.left + 3, rect.top + 8), (rect.right - 3, rect.top + 8), 2)
        pygame.draw.rect(screen, c, (rect.left + 4, rect.top + 13, rect.width - 8, 8), width=1, border_radius=2)
    elif type_id == "thermometer":
        pygame.draw.line(screen, c, (rect.centerx, rect.top + 2), (rect.centerx, rect.bottom - 7), 2)
        pygame.draw.circle(screen, T.ROSE, (rect.centerx, rect.bottom - 5), 3)
    elif type_id == "pressure_gauge":
        pygame.draw.circle(screen, c, (rect.centerx, rect.top + 10), 8, 1)
        pygame.draw.line(screen, T.AMBER, (rect.centerx, rect.top + 10), (rect.centerx + 4, rect.top + 6), 1)
    elif type_id in ("glass_plug", "rubber_plug"):
        pygame.draw.polygon(screen, c, [
            (rect.left + 5, rect.top + 6), (rect.right - 5, rect.top + 6),
            (rect.right - 8, rect.bottom - 6), (rect.left + 8, rect.bottom - 6),
        ], 1)
    elif type_id == "glass_tube":
        pygame.draw.lines(screen, c, False, [
            (rect.left + 4, rect.bottom - 3), (rect.left + 4, rect.top + 6),
            (rect.right - 4, rect.top + 6), (rect.right - 4, rect.top + 6),
        ], 2)
    elif type_id == "pump":
        pygame.draw.circle(screen, c, rect.center, 8, 1)
        pygame.draw.circle(screen, c, rect.center, 2)
    else:
        pygame.draw.rect(screen, c, rect.inflate(-8, -8), width=1, border_radius=3)


# ---------------------------------------------------------------------------
# inspector
# ---------------------------------------------------------------------------
def draw_inspector(ui: UI, lab: Lab, rect: pygame.Rect) -> None:
    pygame.draw.rect(ui.screen, (12, 19, 34), rect)
    pygame.draw.line(ui.screen, T.BORDER, (rect.left, rect.top), (rect.left, rect.bottom))

    pad = 14
    x = rect.left + pad
    width = rect.width - pad * 2
    y = rect.top + 16

    ui.label("VESSEL INSPECTOR", (x, y), 10, T.TEXT_DIM, bold=True)
    y += 20

    vessel = lab.selected
    if vessel is None:
        ui.panel(pygame.Rect(x, y, width, 70), fill=(15, 23, 42), border=T.BORDER_SOFT)
        ui.label("No vessel selected", (x + 12, y + 20), 11, T.TEXT_DIM)
        ui.label("Click any vessel on the bench", (x + 12, y + 38), 9, T.TEXT_FAINT)
        return

    metrics = lab.metrics(vessel)
    ui.label(vessel.label, (x, y), 13, T.WHITE, bold=True)
    ui.label(get_apparatus(vessel.type_id).name if get_apparatus(vessel.type_id) else vessel.type_id, (x, y + 16), 9, T.TEXT_FAINT)
    y += 38

    cards = [
        ("Temperature", f"{vessel.temp:.1f} C", T.AMBER),
        ("Acidity", f"{metrics.ph:.2f}" if metrics.has_solution else "n/a", T.EMERALD),
        (
            "Liquid volume",
            f"{metrics.volume_ml:.2f} / {vessel.max_vol:g} mL" if vessel.holds_liquid else "n/a",
            T.SKY,
        ),
        ("Pressure", f"{metrics.pressure_kpa:.1f} kPa", T.ROSE if metrics.overpressure else T.TEXT),
    ]
    card_w = (width - 8) // 2
    for index, (label, value, colour) in enumerate(cards):
        col, row = index % 2, index // 2
        card = pygame.Rect(x + col * (card_w + 8), y + row * 52, card_w, 46)
        ui.panel(card, fill=(10, 15, 27), border=T.BORDER_SOFT, radius=8)
        ui.label(label, (card.left + 8, card.top + 12), 9, T.TEXT_FAINT)
        size = 14 if len(value) < 12 else 11
        ui.label(value, (card.left + 8, card.top + 30), size, colour, bold=True, mono=True)
    y += 112

    ui.label("Composition", (x, y), 10, T.TEXT_DIM, bold=True)
    y += 16
    if not vessel.contents:
        ui.label("No contents" if vessel.holds_liquid else "No contents - apparatus only", (x, y), 10, T.TEXT_FAINT)
        y += 18
    else:
        for item in vessel.contents[:9]:
            chem = get_chemical(item.chem_id)
            if chem is None:
                continue
            ui.formula(chem.formula, (x, y + 8), 11, T.TEXT)
            amount = f"{item.amount:.2f} {chem.unit}"
            ui.label(amount, (x + width, y + 8), 10, T.TEXT_DIM, mono=True, align="right")
            y += 20
        y += 4

    y += 6
    ui.label("Readouts", (x, y), 10, T.TEXT_DIM, bold=True)
    y += 16
    rows = [
        ("Total mass", f"{metrics.total_mass_g:.2f} g"),
        ("Dissolved solids", f"{metrics.solid_mass_g:.2f} g"),
        ("Gas generated", f"{metrics.gas_mol * 1000:.2f} mmol"),
        ("Fill", f"{metrics.fill_ratio * 100:.0f} %"),
    ]
    for label, value in rows:
        ui.label(label, (x, y), 10, T.TEXT_FAINT)
        ui.label(value, (x + width, y), 10, T.TEXT_DIM, mono=True, align="right")
        y += 17

    y += 6
    warnings = _warnings(metrics, vessel)
    for text, colour in warnings:
        box = pygame.Rect(x, y, width, 22)
        pygame.draw.rect(ui.screen, T.mix(colour, T.BG, 0.78), box, border_radius=6)
        pygame.draw.rect(ui.screen, T.mix(colour, T.BG, 0.4), box, width=1, border_radius=6)
        ui.label(text, (box.left + 8, box.centery), 9, colour, bold=True, valign="center")
        y += 26

    button = pygame.Rect(x, rect.bottom - 52, width, 32)
    if ui.button(button, "Empty & rinse vessel", variant="ghost", size=11):
        lab.push_undo()
        lab.empty_vessel(vessel.id)


def _warnings(metrics, vessel) -> list[tuple[str, tuple[int, int, int]]]:
    out: list[tuple[str, tuple[int, int, int]]] = []
    if metrics.overpressure:
        out.append((f"STOPPER AT RISK  {metrics.pressure_kpa:.0f} kPa", T.ROSE))
    elif vessel.sealed and vessel.temp > 80:
        out.append(("Sealed and hot - pressure rising", T.AMBER))
    if metrics.effervescing:
        out.append(("Gas evolution in progress", T.CYAN))
    if metrics.ph <= 1.5 and metrics.has_solution:
        out.append(("Strongly acidic - corrosive", T.ROSE))
    elif metrics.ph >= 12.5 and metrics.has_solution:
        out.append(("Strongly basic - corrosive", T.VIOLET))
    return out[:3]
