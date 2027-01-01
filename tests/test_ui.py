"""Headless UI smoke tests: the real Qt window, scene and painting."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from chemcore.experiment import Experiment  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    application = QApplication.instance() or QApplication([])
    try:
        from main import _load_application_fonts

        _load_application_fonts()
    except Exception:  # pragma: no cover - fonts are cosmetic
        pass
    yield application


@pytest.fixture()
def window(qapp):
    win = MainWindow(Experiment.demo())
    win.resize(1280, 820)
    win.show()
    qapp.processEvents()
    yield win
    win.close()


def test_window_builds_scene_items(window):
    from chemcore.catalog import REAGENTS

    assert len(window.scene.vessel_items) == 2
    assert window.inspector.values["ph"].text() not in ("", "-")
    assert window.library.reagent_list.count() == len(REAGENTS)


def test_grabbing_the_window_produces_a_png(window, qapp, tmp_path: Path):
    qapp.processEvents()
    pixmap = window.grab()
    assert not pixmap.isNull()
    path = tmp_path / "window.png"
    assert pixmap.save(str(path))
    assert path.stat().st_size > 10_000


def test_dispensing_updates_model_and_inspector(window, qapp):
    experiment = window.experiment
    beaker = experiment.selected
    before = beaker.volume_ml
    window._on_reagent("hcl", 10.0, 1.0)
    qapp.processEvents()
    after = experiment.vessels[0]
    assert after.volume_ml == pytest.approx(before + 10.0, abs=0.01)
    assert after.state.ph < 2.0
    assert window.inspector.values["ph"].text() != "n/a"


def test_selecting_updates_the_inspector(window, qapp):
    second = window.experiment.vessels[1]
    window.experiment.select(second.id)
    qapp.processEvents()
    assert window.inspector.title.text() == second.label


def test_spawn_and_undo_sync_the_scene(window, qapp):
    window.experiment.spawn_apparatus("bunsen", 200.0, 200.0, 1)
    window.scene.sync()
    qapp.processEvents()
    assert len(window.scene.vessel_items) == 3
    window.experiment.undo()
    window.scene.sync()
    qapp.processEvents()
    assert len(window.scene.vessel_items) == 2


def test_wiring_creates_a_connection_item(window, qapp):
    from chemcore.apparatus import PortRef

    left, right = window.experiment.vessels
    window.experiment.connect(PortRef(left.id, "mouth"), PortRef(right.id, "mouth"))
    window.scene.sync()
    qapp.processEvents()
    assert len(window.experiment.connections) == 1
    assert len(window.scene.connection_items) == 1


def test_simulation_tick_does_not_raise(window, qapp):
    window.running = True
    for _ in range(10):
        window._tick()
        qapp.processEvents()
    window.running = False
    assert window.experiment.time_s > 0


def test_grid_and_port_toggles(window, qapp):
    showing = window.experiment.settings.show_grid
    window._toggle_grid()
    assert window.experiment.settings.show_grid is not showing
    ports = window.experiment.settings.show_ports
    window._toggle_ports()
    assert window.experiment.settings.show_ports is not ports


def test_environment_toggle(window, qapp):
    assert window.experiment.settings.show_environment
    window._toggle_environment()
    assert not window.experiment.settings.show_environment
    window._toggle_environment()
    assert window.experiment.settings.show_environment


def test_transfer_spawns_and_finishes_a_stream_effect(window, qapp):
    left, right = window.experiment.vessels
    window.experiment.transfer(left.id, right.id, 10.0)
    qapp.processEvents()
    assert window.scene.effects
    window.scene.advance_effects(2.0)
    assert not window.scene.effects


def test_new_apparatus_are_available(window, qapp):
    from chemcore.catalog import APPARATUS_BY_ID

    for type_id in ("petri_dish", "filter_funnel", "gas_syringe", "desiccator"):
        assert type_id in APPARATUS_BY_ID
        created = window.experiment.spawn_apparatus(type_id, 300.0, 300.0, 1)
        assert created and created[0].type_id == type_id
    qapp.processEvents()
    window.scene.sync()
    assert len(window.scene.vessel_items) == 2 + 4


def test_category_chips_filter_the_reagent_list(window, qapp):
    from chemcore.catalog import REAGENTS

    panel = window.library
    assert panel.reagent_list.count() == len(REAGENTS)
    acid_count = sum(1 for r in REAGENTS if r.category == "acid")
    panel.category_buttons["acid"].click()
    qapp.processEvents()
    assert panel.reagent_list.count() == acid_count
    assert f"{acid_count} reagents" in panel.category_count.text()
    panel.category_buttons["all"].click()
    qapp.processEvents()
    assert panel.reagent_list.count() == len(REAGENTS)


def test_apparatus_controls_pass_count_and_necks(window, qapp):
    from PySide6.QtCore import Qt

    panel = window.library
    panel.serial_buttons[5].click()
    panel.necks_slider.setValue(6)
    qapp.processEvents()
    assert panel.serial == 5
    assert panel.necks == 6

    before = len(window.experiment.vessels)
    panel._on_apparatus(panel.apparatus_list.item(0))
    assert len(window.experiment.vessels) == before + 5

    for row in range(panel.apparatus_list.count()):
        item = panel.apparatus_list.item(row)
        if item.data(Qt.UserRole) == "round_flask":
            panel._on_apparatus(item)
            break
    flask = window.experiment.vessels[-1]
    assert flask.type_id == "round_flask"
    assert flask.necks == 6


def test_instruments_dialog_renders(window, qapp, tmp_path: Path):
    from ui.instruments import InstrumentsDialog

    dialog = InstrumentsDialog(window.experiment, window)
    dialog.resize(980, 620)
    dialog.show()
    qapp.processEvents()
    assert dialog.plot.spectrum is not None
    path = tmp_path / "uvvis.png"
    assert dialog.grab().save(str(path))
    assert path.stat().st_size > 5_000
    dialog.close()


def test_script_dialog_runs_example(window, qapp):
    from ui.script_dialog import ScriptDialog

    example = Path(__file__).resolve().parents[1] / "examples" / "carbonate_demo.json"
    dialog = ScriptDialog(window.experiment, window, example)
    dialog.show()
    qapp.processEvents()
    text = dialog.output.toPlainText()
    assert "PASSED" in text
    assert "8/8 steps passed" in text
    dialog.close()


def test_every_catalogued_apparatus_renders(window, qapp):
    from chemcore.catalog import APPARATUS

    for index, definition in enumerate(APPARATUS):
        column = index % 10
        row = index // 10
        window.experiment.spawn_apparatus(definition.id, 120.0 + column * 145, 160.0 + row * 105, 1)
    qapp.processEvents()
    window.scene.sync()
    window.view.fit_scene()
    qapp.processEvents()
    window.grab()          # must not raise for any of the 74 shapes


def test_apparatus_category_filter_and_search(window, qapp):
    panel = window.library
    assert panel.apparatus_list.count() == 74
    index = panel.apparatus_category.findText("Filtration")
    assert index > 0
    panel.apparatus_category.setCurrentIndex(index)
    qapp.processEvents()
    assert 1 <= panel.apparatus_list.count() < 74
    panel.apparatus_category.setCurrentIndex(0)
    panel.apparatus_search.setText("burette")
    qapp.processEvents()
    assert panel.apparatus_list.count() == 1
    panel.apparatus_search.clear()


def test_element_filter_restricts_to_compounds_containing_that_element(window, qapp):
    from PySide6.QtCore import Qt

    from chemcore.catalog import REAGENTS, reagent as reagent_definition
    from chemcore.formula import elements_in

    panel = window.library
    index = panel.element_filter.findText("Fe · Iron")
    assert index > 0
    panel.element_filter.setCurrentIndex(index)
    qapp.processEvents()
    count = panel.reagent_list.count()
    assert 1 <= count < len(REAGENTS)
    for row in range(count):
        reagent_id = panel.reagent_list.item(row).data(Qt.UserRole)
        assert "Fe" in elements_in(reagent_definition(reagent_id).formula)
    panel.element_filter.setCurrentIndex(0)
    qapp.processEvents()


def test_elements_dialog_lists_all_stable_elements(qapp):
    from ui.elements_dialog import ElementsDialog

    dialog = ElementsDialog()
    assert dialog.table.rowCount() == 81
    dialog.search.setText("iron")
    qapp.processEvents()
    visible = [
        dialog.table.item(row, 1).text()
        for row in range(dialog.table.rowCount())
        if not dialog.table.isRowHidden(row)
    ]
    assert "Fe" in visible
    dialog.search.setText("lanthanide")
    qapp.processEvents()
    from chemcore.elements import ELEMENTS

    rows = {element.symbol: index for index, element in enumerate(ELEMENTS)}
    assert dialog.table.isRowHidden(rows["Mn"]) is True
    assert dialog.table.isRowHidden(rows["La"]) is False
    dialog.close()


def test_selecting_a_reagent_sets_its_stock_molarity(qapp, window):
    from PySide6.QtCore import Qt

    panel = window.library
    target = None
    for row in range(panel.reagent_list.count()):
        item = panel.reagent_list.item(row)
        if item.data(Qt.UserRole) == "hno3_conc":
            target = item
            break
    assert target is not None
    panel.reagent_list.setCurrentItem(target)
    qapp.processEvents()
    assert panel.molarity.value() == pytest.approx(14.0)
