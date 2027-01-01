"""Experiment scripting: a small, declarative JSON runner.

The planner's "experiment scripting" item.  A script is a list of steps that
drive the same public API the UI uses, with expectations that make a classroom
exercise self-checking::

    {"name": "Carbonate + acid", "steps": [
        {"action": "spawn", "apparatus": "erlenmeyer_250", "x": 420, "y": 320},
        {"action": "add", "reagent": "hcl", "amount": 10, "molarity": 1.0},
        {"action": "add", "reagent": "caco3", "amount": 1.0},
        {"action": "wait", "seconds": 6},
        {"action": "expect", "ph_between": [3, 8], "gas_above": 0.002}
    ]}

Steps are executed in order; a failed expectation is recorded and the run
continues so the report shows everything that went wrong.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from . import yamlite
from .species import SPECIES

DEFAULT_STEP_SECONDS = 0.05


@dataclass(slots=True)
class StepResult:
    index: int
    action: str
    ok: bool
    message: str
    points: float = 0.0
    earned: float = 0.0

    def __str__(self) -> str:
        mark = "PASS" if self.ok else "FAIL"
        bonus = f" (+{self.points:g})" if self.points else ""
        return f"[{mark}] {self.index:02d} {self.action}{bonus}: {self.message}"


class ScriptError(Exception):
    pass


def load_script(path: Path | str) -> dict[str, Any]:
    """Load a script from JSON or the supported YAML subset."""
    path = Path(path)
    raw = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix in (".yaml", ".yml"):
        data = yamlite.loads(raw)
    else:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = yamlite.loads(raw)
    if not isinstance(data, dict) or "steps" not in data:
        raise ScriptError("script must be an object with a 'steps' list")
    if not isinstance(data["steps"], list):
        raise ScriptError("'steps' must be a list")
    return data


def _find_vessel(experiment, reference: str | None):
    if reference is None:
        return experiment.selected
    for vessel in experiment.vessels:
        if vessel.id == reference or vessel.label.lower() == reference.lower():
            return vessel
    return None


def _resolve(experiment, step: dict[str, Any]):
    vessel = _find_vessel(experiment, step.get("vessel"))
    if vessel is None:
        raise ScriptError("no vessel selected and no 'vessel' matched")
    return vessel


def _check_expectation(vessel, step: dict[str, Any]) -> tuple[bool, str]:
    state = vessel.state
    if state is None:
        return False, "vessel has no computed state"
    problems: list[str] = []

    if "ph_between" in step:
        low, high = step["ph_between"]
        if not (low <= state.ph <= high):
            problems.append(f"pH {state.ph:.2f} outside [{low}, {high}]")
    if "ph_below" in step and not state.ph < step["ph_below"]:
        problems.append(f"pH {state.ph:.2f} is not below {step['ph_below']}")
    if "ph_above" in step and not state.ph > step["ph_above"]:
        problems.append(f"pH {state.ph:.2f} is not above {step['ph_above']}")
    if "gas_above" in step and not state.gas_mol > step["gas_above"]:
        problems.append(f"gas {state.gas_mol * 1000:.2f} mmol is not above {step['gas_above'] * 1000:.2f} mmol")
    if "gas_below" in step and not state.gas_mol < step["gas_below"]:
        problems.append(f"gas {state.gas_mol * 1000:.2f} mmol is not below {step['gas_below'] * 1000:.2f} mmol")
    if "solid_below" in step and not state.solid_mass_g < step["solid_below"]:
        problems.append(f"solid {state.solid_mass_g:.2f} g is not below {step['solid_below']} g")
    if "solid_above" in step and not state.solid_mass_g > step["solid_above"]:
        problems.append(f"solid {state.solid_mass_g:.2f} g is not above {step['solid_above']} g")
    if "volume_between" in step:
        low, high = step["volume_between"]
        if not (low <= state.volume_ml <= high):
            problems.append(f"volume {state.volume_ml:.1f} mL outside [{low}, {high}]")
    if "temperature_above" in step and not state.temp_c > step["temperature_above"]:
        problems.append(f"temperature {state.temp_c:.1f} C is not above {step['temperature_above']} C")
    if "pressure_above" in step and not state.pressure_kpa > step["pressure_above"]:
        problems.append(f"pressure {state.pressure_kpa:.0f} kPa is not above {step['pressure_above']} kPa")
    if "precipitate" in step:
        species_id = step["precipitate"]
        if state.equilibrium.solid_mol.get(species_id, 0.0) <= 1e-6:
            problems.append(f"no {SPECIES[species_id].formula} precipitate")
    if "concentration_above" in step:
        for species_id, minimum in step["concentration_above"].items():
            value = state.equilibrium.concentrations.get(species_id, 0.0)
            if value <= minimum:
                problems.append(f"[{SPECIES[species_id].formula}] {value:.4f} M is not above {minimum} M")

    if problems:
        return False, step.get("message", "") + ("; " if step.get("message") else "") + "; ".join(problems)
    return True, step.get("message", "ok")


def run_script(
    experiment,
    script: dict[str, Any],
    *,
    on_step: Callable[[StepResult], None] | None = None,
) -> list[StepResult]:
    results: list[StepResult] = []
    for index, step in enumerate(script.get("steps", [])):
        action = str(step.get("action", "")).lower()
        try:
            ok, message = _execute(experiment, action, step)
        except ScriptError as error:
            ok, message = False, str(error)
        points = float(step.get("points", 1.0 if action == "expect" else 0.0))
        result = StepResult(index, action, ok, message, points, points if ok else 0.0)
        results.append(result)
        if on_step is not None:
            on_step(result)
        if not ok and action == "expect" and step.get("stop"):
            break
    return results


def _execute(experiment, action: str, step: dict[str, Any]) -> tuple[bool, str]:
    if action == "spawn":
        definition = step.get("apparatus", "beaker_250")
        x = float(step.get("x", 320.0))
        y = float(step.get("y", 320.0))
        count = int(step.get("count", 1))
        created = experiment.spawn_apparatus(definition, x, y, count)
        if not created:
            return False, f"unknown apparatus {definition}"
        return True, f"{len(created)} x {definition} placed"

    if action == "select":
        vessel = _find_vessel(experiment, step.get("vessel"))
        if vessel is None:
            return False, "vessel not found"
        experiment.select(vessel.id)
        return True, f"selected {vessel.label}"

    if action == "add":
        vessel = _resolve(experiment, step)
        reagent_id = step.get("reagent")
        if not reagent_id:
            return False, "missing 'reagent'"
        amount = float(step.get("amount", 10.0))
        molarity = step.get("molarity")
        before = vessel.volume_ml
        experiment.add_reagent(vessel.id, reagent_id, amount, molarity)
        return True, f"{reagent_id} {amount:g} -> {vessel.label} ({vessel.volume_ml - before:+.1f} mL)"

    if action == "transfer":
        source = _resolve(experiment, step)
        target = _find_vessel(experiment, step.get("to"))
        if target is None:
            return False, "target vessel not found"
        volume = float(step.get("volume", 10.0))
        experiment.transfer(source.id, target.id, volume)
        return True, f"{volume:g} mL {source.label} -> {target.label}"

    if action == "seal":
        vessel = _resolve(experiment, step)
        experiment.seal(vessel.id)
        return True, f"sealed {vessel.label}"

    if action == "unseal":
        vessel = _resolve(experiment, step)
        experiment.unseal(vessel.id)
        return True, f"unsealed {vessel.label}"

    if action == "set_temp":
        vessel = _resolve(experiment, step)
        temperature = float(step.get("temp_c", 25.0))
        experiment.set_temp(vessel.id, temperature)
        return True, f"{vessel.label} set to {temperature:.1f} C"

    if action == "wait":
        seconds = float(step.get("seconds", 1.0))
        dt = float(step.get("dt", DEFAULT_STEP_SECONDS))
        steps = max(1, int(round(seconds / dt)))
        for _ in range(steps):
            experiment.step(dt)
        return True, f"advanced {seconds:g} s"

    if action == "expect":
        vessel = _resolve(experiment, step)
        ok, message = _check_expectation(vessel, step)
        return ok, message

    if action == "note":
        return True, str(step.get("message", ""))

    return False, f"unknown action '{action}'"


def script_passed(results: list[StepResult]) -> bool:
    return all(result.ok for result in results)


def script_score(results: list[StepResult]) -> tuple[float, float]:
    """(earned points, available points) for classroom-style grading."""
    return sum(result.earned for result in results), sum(result.points for result in results)


def report(results: list[StepResult]) -> str:
    lines = [str(result) for result in results]
    passed = sum(1 for result in results if result.ok)
    earned, total = script_score(results)
    percent = (earned / total * 100.0) if total else 100.0
    lines.append("")
    lines.append(
        f"{passed}/{len(results)} steps passed | score {earned:g}/{total:g} ({percent:.0f}%)"
    )
    return "\n".join(lines)
