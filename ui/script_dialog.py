"""Script runner dialog: run a JSON experiment script and show the report."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from chemcore.script import load_script, report, run_script, script_passed

from . import theme as T
from .i18n import tr


class ScriptDialog(QDialog):
    def __init__(self, experiment, parent=None, script_path: Path | None = None) -> None:
        super().__init__(parent)
        self.experiment = experiment
        self.setWindowTitle(tr("Experiment script"))
        self.resize(720, 520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        self.header = QLabel(tr("Run a JSON experiment script"))
        self.header.setFont(T.font(11, True))
        layout.addWidget(self.header)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(T.mono(9))
        self.output.setStyleSheet(
            "background: #0F172A; color: #E2E8F0; border-radius: 6px; padding: 8px;"
        )
        layout.addWidget(self.output, 1)

        self.summary = QLabel("")
        self.summary.setStyleSheet(f"color: {T.MUTED.name()}; font-size: 11px;")
        layout.addWidget(self.summary)

        buttons = QHBoxLayout()
        open_button = QPushButton(tr("Open script..."))
        rerun_button = QPushButton(tr("Run again"))
        close_button = QPushButton(tr("Close"))
        buttons.addWidget(open_button)
        buttons.addWidget(rerun_button)
        buttons.addStretch(1)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

        open_button.clicked.connect(self._choose)
        rerun_button.clicked.connect(self._run_current)
        close_button.clicked.connect(self.accept)

        self._script: dict | None = None
        self._path: Path | None = None
        if script_path is not None:
            self.load(script_path)

    def load(self, path: Path) -> None:
        try:
            self._script = load_script(path)
        except Exception as error:  # noqa: BLE001 - surfaced to the user
            self.output.setPlainText(f"Could not load {path}:\n{error}")
            self.summary.setText(tr("Load failed"))
            return
        self._path = Path(path)
        self.header.setText(f"{self._script.get('name', path.name)}")
        description = self._script.get("description", "")
        self.summary.setText(description)
        self._run_current()

    def _choose(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("Open experiment script"), "examples", "JSON (*.json)")
        if path:
            self.load(Path(path))

    def _run_current(self) -> None:
        if self._script is None:
            return
        results = run_script(self.experiment, self._script)
        lines = [result.__str__() for result in results]
        passed = script_passed(results)
        summary = report(results).splitlines()[-1]
        lines.append("")
        lines.append(summary)
        lines.append(tr("PASSED" if passed else "FAILED"))
        self.output.setPlainText("\n".join(lines))
        self.output.verticalScrollBar().setValue(0)
        colour = T.GREEN if passed else T.RED
        self.summary.setStyleSheet(f"color: {colour.name()}; font-weight: 600;")
        self.summary.setText(summary)
