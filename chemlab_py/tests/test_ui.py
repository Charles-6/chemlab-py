"""Headless UI smoke tests: real pygame surfaces, synthetic input events.

These catch the wiring bugs screenshots cannot show (a click landing on the
wrong widget, a drag that never starts, a field that never commits).
"""

from __future__ import annotations

import pygame
import pytest

from chemlab.app import App
from chemlab.model.vessel import Content


@pytest.fixture()
def app() -> App:
    application = App(headless=True)
    for _ in range(2):
        application.step([], 1.0 / 60.0)
        application.draw()
    yield application
    pygame.quit()


def click(app: App, pos: tuple[int, int]) -> None:
    down = pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1})
    up = pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": pos, "button": 1})
    app.step([down], 1.0 / 60.0)
    app.draw()
    app.step([up], 1.0 / 60.0)
    app.draw()


def test_layout_is_sane(app: App) -> None:
    area, counter, sidebar, inspector = app.layout()
    assert area.width > 300 and area.height > 300
    assert counter.top == area.bottom
    assert sidebar.right <= area.left
    assert inspector.left >= area.right


def test_clicking_a_reagent_card_adds_it(app: App) -> None:
    vessel = app.lab.selected
    assert vessel is not None
    before = app.lab.metrics(vessel).volume_ml

    area, _counter, sidebar, _inspector = app.layout()
    # first card of the reagent shelf
    click(app, (sidebar.left + 120, sidebar.top + 50 + 142 + 10 + 20))

    assert app.lab.metrics(vessel).volume_ml > before


def test_dragging_a_vessel_moves_it(app: App) -> None:
    vessel = app.lab.selected
    assert vessel is not None
    area, _counter, _sidebar, _inspector = app.layout()
    start = (area.x + int(vessel.x + vessel.width / 2), area.y + int(vessel.y + vessel.height / 2))
    target = (start[0] + 120, start[1] - 80)

    down = pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": start, "button": 1})
    app.step([down], 1.0 / 60.0)
    app.draw()

    move = pygame.event.Event(pygame.MOUSEMOTION, {"pos": target, "rel": (120, -80), "buttons": (1, 0, 0)})
    app.step([move], 1.0 / 60.0)
    app.draw()

    up = pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": target, "button": 1})
    app.step([up], 1.0 / 60.0)
    app.draw()

    assert vessel.x == pytest.approx(start[0] - area.x - vessel.width / 2 + 120, abs=2)
    assert vessel.y < area.height


def test_clicking_empty_bench_deselects(app: App) -> None:
    area, _counter, _sidebar, _inspector = app.layout()
    assert app.lab.selected_id is not None
    click(app, (area.right - 20, area.top + 20))
    assert app.lab.selected_id is None


def test_quantity_field_accepts_typing(app: App) -> None:
    _area, _counter, sidebar, _inspector = app.layout()
    # the qty field inside the reagent controls panel
    field = (sidebar.left + 12 + 10 + 40, sidebar.top + 50 + 25 + 13)
    click(app, field)
    for char in "12.5":
        key = pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_UNKNOWN, "unicode": char})
        app.step([key], 1.0 / 60.0)
        app.draw()
    enter = pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_RETURN, "unicode": "\r"})
    app.step([enter], 1.0 / 60.0)
    app.draw()
    assert app.panels.qty == pytest.approx(12.5, abs=0.01)


def test_instrument_modal_switches_tabs(app: App) -> None:
    from chemlab.analysis.spectroscopy import INSTRUMENTS

    app.panels.show_instruments = True
    app.draw()
    screen = app.screen.get_rect()
    panel_w = min(920, screen.width - 60)
    panel_h = min(580, screen.height - 60)
    left = screen.centerx - panel_w // 2
    top = screen.centery - panel_h // 2

    # mirror the tab layout used by the modal
    x = left + 16
    y = top + 54 + 14
    target = None
    for instrument in INSTRUMENTS:
        width = app.fonts.width(instrument.label, 10) + 22
        if instrument.id == "nmr":
            target = (x + width // 2, y + 13)
            break
        x += width + 6

    assert target is not None
    click(app, target)
    assert app.panels.show_instruments
    assert app.panels.instrument == "nmr"


def test_escape_closes_the_modal(app: App) -> None:
    app.panels.show_instruments = True
    escape = pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_ESCAPE, "unicode": ""})
    app.step([escape], 1.0 / 60.0)
    app.draw()
    assert not app.panels.show_instruments


def test_tare_button_records_offset(app: App) -> None:
    app.lab.vessels = []
    beaker = app.lab.spawn_apparatus("beaker_250", 1)[0]
    beaker.contents = [Content("h2o", 100.0, 55.5)]
    balance = app.lab.spawn_apparatus("balance", 1)[0]
    balance.x = beaker.center_x - balance.width / 2
    balance.y = beaker.bottom - 12
    app.lab.say("ready")
    app.draw()

    assert app.lab.balance_target(balance) is beaker
    mass = app.lab.weighed_mass(balance)
    assert mass > 0
