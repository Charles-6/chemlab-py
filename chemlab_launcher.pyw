"""Windowed launcher for ChemLab Studio.

Double-clicking this file (or the desktop shortcut that points at it with
``pythonw.exe``) starts the application without a console window.  stdout and
stderr are redirected to ``~/.chemlab/launcher.log`` so a failure during startup
is still diagnosable, and a message box is shown if the app cannot start.
"""

from __future__ import annotations

import os
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG = Path.home() / ".chemlab_v6" / "launcher.log"


def _open_log():
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        handle = open(LOG, "a", encoding="utf-8", buffering=1)
    except OSError:
        return None
    return handle


def _show_error(message: str) -> None:
    """Best-effort error dialog; never raises."""
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox

        app = QApplication.instance() or QApplication([])
        QMessageBox.critical(None, "ChemLab Studio", message)
        del app
    except Exception:  # pragma: no cover - the dialog is a last resort
        pass


def main() -> int:
    os.chdir(ROOT)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    log = _open_log()
    if log is not None:
        sys.stdout = log
        sys.stderr = log
        print(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} launching from {ROOT} ===")

    try:
        from main import main as run_app

        code = run_app([])
    except SystemExit:
        code = 0
    except BaseException:
        traceback.print_exc()
        _show_error(
            "ChemLab Studio 启动失败。\n\n"
            + traceback.format_exc(limit=4)
            + f"\n\n日志文件：{LOG}"
        )
        code = 1
    finally:
        if log is not None:
            try:
                log.flush()
                log.close()
            except OSError:
                pass
            sys.stdout = None
            sys.stderr = None
    return int(code or 0)


if __name__ == "__main__":
    sys.exit(main())
