"""A deliberately small YAML subset reader for experiment scripts.

PyYAML is not a dependency of this project, and the scripting format only needs
a narrow slice of YAML: block mappings, block sequences, scalars, inline lists
and inline maps.  Tabs are rejected (YAML forbids them for indentation) and
multi-line scalars/anchors are not supported - the error messages say so.

Supported example::

    name: Carbonate + acid
    steps:
      - action: add
        reagent: hcl
        amount: 10          # trailing comment
        molarity: 1.0
      - action: expect
        ph_between: [3, 8]
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable


class YamlError(ValueError):
    pass


def _strip_comment(text: str) -> str:
    quote: str | None = None
    for index, char in enumerate(text):
        if quote:
            if char == quote:
                quote = None
        elif char in ("'", '"'):
            quote = char
        elif char == "#":
            return text[:index]
    return text


def _prepare(text: str) -> list[tuple[int, str]]:
    lines: list[tuple[int, str]] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise YamlError(f"line {number}: tabs are not allowed for indentation")
        stripped = _strip_comment(raw).rstrip()
        if not stripped.strip():
            continue
        indent = len(stripped) - len(stripped.lstrip(" "))
        lines.append((indent, stripped.strip()))
    return lines


def _split_key(text: str) -> tuple[str, str, bool]:
    quote: str | None = None
    for index, char in enumerate(text):
        if quote:
            if char == quote:
                quote = None
        elif char in ("'", '"'):
            quote = char
        elif char == ":":
            if index + 1 == len(text) or text[index + 1] == " ":
                return text[:index].strip(), text[index + 1:].strip(), True
    return text.strip(), "", False


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def _scalar(text: str) -> Any:
    text = text.strip()
    if not text:
        return None
    if text[0] in ("'", '"'):
        return _unquote(text)
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_scalar(part) for part in _split_inline(inner)]
    if text.startswith("{") and text.endswith("}"):
        inner = text[1:-1].strip()
        result: dict[str, Any] = {}
        if inner:
            for part in _split_inline(inner):
                key, rest, found = _split_key(part.strip())
                result[key] = _scalar(rest) if found else None
        return result
    lowered = text.lower()
    if lowered in ("true", "yes", "on"):
        return True
    if lowered in ("false", "no", "off"):
        return False
    if lowered in ("null", "~", "none"):
        return None
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        pass
    return text


def _split_inline(text: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    quote: str | None = None
    current = ""
    for char in text:
        if quote:
            current += char
            if char == quote:
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
            current += char
        elif char in "[{":
            depth += 1
            current += char
        elif char in "]}":
            depth -= 1
            current += char
        elif char == "," and depth == 0:
            parts.append(current.strip())
            current = ""
        else:
            current += char
    if current.strip():
        parts.append(current.strip())
    return parts


def _parse_block(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[Any, int]:
    if index >= len(lines):
        return None, index
    if lines[index][1].startswith("-"):
        return _parse_sequence(lines, index, indent)
    return _parse_mapping(lines, index, indent)


def _parse_mapping(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[dict[str, Any], int]:
    result: dict[str, Any] = {}
    while index < len(lines):
        line_indent, text = lines[index]
        if line_indent < indent or (line_indent == indent and text.startswith("-")):
            break
        if line_indent > indent:
            raise YamlError(f"unexpected indentation near '{text}'")
        key, rest, found = _split_key(text)
        if not found:
            raise YamlError(f"expected 'key: value' near '{text}'")
        index += 1
        if rest:
            result[key] = _scalar(rest)
            continue
        if index < len(lines) and lines[index][0] > line_indent:
            value, index = _parse_block(lines, index, lines[index][0])
            result[key] = value
        else:
            result[key] = None
    return result, index


def _parse_sequence(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[list[Any], int]:
    items: list[Any] = []
    while index < len(lines):
        line_indent, text = lines[index]
        if line_indent != indent or not text.startswith("-"):
            break
        rest = text[1:].strip()
        index += 1
        if not rest:
            if index < len(lines) and lines[index][0] > line_indent:
                value, index = _parse_block(lines, index, lines[index][0])
                items.append(value)
            else:
                items.append(None)
            continue

        if _split_key(rest)[2]:
            item: dict[str, Any] = {}
            key, inline, _found = _split_key(rest)
            if inline:
                item[key] = _scalar(inline)
            elif index < len(lines) and lines[index][0] > line_indent:
                value, index = _parse_block(lines, index, lines[index][0])
                item[key] = value
            else:
                item[key] = None
            if index < len(lines) and lines[index][0] > line_indent and not lines[index][1].startswith("-"):
                more, index = _parse_mapping(lines, index, lines[index][0])
                item.update(more)
            items.append(item)
        else:
            items.append(_scalar(rest))
    return items, index


def loads(text: str) -> Any:
    lines = _prepare(text)
    if not lines:
        return {}
    value, index = _parse_block(lines, 0, lines[0][0])
    if index != len(lines):
        raise YamlError(f"could not parse line {index + 1}: {lines[index][1]}")
    return value


def load(path: Path | str) -> Any:
    return loads(Path(path).read_text(encoding="utf-8"))


def dumps(data: Any, indent: int = 0) -> str:  # pragma: no cover - only for debugging
    """Minimal writer used by tests/debugging, not by the app."""
    pad = " " * indent
    if isinstance(data, dict):
        lines = []
        for key, value in data.items():
            if isinstance(value, (dict, list)):
                lines.append(f"{pad}{key}:")
                lines.append(dumps(value, indent + 2))
            else:
                lines.append(f"{pad}{key}: {_dump_scalar(value)}")
        return "\n".join(lines)
    if isinstance(data, list):
        lines = []
        for item in data:
            if isinstance(item, dict):
                body = dumps(item, indent + 2).splitlines()
                lines.append(f"{pad}- {body[0].strip()}")
                lines.extend(body[1:])
            else:
                lines.append(f"{pad}- {_dump_scalar(item)}")
        return "\n".join(lines)
    return f"{pad}{_dump_scalar(data)}"


def _dump_scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "null"
    if isinstance(value, Iterable) and not isinstance(value, (str, bytes)):
        return "[" + ", ".join(_dump_scalar(item) for item in value) + "]"
    return str(value)
