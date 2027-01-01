"""Light laboratory theme: palette, fonts and small text helpers."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen

# ---------------------------------------------------------------------------
# palette - the planner asked for a neutral light lab, not a dark dashboard
# ---------------------------------------------------------------------------
BG = QColor("#F5F7FA")
BENCH = QColor("#FAFBFD")
GRID = QColor("#DDE7F3")
GRID_MAJOR = QColor("#CBD9EA")
PANEL = QColor("#FFFFFF")
PANEL_ALT = QColor("#F8FAFC")
BORDER = QColor("#DCE3EC")
BORDER_STRONG = QColor("#C3CEDD")
TEXT = QColor("#1E293B")
MUTED = QColor("#64748B")
FAINT = QColor("#94A3B8")
ACCENT = QColor("#0284C7")
ACCENT_LIGHT = QColor("#E0F2FE")
GREEN = QColor("#059669")
GREEN_LIGHT = QColor("#D1FAE5")
AMBER = QColor("#B45309")
AMBER_LIGHT = QColor("#FEF3C7")
RED = QColor("#DC2626")
RED_LIGHT = QColor("#FEE2E2")
VIOLET = QColor("#7C3AED")

GLASS_OUTLINE = QColor("#8DA2B8")
GLASS_HIGHLIGHT = QColor(255, 255, 255, 210)
GLASS_TINT_TOP = QColor(255, 255, 255, 90)
GLASS_TINT_BOTTOM = QColor(203, 224, 240, 55)

FONT_FAMILY = "Segoe UI"


def font(size: int = 9, bold: bool = False) -> QFont:
    f = QFont(FONT_FAMILY)
    f.setPointSize(size)
    f.setBold(bold)
    return f


def mono(size: int = 9, bold: bool = False) -> QFont:
    f = QFont("Consolas")
    f.setPointSize(size)
    f.setBold(bold)
    f.setStyleHint(QFont.Monospace)
    return f


def alpha(colour: QColor, value: int) -> QColor:
    c = QColor(colour)
    c.setAlpha(max(0, min(255, value)))
    return c


def mix(a: QColor, b: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(
        int(a.red() + (b.red() - a.red()) * t),
        int(a.green() + (b.green() - a.green()) * t),
        int(a.blue() + (b.blue() - a.blue()) * t),
    )


def text_width(painter: QPainter, text: str, f: QFont) -> float:
    return QFontMetricsF(f).horizontalAdvance(text)


def draw_text(
    painter: QPainter,
    rect: QRectF,
    text: str,
    f: QFont,
    colour: QColor = TEXT,
    align: Qt.AlignmentFlag = Qt.AlignLeft | Qt.AlignVCenter,
) -> None:
    painter.setFont(f)
    painter.setPen(QPen(colour))
    painter.drawText(rect, int(align), text)


def draw_formula(
    painter: QPainter,
    x: float,
    baseline_y: float,
    text: str,
    size: int,
    colour: QColor = TEXT,
    bold: bool = False,
) -> float:
    """Draw ``H2SO4`` with real subscripts; returns the advance width."""
    main = font(size, bold)
    sub = font(max(6, int(size * 0.72)), bold)
    painter.setFont(main)
    cursor = x
    for ch in text:
        if ch.isdigit():
            painter.setFont(sub)
            painter.setPen(QPen(colour))
            painter.drawText(QPointF(cursor, baseline_y + size * 0.32), ch)
            cursor += QFontMetricsF(sub).horizontalAdvance(ch)
        else:
            painter.setFont(main)
            painter.setPen(QPen(colour))
            painter.drawText(QPointF(cursor, baseline_y), ch)
            cursor += QFontMetricsF(main).horizontalAdvance(ch)
    return cursor - x


def formula_width(text: str, size: int, bold: bool = False) -> float:
    main = QFontMetricsF(font(size, bold))
    sub = QFontMetricsF(font(max(6, int(size * 0.72)), bold))
    total = 0.0
    for ch in text:
        total += sub.horizontalAdvance(ch) if ch.isdigit() else main.horizontalAdvance(ch)
    return total


def draw_chip(
    painter: QPainter,
    rect: QRectF,
    text: str,
    fg: QColor,
    bg: QColor,
    border: QColor | None = None,
    radius: float = 4.0,
) -> None:
    painter.setPen(QPen(border if border is not None else QColor(0, 0, 0, 0)))
    painter.setBrush(bg)
    painter.drawRoundedRect(rect, radius, radius)
    painter.setFont(font(8))
    painter.setPen(QPen(fg))
    painter.drawText(rect, int(Qt.AlignCenter), text)
