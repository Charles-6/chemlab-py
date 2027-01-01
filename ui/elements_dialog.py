"""Read-only dialog: all stable elements, their isotopes and natural abundances."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from chemcore.elements import ELEMENTS, STABLE_ELEMENTS

from .i18n import element_name, tr

HEADERS = (
    "Z", "Symbol", "Name", "Atomic mass", "Category", "Phase",
    "Stable isotopes", "Natural isotopes (NIST, %)",
)


def _stable_text(element) -> str:
    return ", ".join(str(mass) for mass in element.stable_isotopes) or "—"


def _natural_text(element) -> str:
    if not element.natural_isotopes:
        return "—"
    return ", ".join(f"{mass} ({abundance * 100:.4g}%)" for mass, abundance in element.natural_isotopes)


class ElementsDialog(QDialog):
    def __init__(self, on_filter=None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Elements & stable isotopes"))
        self.resize(1120, 680)
        self._on_filter = on_filter
        self._elements = list(ELEMENTS)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        search_row = QHBoxLayout()
        search_row.addWidget(QLabel(tr("Search")))
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("element name, symbol or category..."))
        self.search.textChanged.connect(self._apply_filter)
        search_row.addWidget(self.search, 1)
        layout.addLayout(search_row)

        nuclides = sum(len(e.stable_isotopes) for e in ELEMENTS)
        self.summary = QLabel(
            f"{len(STABLE_ELEMENTS)} elements with stable isotopes · {nuclides} stable nuclides "
            "· Bi added as a primordial, very long-lived extra"
        )
        self.summary.setStyleSheet("color: #64748B; font-size: 11px;")
        layout.addWidget(self.summary)

        self.table = QTableWidget(len(self._elements), len(HEADERS))
        self.table.setHorizontalHeaderLabels([tr(header) for header in HEADERS])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(len(HEADERS) - 1, QHeaderView.Stretch)
        for row, element in enumerate(self._elements):
            values = (
                str(element.z),
                element.symbol,
                element_name(element.symbol, element.name),
                f"{element.atomic_mass:.4f}",
                tr(element.category),
                tr(element.phase),
                _stable_text(element),
                _natural_text(element),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (0, 3):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(row, column, item)
        self.table.itemSelectionChanged.connect(self._update_details)
        layout.addWidget(self.table, 1)

        self.details = QLabel(tr("Select an element to see its isotopes and natural abundances."))
        self.details.setWordWrap(True)
        self.details.setStyleSheet("color: #334155;")
        self.details.setMinimumHeight(36)
        layout.addWidget(self.details)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.show_button = QPushButton(tr("Show related reagents in library"))
        self.show_button.setEnabled(False)
        self.show_button.clicked.connect(self._show_related)
        buttons.addWidget(self.show_button)
        close_button = QPushButton(tr("Close"))
        close_button.clicked.connect(self.accept)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

    def selected_symbol(self) -> str | None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not rows:
            return None
        return self._elements[rows[0].row()].symbol

    def _update_details(self) -> None:
        symbol = self.selected_symbol()
        self.show_button.setEnabled(symbol is not None)
        if symbol is None:
            self.details.setText(tr("Select an element to see its isotopes and natural abundances."))
            return
        element = next(e for e in self._elements if e.symbol == symbol)
        parts = [
            f"<b>{element_name(element.symbol, element.name)} ({element.symbol}, Z={element.z})</b> — {tr(element.category)}, "
            f"{tr(element.phase)} at 25 °C, atomic mass {element.atomic_mass}.",
            f"{tr('Stable isotopes')}: {_stable_text(element)}.",
            f"{tr('Natural isotopes')}: {_natural_text(element)}.",
        ]
        if element.note:
            parts.append(element.note)
        self.details.setText(" ".join(parts))

    def _apply_filter(self, text: str) -> None:
        query = text.strip().lower()
        for row, element in enumerate(self._elements):
            match = (
                not query
                or query in element.name.lower()
                or query in element_name(element.symbol, element.name).lower()
                or query in element.symbol.lower()
                or query in element.category.lower()
                or query in tr(element.category).lower()
            )
            self.table.setRowHidden(row, not match)

    def _show_related(self) -> None:
        symbol = self.selected_symbol()
        if symbol is not None and self._on_filter is not None:
            self._on_filter(symbol)
        self.accept()
