"""Analytical instrument modal: spectra, MS bars and micrographs."""

from __future__ import annotations

import math

import pygame

from ..analysis.spectroscopy import (
    INSTRUMENTS,
    Micrograph,
    Spectrum,
    build,
)
from ..model.lab import Lab
from . import theme as T
from .panels import Panels
from .widgets import UI

AXIS = (100, 116, 139)
GRID = (30, 41, 59)


def draw_modal(ui: UI, lab: Lab, panels: Panels, screen_rect: pygame.Rect) -> None:
    veil = pygame.Surface((screen_rect.width, screen_rect.height), pygame.SRCALPHA)
    veil.fill((2, 6, 23, 200))
    ui.screen.blit(veil, (0, 0))

    width = min(920, screen_rect.width - 60)
    height = min(580, screen_rect.height - 60)
    panel = pygame.Rect(0, 0, width, height)
    panel.center = screen_rect.center

    ui.panel(panel, fill=(15, 23, 42), border=(51, 65, 85), radius=14)

    vessel = lab.selected
    metrics = lab.metrics(vessel) if vessel else None

    header = pygame.Rect(panel.left, panel.top, panel.width, 54)
    pygame.draw.rect(ui.screen, (17, 26, 44), header, border_radius=14)
    pygame.draw.rect(ui.screen, (17, 26, 44), pygame.Rect(header.left, header.centery, header.width, header.height // 2))
    pygame.draw.line(ui.screen, T.BORDER, (header.left, header.bottom), (header.right, header.bottom))

    pygame.draw.circle(ui.screen, (8, 47, 73), (header.left + 26, header.centery), 13)
    pygame.draw.circle(ui.screen, T.SKY, (header.left + 26, header.centery), 13, width=1)
    ui.label("A", (header.left + 26, header.centery), 12, T.SKY, bold=True, align="center")

    ui.label("Analytical characterisation suite", (header.left + 48, header.top + 16), 13, T.WHITE, bold=True)
    if vessel and metrics:
        summary = (
            f"{vessel.label}   {metrics.volume_ml:.2f} mL   pH {metrics.ph:.2f}   "
            f"{vessel.temp:.1f} C   {'sealed' if vessel.sealed else 'open'}"
        )
    else:
        summary = "No vessel selected"
    ui.label(summary, (header.left + 48, header.top + 36), 10, T.TEXT_DIM)

    close = pygame.Rect(header.right - 42, header.top + 14, 26, 26)
    if ui.button(close, "x", variant="ghost", size=12):
        panels.show_instruments = False
    if ui.hovered(close):
        ui.tooltip("Close (Esc)")

    # tabs
    x = panel.left + 16
    y = header.bottom + 14
    for instrument in INSTRUMENTS:
        width_tab = ui.fonts.width(instrument.label, 10) + 22
        if x + width_tab > panel.right - 16:
            x = panel.left + 16
            y += 30
        tab = pygame.Rect(x, y, width_tab, 26)
        active = panels.instrument == instrument.id
        pygame.draw.rect(ui.screen, T.SKY if active else (23, 33, 54), tab, border_radius=7)
        if not active:
            pygame.draw.rect(ui.screen, (36, 48, 68), tab, width=1, border_radius=7)
        ui.label(instrument.label, tab.center, 10, T.BG if active else T.TEXT_DIM, bold=active, align="center")
        if ui.clicked(tab):
            panels.instrument = instrument.id
        x = tab.right + 6

    plot = pygame.Rect(panel.left + 16, y + 36, panel.width - 32, panel.bottom - (y + 36) - 54)
    if vessel is None or metrics is None:
        ui.panel(plot, fill=(2, 6, 23), border=(30, 41, 59), radius=10)
        ui.label(
            "Select a vessel on the bench to load an aliquot into the instrument.",
            plot.center, 11, T.TEXT_DIM, align="center",
        )
        return

    data = build(panels.instrument, vessel.contents, metrics)
    if isinstance(data, Spectrum):
        if data.kind == "bars":
            _plot_bars(ui, plot, data)
        else:
            _plot_curve(ui, plot, data)
        caption = data.caption
    else:
        _plot_micrograph(ui, plot, data)
        caption = data.caption

    ui.label(caption, (panel.left + 18, plot.bottom + 16), 9, T.TEXT_FAINT)
    ui.label(
        f"sample: {vessel.label}   n = {len(vessel.contents)} species",
        (panel.right - 18, plot.bottom + 16), 9, T.TEXT_FAINT, align="right",
    )


# ---------------------------------------------------------------------------
# plots
# ---------------------------------------------------------------------------
def _frame(ui: UI, plot: pygame.Rect) -> pygame.Rect:
    pygame.draw.rect(ui.screen, (2, 6, 23), plot, border_radius=10)
    pygame.draw.rect(ui.screen, (30, 41, 59), plot, width=1, border_radius=10)
    return pygame.Rect(plot.left + 52, plot.top + 16, plot.width - 68, plot.height - 48)


def _axes(ui: UI, box: pygame.Rect, x_label: str, y_label: str) -> None:
    for index in range(5):
        y = box.top + int(box.height * index / 4)
        pygame.draw.line(ui.screen, GRID, (box.left, y), (box.right, y), 1)
        ui.label(f"{1.0 - index * 0.25:.2f}", (box.left - 6, y), 7, T.TEXT_FAINT, align="right")
    for index in range(5):
        x = box.left + int(box.width * index / 4)
        pygame.draw.line(ui.screen, GRID, (x, box.top), (x, box.bottom), 1)
    pygame.draw.line(ui.screen, AXIS, (box.left, box.bottom), (box.right, box.bottom), 1)
    pygame.draw.line(ui.screen, AXIS, (box.left, box.top), (box.left, box.bottom), 1)
    ui.label(x_label, (box.centerx, box.bottom + 20), 9, T.TEXT_FAINT, align="center")
    ui.label(y_label, (box.left - 6, box.top - 10), 9, T.TEXT_FAINT, align="right")


def _plot_curve(ui: UI, plot: pygame.Rect, data: Spectrum) -> None:
    box = _frame(ui, plot)
    _axes(ui, box, data.x_label, data.y_label)

    x0, x1 = data.x_axis
    span = (x1 - x0) or 1.0
    points: list[tuple[int, int]] = []
    for x, y in zip(data.xs, data.ys):
        px = box.left + int((x - x0) / span * box.width)
        py = box.bottom - int(max(0.0, min(1.0, y)) * (box.height - 6))
        points.append((px, py))
    if len(points) > 1:
        colour = T.SKY if data.x_label.startswith("Wavelength") else (
            T.VIOLET if "ppm" in data.x_label else T.EMERALD
        )
        pygame.draw.lines(ui.screen, colour, False, points, 2)

    # annotate the strongest peaks (only when there are few enough to read)
    if 0 < len(data.peaks) <= 6:
        for peak in data.peaks:
            px = box.left + int((peak.x - x0) / span * box.width)
            py = box.bottom - int(max(0.0, min(1.0, peak.height)) * (box.height - 6))
            pygame.draw.circle(ui.screen, colour, (px, py), 2)
            ui.label(peak.label, (px, py - 10), 7, T.TEXT_DIM, align="center")

    # tick labels at both ends of the x axis
    ui.label(f"{x0:g}", (box.left, box.bottom + 6), 8, T.TEXT_FAINT)
    ui.label(f"{x1:g}", (box.right, box.bottom + 6), 8, T.TEXT_FAINT, align="right")


def _plot_bars(ui: UI, plot: pygame.Rect, data: Spectrum) -> None:
    box = _frame(ui, plot)
    _axes(ui, box, data.x_label, data.y_label)

    x0, x1 = data.x_axis
    span = (x1 - x0) or 1.0
    last_label_x = -999
    for peak in data.peaks:
        px = box.left + int((peak.x - x0) / span * box.width)
        height = int(max(0.04, min(1.0, peak.height)) * (box.height - 22))
        pygame.draw.line(ui.screen, T.SKY, (px, box.bottom), (px, box.bottom - height), 3)
        if abs(px - last_label_x) > 26:
            ui.label(f"{peak.x:g}", (px, box.bottom + 8), 8, T.TEXT_FAINT, align="center")
            last_label_x = px
        label = peak.label.split(" ", 1)[-1] if " " in peak.label else peak.label
        if box.width // max(1, len(data.peaks)) > 44:
            ui.formula(label, (px, box.bottom - height - 14), 8, T.TEXT_DIM, align="center")


def _plot_micrograph(ui: UI, plot: pygame.Rect, data: Micrograph) -> None:
    box = _frame(ui, plot)
    pygame.draw.rect(ui.screen, (2, 6, 23), box, border_radius=4)

    inner = pygame.Surface((box.width, box.height))
    inner.fill((4, 8, 20))
    for grain in data.grains:
        cx = int(grain.x * box.width)
        cy = int(grain.y * box.height)
        radius = max(2.0, grain.radius * box.height)
        colour = (*(grain.rgb), grain.alpha)
        surf = pygame.Surface((int(radius * 2) + 2, int(radius * 2) + 2), pygame.SRCALPHA)
        centre = (surf.get_width() // 2, surf.get_height() // 2)
        if grain.sides >= 8:
            pygame.draw.circle(surf, colour, centre, int(radius))
            pygame.draw.circle(surf, (255, 255, 255, min(255, grain.alpha + 40)), centre, int(radius), 1)
        else:
            points = []
            for index in range(grain.sides):
                angle = 2 * math.pi * index / grain.sides + grain.x * 6
                points.append((
                    centre[0] + math.cos(angle) * radius,
                    centre[1] + math.sin(angle) * radius,
                ))
            pygame.draw.polygon(surf, colour, points)
            pygame.draw.polygon(surf, (226, 232, 240, min(255, grain.alpha + 30)), points, 1)
        inner.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))

    ui.screen.blit(inner, box.topleft)
    pygame.draw.rect(ui.screen, (30, 41, 59), box, width=1, border_radius=4)

    bar = pygame.Rect(box.right - 90, box.bottom - 22, 70, 3)
    pygame.draw.rect(ui.screen, (248, 250, 252), bar)
    ui.label(data.scale_label, (box.right - 55, box.bottom - 34), 8, T.WHITE, align="center")
    ui.label("10 um", (bar.left, bar.bottom + 8), 7, T.TEXT_FAINT)
