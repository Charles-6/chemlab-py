"""Screenshot regression: render fixed scenes and compare them with baselines.

    python tools/regression.py --update          # (re)create shots/baseline/*.png
    python tools/regression.py                   # compare, exit 1 on differences

Pixel comparisons use numpy when it is available and a sampled byte comparison
otherwise, so the tool has no hard dependency beyond PySide6.

Baselines are sensitive to the OS font stack; regenerate them on the machine or
container that runs the comparison (the CI workflow runs on windows-latest).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFont, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from chemcore.experiment import Experiment  # noqa: E402
from chemcore.vessel import Vessel  # noqa: E402
from main import _load_application_fonts  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402

APP: QApplication | None = None


# ---------------------------------------------------------------------------
# scenarios
# ---------------------------------------------------------------------------
def _window(experiment: Experiment) -> MainWindow:
    experiment.events.clear()
    experiment.event_counter = 0
    for vessel in experiment.vessels:
        # freeze the post-pour wobble: it is time based and would make the
        # baseline depend on how many timer ticks Qt happened to run
        vessel.agitation = 0.0
    window = MainWindow(experiment)
    window.timer.stop()
    window.resize(1500, 950)
    window.show()
    for _ in range(2):
        APP.processEvents()
    window.view.fit_contents()
    window.scene.refresh_states()
    window.inspector.refresh()
    APP.processEvents()
    return window


def _grab(window) -> QImage:
    return window.grab().toImage()


def scenario_bench() -> QImage:
    return _grab(_window(Experiment.demo()))


def scenario_reaction() -> QImage:
    experiment = Experiment()
    flask = Vessel(id="r1", type_id="erlenmeyer_250", label="Reaction flask", x=420, y=360)
    experiment.vessels = [flask]
    experiment.selected_id = flask.id
    experiment.add_reagent(flask.id, "hcl", 40, 1.0)
    experiment.add_reagent(flask.id, "caco3", 3.0)
    for _ in range(30):
        experiment.step(0.1)
    return _grab(_window(experiment))


def scenario_wiring() -> QImage:
    from chemcore import chemistry
    from chemcore.apparatus import PortRef
    from chemcore.catalog import reagent

    experiment = Experiment()
    left = Vessel(id="w1", type_id="beaker_250", label="Feed", x=300, y=330)
    right = Vessel(id="w2", type_id="beaker_250", label="Receiver", x=700, y=330)
    pump = Vessel(id="w3", type_id="pump", label="Pump", x=500, y=360)
    experiment.vessels = [left, right, pump]
    experiment.selected_id = right.id
    left.add_portion(reagent("water").portion(140))
    left.add_portion(reagent("cuso4").portion(30))
    chemistry.reconcile(left)
    chemistry.reconcile(right)
    experiment.connect(PortRef(left.id, "mouth"), PortRef(pump.id, "inlet"))
    experiment.connect(PortRef(pump.id, "outlet"), PortRef(right.id, "mouth"))
    experiment.set_pump(pump.id, 1)
    for _ in range(20):
        experiment.step(0.1)
    return _grab(_window(experiment))


def scenario_uvvis() -> QImage:
    from ui.instruments import InstrumentsDialog

    experiment = Experiment()
    flask = Vessel(id="u1", type_id="volumetric_flask", label="KMnO4 sample", x=420, y=330)
    experiment.vessels = [flask]
    experiment.selected_id = flask.id
    experiment.add_reagent(flask.id, "water", 100)
    experiment.add_reagent(flask.id, "kmno4", 10, 0.002)
    window = _window(experiment)
    dialog = InstrumentsDialog(experiment, window)
    dialog.resize(980, 620)
    dialog.show()
    APP.processEvents()
    return dialog.grab().toImage()


SCENARIOS = {
    "bench": scenario_bench,
    "reaction": scenario_reaction,
    "wiring": scenario_wiring,
    "uvvis": scenario_uvvis,
}


# ---------------------------------------------------------------------------
# comparison
# ---------------------------------------------------------------------------
def compare(a: QImage, b: QImage, channel_tolerance: int = 10) -> float:
    """Percentage of differing bytes (0..100)."""
    if a.size() != b.size():
        return 100.0
    a = a.convertToFormat(QImage.Format_ARGB32)
    b = b.convertToFormat(QImage.Format_ARGB32)
    try:
        import numpy as np
    except ImportError:
        np = None

    if np is not None:
        left = np.frombuffer(a.constBits(), dtype=np.uint8)
        right = np.frombuffer(b.constBits(), dtype=np.uint8)
        if left.size != right.size:
            return 100.0
        different = np.abs(left.astype(np.int16) - right.astype(np.int16)) > channel_tolerance
        return float(different.mean() * 100.0)

    left_bytes = bytes(a.constBits())
    right_bytes = bytes(b.constBits())
    if len(left_bytes) != len(right_bytes):
        return 100.0
    total = len(left_bytes) // 17
    different = sum(
        1 for index in range(0, len(left_bytes) - 16, 17)
        if abs(left_bytes[index] - right_bytes[index]) > channel_tolerance
    )
    return different / max(1, total) * 100.0


# ---------------------------------------------------------------------------
# cli
# ---------------------------------------------------------------------------
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Screenshot regression")
    parser.add_argument("--update", action="store_true", help="write the baselines")
    parser.add_argument(
        "--baseline-dir", default=str(ROOT / "shots" / "baseline"), help="baseline directory"
    )
    parser.add_argument("--threshold", type=float, default=1.0, help="max %% of differing bytes")
    parser.add_argument("--only", default="", help="comma separated scenario names")
    parser.add_argument("--channel-tolerance", type=int, default=10)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    global APP
    args = parse_args(argv)
    APP = QApplication.instance() or QApplication(sys.argv[:1])
    APP.setFont(QFont("Segoe UI", 9))
    _load_application_fonts()

    baseline_dir = Path(args.baseline_dir)
    baseline_dir.mkdir(parents=True, exist_ok=True)
    wanted = [name.strip() for name in args.only.split(",") if name.strip()] or list(SCENARIOS)

    failures = 0
    missing = 0
    for name in wanted:
        builder = SCENARIOS.get(name)
        if builder is None:
            print(f"unknown scenario {name}")
            failures += 1
            continue
        image = builder()
        path = baseline_dir / f"{name}.png"
        if args.update:
            image.save(str(path))
            print(f"baseline {name:10s} -> {path}")
            continue
        if not path.exists():
            print(f"missing  {name:10s} (run --update to create baselines)")
            missing += 1
            continue
        baseline = QImage(str(path))
        difference = compare(image, baseline, args.channel_tolerance)
        status = "ok" if difference <= args.threshold else "DIFF"
        print(f"{status:4s} {name:10s} {difference:6.3f}% differing")
        if difference > args.threshold:
            failures += 1

    if args.update:
        return 0
    if missing:
        return 2
    return 1 if failures else 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)
