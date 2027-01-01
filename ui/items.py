"""QGraphicsItems for vessels and their connections."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsItem, QGraphicsObject

from chemcore.apparatus import port_anchor

from . import paint
from . import theme as T
from .i18n import tr

GRID = 10.0


class VesselItem(QGraphicsObject):
    """A draggable apparatus on the bench."""

    def __init__(self, vessel_id: str, experiment, ctx: paint.PaintContext) -> None:
        super().__init__()
        self.vessel_id = vessel_id
        self.experiment = experiment
        self.ctx = ctx
        self._dragging = False
        self._press_pos = QPointF()
        self._hover = False
        self.setFlags(
            QGraphicsItem.ItemIsMovable
            | QGraphicsItem.ItemIsSelectable
            | QGraphicsItem.ItemSendsGeometryChanges
        )
        self.setAcceptHoverEvents(True)
        self.setCacheMode(QGraphicsItem.NoCache)
        self.refresh_geometry()

    # ------------------------------------------------------------------ model
    @property
    def vessel(self):
        return self.experiment.get(self.vessel_id)

    def refresh_geometry(self) -> None:
        vessel = self.vessel
        if vessel is None:
            return
        self.prepareGeometryChange()
        self.setPos(vessel.x, vessel.y)
        # racks sit behind the glassware that is placed on them
        self.setZValue(8.0 if vessel.type_id == "drying_rack" else 10 + vessel.y * 0.002)

    def boundingRect(self) -> QRectF:
        vessel = self.vessel
        if vessel is None:
            return QRectF(0, 0, 1, 1)
        return QRectF(-16, -34, vessel.width + 32, vessel.height + 52)

    def shape(self) -> QPainterPath:
        vessel = self.vessel
        path = QPainterPath()
        if vessel is None:
            return path
        path.addRect(QRectF(0, 0, vessel.width, vessel.height))
        return path

    # ------------------------------------------------------------------ paint
    def paint(self, painter: QPainter, option, widget=None) -> None:
        vessel = self.vessel
        if vessel is None:
            return
        painter.setRenderHint(QPainter.Antialiasing)
        paint.paint_vessel(
            painter,
            vessel,
            self.ctx,
            selected=self.experiment.selected_id == self.vessel_id,
            hovered=self._hover,
        )

    # ------------------------------------------------------------------ input
    def mousePressEvent(self, event) -> None:
        self.experiment.select(self.vessel_id)
        self._press_pos = self.pos()
        self._dragging = True
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        self._dragging = False
        if self.scene() is not None:
            self.scene().clear_guides()
        vessel = self.vessel
        if vessel is None:
            return
        target = self.pos()
        if abs(target.x() - vessel.x) < 0.5 and abs(target.y() - vessel.y) < 0.5:
            return
        self.experiment.move_vessel(self.vessel_id, round(target.x(), 1), round(target.y(), 1))

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange and self.scene() is not None:
            vessel = self.vessel
            if vessel is not None:
                bounds = self.scene().sceneRect()
                point: QPointF = value
                x = min(max(bounds.left() + 6, point.x()), bounds.right() - vessel.width - 6)
                y = min(max(bounds.top() + 20, point.y()), bounds.bottom() - vessel.height - 6)
                if getattr(self.experiment.settings, "snap_to_grid", True):
                    x = round(x / GRID) * GRID
                    y = round(y / GRID) * GRID
                snapped = QPointF(x, y)
                if self._dragging:
                    self.scene().update_guides(self, snapped)
                return snapped
        return super().itemChange(change, value)

    def hoverEnterEvent(self, event) -> None:
        self._hover = True
        vessel = self.vessel
        if vessel is not None and vessel.state is not None:
            state = vessel.state
            intensity = state.phenomena.reaction_intensity
            intensity_line = f"\n{tr('Reaction:')} {tr(intensity.value)}" if intensity else ""
            self.setToolTip(
                f"{vessel.label}\n"
                f"{state.volume_ml:.1f} mL  pH {state.ph_label}\n"
                f"{state.temp_c:.1f} °C  {state.pressure_kpa:.0f} kPa"
                f"{intensity_line}"
            )
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().hoverLeaveEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        vessel = self.vessel
        if vessel is not None and vessel.holds_liquid:
            if vessel.sealed:
                self.experiment.unseal(vessel.id)
            else:
                self.experiment.seal(vessel.id)
        super().mouseDoubleClickEvent(event)


class ConnectionItem(QGraphicsItem):
    """A tube between two ports, drawn as a smooth bezier."""

    def __init__(self, connection_id: str, experiment) -> None:
        super().__init__()
        self.connection_id = connection_id
        self.experiment = experiment
        self.setZValue(5)
        self._bounds = QRectF()

    @property
    def connection(self):
        for connection in self.experiment.connections:
            if connection.id == self.connection_id:
                return connection
        return None

    def _endpoints(self) -> tuple[QPointF, QPointF] | None:
        connection = self.connection
        if connection is None:
            return None
        a = self.experiment.get(connection.a.vessel_id)
        b = self.experiment.get(connection.b.vessel_id)
        if a is None or b is None:
            return None
        fa = port_anchor(a.type_id, connection.a.name)
        fb = port_anchor(b.type_id, connection.b.name)
        pa = QPointF(a.x + fa[0] * a.width, a.y + fa[1] * a.height)
        pb = QPointF(b.x + fb[0] * b.width, b.y + fb[1] * b.height)
        return pa, pb

    def _path(self) -> QPainterPath:
        endpoints = self._endpoints()
        path = QPainterPath()
        if endpoints is None:
            return path
        pa, pb = endpoints
        dx = max(30.0, abs(pb.x() - pa.x()) * 0.45)
        c1 = QPointF(pa.x() + dx * (1 if pb.x() >= pa.x() else -1), pa.y())
        c2 = QPointF(pb.x() - dx * (1 if pb.x() >= pa.x() else -1), pb.y())
        path.moveTo(pa)
        path.cubicTo(c1, c2, pb)
        return path

    def refresh_geometry(self) -> None:
        endpoints = self._endpoints()
        self.prepareGeometryChange()
        if endpoints is None:
            self._bounds = QRectF()
            return
        pa, pb = endpoints
        self._bounds = QRectF(pa, pb).normalized().adjusted(-24, -24, 24, 24)

    def boundingRect(self) -> QRectF:
        return self._bounds

    def paint(self, painter: QPainter, option, widget=None) -> None:
        path = self._path()
        if path.isEmpty():
            return
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(Qt.NoBrush)
        pen = QPen(QColor("#94A3B8"), 4.2)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.drawPath(path)
        connection = self.connection
        colour = T.ACCENT if connection and connection.kind == "liquid" else T.VIOLET
        pen = QPen(colour, 1.8)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.drawPath(path)


class RubberBandItem(QGraphicsItem):
    """Preview line while wiring two ports together."""

    def __init__(self) -> None:
        super().__init__()
        self.start = QPointF()
        self.end = QPointF()
        self.visible = False
        self.setZValue(40)

    def set_points(self, start: QPointF, end: QPointF) -> None:
        self.prepareGeometryChange()
        self.start = start
        self.end = end
        self.visible = True
        self.update()

    def hide_band(self) -> None:
        self.visible = False
        self.update()

    def boundingRect(self) -> QRectF:
        return QRectF(self.start, self.end).normalized().adjusted(-8, -8, 8, 8)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        if not self.visible:
            return
        pen = QPen(T.ACCENT, 1.6, Qt.DashLine)
        painter.setPen(pen)
        painter.drawLine(self.start, self.end)
