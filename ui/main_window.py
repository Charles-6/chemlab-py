"""Main window: three-panel laboratory editor and simulation clock."""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QMenu,
    QSizePolicy,
    QSplitter,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from chemcore.experiment import DEFAULT_SAVE, Experiment

from . import theme as T
from .elements_dialog import ElementsDialog
from .instruments import InstrumentsDialog
from .items import RubberBandItem
from .i18n import language, set_language, tr
from .panels import InspectorPanel, LibraryPanel
from .paint import PaintContext
from .script_dialog import ScriptDialog
from .workbench import MiniMap, WorkbenchScene, WorkbenchView

STYLE = f"""
QMainWindow {{ background: {T.BG.name()}; }}
QWidget {{ font-family: "Segoe UI"; font-size: 12px; color: {T.TEXT.name()}; }}
QToolBar {{ background: white; border: none; border-bottom: 1px solid {T.BORDER.name()};
            spacing: 4px; padding: 5px 8px; }}
QToolButton {{ padding: 5px 9px; border-radius: 6px; color: #334155; }}
QToolButton:hover {{ background: #EFF6FF; }}
QToolButton:pressed {{ background: #DBEAFE; }}
QToolButton:disabled {{ color: #CBD5E1; }}
QToolButton#spinStepButton {{ padding: 0px; min-width: 25px; min-height: 26px;
                              background: white; border: 1px solid {T.BORDER.name()}; }}
QToolButton#spinStepButton:hover {{ background: #EFF6FF; border-color: {T.BORDER_STRONG.name()}; }}
QFrame#card {{ background: white; border: 1px solid {T.BORDER.name()}; border-radius: 8px; }}
QListWidget {{ background: white; border: 1px solid #E2E8F0; border-radius: 8px; padding: 3px; }}
QListWidget::item {{ padding: 4px 6px; border-radius: 5px; }}
QListWidget::item:selected {{ background: {T.ACCENT_LIGHT.name()}; color: {T.TEXT.name()}; }}
QListWidget::item:hover {{ background: #F1F5F9; }}
QTableWidget {{ background: white; border: 1px solid #E2E8F0; border-radius: 8px;
                gridline-color: #F1F5F9; }}
QHeaderView::section {{ background: #F8FAFC; border: none; border-bottom: 1px solid #E2E8F0;
                        padding: 4px; font-size: 11px; color: {T.MUTED.name()}; }}
QPushButton {{ background: white; border: 1px solid {T.BORDER.name()}; border-radius: 6px;
               padding: 4px 8px; }}
QPushButton:hover {{ background: #F8FAFC; border-color: {T.BORDER_STRONG.name()}; }}
QPushButton:checked {{ background: #E0F2FE; border-color: #7DD3FC; color: #0369A1;
                        font-weight: 600; }}
QPushButton:disabled {{ color: #CBD5E1; }}
QLineEdit, QComboBox, QDoubleSpinBox {{ background: white; border: 1px solid {T.BORDER.name()};
    border-radius: 6px; padding: 3px 6px; }}
QTabWidget::pane {{ border: 1px solid {T.BORDER.name()}; border-radius: 8px; background: white; }}
QTabBar::tab {{ padding: 6px 14px; background: #F1F5F9; border: 1px solid {T.BORDER.name()};
                border-bottom: none; border-top-left-radius: 6px; border-top-right-radius: 6px;
                margin-right: 2px; color: {T.MUTED.name()}; }}
QTabBar::tab:selected {{ background: white; color: {T.ACCENT.name()}; font-weight: 600; }}
QSplitter::handle {{ background: {T.BG.name()}; width: 6px; }}
QStatusBar {{ background: white; border-top: 1px solid {T.BORDER.name()}; color: {T.MUTED.name()}; }}
QLabel#sectionTitle {{ color: {T.MUTED.name()}; font-weight: 600; }}
"""


class MainWindow(QMainWindow):
    def __init__(self, experiment: Experiment | None = None) -> None:
        super().__init__()
        self.language_settings = QSettings("ChemLab", "ChemLab")
        set_language(str(self.language_settings.value("language", "en")))
        self.setWindowTitle(tr("ChemLab v7 - Python reconstruction"))
        self.resize(1500, 950)
        self.setStyleSheet(STYLE)

        self.experiment = experiment or Experiment.demo()
        self.ctx = PaintContext(self.experiment, 0.0)
        self.running = False
        self._last_tick = time.perf_counter()
        self._last_event = 0
        self._unsubscribe = None

        self.scene = WorkbenchScene(self.experiment, self.ctx)
        self.view = WorkbenchView(self.scene)
        self.library = LibraryPanel(self.experiment)
        self.inspector = InspectorPanel(self.experiment)
        self.minimap = MiniMap(self.view)

        self._build_toolbar()
        self._build_layout()
        self._wire()
        self._bind_experiment()

        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self._tick)
        self.timer.start()

        self._refresh_all()
        self.view.fit_contents()

    # ------------------------------------------------------------------ chrome
    def _build_toolbar(self) -> None:
        bar = QToolBar("Main")
        bar.setIconSize(QSize(16, 16))
        bar.setMovable(False)
        self.addToolBar(bar)

        self.actions: dict[str, QAction] = {}
        self.action_tips: dict[str, str] = {}

        def action(text: str, slot, shortcut: str | None = None, tip: str = "") -> QAction:
            act = QAction(tr(text), self)
            act.triggered.connect(slot)
            if shortcut:
                act.setShortcut(QKeySequence(shortcut))
            if tip:
                act.setToolTip(tr(tip))
            bar.addAction(act)
            self.actions[text] = act
            self.action_tips[text] = tip
            return act

        action("New", self._new_experiment, "Ctrl+N", "Empty bench")
        action("Demo", self._demo_experiment, "Ctrl+D", "Load the demo bench")
        self.language_button = QToolButton()
        self.language_button.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.language_button.setFixedWidth(42)
        self.language_button.setText("EN" if language() == "zh" else "中文")
        self.language_button.setToolTip(tr("Switch language"))
        self.language_button.clicked.connect(self._toggle_language)
        bar.addWidget(self.language_button)
        bar.addSeparator()
        action("Open", self._open, "Ctrl+O")
        action("Save", self._save, "Ctrl+S")
        bar.addSeparator()
        self.undo_action = action("Undo", self._undo, "Ctrl+Z")
        self.redo_action = action("Redo", self._redo, "Ctrl+Y")
        bar.addSeparator()
        self.run_action = action("Run", self._toggle_run, "Ctrl+R", "Start/stop the simulation")
        action("Step", self._step_once, "Ctrl+T", "Advance 0.2 s")
        bar.addSeparator()
        action("Fit", self._fit_scene, "Ctrl+0", "Fit the whole lab")
        action("Focus", self._fit_contents, "Ctrl+Shift+0", "Fit the apparatus only")
        action("100%", self._reset_zoom)
        action("Grid", self._toggle_grid, "Ctrl+G")
        action("Ports", self._toggle_ports, "Ctrl+P")
        action("Lab", self._toggle_environment, "Ctrl+Shift+L", "Show/hide the lab fixtures")
        self.atmosphere_button = QToolButton()
        self.atmosphere_button.setText(tr("Atmosphere"))
        self.atmosphere_button.setPopupMode(QToolButton.InstantPopup)
        self.atmosphere_menu = QMenu(self.atmosphere_button)
        self.atmosphere_actions: dict[str, QAction] = {}
        for atmosphere, label in (
            ("air", "Air"), ("nitrogen", "Nitrogen atmosphere"),
            ("argon", "Argon atmosphere"), ("helium", "Helium atmosphere"),
            ("neon", "Neon atmosphere"),
        ):
            atmosphere_action = QAction(tr(label), self, checkable=True)
            atmosphere_action.triggered.connect(
                lambda _checked=False, selected=atmosphere: self.experiment.set_atmosphere(selected)
            )
            self.atmosphere_actions[atmosphere] = atmosphere_action
            self.atmosphere_menu.addAction(atmosphere_action)
        self.atmosphere_button.setMenu(self.atmosphere_menu)
        bar.addWidget(self.atmosphere_button)
        action("Library", self._toggle_library, "Ctrl+L")
        bar.addSeparator()
        action("Elements", self._open_elements, "Ctrl+Shift+E", "Stable elements and isotope data")
        action("Instruments", self._open_instruments, "Ctrl+I", "Open the analytical instruments")
        action("Script", self._open_script, "Ctrl+E", "Run a JSON experiment script")
        action("Screenshot", self._screenshot, "F12")

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        bar.addWidget(spacer)

        self.run_state = QLabel(tr("PAUSED"))
        self.run_state.setStyleSheet(
            f"color: {T.MUTED.name()}; font-weight: 600; padding: 0 8px;"
        )
        bar.addWidget(self.run_state)

    def _build_layout(self) -> None:
        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self.library)

        centre = QWidget()
        grid = QGridLayout(centre)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.addWidget(self.view, 0, 0)

        overlay = QWidget()
        overlay.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        overlay.setStyleSheet("background: transparent;")
        overlay_layout = QVBoxLayout(overlay)
        overlay_layout.setContentsMargins(0, 12, 12, 12)

        top_row = QHBoxLayout()
        top_row.addStretch(1)
        top_row.addWidget(self.minimap, 0, Qt.AlignTop)
        overlay_layout.addLayout(top_row)
        overlay_layout.addStretch(1)

        self.zoom_label = QLabel("100%")
        self.zoom_label.setStyleSheet(
            f"background: rgba(255,255,255,220); border: 1px solid {T.BORDER.name()};"
            "border-radius: 6px; padding: 3px 8px; color: #475569;"
        )
        bottom_row = QHBoxLayout()
        bottom_row.addStretch(1)
        bottom_row.addWidget(self.zoom_label, 0, Qt.AlignBottom)
        overlay_layout.addLayout(bottom_row)
        overlay.setAttribute(Qt.WA_NoSystemBackground, True)
        grid.addWidget(overlay, 0, 0, Qt.AlignRight | Qt.AlignBottom)

        splitter.addWidget(centre)
        splitter.addWidget(self.inspector)
        splitter.setSizes([320, 900, 340])
        splitter.setStretchFactor(1, 1)
        self.setCentralWidget(splitter)

        self.status = self.statusBar()
        self.status.showMessage(self.experiment.status)

    def _wire(self) -> None:
        self.library.reagentRequested.connect(self._on_reagent)
        self.library.apparatusRequested.connect(self._on_apparatus)
        self.inspector.sealRequested.connect(self.experiment.seal)
        self.inspector.unsealRequested.connect(self.experiment.unseal)
        self.inspector.emptyRequested.connect(self.experiment.empty)
        self.inspector.removeRequested.connect(self.experiment.remove_vessel)
        self.inspector.grindRequested.connect(self.experiment.grind)
        self.view.zoomChanged.connect(self._on_zoom)

    def _bind_experiment(self) -> None:
        if self._unsubscribe is not None:
            self._unsubscribe()
        self._unsubscribe = self.experiment.subscribe(self._on_experiment_changed)

    # ------------------------------------------------------------------ state
    def _on_experiment_changed(self) -> None:
        self.scene.sync()
        self.scene.experiment = self.experiment
        self.inspector.experiment = self.experiment
        self.inspector.refresh()
        self._consume_events()
        self.status.showMessage(self.experiment.status, 6000)
        self.undo_action.setEnabled(self.experiment.can_undo)
        self.redo_action.setEnabled(self.experiment.can_redo)
        for atmosphere, atmosphere_action in self.atmosphere_actions.items():
            atmosphere_action.setChecked(atmosphere == self.experiment.settings.atmosphere)

    def _consume_events(self) -> None:
        for event in self.experiment.events:
            if event.id <= self._last_event:
                continue
            self._last_event = event.id
            if event.kind == "transfer":
                self.scene.play_transfer(
                    event.payload.get("source_id", ""), event.payload.get("target_id", "")
                )
            elif event.kind == "dispense":
                self.scene.play_dispense(event.payload.get("vessel_id", ""))

    def _refresh_all(self) -> None:
        self.scene.sync()
        self.inspector.refresh()
        self.status.showMessage(self.experiment.status, 6000)
        self.undo_action.setEnabled(self.experiment.can_undo)
        self.redo_action.setEnabled(self.experiment.can_redo)

    def _replace_experiment(self, experiment: Experiment) -> None:
        self.experiment = experiment
        self.ctx.experiment = experiment
        self.scene.clear_effects()
        self._last_event = 0
        for item in list(self.scene.vessel_items.values()):
            self.scene.removeItem(item)
            self.scene._retired_items.append(item)
        for item in list(self.scene.connection_items.values()):
            self.scene.removeItem(item)
            self.scene._retired_items.append(item)
        self.scene.vessel_items.clear()
        self.scene.connection_items.clear()
        self.scene.removeItem(self.scene.rubber)
        self.scene.rubber = RubberBandItem()
        self.scene.addItem(self.scene.rubber)
        self.scene.experiment = experiment
        self.scene.pending_port = None
        self.library.experiment = experiment
        self.inspector.experiment = experiment
        self._bind_experiment()
        self.scene.sync()
        self.inspector.refresh()
        self.view.fit_contents()
        self._refresh_all()

    def _toggle_language(self) -> None:
        next_language = "en" if language() == "zh" else "zh"
        set_language(next_language)
        self.language_settings.setValue("language", next_language)
        self._retranslate()

    def _retranslate(self) -> None:
        self.setWindowTitle(tr("ChemLab v7 - Python reconstruction"))
        self.language_button.setText("EN" if language() == "zh" else "中文")
        self.language_button.setToolTip(tr("Switch language"))
        self.atmosphere_button.setText(tr("Atmosphere"))
        for atmosphere, label in (
            ("air", "Air"), ("nitrogen", "Nitrogen atmosphere"),
            ("argon", "Argon atmosphere"), ("helium", "Helium atmosphere"),
            ("neon", "Neon atmosphere"),
        ):
            self.atmosphere_actions[atmosphere].setText(tr(label))
        for key, act in self.actions.items():
            act.setText(tr("Pause" if key == "Run" and self.running else key))
            if self.action_tips[key]:
                act.setToolTip(tr(self.action_tips[key]))
        self.run_state.setText(tr("RUNNING" if self.running else "PAUSED"))
        self.library.set_language()
        self.inspector.set_language()

    # ----------------------------------------------------------------- actions
    def _new_experiment(self) -> None:
        self._replace_experiment(Experiment())

    def _demo_experiment(self) -> None:
        self._replace_experiment(Experiment.demo())

    def _open(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("Open experiment"), str(DEFAULT_SAVE.parent), "JSON (*.json)")
        if not path:
            return
        try:
            self._replace_experiment(Experiment.load(path))
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, tr("Could not open"), str(error))

    def _save(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("Save experiment"), str(DEFAULT_SAVE), "JSON (*.json)")
        if not path:
            return
        try:
            self.experiment.save(path)
        except OSError as error:
            QMessageBox.warning(self, tr("Could not save"), str(error))
        self.status.showMessage(f"{tr('Saved ')}{Path(path).name}", 6000)

    def _undo(self) -> None:
        self.experiment.undo()

    def _redo(self) -> None:
        self.experiment.redo()

    def _toggle_run(self) -> None:
        self.running = not self.running
        self.run_action.setText(tr("Pause" if self.running else "Run"))
        self.run_state.setText(tr("RUNNING" if self.running else "PAUSED"))
        self.run_state.setStyleSheet(
            f"color: {T.GREEN.name() if self.running else T.MUTED.name()}; font-weight: 600; padding: 0 8px;"
        )
        self._last_tick = time.perf_counter()

    def _step_once(self) -> None:
        self.experiment.step(0.2)
        self.scene.refresh_states()
        self.inspector.refresh()

    def _fit_scene(self) -> None:
        self.view.fit_scene()

    def _fit_contents(self) -> None:
        self.view.fit_contents()

    def _reset_zoom(self) -> None:
        self.view.reset_zoom()

    def _toggle_grid(self) -> None:
        self.experiment.settings.show_grid = not self.experiment.settings.show_grid
        self.scene.update()
        self.status.showMessage(tr(f"Grid {'on' if self.experiment.settings.show_grid else 'off'}"), 3000)

    def _toggle_ports(self) -> None:
        self.experiment.settings.show_ports = not self.experiment.settings.show_ports
        self.ctx.show_ports = self.experiment.settings.show_ports
        self.scene.refresh_states()
        self.status.showMessage(
            tr(f"Port markers {'on' if self.experiment.settings.show_ports else 'off'}"), 3000
        )

    def _screenshot(self) -> None:
        stamp = time.strftime("%Y%m%d_%H%M%S")
        path = Path.cwd() / f"chemlab_{stamp}.png"
        self.grab().save(str(path))
        self.status.showMessage(f"{tr('Screenshot')}：{path.name}", 6000)

    def _toggle_library(self) -> None:
        visible = not self.library.isVisible()
        self.library.setVisible(visible)
        self.status.showMessage(tr(f"Library {'shown' if visible else 'hidden'}"), 3000)

    def _toggle_environment(self) -> None:
        settings = self.experiment.settings
        settings.show_environment = not settings.show_environment
        self.scene.update()
        self.status.showMessage(
            tr(f"Lab environment {'shown' if settings.show_environment else 'hidden'}"), 3000
        )
    def _open_elements(self) -> None:
        dialog = ElementsDialog(self._filter_library_element, self)
        dialog.exec()

    def _filter_library_element(self, symbol: str) -> None:
        self.library.setVisible(True)
        self.library.tabs.setCurrentIndex(0)
        self.library.show_element(symbol)

    def _open_instruments(self) -> None:
        dialog = InstrumentsDialog(self.experiment, self)
        dialog.exec()

    def _open_script(self) -> None:
        dialog = ScriptDialog(self.experiment, self)
        dialog.exec()

    # ------------------------------------------------------------- library IO
    def _on_reagent(self, reagent_id: str, amount: float, molarity: float) -> None:
        vessel = self.experiment.selected
        if vessel is None:
            self.experiment.say(tr("Select a vessel first, then dispense a reagent."))
            self.status.showMessage(self.experiment.status, 5000)
            return
        self.experiment.add_reagent(vessel.id, reagent_id, amount, molarity)

    def _on_apparatus(self, type_id: str, count: int = 1, necks: int = 3) -> None:
        centre = self.view.mapToScene(self.view.viewport().rect().center())
        self.experiment.spawn_apparatus(
            type_id, centre.x() - 40, centre.y() - 40, count, necks=necks
        )

    def _on_zoom(self, value: float) -> None:
        self.zoom_label.setText(f"{value * 100:.0f}%")

    # ------------------------------------------------------------------- tick
    def _tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.08, max(0.001, now - self._last_tick))
        self._last_tick = now

        self._consume_events()
        self.scene.advance_effects(dt)

        if not self.running:
            # let the liquid settle even while the simulation is paused
            for vessel in self.experiment.vessels:
                if vessel.agitation > 0.0:
                    vessel.agitation = max(0.0, vessel.agitation - dt * 1.8)
                    item = self.scene.vessel_items.get(vessel.id)
                    if item is not None:
                        item.update()
            return

        self.experiment.step(dt)
        self.ctx.time_s = self.experiment.time_s
        self.scene.refresh_states()
        if int(self.experiment.time_s * 4) % 2 == 0:
            self.inspector.refresh()
        self.minimap.update()

    # ---------------------------------------------------------------- closing
    def closeEvent(self, event) -> None:
        if self._unsubscribe is not None:
            self._unsubscribe()
        super().closeEvent(event)
