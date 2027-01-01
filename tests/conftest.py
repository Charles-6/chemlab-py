"""Shared test setup: force SDL/Qt offscreen before the GUI toolkits load."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# ---------------------------------------------------------------------------
# Qt's offscreen platform can access-violate while the interpreter tears down
# after a Qt-heavy test session.  pytest_unconfigure runs after the terminal
# summary; flush the terminal writer before exiting with the session status.
# ---------------------------------------------------------------------------
import os  # noqa: E402
import sys  # noqa: E402

_SESSION_STATUS = 0


def pytest_sessionfinish(session, exitstatus):
    global _SESSION_STATUS
    _SESSION_STATUS = int(exitstatus)


def pytest_unconfigure(config):
    reporter = config.pluginmanager.getplugin("terminalreporter")
    if reporter is not None:
        try:
            reporter._tw.flush()
        except Exception:
            pass
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(_SESSION_STATUS)
