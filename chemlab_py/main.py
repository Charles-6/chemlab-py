"""ChemLab 2D Studio - Python + pygame rebuild of the React single-file lab.

Usage
-----
    python main.py                 # run the app
    python main.py --load FILE     # open a saved bench
    python main.py --frames 3 --screenshot shot.png --headless   # CI smoke test
"""

from __future__ import annotations

import argparse
import os
import sys


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="chemlab",
        description="ChemLab 2D Studio - analytical & synthetic workbench simulator",
    )
    parser.add_argument("--load", metavar="FILE", help="load a saved bench (JSON)")
    parser.add_argument("--frames", type=int, default=None, help="quit after N frames (testing)")
    parser.add_argument("--screenshot", metavar="FILE", help="save a PNG on exit")
    parser.add_argument("--headless", action="store_true", help="use the SDL dummy video driver")
    parser.add_argument("--empty", action="store_true", help="start with an empty bench")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if args.headless:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

    from chemlab.app import App

    app = App(
        headless=args.headless,
        load_path=args.load,
        start_demo=not args.empty,
    )
    app.run(
        max_frames=args.frames,
        screenshot=args.screenshot,
        fixed_dt=1.0 / 60.0 if args.headless else None,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
