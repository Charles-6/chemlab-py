"""Workbench scene and view: grid, zoom/pan, alignment guides and wiring.

Implements the planner's Milestone 2 editor features: a grid, snapping with
centre-alignment guides, wheel zoom, middle-drag panning, click-to-wire ports
and a minimap.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView, QWidget

from chemcore.apparatus import can_connect, port_anchor

from . import paint
from . import theme as T
from .i18n import tr
from .effects import StreamEffect
from .items import ConnectionItem, RubberBandItem, VesselItem

SCENE_W, SCENE_H = 1600, 1000
PORT_HIT_RADIUS = 11.0

#: palette for the flat-2D lab fixtures (sampled from the reference photographs)
ENV_WALL = QColor("#EEF3F9")
ENV_WALL_LINE = QColor("#D5E0EC")
ENV_CABINET = QColor("#F8FAFD")
ENV_CABINET_LINE = QColor("#DCE5EF")
ENV_CABINET_BLUE = QColor("#41608C")
ENV_COUNTER = QColor("#2E333A")
ENV_COUNTER_EDGE = QColor("#454C55")
ENV_WARNING = QColor("#F2C14E")
ENV_GAS_RED = QColor("#D1495B")


class WorkbenchScene(QGraphicsScene):
    def __init__(self, experiment, ctx: paint.PaintContext) -> None:
        super().__init__()
        self.experiment = experiment
        self.ctx = ctx
        self.setSceneRect(0, 0, SCENE_W, SCENE_H)
        self.vessel_items: dict[str, VesselItem] = {}
        self.connection_items: dict[str, ConnectionItem] = {}
        # Removed QGraphicsItems stay alive for the scene's lifetime.  Letting
        # Python delete them immediately can leave a paint/event in flight on
        # the offscreen Qt platform and abort the process.
        self._retired_items: list = []
        self.guides: list[tuple[str, float]] = []
        self.rubber = RubberBandItem()
        self.addItem(self.rubber)
        self.pending_port: tuple[str, str] | None = None
        self.effects: list[StreamEffect] = []
        self._last_mouse = QPointF()
        self.sync()

    # ------------------------------------------------------------------ sync
    def sync(self) -> None:
        experiment = self.experiment
        alive = {vessel.id for vessel in experiment.vessels}
        for vessel_id in list(self.vessel_items):
            if vessel_id not in alive:
                item = self.vessel_items.pop(vessel_id)
                self.removeItem(item)
                self._retired_items.append(item)
        for vessel in experiment.vessels:
            item = self.vessel_items.get(vessel.id)
            if item is None:
                item = VesselItem(vessel.id, experiment, self.ctx)
                self.addItem(item)
                self.vessel_items[vessel.id] = item
            elif not item._dragging:
                item.refresh_geometry()
            item.update()

        connection_ids = {connection.id for connection in experiment.connections}
        for connection_id in list(self.connection_items):
            if connection_id not in connection_ids:
                item = self.connection_items.pop(connection_id)
                self.removeItem(item)
                self._retired_items.append(item)
        for connection in experiment.connections:
            item = self.connection_items.get(connection.id)
            if item is None:
                item = ConnectionItem(connection.id, experiment)
                self.addItem(item)
                self.connection_items[connection.id] = item
            item.refresh_geometry()
            item.update()
        self.update()

    def refresh_states(self) -> None:
        """Cheap repaint used by the simulation timer."""
        for item in self.vessel_items.values():
            item.update()
        for item in self.connection_items.values():
            item.update()
        self.update()

    # --------------------------------------------------------------- effects
    def _port_position(self, vessel, name: str) -> QPointF:
        fx, fy = port_anchor(vessel.type_id, name)
        return QPointF(vessel.x + fx * vessel.width, vessel.y + fy * vessel.height)

    def _mouth(self, vessel) -> QPointF:
        names = [name for name, kind in vessel.ports if kind == "liquid"]
        name = names[0] if names else (vessel.ports[0][0] if vessel.ports else "mouth")
        point = self._port_position(vessel, name)
        if point.y() >= vessel.y + vessel.height - 1:   # bottom port: pour from the tip
            return QPointF(vessel.center_x, vessel.y + 4)
        return point

    def play_transfer(self, source_id: str, target_id: str) -> None:
        source = self.experiment.get(source_id)
        target = self.experiment.get(target_id)
        if source is None or target is None:
            return
        colour = target.state.phenomena.colour if target.state else (150, 190, 220)
        effect = StreamEffect(self._mouth(source), self._mouth(target), colour, arc=56.0)
        self.effects.append(effect)
        self.addItem(effect)

    def play_dispense(self, vessel_id: str) -> None:
        vessel = self.experiment.get(vessel_id)
        if vessel is None:
            return
        colour = vessel.state.phenomena.colour if vessel.state else (150, 190, 220)
        head = self._mouth(vessel)
        effect = StreamEffect(
            QPointF(head.x(), head.y() - 44), head, colour,
            duration=0.55, droplets=5, arc=10.0,
        )
        self.effects.append(effect)
        self.addItem(effect)

    def advance_effects(self, dt: float) -> None:
        for effect in list(self.effects):
            if not effect.advance(dt):
                self.effects.remove(effect)
                self.removeItem(effect)

    def clear_effects(self) -> None:
        for effect in list(self.effects):
            self.removeItem(effect)
        self.effects.clear()

    # ---------------------------------------------------------------- guides
    def snap_position(self, item: VesselItem, point: QPointF) -> QPointF:
        vessel = item.vessel
        if vessel is None:
            return point
        x, y = point.x(), point.y()
        self.guides.clear()
        best_dx = 5.0
        best_dy = 5.0
        for other in self.vessel_items.values():
            if other is item:
                continue
            other_vessel = other.vessel
            if other_vessel is None:
                continue
            other_cx = other_vessel.x + other_vessel.width / 2
            other_cy = other_vessel.y + other_vessel.height / 2
            my_cx = x + vessel.width / 2
            my_cy = y + vessel.height / 2
            if abs(other_cx - my_cx) < best_dx:
                best_dx = abs(other_cx - my_cx)
                x = other_cx - vessel.width / 2
                self.guides.append(("v", other_cx))
            if abs(other_cy - my_cy) < best_dy:
                best_dy = abs(other_cy - my_cy)
                y = other_cy - vessel.height / 2
                self.guides.append(("h", other_cy))
        if getattr(self.experiment.settings, "snap_to_grid", True):
            x = round(x / 10.0) * 10.0
            y = round(y / 10.0) * 10.0
        bounds = self.sceneRect()
        x = min(max(bounds.left() + 6, x), bounds.right() - vessel.width - 6)
        y = min(max(bounds.top() + 20, y), bounds.bottom() - vessel.height - 6)
        return QPointF(x, y)

    def update_guides(self, item: VesselItem, point: QPointF) -> None:
        self.snap_position(item, point)
        self.update()

    def clear_guides(self) -> None:
        if self.guides:
            self.guides.clear()
            self.update()

    # -------------------------------------------------------------- painting
    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        scene = self.sceneRect()
        inside = scene.intersected(rect)
        # area outside the lab canvas (visible when zoomed out) gets a neutral
        # surround instead of a grid that runs off the edge of the room
        painter.fillRect(rect, QColor("#E5EAF1"))
        if inside.isEmpty():
            return
        painter.fillRect(inside, T.BENCH)
        if getattr(self.experiment.settings, "show_grid", True):
            self._draw_grid(painter, inside)
        if getattr(self.experiment.settings, "show_environment", True):
            self._draw_environment(painter, inside)

    def _draw_grid(self, painter: QPainter, rect: QRectF) -> None:
        minor = 20.0
        major = 100.0
        left = math.floor(rect.left() / minor) * minor
        top = math.floor(rect.top() / minor) * minor
        x = left
        while x < rect.right():
            painter.setPen(QPen(T.GRID if abs(x % major) > 0.1 else T.GRID_MAJOR, 0.0))
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            x += minor
        y = top
        while y < rect.bottom():
            painter.setPen(QPen(T.GRID if abs(y % major) > 0.1 else T.GRID_MAJOR, 0.0))
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            y += minor

    def _draw_environment(self, painter: QPainter, rect: QRectF) -> None:
        """The lab itself: wall furniture, fume hood, bench, sink, gas and glassware.

        Modelled on the reference photographs but kept flat and orthographic:
        blue glass-door cabinets, a white fume hood with a black frame and sash,
        a black epoxy bench top on white cabinets, a gooseneck tap with red/black
        gas valves, a drying rack, a glass reagent shelf and a gas cylinder.
        """
        scene = self.sceneRect()
        left, right, bottom = scene.left(), scene.right(), scene.bottom()
        bench_top = bottom - 74

        self._draw_wall(painter, left, right)
        self._draw_bench(painter, left, right, bench_top, bottom)
        self._draw_sink(painter, left + 74, bench_top)
        self._draw_gas_taps(painter, left + 258, bench_top)
        self._draw_reagent_shelf(painter, left + 878, bench_top)
        self._draw_gas_cylinder(painter, right - 132, bottom)

    # ------------------------------------------------------------ wall stuff
    def _draw_wall(self, painter: QPainter, left: float, right: float) -> None:
        painter.fillRect(QRectF(left, 0, right - left, 96), ENV_WALL)
        painter.setPen(QPen(ENV_WALL_LINE, 1))
        painter.drawLine(QPointF(left, 96), QPointF(right, 96))

        self._draw_wall_cabinets(painter, left + 30, 14, 250, 76)
        self._draw_wall_cabinets(painter, right - 280, 14, 250, 76)
        self._draw_fume_hood(painter, left + 552, 4, 496, 90)
        for x in (left + 330, right - 330):
            self._draw_pendant(painter, x)
        # wall services panel, like the distribution boxes in the photos
        panel = QRectF(right - 360, 40, 46, 34)
        painter.setPen(QPen(QColor("#C3CEDD"), 1))
        painter.setBrush(QColor("#F4F7FB"))
        painter.drawRoundedRect(panel, 3, 3)
        painter.setBrush(QColor("#E4EBF3"))
        painter.drawRect(panel.adjusted(5, 5, -5, -5))
        painter.setFont(T.font(6))
        painter.setPen(QPen(T.FAINT))
        painter.drawText(panel.adjusted(0, 2, 0, 0), int(Qt.AlignCenter), tr("GAS"))

        # task lighting under the wall cabinets and the hood
        for x0 in (left + 30, right - 280):
            self._draw_task_light(painter, x0 + 3, 90.5, 244.0)
        self._draw_task_light(painter, left + 552 + 16, 90.5, 464.0)

    def _draw_task_light(self, painter: QPainter, x: float, y: float, width: float) -> None:
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#FFF3C4"))
        painter.drawRoundedRect(QRectF(x, y, width, 2.6), 1, 1)
        glow = QRectF(x - 4, y + 3, width + 8, 36)
        gradient = QLinearGradient(glow.topLeft(), glow.bottomLeft())
        gradient.setColorAt(0.0, QColor(255, 243, 196, 96))
        gradient.setColorAt(1.0, QColor(255, 243, 196, 0))
        painter.fillRect(glow, gradient)

    def _draw_wall_cabinets(self, painter: QPainter, x: float, y: float, w: float, h: float) -> None:
        frame = QRectF(x, y, w, h)
        painter.setPen(QPen(ENV_CABINET_BLUE.darker(115), 1))
        painter.setBrush(ENV_CABINET_BLUE)
        painter.drawRoundedRect(frame, 3, 3)
        door_w = (w - 12) / 4.0
        for index in range(4):
            door = QRectF(x + 6 + index * door_w, y + 5, door_w - 4, h - 10)
            painter.setPen(QPen(QColor("#6C86AC"), 1))
            painter.setBrush(QColor(214, 230, 245, 190))
            painter.drawRect(door)
            # shelves visible through the glass
            painter.setPen(QPen(QColor(255, 255, 255, 150), 1))
            for shelf in range(1, 3):
                y_line = door.top() + door.height() * shelf / 3.0
                painter.drawLine(QPointF(door.left() + 2, y_line), QPointF(door.right() - 2, y_line))
            # a few bottle silhouettes
            painter.setPen(Qt.NoPen)
            for bottle in range(3):
                bx = door.left() + 4 + bottle * (door.width() / 3.4)
                bh = 8 + (bottle % 2) * 5
                painter.setBrush(QColor(232, 241, 249, 210))
                painter.drawRect(QRectF(bx, door.bottom() - 6 - bh, door.width() * 0.22, bh))
            painter.setPen(QPen(QColor(255, 255, 255, 90), 1))
            painter.drawLine(QPointF(door.left() + 3, door.top() + 3), QPointF(door.left() + 3, door.bottom() - 3))

    def _draw_fume_hood(self, painter: QPainter, x: float, y: float, w: float, h: float) -> None:
        # exhaust duct
        painter.setPen(QPen(QColor("#B9C6D6"), 1))
        painter.setBrush(QColor("#DCE5EF"))
        painter.drawRoundedRect(QRectF(x + w / 2 - 34, -2, 68, 12), 2, 2)
        # body
        painter.setBrush(QColor("#FBFDFF"))
        painter.drawRoundedRect(QRectF(x, y, w, h), 4, 4)
        # black side posts and header
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#3B4148"))
        painter.drawRect(QRectF(x, y, 10, h))
        painter.drawRect(QRectF(x + w - 10, y, 10, h))
        painter.setBrush(QColor("#EEF3F9"))
        painter.drawRect(QRectF(x + 10, y + 4, w - 20, 18))
        painter.setFont(T.font(7, True))
        painter.setPen(QPen(QColor("#5B6B7C")))
        painter.drawText(
            QRectF(x + 10, y + 4, w - 20, 18),
            int(Qt.AlignCenter),
            "FUME HOOD   ·   EXTRACT 0.5 m/s",
        )

        # sash glass with work-in-progress glassware behind it
        sash = QRectF(x + 14, y + 26, w - 28, h - 32)
        painter.setPen(QPen(QColor("#B9CADB"), 1))
        painter.setBrush(QColor(222, 237, 250, 210))
        painter.drawRect(sash)
        painter.setPen(QPen(QColor(255, 255, 255, 170), 1.4))
        for index in range(5):
            offset = sash.left() + sash.width() * (index + 0.5) / 5.0
            painter.drawLine(QPointF(offset - 26, sash.bottom()), QPointF(offset + 26, sash.top()))
        # inner shelf and small apparatus silhouettes
        shelf_y = sash.top() + sash.height() * 0.55
        painter.setPen(QPen(QColor("#AFC1D3"), 1))
        painter.drawLine(QPointF(sash.left(), shelf_y), QPointF(sash.right(), shelf_y))
        painter.setBrush(QColor(255, 255, 255, 170))
        for index in range(5):
            bx = sash.left() + 24 + index * (sash.width() - 48) / 4.0
            if index % 2:
                painter.drawEllipse(QPointF(bx, shelf_y - 10), 9, 9)
            else:
                painter.drawRect(QRectF(bx - 7, shelf_y - 22, 14, 22))
        # sash handle
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawRoundedRect(QRectF(sash.left() + sash.width() / 2 - 26, sash.top() + 2, 52, 4), 2, 2)
        # dark sash frame + bottom lip, like the black-framed hoods in the photos
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor("#3B4148"), 2))
        painter.drawRect(sash)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#3B4148"))
        painter.drawRect(QRectF(sash.left(), sash.bottom() - 3, sash.width(), 3))

        # warning placard beside the hood
        placard = QRectF(x + w + 8, y + 26, 30, 22)
        painter.setPen(QPen(QColor("#D9A441"), 1))
        painter.setBrush(ENV_WARNING)
        painter.drawRoundedRect(placard, 2, 2)
        painter.setFont(T.font(7, True))
        painter.setPen(QPen(QColor("#4A3A12")))
        painter.drawText(placard, int(Qt.AlignCenter), "!")

    def _draw_pendant(self, painter: QPainter, x: float) -> None:
        painter.setPen(QPen(QColor("#B5C2D2"), 1.4))
        painter.drawLine(QPointF(x, 0), QPointF(x, 34))
        painter.setPen(QPen(QColor("#A9B8CA"), 1))
        painter.setBrush(QColor("#F6FAFE"))
        painter.drawRoundedRect(QRectF(x - 40, 34, 80, 7), 3, 3)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(255, 248, 220, 120))
        painter.drawRect(QRectF(x - 34, 41, 68, 3))

    # ------------------------------------------------------------- bench stuff
    def _draw_bench(self, painter: QPainter, left: float, right: float, top: float, bottom: float) -> None:
        # white cabinet carcass
        painter.setPen(Qt.NoPen)
        painter.setBrush(ENV_CABINET)
        painter.drawRect(QRectF(left, top + 18, right - left, bottom - top - 18))

        # doors and handles
        width = right - left
        door_w = 116.0
        count = max(1, int(width // door_w))
        step = width / count
        painter.setPen(QPen(ENV_CABINET_LINE, 1))
        for index in range(1, count):
            x = left + step * index
            painter.drawLine(QPointF(x, top + 22), QPointF(x, bottom - 8))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#C5D2E0"))
        for index in range(count):
            x = left + step * (index + 0.5)
            painter.drawRoundedRect(QRectF(x - 12, top + 30, 24, 4), 2, 2)
        # toe kick
        painter.setBrush(QColor("#D3DDE8"))
        painter.drawRect(QRectF(left, bottom - 8, width, 8))

        # black epoxy slab
        slab = QRectF(left, top, right - left, 18)
        painter.setBrush(ENV_COUNTER)
        painter.drawRect(slab)
        painter.setBrush(ENV_COUNTER_EDGE)
        painter.drawRect(QRectF(left, top, right - left, 2.5))
        painter.setPen(QPen(QColor(255, 255, 255, 26), 1))
        painter.drawLine(QPointF(left, top + 5), QPointF(right, top + 5))

    def _draw_sink(self, painter: QPainter, x: float, bench_top: float) -> None:
        # basin is set into the black slab, seen from the front
        basin = QRectF(x, bench_top - 14, 168, 30)
        painter.setPen(QPen(QColor("#20242A"), 1.2))
        painter.setBrush(QColor("#2B3037"))
        painter.drawRoundedRect(basin, 5, 5)
        painter.setBrush(QColor("#171B20"))
        painter.drawRoundedRect(basin.adjusted(7, 6, -7, -5), 4, 4)
        painter.setPen(QPen(QColor(255, 255, 255, 34), 1))
        painter.drawLine(QPointF(basin.left() + 9, basin.top() + 5), QPointF(basin.right() - 9, basin.top() + 5))

        # gooseneck tap
        path = QPainterPath()
        base_x = x + 138
        path.moveTo(base_x, bench_top - 4)
        path.lineTo(base_x, bench_top - 62)
        path.arcTo(QRectF(base_x - 26, bench_top - 88, 26, 26), 0, 90)
        path.lineTo(base_x - 26, bench_top - 74)
        painter.setBrush(Qt.NoBrush)
        pen = QPen(QColor("#C6D2DF"), 5.0)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.drawPath(path)
        painter.setPen(QPen(QColor(255, 255, 255, 170), 1.6))
        painter.drawPath(path)
        # spout tip + handle
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#AEBCCB"))
        painter.drawEllipse(QPointF(base_x - 26, bench_top - 70), 4, 4)
        painter.setBrush(QColor("#3F6EA8"))
        painter.drawRoundedRect(QRectF(base_x - 8, bench_top - 36, 16, 5), 2, 2)

        painter.setFont(T.font(6))
        painter.setPen(QPen(QColor("#7C8B9C")))
        painter.drawText(QRectF(basin.left(), bench_top + 22, basin.width(), 10), int(Qt.AlignCenter), tr("DI SINK"))

    def _draw_gas_taps(self, painter: QPainter, x: float, bench_top: float) -> None:
        for index, colour in enumerate((ENV_GAS_RED, QColor("#2F343B"))):
            px = x + index * 26
            painter.setPen(QPen(QColor("#AEBCCB"), 4.0))
            painter.drawLine(QPointF(px, bench_top - 2), QPointF(px, bench_top - 26))
            painter.setPen(QPen(QColor("#DCE4EE"), 1))
            painter.setBrush(colour)
            painter.drawEllipse(QPointF(px, bench_top - 30), 6, 6)
            painter.setBrush(QColor("#FFFFFF"))
            painter.drawEllipse(QPointF(px, bench_top - 30), 1.6, 1.6)
        painter.setFont(T.font(6))
        painter.setPen(QPen(QColor("#7C8B9C")))
        painter.drawText(QRectF(x - 6, bench_top + 20, 60, 10), int(Qt.AlignCenter), tr("GAS"))

    def _draw_reagent_shelf(self, painter: QPainter, x: float, bench_top: float) -> None:
        width = 168.0
        names = ("HCl", "NaOH", "HNO3", "H2O")
        for level, shelf_y in enumerate((bench_top - 30, bench_top - 62)):
            painter.setPen(QPen(QColor("#B9CADB"), 1))
            painter.setBrush(QColor(222, 237, 250, 220))
            painter.drawRect(QRectF(x, shelf_y, width, 3.4))
            painter.setPen(QPen(QColor(255, 255, 255, 160), 1))
            painter.drawLine(QPointF(x + 2, shelf_y + 1), QPointF(x + width - 2, shelf_y + 1))
            colours = ("#BAE6FD", "#FDE68A", "#DDD6FE", "#BBF7D0")
            for index in range(4):
                bx = x + 10 + index * 40
                height = 18 + (index % 2) * 5
                painter.setPen(QPen(QColor("#B9C7D8"), 1))
                painter.setBrush(QColor(255, 255, 255, 150))
                painter.drawRoundedRect(QRectF(bx, shelf_y - height, 20, height), 2, 2)
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(colours[(index + level) % len(colours)]))
                painter.drawRect(QRectF(bx + 2, shelf_y - height * 0.55, 16, height * 0.5))
                painter.setPen(QPen(QColor("#B9C7D8"), 1))
                painter.drawRect(QRectF(bx + 7, shelf_y - height - 4, 6, 4))
                # printed label on the bottle
                label = QRectF(bx + 3, shelf_y - height + 3, 14, 7)
                painter.setPen(QPen(QColor("#C9D5E2"), 0.8))
                painter.setBrush(QColor(255, 255, 255, 235))
                painter.drawRect(label)
                painter.setFont(T.font(4, True))
                painter.setPen(QPen(QColor("#4B5B6B")))
                painter.drawText(label, int(Qt.AlignCenter), names[index])
        # side supports
        painter.setPen(QPen(QColor("#C3D1E0"), 1))
        painter.drawLine(QPointF(x, bench_top - 66), QPointF(x, bench_top))
        painter.drawLine(QPointF(x + width, bench_top - 66), QPointF(x + width, bench_top))
        painter.setFont(T.font(6))
        painter.setPen(QPen(QColor("#7C8B9C")))
        painter.drawText(QRectF(x, bench_top + 20, width, 10), int(Qt.AlignCenter), tr("REAGENTS"))

    def _draw_gas_cylinder(self, painter: QPainter, x: float, bottom: float) -> None:
        body = QRectF(x, bottom - 74 - 132, 52, 132)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(15, 23, 42, 22))
        painter.drawEllipse(QRectF(body.left() - 6, bottom - 76, body.width() + 12, 9))
        painter.setPen(QPen(QColor("#7E929A"), 1))
        painter.setBrush(QColor("#9FB4B8"))
        painter.drawRoundedRect(body, 6, 6)
        # shoulder + neck + valve
        painter.setBrush(QColor("#8EA4A9"))
        painter.drawRoundedRect(QRectF(body.left() + 6, body.top() - 8, body.width() - 12, 12), 4, 4)
        painter.setPen(QPen(QColor("#7E929A"), 2))
        painter.drawLine(QPointF(body.center().x(), body.top() - 8), QPointF(body.center().x(), body.top() - 20))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#D1495B"))
        painter.drawEllipse(QPointF(body.center().x(), body.top() - 24), 6, 6)
        # label
        painter.setPen(QPen(QColor("#E7EEF3"), 1))
        painter.setBrush(QColor("#F4F8FA"))
        painter.drawRoundedRect(QRectF(body.left() + 6, body.top() + 46, body.width() - 12, 26), 2, 2)
        painter.setFont(T.font(8, True))
        painter.setPen(QPen(QColor("#33506A")))
        painter.drawText(
            QRectF(body.left() + 6, body.top() + 46, body.width() - 12, 26),
            int(Qt.AlignCenter),
            "N2",
        )
        # strap
        painter.setPen(QPen(QColor("#5C6F78"), 2))
        painter.drawLine(QPointF(body.left() - 4, body.top() + 78), QPointF(body.right() + 4, body.top() + 78))
        painter.setFont(T.font(6))
        painter.setPen(QPen(QColor("#7C8B9C")))
        painter.drawText(QRectF(body.left() - 10, bottom - 18, body.width() + 20, 10), int(Qt.AlignCenter), tr("GAS CYLINDER"))



    def drawForeground(self, painter: QPainter, rect: QRectF) -> None:
        for orientation, position in self.guides:
            pen = QPen(QColor(2, 132, 199, 140), 1.0, Qt.DashLine)
            painter.setPen(pen)
            if orientation == "v":
                painter.drawLine(QPointF(position, rect.top()), QPointF(position, rect.bottom()))
            else:
                painter.drawLine(QPointF(rect.left(), position), QPointF(rect.right(), position))

    # ----------------------------------------------------------------- input
    def nearest_port(self, scene_pos: QPointF):
        best = None
        best_distance = PORT_HIT_RADIUS
        for vessel in self.experiment.vessels:
            for name, _kind in vessel.ports:
                from chemcore.apparatus import port_anchor

                fx, fy = port_anchor(vessel.type_id, name)
                point = QPointF(vessel.x + fx * vessel.width, vessel.y + fy * vessel.height)
                distance = math.hypot(point.x() - scene_pos.x(), point.y() - scene_pos.y())
                if distance < best_distance:
                    best = (vessel, name, point)
                    best_distance = distance
        return best

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.LeftButton:
            super().mousePressEvent(event)
            return
        hit = self.nearest_port(event.scenePos())
        if hit is not None:
            vessel, name, point = hit
            if self.pending_port is None:
                self.pending_port = (vessel.id, name)
                self.rubber.set_points(point, point)
                self.experiment.say(f"Port {vessel.label}/{name} selected: click a compatible port.")
                event.accept()
                return
            source_vessel = self.experiment.get(self.pending_port[0])
            if source_vessel is not None:
                if can_connect(source_vessel.type_id, self.pending_port[1], vessel.type_id, name):
                    self.experiment.connect(
                        self._port_ref(self.pending_port), self._port_ref((vessel.id, name))
                    )
                else:
                    self.experiment.say("Ports are not compatible.")
            self.cancel_wiring()
            event.accept()
            return
        super().mousePressEvent(event)
        if not self.items(event.scenePos()):
            self.experiment.select(None)

    def mouseMoveEvent(self, event) -> None:
        self._last_mouse = event.scenePos()
        if self.pending_port is not None:
            vessel = self.experiment.get(self.pending_port[0])
            if vessel is not None:
                from chemcore.apparatus import port_anchor

                fx, fy = port_anchor(vessel.type_id, self.pending_port[1])
                start = QPointF(vessel.x + fx * vessel.width, vessel.y + fy * vessel.height)
                self.rubber.set_points(start, event.scenePos())
        super().mouseMoveEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape and self.pending_port is not None:
            self.cancel_wiring()
            event.accept()
            return
        super().keyPressEvent(event)

    def cancel_wiring(self) -> None:
        self.pending_port = None
        self.rubber.hide_band()

    @staticmethod
    def _port_ref(pair: tuple[str, str]):
        from chemcore.apparatus import PortRef

        return PortRef(pair[0], pair[1])


class WorkbenchView(QGraphicsView):
    zoomChanged = Signal(float)

    def __init__(self, scene: WorkbenchScene) -> None:
        super().__init__(scene)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.BoundingRectViewportUpdate)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._panning = False
        self._pan_origin = QPointF()
        self._zoom = 1.0

    # ------------------------------------------------------------------ zoom
    def wheelEvent(self, event) -> None:
        if event.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier):
            super().wheelEvent(event)
            return
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.zoom_by(factor)
        event.accept()

    def zoom_by(self, factor: float) -> None:
        target = max(0.35, min(3.0, self._zoom * factor))
        factor = target / self._zoom
        if abs(factor - 1.0) < 1e-6:
            return
        self._zoom = target
        self.scale(factor, factor)
        self.zoomChanged.emit(self._zoom)

    def reset_zoom(self) -> None:
        self.resetTransform()
        self._zoom = 1.0
        self.zoomChanged.emit(1.0)

    def fit_contents(self) -> None:
        # do not use itemsBoundingRect(): it includes the hidden rubber-band
        # helper at (0, 0) and would zoom out to the whole scene
        rect = QRectF()
        scene = self.scene()
        if scene is None:
            return
        items = list(scene.vessel_items.values()) + list(scene.connection_items.values())
        for item in items:
            box = item.sceneBoundingRect()
            rect = box if rect.isNull() else rect.united(box)
        if rect.isNull() or rect.isEmpty():
            self.fit_scene()
            return
        self.fitInView(rect.adjusted(-70, -70, 70, 70), Qt.KeepAspectRatio)
        # never zoom past 1:1 when framing contents, otherwise two small items
        # fill the screen and the lab context disappears
        if self.transform().m11() > 1.0:
            self.resetTransform()
            self.centerOn(rect.center())
        self._zoom = self.transform().m11()
        self.zoomChanged.emit(self._zoom)

    def fit_scene(self) -> None:
        """Show the whole lab: fume hood, bench, sink and shelf."""
        self.fitInView(self.scene().sceneRect(), Qt.KeepAspectRatio)
        self._zoom = self.transform().m11()
        self.zoomChanged.emit(self._zoom)

    # ------------------------------------------------------------------- pan
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MiddleButton:
            self._panning = True
            self._pan_origin = event.position()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._panning:
            delta = event.position() - self._pan_origin
            self._pan_origin = event.position()
            self.horizontalScrollBar().setValue(int(self.horizontalScrollBar().value() - delta.x()))
            self.verticalScrollBar().setValue(int(self.verticalScrollBar().value() - delta.y()))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MiddleButton and self._panning:
            self._panning = False
            self.setCursor(Qt.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)


class MiniMap(QWidget):
    """Small overview with the current viewport rectangle."""

    def __init__(self, view: WorkbenchView) -> None:
        super().__init__()
        self.view = view
        self.setFixedSize(190, 130)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(T.BORDER))
        painter.setBrush(QColor(255, 255, 255, 235))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 8, 8)

        scene = self.view.scene()
        if scene is None:
            return
        source = scene.sceneRect()
        target = self.rect().adjusted(8, 8, -8, -8)
        scale = min(target.width() / source.width(), target.height() / source.height())
        painter.save()
        painter.translate(
            target.left() + (target.width() - source.width() * scale) / 2,
            target.top() + (target.height() - source.height() * scale) / 2,
        )
        painter.scale(scale, scale)

        for vessel in scene.experiment.vessels:
            colour = QColor(148, 163, 184)
            if vessel.state is not None:
                colour = QColor(*vessel.state.phenomena.colour)
            painter.setPen(QPen(T.BORDER, 2 / max(scale, 0.01)))
            painter.setBrush(colour)
            painter.drawRoundedRect(
                QRectF(vessel.x, vessel.y, vessel.width, vessel.height), 3, 3
            )

        visible = self.view.mapToScene(self.view.viewport().rect()).boundingRect()
        painter.setPen(QPen(T.ACCENT, 2 / max(scale, 0.01)))
        painter.setBrush(QColor(2, 132, 199, 20))
        painter.drawRect(visible)
        painter.restore()

    def mousePressEvent(self, event) -> None:
        scene = self.view.scene()
        if scene is None:
            return
        source = scene.sceneRect()
        target = self.rect().adjusted(8, 8, -8, -8)
        scale = min(target.width() / source.width(), target.height() / source.height())
        offset_x = target.left() + (target.width() - source.width() * scale) / 2
        offset_y = target.top() + (target.height() - source.height() * scale) / 2
        point = QPointF(
            (event.position().x() - offset_x) / scale + source.left(),
            (event.position().y() - offset_y) / scale + source.top(),
        )
        self.view.centerOn(point)
