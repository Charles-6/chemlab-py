"""Generate a set of headless screenshots for visual regression / review.

    python tools/shots.py out_dir

Each scenario mutates the lab directly (no input simulation) and renders one
frame, so the images are deterministic.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from chemlab.app import App  # noqa: E402
from chemlab.model.vessel import Content  # noqa: E402


def render(app: App, path: Path, frames: int = 2) -> None:
    for _ in range(frames):
        app.step([], 1.0 / 60.0)
        app.draw()
        pygame.display.flip()
    pygame.image.save(app.screen, str(path))
    print("wrote", path)


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "shots")
    out.mkdir(parents=True, exist_ok=True)

    # 1. default bench
    app = App(headless=True)
    render(app, out / "01_bench.png")

    # 2. reaction: acid + carbonate in a sealed flask with indicator
    app.lab.vessels = []
    app.lab.spawn_apparatus("erlenmeyer_250", 1)
    vessel = app.lab.vessels[0]
    vessel.contents = [Content("hcl", 60.0, 1.0), Content("nahco3", 4.0)]
    app.lab.selected_id = vessel.id
    render(app, out / "02_reaction.png")

    # 3. bunsen heating a beaker of copper sulfate
    app.lab.vessels = []
    burner = app.lab.spawn_apparatus("bunsen", 1)[0]
    beaker = app.lab.spawn_apparatus("beaker_250", 1)[0]
    beaker.x = burner.center_x - beaker.width / 2
    beaker.y = burner.y - beaker.height + 4
    beaker.contents = [Content("h2o", 120.0, 55.5), Content("cuso4", 30.0, 0.5)]
    beaker.temp = 88.0
    app.lab.selected_id = beaker.id
    render(app, out / "03_bunsen.png")

    # 4. instruments modal, UV-Vis of permanganate
    app.lab.vessels = []
    flask = app.lab.spawn_apparatus("volumetric_flask", 1)[0]
    flask.contents = [Content("h2o", 100.0, 55.5), Content("kmno4", 2.0, 0.2)]
    app.lab.selected_id = flask.id
    app.panels.show_instruments = True
    app.panels.instrument = "uvvis"
    render(app, out / "04_uvvis.png")
    app.panels.instrument = "nmr"
    render(app, out / "05_nmr.png")
    app.panels.instrument = "sem"
    render(app, out / "06_sem.png")

    # 5. safety lab off, several apparatus types
    app2 = App(headless=True)
    app2.lab.settings.safety_mode = False
    app2.lab.vessels = []
    for def_id, x in (
        ("burette", 80), ("pipette", 140), ("grad_cylinder", 200),
        ("test_tube", 270), ("round_flask", 350), ("dewar_flask", 480),
        ("balance", 600), ("thermometer", 700),
    ):
        created = app2.lab.spawn_apparatus(def_id, 1)[0]
        created.x = x
    render(app2, out / "07_apparatus.png")

    # 6. the apparatus shelf
    app2.panels.tab = "apparatus"
    render(app2, out / "08_shelf.png")

    # 7. MS and XRD views
    app3 = App(headless=True)
    app3.lab.vessels = []
    vessel = app3.lab.spawn_apparatus("beaker_250", 1)[0]
    vessel.contents = [Content("h2o", 80.0, 55.5), Content("nahco3", 3.0), Content("cu", 4.0)]
    app3.lab.selected_id = vessel.id
    app3.panels.show_instruments = True
    app3.panels.instrument = "ms"
    render(app3, out / "09_ms.png")
    app3.panels.instrument = "xrd"
    render(app3, out / "10_xrd.png")

    pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
