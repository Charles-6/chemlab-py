"""Render deterministic scenes to PNG using the Qt offscreen platform.

    python tools/shots.py out_dir
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from chemcore.catalog import reagent  # noqa: E402
from chemcore.experiment import Experiment  # noqa: E402
from chemcore.vessel import Vessel  # noqa: E402
from main import _load_application_fonts  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402

APP = QApplication(sys.argv[:1])
APP.setFont(QFont("Segoe UI", 9))
_load_application_fonts()


def render(window: MainWindow, path: Path) -> None:
    for _ in range(3):
        APP.processEvents()
    window.view.fit_contents()
    window.scene.refresh_states()
    window.inspector.refresh()
    APP.processEvents()
    window.grab().save(str(path))
    print("wrote", path)


def new_window(experiment: Experiment) -> MainWindow:
    # drop pending dispense/transfer events and the post-pour wobble so the
    # render is deterministic and does not catch an animation mid-flight
    experiment.events.clear()
    experiment.event_counter = 0
    for vessel in experiment.vessels:
        vessel.agitation = 0.0
    window = MainWindow(experiment)
    window.resize(1500, 950)
    window.show()
    return window


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "shots")
    out.mkdir(parents=True, exist_ok=True)

    # 1. demo bench
    render(new_window(Experiment.demo()), out / "01_bench.png")

    # 2. acid + carbonate, mid-reaction
    experiment = Experiment()
    flask = Vessel(id="a1", type_id="erlenmeyer_250", label="Reaction flask", x=420, y=360)
    experiment.vessels = [flask]
    experiment.selected_id = flask.id
    experiment.add_reagent(flask.id, "hcl", 40, 1.0)
    experiment.add_reagent(flask.id, "caco3", 3.0)
    for _ in range(30):
        experiment.step(0.1)
    window = new_window(experiment)
    render(window, out / "02_reaction.png")

    # 3. sealed vessel under pressure
    experiment = Experiment()
    vessel = Vessel(id="a2", type_id="erlenmeyer_250", label="Sealed flask", x=420, y=360, sealed=True)
    experiment.vessels = [vessel]
    experiment.selected_id = vessel.id
    experiment.add_reagent(vessel.id, "hcl", 25, 1.0)
    experiment.add_reagent(vessel.id, "caco3", 4.0)
    for _ in range(40):
        experiment.step(0.1)
    window = new_window(experiment)
    render(window, out / "03_pressure.png")

    # 4. wired apparatus: two vessels + pump + tube
    experiment = Experiment()
    left = Vessel(id="a3", type_id="beaker_250", label="Feed", x=300, y=330)
    right = Vessel(id="a4", type_id="beaker_250", label="Receiver", x=700, y=330)
    pump = Vessel(id="a5", type_id="pump", label="Pump", x=500, y=360)
    tube = Vessel(id="a6", type_id="glass_tube", label="Line", x=500, y=250)
    experiment.vessels = [left, right, pump, tube]
    experiment.selected_id = right.id
    left.add_portion(reagent("water").portion(140))
    left.add_portion(reagent("cuso4").portion(30))
    from chemcore import chemistry

    chemistry.reconcile(left)
    chemistry.reconcile(right)
    from chemcore.apparatus import PortRef

    experiment.connect(PortRef(left.id, "mouth"), PortRef(pump.id, "inlet"))
    experiment.connect(PortRef(pump.id, "outlet"), PortRef(right.id, "mouth"))
    experiment.connect(PortRef(tube.id, "left"), PortRef(left.id, "mouth"))
    experiment.set_pump(pump.id, 1)
    for _ in range(20):
        experiment.step(0.1)
    window = new_window(experiment)
    render(window, out / "04_wiring.png")

    # 5. apparatus library tab and a selection of apparatus
    experiment = Experiment()
    experiment.spawn_apparatus("bunsen", 260, 520, 1)
    beaker = experiment.spawn_apparatus("beaker_250", 250, 430, 1)[0]
    experiment.add_reagent(beaker.id, "water", 120)
    experiment.selected_id = beaker.id
    for type_id, x in (("burette", 420), ("grad_cylinder", 500), ("thermometer", 580), ("pressure_gauge", 640)):
        experiment.spawn_apparatus(type_id, x, 380, 1)
    experiment.spawn_apparatus("round_flask", 720, 360, 1, necks=5)
    for _ in range(400):
        experiment.step(0.05)
    window = new_window(experiment)
    window.library.tabs.setCurrentIndex(1)
    render(window, out / "05_heat_apparatus.png")

    # 6. precipitation: silver chloride and copper hydroxide
    experiment = Experiment()
    a = Vessel(id="a7", type_id="test_tube", label="AgCl", x=380, y=360)
    b = Vessel(id="a8", type_id="test_tube", label="Cu(OH)2", x=480, y=360)
    c = Vessel(id="a9", type_id="test_tube", label="Clear", x=580, y=360)
    experiment.vessels = [a, b, c]
    experiment.selected_id = b.id
    for vessel, first, second in ((a, ("agno3", 15), ("hcl", 5)), (b, ("cuso4", 15), ("naoh", 10)), (c, ("cuso4", 15), ())):
        experiment.add_reagent(vessel.id, first[0], first[1], 0.5 if first[0] == "cuso4" else 0.1)
        if second:
            experiment.add_reagent(vessel.id, second[0], second[1], 1.0 if second[0] == "naoh" else 1.0)
    window = new_window(experiment)
    render(window, out / "06_precipitates.png")

    # 7. UV-Vis of permanganate
    from ui.instruments import InstrumentsDialog  # noqa: E402

    experiment = Experiment()
    flask = Vessel(id="a10", type_id="volumetric_flask", label="KMnO4 sample", x=420, y=330)
    experiment.vessels = [flask]
    experiment.selected_id = flask.id
    experiment.add_reagent(flask.id, "water", 100)
    experiment.add_reagent(flask.id, "kmno4", 10, 0.002)
    window = new_window(experiment)
    dialog = InstrumentsDialog(experiment, window)
    dialog.resize(980, 620)
    dialog.show()
    APP.processEvents()
    dialog.grab().save(str(out / "07_uvvis.png"))
    print("wrote", out / "07_uvvis.png")

    # 8. 1H-NMR of an ethanol / water mixture
    experiment = Experiment()
    flask = Vessel(id="a11", type_id="beaker_250", label="Ethanol sample", x=420, y=330)
    experiment.vessels = [flask]
    experiment.selected_id = flask.id
    experiment.add_reagent(flask.id, "water", 20)
    experiment.add_reagent(flask.id, "ethanol", 20)
    window = new_window(experiment)
    dialog = InstrumentsDialog(experiment, window)
    dialog.resize(980, 620)
    dialog.show()
    dialog.list.setCurrentRow(2)
    APP.processEvents()
    dialog.grab().save(str(out / "08_nmr.png"))
    print("wrote", out / "08_nmr.png")

    # 9. experiment script report
    from ui.script_dialog import ScriptDialog  # noqa: E402

    experiment = Experiment()
    window = MainWindow(experiment)
    window.resize(900, 700)
    window.show()
    script_dialog = ScriptDialog(experiment, window, ROOT / "examples" / "carbonate_demo.json")
    script_dialog.resize(760, 560)
    script_dialog.show()
    APP.processEvents()
    script_dialog.grab().save(str(out / "09_script.png"))
    print("wrote", out / "09_script.png")

    # 10. the three new apparatus: separating funnel, distillation head, pH meter
    experiment = Experiment()
    beaker = Vessel(id="b1", type_id="beaker_250", label="Acid", x=300, y=420)
    meter = Vessel(id="p1", type_id="probe", label="pH / T probe", x=330, y=372)
    funnel = Vessel(id="s1", type_id="sep_funnel", label="Separating funnel", x=470, y=392)
    head = Vessel(id="d1", type_id="distillation_head", label="Distillation head", x=600, y=410)
    experiment.vessels = [beaker, meter, funnel, head]
    experiment.selected_id = beaker.id
    experiment.add_reagent(beaker.id, "water", 120)
    experiment.add_reagent(beaker.id, "hcl", 6, 1.0)
    experiment.add_reagent(funnel.id, "water", 90)
    experiment.add_reagent(funnel.id, "cuso4", 60)
    window = new_window(experiment)
    render(window, out / "10_new_apparatus.png")

    # 12. expanded v6 catalogue: a shelf of the new glassware
    experiment = Experiment()
    showcase = (
        "petri_dish", "filter_funnel", "sep_funnel", "desiccator",
        "weigh_bottle", "evap_dish", "soxhlet", "boiling_tube",
        "florence_flask", "pear_flask", "two_neck_flask", "watch_glass",
        "crystallizing_dish", "reagent_bottle", "dropping_bottle", "gas_syringe",
    )
    for index, type_id in enumerate(showcase):
        column = index % 8
        row = index // 8
        experiment.spawn_apparatus(type_id, 150.0 + column * 170, 300.0 + row * 220, 1)
    window = new_window(experiment)
    for _ in range(3):
        APP.processEvents()
    window.view.fit_scene()
    window.scene.refresh_states()
    APP.processEvents()
    window.grab().save(str(out / "12_catalog_shelf.png"))
    print("wrote", out / "12_catalog_shelf.png")

    # 13. element filter: all common Fe reagents in the library
    experiment = Experiment.demo()
    window = new_window(experiment)
    window.library.show_element("Fe")
    for _ in range(3):
        APP.processEvents()
    window.view.fit_contents()
    window.scene.refresh_states()
    APP.processEvents()
    window.grab().save(str(out / "13_element_library.png"))
    print("wrote", out / "13_element_library.png")

    # 14. Elements dialog: stable elements, stable isotopes and natural abundances
    from ui.elements_dialog import ElementsDialog  # noqa: E402

    dialog = ElementsDialog()
    dialog.resize(1120, 680)
    dialog.show()
    for _ in range(3):
        APP.processEvents()
    dialog.table.selectRow(25)          # Fe
    APP.processEvents()
    dialog.grab().save(str(out / "14_elements_dialog.png"))
    print("wrote", out / "14_elements_dialog.png")
    dialog.close()

    # 15. v7.1 extended chemistry: four coloured beakers
    experiment = Experiment()
    samples = (
        ("BaSO4", "bacl2", 20, 1.0, "na2so4", 20, 1.0),
        ("Ag2CrO4", "agno3", 20, 0.1, "k2cro4", 20, 1.0),
        ("FeSCN2+", "fecl3", 20, 0.5, "kscn", 20, 1.0),
        ("Cu(NH3)4", "cuso4", 20, 0.5, "nh3", 50, 1.0),
    )
    beakers = []
    for index, (label, *_rest) in enumerate(samples):
        vessel = Vessel(
            id=f"a{20 + index}", type_id="beaker_250", label=label,
            x=200.0 + index * 190.0, y=430.0,
        )
        beakers.append(vessel)
    experiment.vessels = beakers
    experiment.selected_id = beakers[0].id
    for vessel, (_label, first, amount1, molarity1, second, amount2, molarity2) in zip(
        beakers, samples
    ):
        experiment.add_reagent(vessel.id, first, amount1, molarity1)
        experiment.add_reagent(vessel.id, second, amount2, molarity2)
    for _ in range(80):
        experiment.step(0.05)
    window = new_window(experiment)
    render(window, out / "15_extended_chemistry.png")

    # 11. whole-lab overview: wall cabinets, fume hood, bench, sink, gas and racks
    experiment = Experiment.demo()
    window = new_window(experiment)
    for _ in range(3):
        APP.processEvents()
    window.view.fit_scene()
    window.scene.refresh_states()
    APP.processEvents()
    window.grab().save(str(out / "11_lab_overview.png"))
    print("wrote", out / "11_lab_overview.png")

    return 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    # Qt's offscreen plugin can crash while tearing down the platform object;
    # this is a screenshot tool, so exit before that happens.
    os._exit(code)
