"""Short-lived visual effects: pouring streams and falling droplets.

Effects are pure decoration: the model transfers material instantly, the view
animates a stream for a fraction of a second so the action reads as a pour.
Each effect removes itself when it finishes.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsObject


def _as_colour(value) -> QColor:
    if isinstance(value, QColor):
        return QColor(value)
    if isinstance(value, (tuple, list)) and len(value) >= 3:
        return QColor(int(value[0]), int(value[1]), int(value[2]))
    return QColor(value)


class StreamEffect(QGraphicsObject):
    """A curved stream between two points with droplets travelling along it."""

    def __init__(
        self,
        start: QPointF,
        end: QPointF,
        colour: tuple[int, int, int] | QColor,
        *,
        duration: float = 0.85,
        droplets: int = 7,
        arc: float = 54.0,
    ) -> None:
        super().__init__()
        self.start = QPointF(start)
        self.end = QPointF(end)
        self.colour = _as_colour(colour)
        self.duration = max(0.1, duration)
        self.droplets = max(1, droplets)
        self.arc = arc
        self.t = 0.0
        self.setZValue(70)
        self.setAcceptedMouseButtons(Qt.NoButton)

    def advance(self, dt: float) -> bool:
        self.t += dt
        self.update()
        return self.t < self.duration

    def boundingRect(self) -> QRectF:
        rect = QRectF(self.start, self.end).normalized()
        return rect.adjusted(-26, -self.arc - 26, 26, 26)

    def _path(self) -> QPainterPath:
        path = QPainterPath(self.start)
        middle = (self.start + self.end) / 2.0
        control = QPointF(middle.x(), min(self.start.y(), self.end.y()) - self.arc)
        path.quadTo(control, self.end)
        return path

    def paint(self, painter: QPainter, option, widget=None) -> None:
        progress = min(1.0, self.t / self.duration)
        fade = 1.0 - progress
        if fade <= 0.0:
            return
        painter.setRenderHint(QPainter.Antialiasing)
        path = self._path()

        stream = QColor(self.colour)
        stream.setAlpha(int(160 * fade) + 40)
        pen = QPen(stream, 3.2 * fade + 0.9)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)

        for index in range(self.droplets):
            u = (progress * 1.6 + index / self.droplets) % 1.0
            point = path.pointAtPercent(u)
            drop = QColor(self.colour)
            drop.setAlpha(int(220 * fade) + 20)
            painter.setPen(Qt.NoPen)
            painter.setBrush(drop)
            painter.drawEllipse(point, 1.7, 2.9)
