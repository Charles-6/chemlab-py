"""Tiny chemical-formula parser used for molar masses and element filters."""

from __future__ import annotations

import re

from .elements import ELEMENT_BY_SYMBOL

_TOKEN = re.compile(r"([A-Z][a-z]?|\(|\)|\d+|\u00b7|\*)")
_SPLIT = re.compile(r"[\u00b7*]")
_SUBSCRIPT = str.maketrans("0123456789", "\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089")
_SUPERSCRIPT = str.maketrans("0123456789+-", "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b")


def display_formula(formula: str, charge: int = 0) -> str:
    """Format a stored ASCII formula for compact UI display."""
    rendered = formula.translate(_SUBSCRIPT)
    if charge:
        magnitude = "" if abs(charge) == 1 else str(abs(charge))
        sign = "+" if charge > 0 else "-"
        rendered += (magnitude + sign).translate(_SUPERSCRIPT)
    return rendered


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
