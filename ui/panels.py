"""Left library and right inspector panels."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QComboBox,
    QAbstractItemView,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QSlider,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from chemcore.catalog import (
    APPARATUS,
    APPARATUS_CATEGORIES,
    CATEGORIES,
    REAGENTS,
    reagent as reagent_definition,
    reagents_by_category,
)
from chemcore.elements import ELEMENTS
from chemcore.formula import display_formula, elements_in
from chemcore.species import SPECIES

from . import paint
from . import theme as T
from .i18n import apparatus_name, category_name, element_name, reagent_name, tr


def _reagent_icon(colour: QColor, kind: str) -> QIcon:
    pixmap = QPixmap(26, 30)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(QColor("#94A3B8"))
    painter.setBrush(QColor(255, 255, 255, 0))
    body = pixmap.rect().adjusted(5, 7, -5, -3)
    painter.drawRoundedRect(body, 3, 3)
    painter.setPen(QColor("#CBD5E1"))
    painter.drawLine(9, 3, 17, 3)
    if kind == "solution":
        inner = body.adjusted(1, body.height() // 2, -1, -1)
        painter.setPen(Qt.NoPen)
        painter.setBrush(colour)
        painter.drawRect(inner)
    elif kind == "solid":
        inner = body.adjusted(2, 6, -2, -3)
        painter.setPen(QColor(71, 85, 105, 100))
        painter.setBrush(colour)
        painter.drawRoundedRect(inner, 2, 2)
    elif kind == "liquid":
        puddle = body.adjusted(2, body.height() // 2, -2, -3)
        painter.setPen(Qt.NoPen)
        painter.setBrush(colour)
        painter.drawEllipse(puddle)
    elif kind == "gas":
        painter.setPen(Qt.NoPen)
        painter.setBrush(colour)
        painter.drawEllipse(body.adjusted(5, 6, -5, -7))
    painter.end()
    return QIcon(pixmap)


def _step_controls(spinbox: QDoubleSpinBox) -> QHBoxLayout:
    controls = QHBoxLayout()
    controls.setContentsMargins(0, 0, 0, 0)
    controls.setSpacing(2)
    for text, steps in (("−", -1), ("+", 1)):
        button = QToolButton()
        button.setObjectName("spinStepButton")
        button.setText(text)
        button.setFixedSize(25, 26)
        button.setAutoRepeat(True)
        button.setAutoRepeatDelay(350)
        button.setAutoRepeatInterval(90)
        button.setToolTip(f"{text} {spinbox.suffix().strip()}")
        button.clicked.connect(lambda _checked=False, delta=steps: spinbox.stepBy(delta))
        controls.addWidget(button)
    return controls


class LibraryPanel(QWidget):
    reagentRequested = Signal(str, float, float)   # reagent id, amount, molarity
    apparatusRequested = Signal(str, int, int)     # apparatus id, count, necks

    def __init__(self, experiment) -> None:
        super().__init__()
        self.experiment = experiment
        self.setMinimumWidth(280)
        self.setMaximumWidth(380)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        self.library_title = QLabel(tr("Library"))
        self.library_title.setFont(T.font(11, True))
        layout.addWidget(self.library_title)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_reagents(), "")
        self.tabs.addTab(self._build_apparatus(), "")
        layout.addWidget(self.tabs, 1)

    # --------------------------------------------------------------- reagents
    def _build_reagents(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Search reagents..."))
        self.search.textChanged.connect(self._filter_reagents)
        layout.addWidget(self.search)

        self.element_filter = QComboBox()
        self.element_filter.addItem(tr("All elements"), None)
        for element in ELEMENTS:
            self.element_filter.addItem(element_name(element.symbol, element.name), element.symbol)
        self.element_filter.currentIndexChanged.connect(self._filter_reagents)
        layout.addWidget(self.element_filter)

        self._category = "all"
        category_grid = QGridLayout()
        category_grid.setSpacing(4)
        self.category_buttons: dict[str, QPushButton] = {}
        for index, category in enumerate(CATEGORIES):
            button = QPushButton(category_name(category))
            button.setCheckable(True)
            button.setChecked(category == "all")
            button.setMinimumHeight(22)
            button.clicked.connect(lambda _checked=False, name=category: self._set_category(name))
            category_grid.addWidget(button, index // 4, index % 4)
            self.category_buttons[category] = button
        layout.addLayout(category_grid)

        self.category_count = QLabel("")
        self.category_count.setStyleSheet(f"color: {T.MUTED.name()}; font-size: 11px;")
        layout.addWidget(self.category_count)

        row = QVBoxLayout()
        row.setSpacing(4)
        self.amount = QDoubleSpinBox()
        self.amount.setRange(0.01, 500.0)
        self.amount.setDecimals(2)
        self.amount.setValue(10.0)
        self.amount.setSuffix(" mL")
        self.amount.setSingleStep(1.0)
        self.amount.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.molarity = QDoubleSpinBox()
        self.molarity.setRange(0.001, 20.0)
        self.molarity.setDecimals(3)
        self.molarity.setValue(1.0)
        self.molarity.setSuffix(" M")
        self.molarity.setSingleStep(0.1)
        self.molarity.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.amount_label = QLabel(tr("Amount"))
        self.conc_label = QLabel(tr("Conc"))
        for label, spinbox in ((self.amount_label, self.amount), (self.conc_label, self.molarity)):
            control_row = QHBoxLayout()
            control_row.setContentsMargins(0, 0, 0, 0)
            control_row.setSpacing(4)
            label.setMinimumWidth(38)
            control_row.addWidget(label)
            control_row.addWidget(spinbox, 1)
            control_row.addLayout(_step_controls(spinbox))
            row.addLayout(control_row)
        layout.addLayout(row)

        self.reagent_list = QListWidget()
        self.reagent_list.setIconSize(QSize(26, 30))
        self.reagent_list.setSpacing(1)
        self.reagent_list.itemDoubleClicked.connect(self._on_reagent)
        self.reagent_list.itemActivated.connect(self._on_reagent)
        self.reagent_list.currentItemChanged.connect(self._on_reagent_selected)
        self.reagent_list.setToolTip(tr("Double-click (or press Enter) to dispense into the selected vessel"))
        layout.addWidget(self.reagent_list, 1)

        self.reagent_hint = QLabel(
            tr("Double-click a reagent to dispense it. Gas doses are mL at 25 C; "
            "solids and liquid elements are weighed (1/5 of the entry).")
        )
        self.reagent_hint.setWordWrap(True)
        self.reagent_hint.setStyleSheet(f"color: {T.MUTED.name()}; font-size: 11px;")
        layout.addWidget(self.reagent_hint)

        self._populate_reagents()
        return page

    def _set_category(self, name: str) -> None:
        if name == self._category:
            self.category_buttons[name].setChecked(True)
            return
        self._category = name
        for key, button in self.category_buttons.items():
            button.setChecked(key == name)
        self._populate_reagents()

    def show_element(self, symbol: str) -> None:
        index = self.element_filter.findData(symbol)
        if index >= 0:
            self.element_filter.setCurrentIndex(index)

    def _populate_reagents(self) -> None:
        query = self.search.text().strip().lower()
        category = self._category
        element = self.element_filter.currentData() if hasattr(self, "element_filter") else None
        self.reagent_list.clear()
        shown = 0
        for reagent in reagents_by_category(category):
            localized_name = reagent_name(reagent.id, reagent.name)
            if query and query not in reagent.name.lower() and query not in localized_name.lower() and query not in reagent.formula.lower():
                continue
            if element is not None and element not in elements_in(reagent.formula):
                continue
            if reagent.kind == "solution":
                detail = f"{reagent.stock_molarity:g} M stock"
            elif reagent.kind == "gas":
                detail = "gas · mL at 25 C"
            elif reagent.kind == "liquid":
                detail = "liquid"
            else:
                detail = "solid"
            item = QListWidgetItem(
                _reagent_icon(
                    QColor(*reagent.color) if reagent.color else QColor("#F4F7FA"),
                    reagent.kind,
                ),
                f"{reagent_name(reagent.id, reagent.name)}\n{display_formula(reagent.formula)}  ·  {tr(detail)}",
            )
            item.setData(Qt.UserRole, reagent.id)
            item.setSizeHint(QSize(0, 40))
            self.reagent_list.addItem(item)
            shown += 1
        if hasattr(self, "category_count"):
            suffix = f" · {element}" if element else ""
            self.category_count.setText(
                tr("reagent count").format(count=shown, category=category_name(category), element=suffix)
            )

    def _filter_reagents(self) -> None:
        self._populate_reagents()

    def _on_reagent_selected(self, current, _previous) -> None:
        if current is None:
            return
        definition = reagent_definition(current.data(Qt.UserRole))
        if definition.kind == "solution" and definition.stock_molarity > 0:
            self.molarity.setValue(min(self.molarity.maximum(), definition.stock_molarity))

    def _on_reagent(self, item: QListWidgetItem) -> None:
        reagent_id = item.data(Qt.UserRole)
        definition = reagent_definition(reagent_id)
        if definition.kind in ("solution", "gas"):
            amount = self.amount.value()
        else:
            # solids and liquid elements are weighed; keep the learned /5 scale
            amount = max(0.05, self.amount.value() / 5.0)
        self.reagentRequested.emit(reagent_id, amount, self.molarity.value())

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            item = self.reagent_list.currentItem()
            if item is not None:
                self._on_reagent(item)
                return
        super().keyPressEvent(event)
    # ------------------------------------------------------------- apparatus
    def _build_apparatus(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.serial = 1
        self.necks = 3
        controls = QFrame()
        controls.setObjectName("card")
        controls_layout = QVBoxLayout(controls)
        controls_layout.setContentsMargins(8, 6, 8, 6)
        controls_layout.setSpacing(4)

        serial_row = QHBoxLayout()
        serial_row.setSpacing(4)
        self.spawn_label = QLabel(tr("Spawn qty"))
        serial_row.addWidget(self.spawn_label)
        self.serial_buttons: dict[int, QPushButton] = {}
        for count in (1, 2, 5, 10):
            button = QPushButton(f"{count}x")
            button.setCheckable(True)
            button.setChecked(count == 1)
            button.setMinimumHeight(22)
            button.clicked.connect(lambda _checked=False, value=count: self._set_serial(value))
            serial_row.addWidget(button)
            self.serial_buttons[count] = button
        serial_row.addStretch(1)
        controls_layout.addLayout(serial_row)

        neck_row = QHBoxLayout()
        neck_row.setSpacing(4)
        self.necks_title = QLabel(tr("Flask necks"))
        neck_row.addWidget(self.necks_title)
        self.necks_slider = QSlider(Qt.Horizontal)
        self.necks_slider.setRange(1, 10)
        self.necks_slider.setValue(3)
        self.necks_slider.valueChanged.connect(self._set_necks)
        neck_row.addWidget(self.necks_slider, 1)
        self.necks_label = QLabel("3")
        self.necks_label.setMinimumWidth(16)
        self.necks_label.setStyleSheet(f"color: {T.ACCENT.name()}; font-weight: 600;")
        neck_row.addWidget(self.necks_label)
        controls_layout.addLayout(neck_row)
        layout.addWidget(controls)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(4)
        self.apparatus_search = QLineEdit()
        self.apparatus_search.setPlaceholderText(tr("Search apparatus..."))
        self.apparatus_search.textChanged.connect(self._populate_apparatus)
        filter_row.addWidget(self.apparatus_search, 1)
        layout.addLayout(filter_row)

        self.apparatus_category = QComboBox()
        self.apparatus_category.addItem(tr("All categories"))
        for category in APPARATUS_CATEGORIES:
            self.apparatus_category.addItem(category_name(category))
        self.apparatus_category.currentIndexChanged.connect(self._populate_apparatus)
        layout.addWidget(self.apparatus_category)

        self.apparatus_count = QLabel("")
        self.apparatus_count.setStyleSheet(f"color: {T.MUTED.name()}; font-size: 11px;")
        layout.addWidget(self.apparatus_count)

        self.apparatus_list = QListWidget()
        self.apparatus_list.setIconSize(QSize(30, 34))
        self.apparatus_list.setSpacing(1)
        self.apparatus_list.itemDoubleClicked.connect(self._on_apparatus)
        self.apparatus_list.itemActivated.connect(self._on_apparatus)
        layout.addWidget(self.apparatus_list, 1)

        self.apparatus_hint = QLabel(tr("Double-click to place the apparatus in the middle of the bench."))
        self.apparatus_hint.setWordWrap(True)
        self.apparatus_hint.setStyleSheet(f"color: {T.MUTED.name()}; font-size: 11px;")
        layout.addWidget(self.apparatus_hint)

        self._populate_apparatus()
        return page

    def _populate_apparatus(self) -> None:
        query = self.apparatus_search.text().strip().lower()
        index = self.apparatus_category.currentIndex()
        category = None if index <= 0 else APPARATUS_CATEGORIES[index - 1]
        self.apparatus_list.clear()
        shown = 0
        for definition in APPARATUS:
            if category is not None and definition.category != category:
                continue
            localized_name = apparatus_name(definition.id, definition.name)
            if query and query not in definition.name.lower() and query not in localized_name.lower():
                continue
            volume = (
                f"{definition.max_volume_ml:g} mL"
                if definition.max_volume_ml
                else "no reservoir"
            )
            item = QListWidgetItem(
                paint.vessel_icon(definition.id, 30, 34, T.MUTED),
                f"{apparatus_name(definition.id, definition.name)}\n{category_name(definition.category)}  ·  {tr(volume)}",
            )
            item.setData(Qt.UserRole, definition.id)
            item.setSizeHint(QSize(0, 40))
            self.apparatus_list.addItem(item)
            shown += 1
        self.apparatus_count.setText(tr("apparatus count").format(count=shown))

    def _set_serial(self, value: int) -> None:
        self.serial = value
        for count, button in self.serial_buttons.items():
            button.setChecked(count == value)

    def _set_necks(self, value: int) -> None:
        self.necks = value
        self.necks_label.setText(str(value))

    def set_language(self) -> None:
        self.library_title.setText(tr("Library"))
        self.tabs.setTabText(0, f"{tr('Reagents')} ({len(REAGENTS)})")
        self.tabs.setTabText(1, f"{tr('Apparatus')} ({len(APPARATUS)})")
        self.search.setPlaceholderText(tr("Search reagents..."))
        self.element_filter.setItemText(0, tr("All elements"))
        for index, element in enumerate(ELEMENTS, start=1):
            self.element_filter.setItemText(index, element_name(element.symbol, element.name))
        for key, button in self.category_buttons.items():
            button.setText(category_name(key))
        self.amount_label.setText(tr("Amount"))
        self.conc_label.setText(tr("Conc"))
        self.reagent_list.setToolTip(tr("Double-click (or press Enter) to dispense into the selected vessel"))
        self.reagent_hint.setText(tr("Double-click a reagent to dispense it. Gas doses are mL at 25 C; "
                                      "solids and liquid elements are weighed (1/5 of the entry)."))
        self.spawn_label.setText(tr("Spawn qty"))
        self.necks_title.setText(tr("Flask necks"))
        self.apparatus_search.setPlaceholderText(tr("Search apparatus..."))
        self.apparatus_category.setItemText(0, tr("All categories"))
        for index, category in enumerate(APPARATUS_CATEGORIES, start=1):
            self.apparatus_category.setItemText(index, category_name(category))
        self.apparatus_hint.setText(tr("Double-click to place the apparatus in the middle of the bench."))
        self._populate_reagents()
        self._populate_apparatus()

    def _on_apparatus(self, item: QListWidgetItem) -> None:
        self.apparatusRequested.emit(item.data(Qt.UserRole), self.serial, self.necks)


class InspectorPanel(QWidget):
    sealRequested = Signal(str)
    unsealRequested = Signal(str)
    emptyRequested = Signal(str)
    removeRequested = Signal(str)
    grindRequested = Signal(str)
    tareRequested = Signal(str)

    def __init__(self, experiment) -> None:
        super().__init__()
        self.experiment = experiment
        self.setMinimumWidth(300)
        self.setMaximumWidth(400)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        header = QHBoxLayout()
        self.inspector_header = QLabel(tr("Inspector"))
        self.inspector_header.setFont(T.font(11, True))
        self.title = QLabel(tr("No selection"))
        self.title.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.title.setStyleSheet(f"color: {T.ACCENT.name()}; font-weight: 600;")
        header.addWidget(self.inspector_header)
        header.addWidget(self.title, 1)
        layout.addLayout(header)

        self.metrics = QFrame()
        self.metrics.setObjectName("card")
        grid = QFormLayout(self.metrics)
        grid.setContentsMargins(10, 8, 10, 8)
        grid.setVerticalSpacing(4)
        self.values: dict[str, QLabel] = {}
        self.metric_captions: dict[str, QLabel] = {}
        for key, label in (
            ("temperature", "Temperature"),
            ("ph", "pH"),
            ("volume", "Liquid volume"),
            ("pressure", "Pressure"),
            ("mass", "Contents mass"),
            ("solids", "Dissolved solids"),
        ):
            value = QLabel("-")
            value.setFont(T.mono(9, True))
            value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.values[key] = value
            caption = QLabel(tr(label))
            caption.setStyleSheet(f"color: {T.MUTED.name()};")
            self.metric_captions[key] = caption
            grid.addRow(caption, value)
        layout.addWidget(self.metrics)

        self.composition_title = QLabel(tr("Composition"))
        self.composition_title.setFont(T.font(9, True))
        self.composition_title.setStyleSheet(f"color: {T.MUTED.name()};")
        layout.addWidget(self.composition_title)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([tr("Species"), tr("mmol"), tr("mol/L")])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setMaximumHeight(190)
        layout.addWidget(self.table)

        self.notes = QLabel("")
        self.notes.setWordWrap(True)
        self.notes.setStyleSheet(
            f"color: {T.MUTED.name()}; background: {T.AMBER_LIGHT.name()}; "
            "border: 1px solid #FDE68A; border-radius: 5px; padding: 5px; font-size: 11px;"
        )
        self.notes.setVisible(False)
        layout.addWidget(self.notes)

        buttons = QHBoxLayout()
        self.seal_button = QPushButton(tr("Seal"))
        self.empty_button = QPushButton(tr("Empty"))
        self.remove_button = QPushButton(tr("Remove"))
        for button in (self.seal_button, self.empty_button, self.remove_button):
            button.setMinimumHeight(26)
            buttons.addWidget(button)
        layout.addLayout(buttons)

        self.grind_button = QPushButton(tr("Grind solids"))
        self.grind_button.setMinimumHeight(26)
        layout.addWidget(self.grind_button)

        self.seal_button.clicked.connect(self._toggle_seal)
        self.empty_button.clicked.connect(lambda: self._emit(self.emptyRequested))
        self.remove_button.clicked.connect(lambda: self._emit(self.removeRequested))
        self.grind_button.clicked.connect(lambda: self._emit(self.grindRequested))

        self.log_title = QLabel(tr("Experiment history"))
        self.log_title.setFont(T.font(9, True))
        self.log_title.setStyleSheet(f"color: {T.MUTED.name()};")
        layout.addWidget(self.log_title)
        self.log = QListWidget()
        self.log.setMaximumHeight(140)
        self.log.setStyleSheet("font-size: 11px;")
        layout.addWidget(self.log, 1)

        self.refresh()

    # ------------------------------------------------------------------ data
    def _selected(self):
        return self.experiment.selected

    def set_language(self) -> None:
        self.inspector_header.setText(tr("Inspector"))
        self.metric_captions["temperature"].setText(tr("Temperature"))
        self.metric_captions["ph"].setText("pH")
        self.metric_captions["volume"].setText(tr("Liquid volume"))
        self.metric_captions["pressure"].setText(tr("Pressure"))
        self.metric_captions["mass"].setText(tr("Contents mass"))
        self.metric_captions["solids"].setText(tr("Dissolved solids"))
        self.composition_title.setText(tr("Composition"))
        self.table.setHorizontalHeaderLabels([tr("Species"), tr("mmol"), tr("mol/L")])
        self.seal_button.setText(tr("Unseal" if self._selected() and self._selected().sealed else "Seal"))
        self.empty_button.setText(tr("Empty"))
        self.remove_button.setText(tr("Remove"))
        self.grind_button.setText(tr("Grind solids"))
        self.log_title.setText(tr("Experiment history"))
        self.refresh()

    def _emit(self, signal) -> None:
        vessel = self._selected()
        if vessel is not None:
            signal.emit(vessel.id)

    def _toggle_seal(self) -> None:
        vessel = self._selected()
        if vessel is None:
            return
        if vessel.sealed:
            self.unsealRequested.emit(vessel.id)
        else:
            self.sealRequested.emit(vessel.id)

    def refresh(self) -> None:
        vessel = self._selected()
        if vessel is None or vessel.state is None:
            self.title.setText(tr("No selection"))
            for label in self.values.values():
                label.setText("-")
            self.table.setRowCount(0)
            self.notes.setVisible(False)
            self._refresh_log()
            return

        state = vessel.state
        self.title.setText(vessel.label)
        self.values["temperature"].setText(f"{state.temp_c:.1f} C")
        self.values["ph"].setText(state.ph_label)
        self.values["volume"].setText(
            f"{state.volume_ml:.1f} / {vessel.max_volume_ml:g} mL"
            if vessel.holds_liquid else tr("n/a")
        )
        self.values["pressure"].setText(f"{state.pressure_kpa:.0f} kPa")
        self.values["mass"].setText(f"{state.mass_g:.2f} g")
        self.values["solids"].setText(f"{state.solid_mass_g:.2f} g")

        colour = T.RED if state.overpressure else T.TEXT
        self.values["pressure"].setStyleSheet(f"color: {colour.name()};")
        ph_colour = T.RED if state.ph < 3 else (T.VIOLET if state.ph > 11 else T.TEXT)
        self.values["ph"].setStyleSheet(
            f"color: {ph_colour.name()};" if state.has_liquid else f"color: {T.FAINT.name()};"
        )

        self.seal_button.setText(tr("Unseal" if vessel.sealed else "Seal"))
        self.seal_button.setEnabled(vessel.holds_liquid)
        self.empty_button.setEnabled(bool(vessel.contents))
        self.grind_button.setEnabled(state.solid_mass_g > 0)

        self._fill_table(vessel, state)
        show_notes = bool(state.notes) and state.has_liquid
        self.notes.setText(tr("Model notes: ") + "; ".join(tr(note) for note in state.notes))
        self.notes.setVisible(show_notes)
        self._refresh_log()

    def _fill_table(self, vessel, state) -> None:
        rows = sorted(
            (
                (species_id, mol)
                for species_id, mol in vessel.contents.items()
                if mol > 1e-9
                and species_id != "h2o"
                and SPECIES[species_id].phase.value != "g"
            ),
            key=lambda pair: pair[1],
            reverse=True,
        )[:12]
        self.table.setRowCount(len(rows))
        litre = max(1e-9, vessel.volume_ml / 1000.0)
        for row, (species_id, mol) in enumerate(rows):
            species = SPECIES[species_id]
            formula_item = QTableWidgetItem(display_formula(species.formula, species.charge))
            formula_item.setForeground(QColor("#334155"))
            self.table.setItem(row, 0, formula_item)
            mmol_item = QTableWidgetItem(f"{mol * 1000:.3f}")
            mmol_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(row, 1, mmol_item)
            concentration = mol / litre if species.phase.value != "s" else 0.0
            c_item = QTableWidgetItem(f"{concentration:.4f}")
            c_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(row, 2, c_item)

    def _refresh_log(self) -> None:
        self.log.clear()
        for entry in self.experiment.log[-14:][::-1]:
            self.log.addItem(f"[{entry.time_s:6.1f}s] {entry.text}")
