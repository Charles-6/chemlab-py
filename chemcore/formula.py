"""Tiny chemical-formula parser used for molar masses and element filters."""

from __future__ import annotations

import re

from .elements import ELEMENT_BY_SYMBOL

_TOKEN = re.compile(r"([A-Z][a-z]?|\(|\)|\d+|\u00b7|\*)")
_SPLIT = re.compile(r"[\u00b7*]")


def _parse_part(formula: str) -> dict[str, int]:
    tokens = _TOKEN.findall(formula)
    if not tokens or "".join(tokens) != formula:
        raise ValueError(f"cannot parse formula: {formula!r}")
    stack: list[dict[str, int]] = [{}]
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token == "(":
            stack.append({})
        elif token == ")":
            if len(stack) <= 1:
                raise ValueError(f"unbalanced formula: {formula!r}")
            group = stack.pop()
            multiplier = 1
            if index + 1 < len(tokens) and tokens[index + 1].isdigit():
                multiplier = int(tokens[index + 1])
                index += 1
            for symbol, count in group.items():
                stack[-1][symbol] = stack[-1].get(symbol, 0) + count * multiplier
        elif token.isdigit():
            raise ValueError(f"dangling multiplier in formula: {formula!r}")
        else:
            symbol = token
            if symbol not in ELEMENT_BY_SYMBOL:
                raise ValueError(f"unknown element {symbol!r} in {formula!r}")
            multiplier = 1
            if index + 1 < len(tokens) and tokens[index + 1].isdigit():
                multiplier = int(tokens[index + 1])
                index += 1
            stack[-1][symbol] = stack[-1].get(symbol, 0) + multiplier
        index += 1
    if len(stack) != 1:
        raise ValueError(f"unbalanced formula: {formula!r}")
    return {symbol: count for symbol, count in stack[0].items() if count}


def parse_formula(formula: str) -> dict[str, int]:
    """Return element -> atom count, supporting parentheses and hydrates."""
    total: dict[str, int] = {}
    for part in _SPLIT.split(formula):
        part = part.strip()
        if not part:
            continue
        match = re.match(r"^(\d+)(.*)$", part)
        multiplier = 1
        if match:
            multiplier = int(match.group(1))
            part = match.group(2)
        for symbol, count in _parse_part(part).items():
            total[symbol] = total.get(symbol, 0) + count * multiplier
    return total


def molar_mass(formula: str) -> float:
    """Sum of standard atomic weights, in g/mol."""
    total = 0.0
    for symbol, count in parse_formula(formula).items():
        total += ELEMENT_BY_SYMBOL[symbol].atomic_mass * count
    return total


def elements_in(formula: str) -> frozenset[str]:
    try:
        return frozenset(parse_formula(formula))
    except ValueError:
        return frozenset()
