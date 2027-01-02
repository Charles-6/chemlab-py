"""Painting routines for vessels and apparatus.

The painter works in item-local coordinates (0,0 = top-left of the bounding
box).  Glassware is drawn as a translucent body with a clipped liquid fill,
meniscus, graduations and a soft contact shadow; the other apparatus have their
own silhouettes rather than generic rectangles.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)

from chemcore import chemistry

from . import glass
from . import theme as T


@dataclass(slots=True)
class PaintContext:
    experiment: object
    time_s: float
    show_ports: bool = True
    show_grid: bool = True


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _shadow(painter: QPainter, rect: QRectF) -> None:
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(15, 23, 42, 26))
    painter.drawEllipse(QRectF(rect.left() - 6, rect.bottom() - 4, rect.width() + 12, 9))
    painter.setBrush(QColor(15, 23, 42, 14))
    painter.drawEllipse(QRectF(rect.left() - 12, rect.bottom() - 2, rect.width() + 24, 12))


def _glass_body(painter: QPainter, path: QPainterPath, rect: QRectF, luster: float = 0.78, roughness: float = 0.16) -> None:
    gradient = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
    gradient.setColorAt(0.0, T.GLASS_TINT_TOP)
    gradient.setColorAt(0.55, QColor(255, 255, 255, 40))
    gradient.setColorAt(1.0, T.GLASS_TINT_BOTTOM)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(gradient))
    painter.drawPath(path)

    # vertical specular highlight
    highlight = QPainterPath()
    width = rect.width() * (0.035 + 0.12 * roughness)
    highlight.addRoundedRect(
        QRectF(rect.left() + rect.width() * 0.12, rect.top() + 8, width, rect.height() * 0.62),
        max(1.0, width / 3), max(1.0, width / 3),
    )
    painter.setBrush(QColor(255, 255, 255, round(35 + 150 * luster)))
    painter.drawPath(highlight.intersected(path))


def _liquid(painter: QPainter, type_id: str, rect: QRectF, state, time_s: float, agitation: float = 0.0) -> None:
    if state is None or state.volume_ml <= 0 or state.fill_ratio <= 0:
        return
    path = glass.liquid_path(type_id, rect.width(), rect.height(), state.fill_ratio)
    if path.isEmpty():
        return
    phenomena = state.phenomena
    colour = QColor(*phenomena.colour)
    colour.setAlphaF(min(0.86, max(0.18, phenomena.opacity)))
    painter.setPen(Qt.NoPen)
    painter.setBrush(colour)
    painter.drawPath(path)

    surface_y = glass.surface_height(rect.height(), state.fill_ratio)
    meniscus = QPainterPath()
    meniscus.addEllipse(
        QRectF(rect.left(), surface_y - 3.0, rect.width(), 6.0)
    )
    meniscus = meniscus.intersected(glass.glass_path(type_id, rect.width(), rect.height()))
    # Surface reflection is independent from solution colour and solute.
    surface = QLinearGradient(rect.left(), surface_y - 2, rect.left(), surface_y + 3)
    surface.setColorAt(0.0, QColor(255, 255, 255, 132))
    surface.setColorAt(0.45, QColor(255, 255, 255, 38))
    surface.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.setBrush(QBrush(surface))
    painter.drawPath(meniscus)

    # a readable surface line even for almost colourless solutions; it wobbles
    # for a moment after a pour or a dispense
    pen = QPen(QColor(100, 130, 160, 150))
    pen.setWidthF(0.9)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    agitation = max(agitation, phenomena.surface_wobble)
    if agitation > 0.02:
        wave = QPolygonF()
        steps = 26
        for index in range(steps + 1):
            x = rect.left() + rect.width() * index / steps
            y = surface_y + math.sin(index * 0.85 + time_s * 7.0) * 2.8 * agitation
            wave.append(QPointF(x, y))
        painter.drawPolyline(wave)
    else:
        painter.drawLine(
            QPointF(rect.left() + 2, surface_y), QPointF(rect.right() - 2, surface_y)
        )

    if phenomena.bubbles.active:
        _bubbles(painter, type_id, rect, state, time_s)


def _bubbles(painter: QPainter, type_id: str, rect: QRectF, state, time_s: float) -> None:
    path = glass.liquid_path(type_id, rect.width(), rect.height(), state.fill_ratio)
    if path.isEmpty():
        return
    top = glass.surface_height(rect.height(), state.fill_ratio)
    height = rect.height() - top - 4
    if height <= 4:
        return
    painter.save()
    painter.setClipPath(path)
    painter.setPen(Qt.NoPen)
    bubbles = state.phenomena.bubbles
    for index in range(bubbles.count):
        travel = (time_s * bubbles.speed + index * 17.0) % max(1.0, height)
        x = rect.left() + 4 + ((index * 37 + 11) % max(1, int(rect.width() - 8)))
        y = rect.bottom() - 4 - travel
        radius = (1.6 if index % 3 else 2.4) * (0.85 + 0.25 * bubbles.strength)
        painter.setBrush(QColor(255, 255, 255, 190))
        painter.drawEllipse(QPointF(x, y), radius, radius)
    painter.restore()


def _sediment(painter: QPainter, type_id: str, rect: QRectF, state) -> None:
    if state is None or state.phenomena.sediment_mass_g <= 0:
        return
    path = glass.glass_path(type_id, rect.width(), rect.height())
    thickness = max(
        2.0,
        min(rect.height() * 0.13, 3.0 + math.sqrt(state.phenomena.sediment_mass_g) * 3.2),
    )
    base = rect.bottom() - 3
    mound = QPainterPath()
    mound.moveTo(rect.left(), base)
    steps = 14
    for index in range(steps + 1):
        x = rect.left() + rect.width() * index / steps
        bump = math.sin(index / steps * math.pi) * thickness * 0.8
        mound.lineTo(x, base - thickness - bump)
    mound.lineTo(rect.right(), base)
    mound.closeSubpath()
    painter.setPen(Qt.NoPen)
    sediment_colour = QColor(*state.phenomena.sediment_colour, 220)
    painter.setBrush(sediment_colour)
    painter.drawPath(mound.intersected(path))
    # grain speckle
    grain_colour = QColor(*state.phenomena.sediment_colour, 230).lighter(120)
    painter.setBrush(grain_colour)
    for index in range(6):
        x = rect.left() + 5 + (index * 29) % max(1, int(rect.width() - 10))
        y = base - thickness * 0.5 - (index % 2) * 2
        painter.drawEllipse(QPointF(x, y), 1.0 + (index % 2) * 0.6, 1.0)
    luster = state.phenomena.sediment_luster
    if luster > 0.22:
        pen = QPen(QColor(255, 255, 255, round(18 + 100 * luster)))
        pen.setWidthF(max(0.45, 1.0 - 0.55 * state.phenomena.sediment_roughness))
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawLine(QPointF(rect.left() + rect.width() * 0.34, base - thickness * 0.78), QPointF(rect.left() + rect.width() * 0.55, base - thickness * 0.78))


def _graduations(painter: QPainter, type_id: str, rect: QRectF) -> None:
    if type_id not in ("beaker_250", "grad_cylinder", "burette", "volumetric_flask", "test_tube", "erlenmeyer_250"):
        return
    pen = QPen(QColor(120, 140, 160, 120))
    pen.setWidthF(0.8)
    painter.setPen(pen)
    for index in range(1, 5):
        y = rect.bottom() - rect.height() * 0.15 * index
        length = rect.width() * (0.22 if index % 2 else 0.14)
        painter.drawLine(QPointF(rect.right() - 4, y), QPointF(rect.right() - 4 - length, y))


def _steam(painter: QPainter, rect: QRectF, state, time_s: float) -> None:
    if state is None or state.phenomena.steam <= 0:
        return
    intensity = state.phenomena.steam
    painter.setPen(Qt.NoPen)
    for index in range(4):
        rise = (time_s * 26 + index * 15) % 44
        alpha = int(max(0, 110 - rise * 2.4) * intensity)
        if alpha <= 3:
            continue
        x = rect.center().x() - 12 + index * 8 + math.sin(time_s * 2 + index) * 4
        y = rect.top() - 14 - rise
        painter.setBrush(QColor(148, 163, 184, alpha))
        painter.drawEllipse(QPointF(x, y), 4.0, 3.2)


def _seal_cap(painter: QPainter, rect: QRectF, state) -> None:
    if state is None or not getattr(state, "volume_ml", 0) >= 0:
        return
    # the cap is drawn by the caller only when sealed; kept separate for clarity


# ---------------------------------------------------------------------------
# public: vessel
# ---------------------------------------------------------------------------
def paint_vessel(painter: QPainter, vessel, ctx: PaintContext, selected: bool, hovered: bool) -> None:
    state = vessel.state
    if state is None:
        state = chemistry.reconcile(vessel)
    rect = QRectF(0, 0, vessel.width, vessel.height)

    _shadow(painter, rect)

    type_id = vessel.type_id
    if type_id == "bunsen":
        _paint_bunsen(painter, rect, ctx)
    elif type_id == "balance":
        _paint_balance(painter, vessel, rect, ctx)
    elif type_id == "thermometer":
        _paint_thermometer(painter, vessel, rect, ctx)
    elif type_id == "pressure_gauge":
        _paint_gauge(painter, vessel, rect, ctx)
    elif type_id == "probe":
        _paint_probe(painter, vessel, rect, ctx)
    elif type_id in ("retort_frame", "utility_clamp", "ring_mat", "stir_rod", "hydrometer", "microscope_slide"):
        _paint_support(painter, vessel, rect)
    elif type_id == "pump":
        _paint_pump(painter, vessel, rect, ctx)
    elif type_id in ("glass_plug", "rubber_plug"):
        _paint_plug(painter, vessel, rect)
    elif type_id == "glass_tube":
        _paint_tube(painter, vessel, rect)
    elif vessel.max_volume_ml > 0:
        _paint_glassware(painter, vessel, rect, ctx, state)
    else:
        painter.setPen(QPen(T.BORDER_STRONG))
        painter.setBrush(T.PANEL_ALT)
        painter.drawRoundedRect(rect, 5, 5)

    _paint_label(painter, vessel, rect, state, selected)
    if selected:
        ring = rect.adjusted(-5, -5, 5, 5)
        pen = QPen(T.ACCENT)
        pen.setWidthF(1.6)
        pen.setStyle(Qt.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(ring, 8, 8)

    if ctx.show_ports:
        _paint_ports(painter, vessel, rect)


def _paint_glassware(painter: QPainter, vessel, rect: QRectF, ctx: PaintContext, state) -> None:
    path = glass.glass_path(vessel.type_id, rect.width(), rect.height())
    _glass_body(painter, path, rect, vessel.definition.luster, vessel.definition.roughness)
    _liquid(painter, vessel.type_id, rect, state, ctx.time_s, vessel.agitation)
    _sediment(painter, vessel.type_id, rect, state)
    _graduations(painter, vessel.type_id, rect)

    pen = QPen(T.GLASS_OUTLINE)
    pen.setWidthF(1.5)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    painter.drawPath(path)

    if vessel.type_id == "dewar_flask":
        inner = QRectF(10, 12, rect.width() - 20, rect.height() - 24)
        painter.setPen(QPen(QColor(125, 211, 252, 160), 1.0))
        painter.drawRoundedRect(inner, 7, 7)
    if vessel.type_id == "condenser":
        painter.setPen(QPen(T.GLASS_OUTLINE, 2.0))
        painter.drawLine(QPointF(0, rect.height() * 0.3), QPointF(rect.width() * 0.3, rect.height() * 0.3))
        painter.drawLine(QPointF(rect.width() * 0.7, rect.height() * 0.7), QPointF(rect.width(), rect.height() * 0.7))
    if vessel.type_id == "sep_funnel":
        # stopcock
        y = rect.top() + rect.height() * 0.72
        painter.setPen(QPen(T.GLASS_OUTLINE, 1.4))
        painter.setBrush(QColor("#E2E8F0"))
        painter.drawRoundedRect(QRectF(rect.center().x() - 9, y - 3, 18, 7), 3, 3)
        painter.drawLine(QPointF(rect.center().x(), y), QPointF(rect.center().x() + 12, y - 8))
    if vessel.type_id == "distillation_head":
        painter.setPen(QPen(T.GLASS_OUTLINE, 2.0))
        arm_y = rect.top() + rect.height() * 0.32
        painter.drawLine(QPointF(rect.width() * 0.62, arm_y), QPointF(rect.width() - 2, arm_y + 6))
        painter.drawLine(QPointF(rect.width() - 2, arm_y + 6), QPointF(rect.width() - 2, arm_y + 16))
        painter.setPen(QPen(T.GLASS_OUTLINE, 1.2))
        painter.drawLine(QPointF(rect.width() * 0.5, 0), QPointF(rect.width() * 0.42, rect.height() * 0.18))
    if vessel.type_id == "round_flask":
        painter.setPen(QPen(T.GLASS_OUTLINE, 1.2))
        painter.setBrush(QColor(255, 255, 255, 60))
        for index in range(2):
            x = rect.width() * (0.28 + index * 0.36)
            painter.drawRect(QRectF(x - 3, -4, 6, 8))

    _steam(painter, rect, state, ctx.time_s)

    if vessel.sealed:
        cap = QRectF(rect.center().x() - rect.width() * 0.17, -3, rect.width() * 0.34, 7)
        painter.setPen(QPen(QColor("#CBD5E1"), 1.0))
        painter.setBrush(QColor("#E2E8F0"))
        painter.drawRoundedRect(cap, 3, 3)


# ---------------------------------------------------------------------------
# apparatus
# ---------------------------------------------------------------------------
def _paint_bunsen(painter: QPainter, rect: QRectF, ctx: PaintContext) -> None:
    cx = rect.center().x()
    base = QRectF(cx - rect.width() * 0.42, rect.bottom() - 8, rect.width() * 0.84, 7)
    painter.setPen(QPen(T.BORDER_STRONG))
    painter.setBrush(QColor("#CBD5E1"))
    painter.drawRoundedRect(base, 3, 3)
    barrel = QRectF(cx - 5, rect.bottom() - 34, 10, 27)
    painter.setBrush(QColor("#94A3B8"))
    painter.drawRect(barrel)

    flicker = 0.9 + 0.12 * math.sin(ctx.time_s * 9.0)
    flame_h = 26 * flicker
    flame = QPolygonF([
        QPointF(cx, barrel.top() - flame_h),
        QPointF(cx + 7, barrel.top() - 2),
        QPointF(cx - 7, barrel.top() - 2),
    ])
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(249, 115, 22, 180))
    painter.drawPolygon(flame)
    inner = QPolygonF([
        QPointF(cx, barrel.top() - flame_h * 0.62),
        QPointF(cx + 3.4, barrel.top() - 2),
        QPointF(cx - 3.4, barrel.top() - 2),
    ])
    painter.setBrush(QColor(253, 224, 71, 220))
    painter.drawPolygon(inner)


def _paint_balance(painter: QPainter, vessel, rect: QRectF, ctx: PaintContext) -> None:
    painter.setPen(QPen(T.BORDER_STRONG))
    painter.setBrush(QColor("#E2E8F0"))
    painter.drawRoundedRect(QRectF(4, 2, rect.width() - 8, 5), 2, 2)
    body = QRectF(0, 10, rect.width(), rect.height() - 10)
    painter.setBrush(QColor("#F8FAFC"))
    painter.drawRoundedRect(body, 6, 6)

    target = ctx.experiment.balance_target(vessel)
    if target is not None and target.state is not None:
        mass = max(0.0, target.state.mass_g - vessel.tared_offset_g)
    else:
        mass = 0.0
    display = QRectF(body.left() + 8, body.top() + 7, body.width() * 0.52, 18)
    painter.setBrush(QColor("#0F172A"))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(display, 3, 3)
    T.draw_text(painter, display.adjusted(5, 0, -4, 0), f"{mass:7.2f} g", T.mono(8, True), QColor("#34D399"), Qt.AlignRight | Qt.AlignVCenter)

    tare = QRectF(body.right() - 44, body.top() + 7, 38, 18)
    painter.setBrush(QColor("#E2E8F0"))
    painter.setPen(QPen(T.BORDER_STRONG))
    painter.drawRoundedRect(tare, 3, 3)
    T.draw_text(painter, tare, "TARE", T.font(7, True), T.MUTED, Qt.AlignCenter)


def _paint_thermometer(painter: QPainter, vessel, rect: QRectF, ctx: PaintContext) -> None:
    target = ctx.experiment.probe_target(vessel)
    temp = target.temp_c if target is not None else 22.0
    cx = rect.center().x()
    tube = QRectF(cx - 3.5, 14, 7, rect.height() - 30)
    painter.setPen(QPen(T.GLASS_OUTLINE))
    painter.setBrush(QColor("#FFFFFF"))
    painter.drawRoundedRect(tube, 3.5, 3.5)
    fraction = max(0.0, min(1.0, (temp - 10.0) / 95.0))
    column_h = (tube.height() - 6) * fraction
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#EF4444"))
    painter.drawRoundedRect(
        QRectF(tube.left() + 1.5, tube.bottom() - 3 - column_h, tube.width() - 3, column_h), 2, 2
    )
    painter.setPen(QPen(QColor("#FCA5A5")))
    painter.setBrush(QColor("#EF4444"))
    painter.drawEllipse(QPointF(cx, rect.height() - 8), 5.0, 5.0)
    T.draw_text(
        painter, QRectF(rect.left() - 8, -2, rect.width() + 16, 12),
        f"{temp:.1f} C", T.mono(7, True), T.AMBER, Qt.AlignCenter,
    )


def _paint_gauge(painter: QPainter, vessel, rect: QRectF, ctx: PaintContext) -> None:
    target = ctx.experiment.probe_target(vessel)
    pressure = target.state.pressure_kpa if target is not None and target.state else 101.3
    radius = min(rect.width(), rect.height()) / 2 - 3
    centre = QPointF(rect.center().x(), rect.top() + radius + 3)
    painter.setPen(QPen(T.BORDER_STRONG, 1.4))
    painter.setBrush(QColor("#F8FAFC"))
    painter.drawEllipse(centre, radius, radius)
    for index in range(9):
        angle = math.radians(-210 + index * 30)
        painter.setPen(QPen(QColor("#CBD5E1"), 1.0))
        painter.drawLine(
            QPointF(centre.x() + math.cos(angle) * (radius - 3), centre.y() + math.sin(angle) * (radius - 3)),
            QPointF(centre.x() + math.cos(angle) * (radius - 8), centre.y() + math.sin(angle) * (radius - 8)),
        )
    ratio = max(0.0, min(1.0, pressure / 400.0))
    angle = math.radians(-210 + ratio * 240)
    painter.setPen(QPen(QColor("#DC2626"), 1.8))
    painter.drawLine(
        centre,
        QPointF(centre.x() + math.cos(angle) * (radius - 8), centre.y() + math.sin(angle) * (radius - 8)),
    )
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#475569"))
    painter.drawEllipse(centre, 2.2, 2.2)
    T.draw_text(
        painter, QRectF(centre.x() - 24, centre.y() + 4, 48, 12),
        f"{pressure:.0f}", T.mono(7, True), T.TEXT, Qt.AlignCenter,
    )



def _paint_support(painter: QPainter, vessel, rect: QRectF) -> None:
    """Supports, tools and the hydrometer/slide: no liquid, drawn as a rig."""
    type_id = vessel.type_id
    stroke = QPen(T.BORDER_STRONG, 1.4)
    metal = QColor("#94A3B8")
    if type_id == "retort_frame":
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#CBD5E1"))
        painter.drawRoundedRect(QRectF(rect.left() + 6, rect.bottom() - 12, rect.width() - 12, 9), 2, 2)
        painter.setBrush(metal)
        painter.drawRect(QRectF(rect.center().x() - 3, rect.top() + 4, 6, rect.height() - 14))
        for offset in (0.28, 0.56):
            y = rect.top() + rect.height() * offset
            painter.drawRect(QRectF(rect.left() + 10, y, rect.width() * 0.36, 5))
            painter.drawRect(QRectF(rect.right() - 10 - rect.width() * 0.36, y + 22, rect.width() * 0.36, 5))
    elif type_id == "utility_clamp":
        painter.setPen(QPen(metal, 6))
        painter.drawLine(QPointF(rect.left() + 4, rect.center().y()), QPointF(rect.right() - 16, rect.center().y()))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#64748B"))
        painter.drawRoundedRect(QRectF(rect.right() - 26, rect.center().y() - 10, 22, 8), 3, 3)
        painter.drawRoundedRect(QRectF(rect.right() - 26, rect.center().y() + 2, 22, 8), 3, 3)
    elif type_id == "ring_mat":
        painter.setPen(QPen(metal, 5))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QRectF(rect.left() + 10, rect.center().y() - rect.height() * 0.30, rect.width() - 20, rect.height() * 0.60))
        painter.setPen(QPen(QColor("#CBD5E1"), 2))
        painter.setBrush(QColor(203, 213, 225, 120))
        painter.drawEllipse(QRectF(rect.left() + 16, rect.center().y() - rect.height() * 0.22, rect.width() - 32, rect.height() * 0.44))
        painter.setPen(QPen(QColor("#94A3B8"), 1))
        for step in range(1, 4):
            y = rect.center().y() - rect.height() * 0.18 + step * rect.height() * 0.12
            painter.drawLine(QPointF(rect.left() + 20, y), QPointF(rect.right() - 20, y))
    elif type_id == "stir_rod":
        painter.setPen(QPen(QColor(226, 232, 240, 230), 3))
        painter.drawLine(QPointF(rect.left() + 3, rect.bottom() - 6), QPointF(rect.right() - 3, rect.top() + 6))
    elif type_id == "hydrometer":
        painter.setPen(stroke)
        painter.setBrush(QColor(226, 232, 240, 160))
        painter.drawEllipse(QRectF(rect.center().x() - 9, rect.top() + 18, 18, rect.height() * 0.45))
        painter.setBrush(QColor(248, 250, 252, 180))
        painter.drawRect(QRectF(rect.center().x() - 4, rect.top() + 6, 8, rect.height() * 0.62))
        painter.setPen(QPen(QColor("#64748B"), 1))
        for step in range(5):
            y = rect.top() + 12 + step * 9
            painter.drawLine(QPointF(rect.center().x() - 3, y), QPointF(rect.center().x() + 3, y))
    elif type_id == "microscope_slide":
        painter.setPen(stroke)
        painter.setBrush(QColor(226, 240, 250, 200))
        painter.drawRoundedRect(QRectF(rect.left() + 2, rect.center().y() - 6, rect.width() - 4, 12), 2, 2)
        painter.setPen(QPen(QColor("#94A3B8"), 1))
        painter.setBrush(QColor(255, 255, 255, 150))
        painter.drawEllipse(QRectF(rect.center().x() - 9, rect.center().y() - 5, 18, 10))


def _paint_probe(painter: QPainter, vessel, rect: QRectF, ctx: PaintContext) -> None:
    target = ctx.experiment.probe_target(vessel)
    ph = target.state.ph if target is not None and target.state is not None else 7.0
    body = QRectF(rect.left() + 2, rect.top() + 4, rect.width() - 4, rect.height() - 28)
    painter.setPen(QPen(T.BORDER_STRONG))
    painter.setBrush(QColor("#F8FAFC"))
    painter.drawRoundedRect(body, 7, 7)
    display = QRectF(body.left() + 7, body.top() + 8, body.width() - 14, 20)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#0F172A"))
    painter.drawRoundedRect(display, 4, 4)
    if ph < 6.5:
        colour = QColor("#F87171")
    elif ph > 7.5:
        colour = QColor("#60A5FA")
    else:
        colour = QColor("#34D399")
    T.draw_text(
        painter, display.adjusted(4, 0, -4, 0), f"pH {ph:5.2f}", T.mono(9, True), colour,
        Qt.AlignRight | Qt.AlignVCenter,
    )
    T.draw_text(
        painter, QRectF(body.left(), body.bottom() - 14, body.width(), 12),
        "pH METER", T.font(6, True), T.MUTED, Qt.AlignCenter,
    )
    # electrode
    cx = rect.center().x()
    painter.setPen(QPen(QColor("#94A3B8"), 2.4))
    painter.drawLine(QPointF(cx, body.bottom()), QPointF(cx, rect.bottom() - 4))
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#CBD5E1"))
    painter.drawEllipse(QPointF(cx, rect.bottom() - 3), 3.2, 3.2)


def _paint_pump(painter: QPainter, vessel, rect: QRectF, ctx: PaintContext) -> None:
    box = rect.adjusted(1, 6, -1, -6)
    painter.setPen(QPen(T.BORDER_STRONG))
    painter.setBrush(QColor("#F1F5F9"))
    painter.drawRoundedRect(box, 7, 7)
    running = vessel.pump_flow != 0
    colour = T.ACCENT if running else T.FAINT
    label = "PUMP" if not running else ("PUMP >" if vessel.pump_flow > 0 else "< PUMP")
    T.draw_text(painter, QRectF(box.left(), box.top() + 3, box.width(), 12), label, T.font(7, True), colour, Qt.AlignCenter)
    if running:
        track = QRectF(box.center().x() - 16, box.bottom() - 12, 32, 4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#E2E8F0"))
        painter.drawRoundedRect(track, 2, 2)
        offset = (ctx.time_s * 22) % 32
        x = track.left() + (offset if vessel.pump_flow > 0 else 32 - offset)
        painter.setBrush(T.ACCENT)
        painter.drawEllipse(QPointF(x, track.center().y()), 2.6, 2.6)
    # ports
    painter.setPen(QPen(colour, 1.4))
    painter.setBrush(QColor("#FFFFFF"))
    painter.drawEllipse(QPointF(rect.left() + 1, rect.center().y()), 3, 3)
    painter.drawEllipse(QPointF(rect.right() - 1, rect.center().y()), 3, 3)


def _paint_plug(painter: QPainter, vessel, rect: QRectF) -> None:
    colour = QColor("#94A3B8") if vessel.type_id == "rubber_plug" else QColor("#E2E8F0")
    polygon = QPolygonF([
        QPointF(2, 2),
        QPointF(rect.width() - 2, 2),
        QPointF(rect.width() - 5, rect.height() - 1),
        QPointF(5, rect.height() - 1),
    ])
    painter.setPen(QPen(T.GLASS_OUTLINE))
    painter.setBrush(colour)
    painter.drawPolygon(polygon)
    if vessel.definition.material == "glass":
        painter.setPen(QPen(QColor(255, 255, 255, round(30 + 145 * vessel.definition.luster)), max(0.7, 2.0 * (1 - vessel.definition.roughness))))
        painter.drawLine(QPointF(rect.left() + 5, rect.top() + 4), QPointF(rect.left() + 7, rect.bottom() - 5))
    elif vessel.definition.material == "rubber":
        painter.setPen(QPen(QColor(255, 255, 255, 28), 1.0))
        painter.drawLine(QPointF(rect.left() + 5, rect.top() + 5), QPointF(rect.right() - 6, rect.top() + 5))


def _paint_tube(painter: QPainter, vessel, rect: QRectF) -> None:
    paths = {
        "u_bend": [(0.14, 0.95), (0.14, 0.30), (0.24, 0.14), (0.76, 0.14), (0.86, 0.30), (0.86, 0.95)],
        "elbow": [(0.14, 0.95), (0.14, 0.26), (0.26, 0.14), (0.90, 0.14)],
        "s_bridge": [(0.10, 0.95), (0.10, 0.60), (0.46, 0.60), (0.46, 0.20), (0.92, 0.20)],
        "straight": [(0.06, 0.50), (0.94, 0.50)],
    }
    points = [QPointF(rect.left() + x * rect.width(), rect.top() + y * rect.height())
              for x, y in paths.get(vessel.tube_shape, paths["u_bend"])]
    pen = QPen(QColor("#94A3B8"), 4.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    for index in range(len(points) - 1):
        painter.drawLine(points[index], points[index + 1])
    pen = QPen(QColor("#BAE6FD"), 2.0)
    pen.setCapStyle(Qt.RoundCap)
    painter.setPen(pen)
    for index in range(len(points) - 1):
        painter.drawLine(points[index], points[index + 1])


# ---------------------------------------------------------------------------
# chrome
# ---------------------------------------------------------------------------
def _paint_label(painter: QPainter, vessel, rect: QRectF, state, selected: bool) -> None:
    label = vessel.label
    f = T.font(7, selected)
    width = T.text_width(painter, label, f) + 12
    chip = QRectF(rect.center().x() - width / 2, -18, width, 13)
    painter.setPen(QPen(T.BORDER))
    painter.setBrush(QColor(255, 255, 255, 235))
    painter.drawRoundedRect(chip, 4, 4)
    T.draw_text(painter, chip, label, f, T.TEXT if not selected else T.ACCENT, Qt.AlignCenter)

    if state is not None and state.overpressure:
        badge = QRectF(rect.right() + 2, rect.top() - 16, 14, 14)
        painter.setPen(Qt.NoPen)
        painter.setBrush(T.RED)
        painter.drawEllipse(badge)
        T.draw_text(painter, badge, "!", T.font(8, True), QColor("#FFFFFF"), Qt.AlignCenter)


def _paint_ports(painter: QPainter, vessel, rect: QRectF) -> None:
    for name, kind in vessel.ports:
        fx, fy = _anchor(vessel.type_id, name)
        centre = QPointF(rect.left() + fx * rect.width(), rect.top() + fy * rect.height())
        colour = T.ACCENT if kind == "liquid" else (T.VIOLET if kind == "gas" else T.AMBER)
        painter.setPen(QPen(colour, 1.2))
        painter.setBrush(QColor(255, 255, 255, 230))
        painter.drawEllipse(centre, 3.0, 3.0)


def _anchor(type_id: str, name: str) -> tuple[float, float]:
    from chemcore.apparatus import port_anchor

    return port_anchor(type_id, name)


def vessel_icon(type_id: str, width: int, height: int, colour: QColor) -> "object":
    """Small monochrome silhouette used by the library list."""
    from PySide6.QtGui import QPixmap

    pixmap = QPixmap(width, height)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    if type_id in glass.BUILDERS:
        path = glass.glass_path(type_id, width - 4, height - 4)
        painter.translate(2, 2)
        pen = QPen(colour)
        pen.setWidthF(1.1)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
    elif type_id == "probe":
        painter.setPen(QPen(colour, 1.2))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(6, 5, width - 12, height - 18), 3, 3)
        painter.drawLine(QPointF(width / 2, height - 13), QPointF(width / 2, height - 4))
        painter.drawEllipse(QPointF(width / 2, height - 3), 2, 2)
    elif type_id in ("retort_frame", "utility_clamp", "ring_mat", "stir_rod", "hydrometer", "microscope_slide"):
        painter.setPen(QPen(colour, 1.2))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(QRectF(8, 6, width - 16, height - 14))
    else:
        painter.setPen(QPen(colour, 1.2))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(4, 4, width - 8, height - 8), 3, 3)
    painter.end()
    return pixmap
