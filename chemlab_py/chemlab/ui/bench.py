"""The bench canvas: background, safety fixtures, vessels and live effects.

The view owns its own drag interaction (start / move / settle) because dragging
is canvas-local; everything else delegates to the ``Lab`` controller.
"""

from __future__ import annotations

import math

import pygame

from ..config import POUR_VOLUME_ML
from ..model.lab import Lab
from ..model.metrics import Metrics
from ..model.vessel import Vessel
from . import shapes
from . import theme as T
from .theme import FontBook
from .widgets import UI

STEAM_TEMP = 72.0


class BenchView:
    def __init__(self, fonts: FontBook) -> None:
        self.fonts = fonts
        self.drag_id: str | None = None
        self._drag_dx = 0.0
        self._drag_dy = 0.0
        self.vessel_rects: dict[str, pygame.Rect] = {}
        self._bg: dict[tuple[int, int, bool], pygame.Surface] = {}
        self._counter: dict[tuple[int, int], pygame.Surface] = {}

    # ------------------------------------------------------------------ public
    def draw(
        self,
        ui: UI,
        lab: Lab,
        area: pygame.Rect,
        counter: pygame.Rect,
        phase: float,
    ) -> None:
        self._draw_background(ui, lab, area)
        if lab.settings.safety_mode:
            self._draw_safety(ui, lab, area, phase)
        self._draw_countertop(ui, lab, area, counter)

        self.vessel_rects.clear()
        for vessel in sorted(lab.vessels, key=lambda v: (v.y, v.x)):
            rect = pygame.Rect(area.x + int(vessel.x), area.y + int(vessel.y), vessel.width, vessel.height)
            self._draw_vessel(ui, lab, vessel, rect, phase, vessel.id == lab.selected_id)

        if self.drag_id is not None:
            if ui.mouse_down:
                self._update_drag(ui, lab, area)
            else:
                lab.settle(self.drag_id, bottom=area.height)
                self.drag_id = None

        if not ui._click_used and ui.click_inside(area):
            lab.select(None)

    # ------------------------------------------------------------- background
    def _draw_background(self, ui: UI, lab: Lab, area: pygame.Rect) -> None:
        key = (area.width, area.height, lab.settings.safety_mode)
        surf = self._bg.get(key)
        if surf is None:
            centre = (area.width * 0.5, area.height * 0.25)
            radius = max(area.width, area.height) * 0.78
            inner = (30, 41, 59) if lab.settings.safety_mode else (23, 32, 51)
            surf = T.radial_gradient((area.width, area.height), centre, inner, T.BG_DEEP, radius)
            self._bg[key] = surf
        ui.screen.blit(surf, area.topleft)

    def _draw_safety(self, ui: UI, lab: Lab, area: pygame.Rect, phase: float) -> None:
        screen = ui.screen
        settings = lab.settings

        hood = pygame.Rect(area.x + area.width // 2 - 270, area.y + 8, 540, 52)
        pygame.draw.rect(screen, (15, 23, 42), hood, border_radius=10)
        pygame.draw.rect(screen, (51, 65, 85), hood, width=1, border_radius=10)
        ui.label("Fume hood exhaust", (hood.x + 14, hood.centery - 8), 11, T.TEXT_DIM)
        ui.label(
            "0.52 m/s active" if settings.hood_on else "standby",
            (hood.x + 14, hood.centery + 8), 11,
            T.SKY if settings.hood_on else T.TEXT_FAINT, mono=True,
        )
        ui.label("HEPA + scrubber", (hood.right - 14, hood.centery), 10, T.EMERALD, align="right")
        if settings.hood_on:
            for index in range(5):
                offset = (phase * 26 + index * 14) % 52
                x = hood.x + 40 + index * (hood.width - 80) / 4
                y = hood.bottom + 4 + (52 - offset) * 0.4
                pygame.draw.line(screen, (56, 189, 248), (x, y), (x, y + 14), 1)

        # DI sink + animated stream
        sink_x = area.x + 44
        basin = pygame.Rect(sink_x, area.bottom - 96, 112, 20)
        pygame.draw.rect(screen, (51, 65, 85), basin, border_radius=4)
        pygame.draw.rect(screen, (71, 85, 105), basin, width=1, border_radius=4)
        ui.label("DI sink", (basin.centerx, basin.centery), 9, T.TEXT_DIM, align="center")
        spout = pygame.Rect(sink_x + 46, basin.top - 56, 12, 56)
        pygame.draw.rect(screen, (100, 116, 139), spout, border_radius=5)
        pygame.draw.rect(screen, (148, 163, 184), (spout.x - 14, spout.y - 4, 40, 9), border_radius=4)
        if settings.faucet_on:
            stream_h = 96
            alpha = int(150 + 60 * math.sin(phase * 6))
            stream = pygame.Surface((5, stream_h), pygame.SRCALPHA)
            stream.fill((34, 211, 238, alpha))
            screen.blit(stream, (spout.centerx - 2, spout.y + 6))

        # eye wash
        wash = pygame.Rect(area.right - 150, area.bottom - 96, 96, 20)
        pygame.draw.rect(screen, (6, 78, 59), wash, border_radius=4)
        ui.label("EYE WASH", (wash.centerx, wash.centery), 9, T.EMERALD, bold=True, align="center")
        housing = pygame.Rect(wash.centerx - 32, wash.top - 46, 64, 42)
        pygame.draw.ellipse(screen, (15, 23, 42), housing)
        pygame.draw.ellipse(screen, (16, 185, 129), housing, width=2)
        active = settings.eye_wash_until >= 0
        if active:
            for side in (-1, 1):
                height = int(24 + 8 * math.sin(phase * 7 + side))
                x = housing.centerx + side * 9
                pygame.draw.line(screen, T.CYAN, (x, housing.bottom - 6), (x, housing.bottom - 6 - height), 3)
        else:
            ui.label("~", housing.center, 14, T.EMERALD, align="center")

    # -------------------------------------------------------------- countertop
    def _draw_countertop(self, ui: UI, lab: Lab, area: pygame.Rect, counter: pygame.Rect) -> None:
        key = (counter.width, counter.height)
        surf = self._counter.get(key)
        if surf is None:
            surf = T.vertical_gradient((counter.width, counter.height), (30, 41, 59), (15, 23, 42))
            self._counter[key] = surf
        ui.screen.blit(surf, counter.topleft)
        pygame.draw.line(ui.screen, (71, 85, 105), (counter.left, counter.top), (counter.right, counter.top), 2)

        button_h = 30
        button_y = counter.centery - button_h // 2 + 6
        remove_w = 108
        pour_w = 168
        remove_rect = pygame.Rect(counter.right - 16 - remove_w, button_y, remove_w, button_h)
        pour_rect = pygame.Rect(remove_rect.left - 10 - pour_w, button_y, pour_w, button_h)

        selected = lab.selected
        can_pour = bool(selected and selected.can_pour and not selected.sealed)
        if ui.button(pour_rect, f"Pour {POUR_VOLUME_ML:g} mL", variant="sky", enabled=can_pour, size=11, bold=True):
            lab.push_undo()
            lab.quick_pour()
        if ui.button(remove_rect, "Remove", variant="danger", enabled=selected is not None, size=11, icon="x"):
            if selected is not None:
                lab.push_undo()
                lab.remove_vessel(selected.id)

        toast_rect = pygame.Rect(counter.left + 18, counter.top + 10, pour_rect.left - counter.left - 34, 24)
        text = lab.toast
        max_w = toast_rect.width
        if self.fonts.width(text, 11) > max_w:
            while text and self.fonts.width(text + "...", 11) > max_w:
                text = text[:-1]
            text += "..."
        ui.label(text, (toast_rect.left, counter.centery + 2), 11, T.TEXT_DIM, valign="center")

    # ------------------------------------------------------------------ vessel
    def _draw_vessel(
        self,
        ui: UI,
        lab: Lab,
        vessel: Vessel,
        rect: pygame.Rect,
        phase: float,
        selected: bool,
    ) -> None:
        metrics = lab.metrics(vessel)
        self.vessel_rects[vessel.id] = rect
        if selected:
            ring = rect.inflate(10, 10)
            pygame.draw.rect(ui.screen, (56, 189, 248), ring, width=1, border_radius=10)
        self._shadow(ui, rect)

        type_id = vessel.type_id
        if type_id == "bunsen":
            self._draw_bunsen(ui, vessel, rect, phase)
        elif type_id == "balance":
            self._draw_balance(ui, lab, vessel, rect)
        elif type_id == "thermometer":
            self._draw_thermometer(ui, lab, vessel, rect)
        elif type_id == "pressure_gauge":
            self._draw_gauge(ui, lab, vessel, rect)
        elif type_id == "glass_tube":
            self._draw_tube(ui, lab, vessel, rect)
        elif type_id == "pump":
            self._draw_pump(ui, lab, vessel, rect, phase)
        elif type_id in ("glass_plug", "rubber_plug"):
            self._draw_plug(ui, vessel, rect)
        elif vessel.max_vol > 0:
            self._draw_glassware(ui, lab, vessel, rect, metrics, phase)
        else:
            pygame.draw.rect(ui.screen, T.PANEL_3, rect, border_radius=6)
            ui.label("apparatus", rect.center, 9, T.TEXT_FAINT, align="center")

        self._draw_label(ui, vessel, rect, metrics)
        self._handle_input(ui, lab, vessel, rect)

    def _shadow(self, ui: UI, rect: pygame.Rect) -> None:
        shadow = pygame.Surface((rect.width + 14, 10), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 90), shadow.get_rect())
        ui.screen.blit(shadow, (rect.centerx - shadow.get_width() // 2, rect.bottom - 4))

    def _draw_label(self, ui: UI, vessel: Vessel, rect: pygame.Rect, metrics: Metrics) -> None:
        text = vessel.label
        if vessel.sealed:
            text += " [sealed]"
        width = self.fonts.width(text, 9) + 12
        chip = pygame.Rect(rect.centerx - width // 2, rect.top - 17, width, 15)
        pygame.draw.rect(ui.screen, (10, 15, 27), chip, border_radius=4)
        pygame.draw.rect(ui.screen, T.BORDER, chip, width=1, border_radius=4)
        ui.label(text, chip.center, 9, T.TEXT if not vessel.sealed else T.AMBER, align="center")

        if metrics.overpressure:
            badge = pygame.Rect(rect.right - 12, rect.top - 16, 16, 16)
            pygame.draw.circle(ui.screen, T.ROSE, badge.center, 8)
            ui.label("!", badge.center, 11, T.WHITE, bold=True, align="center")

    # --------------------------------------------------------------- glassware
    def _draw_glassware(
        self,
        ui: UI,
        lab: Lab,
        vessel: Vessel,
        rect: pygame.Rect,
        metrics: Metrics,
        phase: float,
    ) -> None:
        type_id = vessel.type_id
        shapes.draw_tint(ui.screen, type_id, rect)

        if metrics.volume_ml > 0:
            rgba = metrics.liquid_rgba or (186, 230, 253, 90)
            # The bench is much darker than the original CSS panel, so lift the
            # alpha a little to keep pale solutions readable.
            rgba = (rgba[0], rgba[1], rgba[2], min(232, int(rgba[3] * 1.45)))
            bubbles = 0
            if metrics.effervescing:
                bubbles = 6
            if metrics.boiling:
                bubbles = 8
            liquid = shapes.render_liquid(
                type_id, rect.width, rect.height, metrics.fill_ratio, rgba,
                phase=phase, bubbles=bubbles, bubble_speed=1.7 if metrics.boiling else 1.0,
            )
            ui.screen.blit(liquid, rect.topleft)

        if metrics.solid_mass_g > 0:
            colour = self._solid_colour(vessel)
            ui.screen.blit(
                shapes.render_sediment(type_id, rect.width, rect.height, metrics.solid_mass_g, colour),
                rect.topleft,
            )

        self._draw_decor(ui, vessel, rect)
        shapes.draw_outline(ui.screen, type_id, rect)

        if type_id in ("beaker_250", "grad_cylinder", "burette", "volumetric_flask", "test_tube"):
            self._draw_graduations(ui, rect)

        if metrics.boiling:
            self._draw_steam(ui, rect, phase, intense=True)
        elif metrics.volume_ml > 0 and vessel.temp >= STEAM_TEMP and not vessel.sealed:
            self._draw_steam(ui, rect, phase, intense=False)

        if vessel.sealed:
            cap = pygame.Rect(rect.centerx - rect.width * 0.18, rect.top - 4, rect.width * 0.36, 8)
            pygame.draw.rect(ui.screen, (148, 163, 184), cap, border_radius=3)
            pygame.draw.rect(ui.screen, (226, 232, 240), cap, width=1, border_radius=3)
            if ui.clicked(cap):
                lab.push_undo()
                lab.toggle_seal(vessel.id)
            elif ui.hovered(cap):
                ui.tooltip("Click to unseal")

        if type_id == "grinder":
            button = pygame.Rect(rect.right - 44, rect.top + 4, 40, 16)
            if ui.button(button, "Grind", variant="warning", size=9, bold=True):
                lab.push_undo()
                lab.grind(vessel.id)

    def _solid_colour(self, vessel: Vessel) -> tuple[int, int, int]:
        for item, chem in vessel.iter_chemicals():
            if chem.kind == "solid":
                return chem.color
        return T.AMBER

    def _draw_decor(self, ui: UI, vessel: Vessel, rect: pygame.Rect) -> None:
        type_id = vessel.type_id
        if type_id == "round_flask":
            necks = max(1, min(10, vessel.necks))
            slot = rect.width / (necks + 1)
            for index in range(necks):
                x = rect.x + slot * (index + 1)
                neck = pygame.Rect(int(x - 4), rect.top - 12, 8, 16)
                pygame.draw.rect(ui.screen, (23, 33, 54), neck)
                pygame.draw.rect(ui.screen, T.GLASS, neck, width=1)
        elif type_id == "dewar_flask":
            inner = rect.inflate(-12, -14)
            pygame.draw.rect(ui.screen, (125, 211, 252), inner, width=1, border_radius=8)
        elif type_id == "condenser":
            for side in (-1, 1):
                x = rect.centerx + side * rect.width * 0.42
                pygame.draw.line(ui.screen, T.GLASS, (x, rect.centery - 18), (x + side * 8, rect.centery - 18), 3)
                pygame.draw.line(ui.screen, T.GLASS, (x, rect.centery + 18), (x + side * 8, rect.centery + 18), 3)

    def _draw_graduations(self, ui: UI, rect: pygame.Rect) -> None:
        colour = T.mix(T.GLASS, T.BG, 0.45)
        for index in range(1, 5):
            y = rect.bottom - int(rect.height * 0.18 * index)
            length = int(rect.width * (0.30 if index % 2 else 0.20))
            pygame.draw.line(ui.screen, colour, (rect.right - 4, y), (rect.right - 4 - length, y), 1)

    def _draw_steam(self, ui: UI, rect: pygame.Rect, phase: float, intense: bool) -> None:
        count = 4 if intense else 3
        for index in range(count):
            rise = (phase * 22 + index * 15) % 46
            drift = math.sin(phase * 1.7 + index) * 5
            alpha = max(0, int(120 - rise * 2.2))
            if alpha <= 0:
                continue
            puff = pygame.Surface((10, 10), pygame.SRCALPHA)
            pygame.draw.circle(puff, (226, 232, 240, alpha), (5, 5), 4)
            x = rect.centerx - 12 + index * (24 / max(1, count - 1)) + drift
            ui.screen.blit(puff, (x, rect.top - 12 - rise))

    # ------------------------------------------------------------------ special
    def _draw_bunsen(self, ui: UI, vessel: Vessel, rect: pygame.Rect, phase: float) -> None:
        screen = ui.screen
        base = pygame.Rect(rect.left + 4, rect.bottom - 8, rect.width - 8, 8)
        pygame.draw.rect(screen, (51, 65, 85), base, border_radius=3)
        barrel = pygame.Rect(rect.centerx - 5, rect.bottom - 34, 10, 26)
        pygame.draw.rect(screen, (100, 116, 139), barrel)
        pygame.draw.rect(screen, T.GLASS, barrel, width=1)

        scale_y = 0.92 + 0.16 * math.sin(phase * 2.3)
        scale_x = 0.95 + 0.10 * math.cos(phase * 3.1)
        flame_h = int(30 * scale_y)
        flame_w = int(14 * scale_x)
        flame_top = barrel.top - flame_h
        for step, colour in ((1.0, (251, 191, 36)), (0.72, (249, 115, 22)), (0.40, (254, 240, 138))):
            h = int(flame_h * step)
            w = int(flame_w * step)
            points = [
                (rect.centerx, flame_top + flame_h - h),
                (rect.centerx + w // 2, barrel.top - 2),
                (rect.centerx - w // 2, barrel.top - 2),
            ]
            pygame.draw.polygon(screen, colour, points)
        pygame.draw.circle(screen, (103, 232, 249), (rect.centerx, barrel.top - 5), 3)

    def _draw_balance(self, ui: UI, lab: Lab, vessel: Vessel, rect: pygame.Rect) -> None:
        screen = ui.screen
        mass = lab.weighed_mass(vessel)
        pan = pygame.Rect(rect.left + 6, rect.top + 2, rect.width - 12, 5)
        pygame.draw.rect(screen, (203, 213, 225), pan, border_radius=2)
        body = pygame.Rect(rect.left, rect.top + 12, rect.width, rect.height - 12)
        pygame.draw.rect(screen, (23, 33, 54), body, border_radius=8)
        pygame.draw.rect(screen, (71, 85, 105), body, width=1, border_radius=8)
        ui.label(
            f"{mass:.2f} g", (body.left + 10, body.centery), 12, T.EMERALD,
            bold=True, mono=True, valign="center",
        )
        button = pygame.Rect(body.right - 50, body.centery - 9, 44, 18)
        if ui.button(button, "TARE", variant="ghost", size=9, bold=True):
            lab.push_undo()
            lab.tare(vessel.id)

    def _draw_thermometer(self, ui: UI, lab: Lab, vessel: Vessel, rect: pygame.Rect) -> None:
        screen = ui.screen
        target = lab.probe_target(vessel)
        temp = target.temp if target else 22.0
        tube = pygame.Rect(rect.centerx - 5, rect.top + 2, 10, rect.height - 20)
        pygame.draw.rect(screen, (15, 23, 42), tube, border_radius=5)
        pygame.draw.rect(screen, T.GLASS, tube, width=1, border_radius=5)
        fraction = max(0.0, min(1.0, (temp - 10.0) / 95.0))
        column_h = int((tube.height - 8) * fraction)
        column = pygame.Rect(tube.left + 2, tube.bottom - 4 - column_h, tube.width - 4, column_h)
        pygame.draw.rect(screen, T.ROSE, column, border_radius=2)
        bulb = pygame.Rect(rect.centerx - 5, rect.bottom - 10, 10, 10)
        pygame.draw.circle(screen, T.ROSE, bulb.center, 6)
        pygame.draw.circle(screen, (254, 205, 211), bulb.center, 6, width=1)
        ui.label(f"{temp:.1f}", (rect.centerx, rect.top - 24), 10, T.AMBER, mono=True, align="center")
        ui.label("C", (rect.centerx, rect.top - 12), 8, T.TEXT_FAINT, align="center")

    def _draw_gauge(self, ui: UI, lab: Lab, vessel: Vessel, rect: pygame.Rect) -> None:
        screen = ui.screen
        target = lab.probe_target(vessel)
        pressure = lab.metrics(target).pressure_kpa if target else 101.325
        radius = min(rect.width, rect.height) // 2 - 2
        centre = (rect.centerx, rect.top + radius + 2)
        pygame.draw.circle(screen, (226, 232, 240), centre, radius)
        pygame.draw.circle(screen, (100, 116, 139), centre, radius, width=2)
        for index in range(11):
            angle = math.radians(-225 + index * 27)
            inner = radius - 4
            outer = radius - 9
            pygame.draw.line(
                screen, (71, 85, 105),
                (centre[0] + math.cos(angle) * inner, centre[1] + math.sin(angle) * inner),
                (centre[0] + math.cos(angle) * outer, centre[1] + math.sin(angle) * outer),
                1,
            )
        ratio = max(0.0, min(1.0, pressure / 400.0))
        angle = math.radians(-225 + ratio * 270)
        tip = (
            centre[0] + math.cos(angle) * (radius - 8),
            centre[1] + math.sin(angle) * (radius - 8),
        )
        pygame.draw.line(screen, (185, 28, 28), centre, tip, 2)
        pygame.draw.circle(screen, (71, 85, 105), centre, 2)
        ui.label(f"{pressure:.0f}", (centre[0], centre[1] + radius // 2), 10, (15, 23, 42), bold=True, mono=True, align="center")
        ui.label("kPa", (centre[0], centre[1] + radius // 2 + 11), 7, (71, 85, 105), align="center")
        stem = pygame.Rect(rect.centerx - 2, rect.bottom - 6, 4, 6)
        pygame.draw.rect(screen, (148, 163, 184), stem)

    def _draw_tube(self, ui: UI, lab: Lab, vessel: Vessel, rect: pygame.Rect) -> None:
        w, h = rect.width, rect.height
        paths = {
            "u_bend": [(0.16, 0.96), (0.16, 0.28), (0.24, 0.14), (0.76, 0.14), (0.84, 0.28), (0.84, 0.96)],
            "elbow": [(0.16, 0.96), (0.16, 0.24), (0.26, 0.12), (0.9, 0.12)],
            "s_bridge": [(0.12, 0.96), (0.12, 0.62), (0.48, 0.62), (0.48, 0.2), (0.9, 0.2)],
            "straight": [(0.05, 0.5), (0.95, 0.5)],
        }
        points = [(rect.x + x * w, rect.y + y * h) for x, y in paths.get(vessel.tube_shape, paths["u_bend"])]
        pygame.draw.lines(ui.screen, (71, 85, 105), False, points, 7)
        pygame.draw.lines(ui.screen, (125, 211, 252), False, points, 3)

    def _draw_pump(self, ui: UI, lab: Lab, vessel: Vessel, rect: pygame.Rect, phase: float) -> None:
        pygame.draw.rect(ui.screen, (23, 33, 54), rect, border_radius=10)
        colour = T.SKY if vessel.pump_flow != 0 else T.TEXT_DIM
        pygame.draw.rect(ui.screen, colour, rect, width=1, border_radius=10)
        label = {1: "PUMP >", -1: "< PUMP", 0: "PUMP OFF"}[vessel.pump_flow]
        ui.label(label, (rect.centerx, rect.centery - 6), 10, colour, bold=True, align="center")
        if vessel.pump_flow != 0:
            track = pygame.Rect(rect.centerx - 22, rect.centery + 8, 44, 5)
            pygame.draw.rect(ui.screen, (5, 8, 14), track, border_radius=3)
            offset = (phase * 14) % 44
            x = track.left + (offset if vessel.pump_flow == 1 else 44 - offset)
            pygame.draw.circle(ui.screen, T.CYAN, (int(x), track.centery), 3)

    def _draw_plug(self, ui: UI, vessel: Vessel, rect: pygame.Rect) -> None:
        colour = (71, 85, 105) if vessel.type_id == "rubber_plug" else (186, 230, 253)
        points = [
            (rect.left + 2, rect.top + 2),
            (rect.right - 2, rect.top + 2),
            (rect.right - 6, rect.bottom - 2),
            (rect.left + 6, rect.bottom - 2),
        ]
        pygame.draw.polygon(ui.screen, colour, points)
        pygame.draw.polygon(ui.screen, T.GLASS, points, width=1)
        if rect.height >= 22:
            ui.label("PLUG", rect.center, 8, (15, 23, 42), bold=True, align="center")

    # ------------------------------------------------------------------- input
    def _handle_input(self, ui: UI, lab: Lab, vessel: Vessel, rect: pygame.Rect) -> None:
        if ui.hovered(rect):
            if vessel.max_vol > 0:
                metrics = lab.metrics(vessel)
                ui.tooltip(
                    f"{vessel.label}  |  {metrics.volume_ml:.1f} mL  pH {metrics.ph:.2f}"
                )
            else:
                ui.tooltip(vessel.label)
        if self.drag_id is None and ui.take_click(rect):
            lab.select(vessel.id)
            self.drag_id = vessel.id
            self._drag_dx = ui.mouse[0] - rect.left
            self._drag_dy = ui.mouse[1] - rect.top
            lab.push_undo()

    def _update_drag(self, ui: UI, lab: Lab, area: pygame.Rect) -> None:
        vessel = lab.get(self.drag_id)
        if vessel is None:
            self.drag_id = None
            return
        x = ui.mouse[0] - area.x - self._drag_dx
        y = ui.mouse[1] - area.y - self._drag_dy
        x = max(4.0, min(area.width - vessel.width - 4.0, x))
        y = max(18.0, min(area.height - vessel.height - 4.0, y))
        lab.move(vessel.id, round(x), round(y))
