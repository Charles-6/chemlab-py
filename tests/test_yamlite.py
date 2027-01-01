"""Tests for the small YAML subset used by experiment scripts."""

from __future__ import annotations

from pathlib import Path

import pytest

from chemcore import yamlite

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_parses_a_script_shape():
    text = """
    name: demo
    steps:
      - action: add
        reagent: hcl
        amount: 10          # trailing comment
      - action: expect
        ph_between: [3, 8]
        concentration_above:
          ag+: 0.01
    """
    data = yamlite.loads(text)
    assert data["name"] == "demo"
    assert data["steps"][0] == {"action": "add", "reagent": "hcl", "amount": 10}
    assert data["steps"][1]["ph_between"] == [3, 8]
    assert data["steps"][1]["concentration_above"] == {"ag+": 0.01}


def test_scalar_types():
    data = yamlite.loads(
        "i: 1\nf: 2.5\nb: true\noff_flag: no\nquoted: 'x: y'\nempty: null\ns: hello world"
    )
    assert data["i"] == 1
    assert data["f"] == 2.5
    assert data["b"] is True
    assert data["off_flag"] is False
    assert data["quoted"] == "x: y"
    assert data["empty"] is None
    assert data["s"] == "hello world"


def test_inline_map():
    data = yamlite.loads("m: {a: 1, b: two}")
    assert data["m"] == {"a": 1, "b": "two"}


def test_tabs_are_rejected():
    with pytest.raises(yamlite.YamlError):
        yamlite.loads("a:\n\tb: 1")


def test_empty_document():
    assert yamlite.loads("") == {}


def test_crlf_and_blank_lines():
    data = yamlite.loads("name: x\r\n\r\nsteps:\r\n  - action: note\r\n")
    assert data["name"] == "x"
    assert data["steps"] == [{"action": "note"}]


def test_real_example_loads():
    data = yamlite.load(EXAMPLES / "carbonate_demo.yaml")
    assert data["name"].startswith("Carbonate")
    assert len(data["steps"]) == 9
    points = sum(step.get("points", 0) for step in data["steps"])
    assert points == 25


def test_dumps_roundtrip():
    data = {"name": "x", "steps": [{"action": "add", "amount": 5}]}
    text = yamlite.dumps(data)
    assert yamlite.loads(text) == data
