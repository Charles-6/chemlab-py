"""Application shell: window, layout, event loop and screenshots."""

from __future__ import annotations

from pathlib import Path

import pygame

from .config import (
    APP_NAME,
    APP_SUBTITLE,
    COUNTERTOP_H,
    FPS,
    HEADER_H,
    INSPECTOR_W,
    MIN_WINDOW_H,
    MIN_WINDOW_W,
    SIDEBAR_W,
    WINDOW_H,
    WINDOW_W,
)
from .model.lab import DEFAULT_SAVE_PATH, Lab
from .ui import instruments
from .ui.bench import BenchView
from .ui.panels import Panels, draw_header, draw_inspector, draw_sidebar
from .ui.theme import FontBook
from .ui.widgets import UI

PHYSICS_STEP = 1.0 / 60.0


class App:
    def __init__(
        self,
        *,
        headless: bool = False,
        load_path: str | Path | None = None,
        start_demo: bool = True,
    ) -> None:
        pygame.init()
        pygame.display.set_caption(f"{APP_NAME} - {APP_SUBTITLE}")
        self.headless = headless
        self.screen = pygame.display.set_mode(
            (WINDOW_W, WINDOW_H), pygame.RESIZABLE if not headless else 0
        )
        self.fonts = FontBook()
        self.ui = UI(self.screen, self.fonts)
        self.bench = BenchView(self.fonts)
        self.panels = Panels()

        if load_path is not None and Path(load_path).exists():
            try:
                self.lab = Lab.load(load_path)
            except (OSError, ValueError) as exc:
                self.lab = Lab.demo()
                self.lab.say(f"Could not load save: {exc}")
        elif start_demo:
            self.lab = Lab.demo()
        else:
            self.lab = Lab()

        self.clock = pygame.time.Clock()
        self.phase = 0.0
        self.running = True
        self._accumulator = 0.0
        self._first_layout = start_demo
        self._autosave_timer = 0.0
        self._cursor: int | None = None
        self._frame = 0

    # ------------------------------------------------------------------ layout
    def layout(self) -> tuple[pygame.Rect, pygame.Rect, pygame.Rect, pygame.Rect]:
        width, height = self.screen.get_size()
        sidebar = pygame.Rect(0, HEADER_H, SIDEBAR_W, height - HEADER_H)
        inspector = pygame.Rect(width - INSPECTOR_W, HEADER_H, INSPECTOR_W, height - HEADER_H)
        bench_w = max(320, width - SIDEBAR_W - INSPECTOR_W)
        counter = pygame.Rect(SIDEBAR_W, height - COUNTERTOP_H, bench_w, COUNTERTOP_H)
        area = pygame.Rect(SIDEBAR_W, HEADER_H, bench_w, height - HEADER_H - COUNTERTOP_H)
        return area, counter, sidebar, inspector

    def _apply_layout(self) -> None:
        area, _counter, _sidebar, _inspector = self.layout()
        self.lab.bench_bottom = float(area.height)
        self.lab.bench_right = float(area.width)
        if self._first_layout:
            for vessel in self.lab.vessels:
                vessel.y = area.height - vessel.height - 8
            self._first_layout = False
        self.lab.clamp_to_bench(4, area.width, 18, area.height)

    # ------------------------------------------------------------------ events
    def _handle_events(self, events: list[pygame.event.Event]) -> None:
        mods = pygame.key.get_mods()
        ctrl = mods & pygame.KMOD_CTRL
        for event in events:
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.VIDEORESIZE:
                width = max(MIN_WINDOW_W, event.w)
                height = max(MIN_WINDOW_H, event.h)
                self.screen = pygame.display.set_mode((width, height), pygame.RESIZABLE)
                self.ui.screen = self.screen
                self._apply_layout()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if self.panels.show_instruments:
                        self.panels.show_instruments = False
                    else:
                        self.lab.select(None)
                elif event.key == pygame.K_F12 or (ctrl and event.key == pygame.K_s):
                    self.save_screenshot()
                elif ctrl and event.key == pygame.K_z:
                    self.lab.undo()
                elif ctrl and event.key == pygame.K_y:
                    self.lab.redo()
                elif ctrl and event.key == pygame.K_o:
                    self._load_session()
                elif ctrl and event.key == pygame.K_d:
                    if self.lab.selected_id:
                        self.lab.push_undo()
                        self.lab.remove_vessel(self.lab.selected_id)
                elif event.key == pygame.K_TAB:
                    self.panels.tab = "apparatus" if self.panels.tab == "reagents" else "reagents"
                elif event.key in (pygame.K_DELETE, pygame.K_BACKSPACE) and self.ui.focus is None:
                    if self.lab.selected_id:
                        self.lab.push_undo()
                        self.lab.remove_vessel(self.lab.selected_id)
                elif event.key == pygame.K_p and ctrl is False:
                    self.lab.push_undo()
                    self.lab.quick_pour()

    # -------------------------------------------------------------------- step
    def step(self, events: list[pygame.event.Event], dt: float) -> None:
        self._handle_events(events)
        self._apply_layout()
        self.ui.begin(events, dt)
        self.phase += dt * 4.2

        self._accumulator += dt
        steps = 0
        while self._accumulator >= PHYSICS_STEP and steps < 5:
            self.lab.tick(PHYSICS_STEP)
            self._accumulator -= PHYSICS_STEP
            steps += 1
        if steps == 5:
            self._accumulator = 0.0

    # -------------------------------------------------------------------- draw
    def draw(self) -> None:
        area, counter, sidebar, inspector = self.layout()
        modal = self.panels.show_instruments
        self.ui.blocked = modal

        draw_header(self.ui, self.lab, self.panels)
        draw_sidebar(self.ui, self.lab, self.panels, sidebar)
        self.bench.draw(self.ui, self.lab, area, counter, self.phase)
        draw_inspector(self.ui, self.lab, inspector)

        self.ui.blocked = False
        if modal:
            instruments.draw_modal(self.ui, self.lab, self.panels, self.screen.get_rect())

        self.ui.end()
        self._update_cursor()

    def _update_cursor(self) -> None:
        if self.headless:
            return
        hover = any(rect.collidepoint(self.ui.mouse) for rect in self.bench.vessel_rects.values())
        wanted = pygame.SYSTEM_CURSOR_HAND if hover else pygame.SYSTEM_CURSOR_ARROW
        if wanted != self._cursor:
            try:
                pygame.mouse.set_cursor(wanted)
                self._cursor = wanted
            except pygame.error:
                self._cursor = wanted

    # ------------------------------------------------------------------- misc
    def save_screenshot(self, path: str | Path | None = None) -> Path:
        path = Path(path or f"chemlab_{self._frame:04d}.png")
        pygame.image.save(self.screen, str(path))
        self.lab.say(f"Screenshot saved to {path.name}")
        return path

    def _load_session(self) -> None:
        if not DEFAULT_SAVE_PATH.exists():
            self.lab.say("No saved session yet - press Ctrl+S to save one.")
            return
        try:
            loaded = Lab.load()
        except (OSError, ValueError) as exc:
            self.lab.say(f"Load failed: {exc}")
            return
        self.lab = loaded
        self._first_layout = False
        self.lab.say(f"Session loaded from {DEFAULT_SAVE_PATH}")

    def _autosave(self, dt: float) -> None:
        if self.headless:
            return
        self._autosave_timer += dt
        if self._autosave_timer < 20.0:
            return
        self._autosave_timer = 0.0
        try:
            self.lab.save()
        except OSError:
            pass

    # --------------------------------------------------------------------- run
    def run(
        self,
        max_frames: int | None = None,
        screenshot: str | Path | None = None,
        fixed_dt: float | None = None,
    ) -> None:
        self._apply_layout()
        while self.running:
            if fixed_dt is not None:
                dt = fixed_dt
            else:
                dt = min(0.05, self.clock.tick(FPS) / 1000.0)

            events = pygame.event.get()
            self.step(events, dt)
            self.draw()
            pygame.display.flip()
            self._frame += 1
            self._autosave(dt)

            if max_frames is not None and self._frame >= max_frames:
                break

        if screenshot:
            self.save_screenshot(screenshot)
        pygame.quit()
