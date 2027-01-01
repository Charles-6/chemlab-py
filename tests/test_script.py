"""Experiment scripting tests."""

from __future__ import annotations

from pathlib import Path


from chemcore.experiment import Experiment
from chemcore.script import (
    load_script,
    report,
    run_script,
    script_passed,
    script_score,
)

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_carbonate_example_passes():
    experiment = Experiment()
    script = load_script(EXAMPLES / "carbonate_demo.json")
    results = run_script(experiment, script)
    assert script_passed(results), report(results)
    assert experiment.vessels
    assert experiment.vessels[0].state.gas_mol > 0


def test_precipitation_example_passes():
    experiment = Experiment()
    results = run_script(experiment, load_script(EXAMPLES / "precipitation_demo.json"))
    assert script_passed(results), report(results)
    assert experiment.vessels[0].state.equilibrium.solid_mol["agcl(s)"] > 0.0004


def test_yaml_script_runs_and_scores():
    experiment = Experiment()
    results = run_script(experiment, load_script(EXAMPLES / "carbonate_demo.yaml"))
    assert script_passed(results), report(results)
    earned, total = script_score(results)
    assert (earned, total) == (25, 25)
    assert "score 25/25" in report(results)


def test_failed_expectation_earns_no_points():
    results = run_script(
        Experiment(),
        {"steps": [
            {"action": "spawn"},
            {"action": "expect", "ph_above": 10.0, "points": 5},
        ]},
    )
    earned, total = script_score(results)
    assert total == 5
    assert earned == 0


def test_failing_expectation_is_reported():
    experiment = Experiment()
    script = {
        "steps": [
            {"action": "spawn", "apparatus": "beaker_250"},
            {"action": "add", "reagent": "water", "amount": 50},
            {"action": "expect", "ph_above": 10.0},
        ]
    }
    results = run_script(experiment, script)
    assert not script_passed(results)
    assert results[-1].ok is False


def test_unknown_action_is_reported_not_raised():
    experiment = Experiment()
    results = run_script(experiment, {"steps": [{"action": "teleport"}]})
    assert results[0].ok is False
    assert "unknown action" in results[0].message


def test_script_can_select_and_transfer():
    experiment = Experiment()
    experiment.spawn_apparatus("beaker_250", 200, 300, 1)
    experiment.spawn_apparatus("beaker_250", 400, 300, 1)
    first, second = experiment.vessels
    experiment.add_reagent(first.id, "water", 80)
    script = {
        "steps": [
            {"action": "select", "vessel": first.label},
            {"action": "transfer", "vessel": first.label, "to": second.label, "volume": 20},
            {"action": "expect", "volume_between": [15, 25], "vessel": second.label},
        ]
    }
    results = run_script(experiment, script)
    assert script_passed(results), report(results)


def test_expectation_reports_specific_numbers():
    experiment = Experiment.demo()
    results = run_script(
        experiment,
        {"steps": [{"action": "expect", "ph_between": [9, 10]}]},
    )
    assert results[0].ok is False
    assert "outside" in results[0].message
