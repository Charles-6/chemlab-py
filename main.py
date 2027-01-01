"""ChemLab v7 - native Python desktop rebuild of the 2D chemistry lab.

    python main.py                 # run the app
    python main.py --demo          # demo bench (default)
    python main.py --load FILE     # open a saved experiment
    python main.py --screenshot out.png --offscreen   # headless render (CI)
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="chemlab_v7", description="ChemLab v7")
    parser.add_argument("--load", metavar="FILE", help="open a saved experiment (JSON)")
    parser.add_argument("--empty", action="store_true", help="start with an empty bench")
    parser.add_argument("--screenshot", metavar="FILE", help="render one frame and save a PNG")
    parser.add_argument("--offscreen", action="store_true", help="use the Qt offscreen platform")
    parser.add_argument("--script", metavar="FILE", help="run a JSON experiment script headlessly")
    parser.add_argument("--width", type=int, default=1500)
    parser.add_argument("--height", type=int, default=950)
    return parser.parse_args(argv)


def _load_application_fonts() -> None:
    """Register UI fonts explicitly.

    The Qt offscreen platform does not use the system font database, and even on
    some Windows setups the default font can be missing.  Registering the files
    directly makes the app look identical in a window and in headless renders.
    """
    from pathlib import Path

    from PySide6.QtGui import QFontDatabase

    candidates = [
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\consola.ttf",
        r"C:\Windows\Fonts\consolab.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]
    for candidate in candidates:
        try:
            if Path(candidate).is_file():
                QFontDatabase.addApplicationFont(candidate)
        except OSError:
            continue


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.offscreen:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    if args.script:
        # headless: no Qt needed at all
        from chemcore.experiment import Experiment
        from chemcore.script import load_script, report, run_script, script_passed

        experiment = Experiment()
        script = load_script(args.script)
        print(f"# {script.get('name', args.script)}")
        results = run_script(experiment, script)
        print(report(results))
        return 0 if script_passed(results) else 1

    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QFont, QIcon
    from PySide6.QtWidgets import QApplication

    from chemcore.experiment import Experiment
    from ui.main_window import MainWindow

    application = QApplication(sys.argv[:1])
    application.setApplicationName("ChemLab v7")
    _load_application_fonts()
    application.setFont(QFont("Segoe UI", 9))
    icon_path = Path(__file__).resolve().parent / "assets" / "chemlab.ico"
    if icon_path.is_file():
        application.setWindowIcon(QIcon(str(icon_path)))

    experiment = None
    if args.load:
        experiment = Experiment.load(args.load)
    elif args.empty:
        experiment = Experiment()

    window = MainWindow(experiment)
    window.resize(args.width, args.height)
    window.show()

    if args.screenshot:
        # let layout, styles and the scene settle before grabbing
        for _ in range(3):
            application.processEvents()
        window.view.fit_contents()
        application.processEvents()
        window.grab().save(args.screenshot)
        print(f"wrote {args.screenshot}")
        QTimer.singleShot(0, application.quit)
        application.exec()
        return 0

    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
