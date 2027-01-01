"""Instrument dialog: choose a technique, inspect the spectrum, export it."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from chemcore.formula import display_formula
from chemcore.instruments import INSTRUMENTS, Spectrum, build, sample_summary

from . import theme as T
from .i18n import tr


class SpectrumPlot(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.spectrum: Spectrum | None = None
        self.setMinimumSize(520, 340)

    def set_spectrum(self, spectrum: Spectrum | None) -> None:
        self.spectrum = spectrum
        self.update()

    # ------------------------------------------------------------------ paint
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.fillRect(self.rect(), QColor("#FFFFFF"))

        spectrum = self.spectrum
        if spectrum is None or not spectrum.x:
            painter.setPen(QPen(T.MUTED))
            painter.setFont(T.font(10))
            painter.drawText(self.rect(), int(Qt.AlignCenter), self._placeholder())
            return

        left, right = 64.0, self.width() - 18.0
        top, bottom = 22.0, self.height() - 46.0
        if right - left < 40 or bottom - top < 40:
            return

        x_left = spectrum.x[0]
        x_right = spectrum.x[-1]
        span_x = (x_right - x_left) or 1.0
        y_low, y_high = spectrum.y_range
        span_y = (y_high - y_low) or 1.0

        def to_px(x: float) -> float:
            return left + (x - x_left) / span_x * (right - left)

        def to_py(y: float) -> float:
            return bottom - (y - y_low) / span_y * (bottom - top)

        # grid
        painter.setPen(QPen(QColor("#EDF2F7"), 1))
        for index in range(6):
            y = top + (bottom - top) * index / 5
            painter.drawLine(QPointF(left, y), QPointF(right, y))
        for index in range(6):
            x = left + (right - left) * index / 5
            painter.drawLine(QPointF(x, top), QPointF(x, bottom))

        # axes
        painter.setPen(QPen(QColor("#94A3B8"), 1.2))
        painter.drawLine(QPointF(left, top), QPointF(left, bottom))
        painter.drawLine(QPointF(left, bottom), QPointF(right, bottom))

        # tick labels
        painter.setFont(T.font(8))
        painter.setPen(QPen(T.FAINT))
        for index in range(6):
            t = index / 5
            x = left + (right - left) * t
            value = x_left + span_x * t
            painter.drawText(
                QRectF(x - 34, bottom + 6, 68, 14), int(Qt.AlignCenter), self._format_tick(value, span_x)
            )
        for index in range(6):
            t = index / 5
            y = top + (bottom - top) * t
            value = y_high - span_y * t
            painter.drawText(
                QRectF(4, y - 8, left - 10, 16), int(Qt.AlignRight | Qt.AlignVCenter),
                self._format_tick(value, span_y),
            )

        # axis captions
        painter.setFont(T.font(9))
        painter.setPen(QPen(T.MUTED))
        painter.drawText(
            QRectF(left, self.height() - 22, right - left, 18),
            int(Qt.AlignCenter), spectrum.x_label,
        )
        painter.save()
        painter.translate(14, (top + bottom) / 2)
        painter.rotate(-90)
        painter.drawText(QRectF(-120, -14, 240, 18), int(Qt.AlignCenter), spectrum.y_label)
        painter.restore()

        if spectrum.kind == "bars":
            self._paint_bars(painter, spectrum, to_px, to_py, bottom)
        else:
            self._paint_line(painter, spectrum, to_px, to_py)

    def _placeholder(self) -> str:
        return tr("No sample - select a vessel on the bench.")

    def _paint_line(self, painter: QPainter, spectrum: Spectrum, to_px, to_py) -> None:
        polygon = QPolygonF([QPointF(to_px(x), to_py(y)) for x, y in zip(spectrum.x, spectrum.y)])
        colour = self._accent(spectrum.instrument)
        painter.setPen(QPen(colour, 1.8))
        painter.setBrush(Qt.NoBrush)
        painter.drawPolyline(polygon)

        painter.setFont(T.font(7))
        last_label_x = -999.0
        for peak in spectrum.peaks:
            x = to_px(peak.x)
            y = to_py(min(peak.y, spectrum.y_range[1]))
            if spectrum.instrument == "ftir":
                y = to_py(min(spectrum.y_range[1], peak.y))
            painter.setPen(QPen(colour, 1))
            painter.setBrush(colour)
            painter.drawEllipse(QPointF(x, y), 2.6, 2.6)
            if abs(x - last_label_x) > 54 and peak.label:
                painter.setPen(QPen(T.MUTED))
                painter.drawText(
                    QRectF(x - 40, y - 20, 80, 14), int(Qt.AlignCenter), display_formula(peak.label)
                )
                last_label_x = x

    def _paint_bars(self, painter: QPainter, spectrum: Spectrum, to_px, to_py, bottom: float) -> None:
        colour = self._accent(spectrum.instrument)
        painter.setPen(QPen(colour, 2))
        last_label_x = -999.0
        for peak in spectrum.peaks:
            x = to_px(peak.x)
            y = to_py(peak.y)
            painter.setPen(QPen(colour, 2.2))
            painter.drawLine(QPointF(x, bottom), QPointF(x, y))
            if abs(x - last_label_x) > 26:
                painter.setPen(QPen(T.FAINT))
                painter.setFont(T.font(7))
                painter.drawText(QRectF(x - 22, bottom + 6, 44, 12), int(Qt.AlignCenter), f"{peak.x:g}")
                last_label_x = x

    @staticmethod
    def _accent(instrument: str) -> QColor:
        return {
            "uvvis": QColor("#0EA5E9"),
            "ftir": QColor("#059669"),
            "nmr": QColor("#7C3AED"),
            "ms": QColor("#D97706"),
            "xrd": QColor("#DC2626"),
        }.get(instrument, T.ACCENT)

    @staticmethod
    def _format_tick(value: float, span: float) -> str:
        if abs(value) >= 1000:
            return f"{value:.0f}"
        if abs(span) >= 20:
            return f"{value:.1f}"
        return f"{value:.2f}"


class InstrumentsDialog(QDialog):
    def __init__(self, experiment, parent=None) -> None:
        super().__init__(parent)
        self.experiment = experiment
        self.setWindowTitle(tr("Analytical instruments"))
        self.resize(980, 620)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        self.header = QLabel(tr("No vessel selected"))
        self.header.setFont(T.font(11, True))
        layout.addWidget(self.header)

        body = QHBoxLayout()
        body.setSpacing(10)
        self.list = QListWidget()
        self.list.setMaximumWidth(150)
        for instrument_id, label in INSTRUMENTS:
            item = QListWidgetItem(tr(label))
            item.setData(Qt.UserRole, instrument_id)
            self.list.addItem(item)
        self.list.setCurrentRow(0)
        self.list.currentRowChanged.connect(self._refresh)
        body.addWidget(self.list)

        right = QVBoxLayout()
        right.setSpacing(6)
        self.plot = SpectrumPlot()
        right.addWidget(self.plot, 1)
        self.caption = QLabel("")
        self.caption.setWordWrap(True)
        self.caption.setStyleSheet(f"color: {T.MUTED.name()}; font-size: 11px;")
        right.addWidget(self.caption)

        buttons = QHBoxLayout()
        self.export_csv_button = QPushButton(tr("Export CSV"))
        self.export_png_button = QPushButton(tr("Export PNG"))
        self.refresh_button = QPushButton(tr("Refresh"))
        close_button = QPushButton(tr("Close"))
        buttons.addWidget(self.export_csv_button)
        buttons.addWidget(self.export_png_button)
        buttons.addStretch(1)
        buttons.addWidget(self.refresh_button)
        buttons.addWidget(close_button)
        right.addLayout(buttons)
        body.addLayout(right, 1)
        layout.addLayout(body, 1)

        self.export_csv_button.clicked.connect(self._export_csv)
        self.export_png_button.clicked.connect(self._export_png)
        self.refresh_button.clicked.connect(self._refresh)
        close_button.clicked.connect(self.accept)

        self._timer = QTimer(self)
        self._timer.setInterval(700)
        self._timer.timeout.connect(self._refresh)
        self._timer.start()
        self._refresh()

    # ------------------------------------------------------------------ state
    def instrument(self) -> str:
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item is not None else "uvvis"

    def _refresh(self) -> None:
        vessel = self.experiment.selected
        self.header.setText(sample_summary(vessel))
        if vessel is None:
            self.plot.set_spectrum(None)
            self.caption.setText(tr("Select a vessel on the bench, then reopen the instrument."))
            return
        spectrum = build(self.instrument(), vessel)
        self.plot.set_spectrum(spectrum)
        peaks = ", ".join(f"{peak.label} @ {peak.x:g}" for peak in spectrum.peaks[:4])
        self.caption.setText(tr(spectrum.caption) + (f"   {tr('Peaks:')} {peaks}" if peaks else ""))

    # ----------------------------------------------------------------- export
    def _export_csv(self) -> None:
        spectrum = self.plot.spectrum
        if spectrum is None or not spectrum.x:
            return
        name = f"{self.instrument()}_{self.experiment.selected.label.replace(' ', '_')}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Export spectrum", name, "CSV (*.csv)")
        if not path:
            return
        Path(path).write_text(spectrum.to_csv(), encoding="utf-8")
        self.caption.setText(f"{tr('Saved ')}{path}")

    def _export_png(self) -> None:
        name = f"{self.instrument()}_{self.experiment.selected.label.replace(' ', '_')}.png"
        path, _ = QFileDialog.getSaveFileName(self, "Export plot", name, "PNG (*.png)")
        if not path:
            return
        self.plot.grab().save(path)
        self.caption.setText(f"{tr('Saved ')}{path}")
