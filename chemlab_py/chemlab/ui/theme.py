"""Colours, fonts and text helpers.

Formulas are stored as ASCII (``H2SO4``) and rendered with real subscripts, so
the app never depends on a font shipping U+2080..U+2089 or U+00B7.
"""

from __future__ import annotations

import os
from pathlib import Path

import pygame

# ---------------------------------------------------------------------------
# palette (slate / sky, matching the original Tailwind theme)
# ---------------------------------------------------------------------------
BG = (9, 13, 22)
BG_DEEP = (5, 8, 14)
PANEL = (15, 23, 42)
PANEL_2 = (23, 33, 54)
PANEL_3 = (30, 41, 59)
PANEL_4 = (41, 55, 78)
BORDER = (51, 65, 85)
BORDER_SOFT = (30, 41, 59)
WHITE = (248, 250, 252)
TEXT = (226, 232, 240)
TEXT_DIM = (148, 163, 184)
TEXT_FAINT = (100, 116, 139)
SKY = (56, 189, 248)
SKY_DEEP = (2, 132, 199)
INDIGO = (129, 140, 248)
EMERALD = (52, 211, 153)
EMERALD_DEEP = (16, 185, 129)
AMBER = (245, 158, 11)
ROSE = (244, 63, 94)
CYAN = (34, 211, 238)
VIOLET = (167, 139, 250)
GLASS = (203, 213, 225)

MONO_FILES = ("consola.ttf", "cour.ttf", "lucon.ttf", "DejaVuSansMono.ttf", "Menlo.ttc")
SANS_FILES = ("segoeui.ttf", "tahoma.ttf", "arial.ttf", "calibri.ttf", "DejaVuSans.ttf", "Helvetica.ttc")

_MAX_CACHE = 4096


def _font_directories() -> tuple[Path, ...]:
    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    return (
        windir / "Fonts",
        Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
        Path("/usr/share/fonts/truetype/dejavu"),
        Path("/usr/share/fonts/truetype/liberation"),
        Path("/System/Library/Fonts"),
    )


def _find_font(files: tuple[str, ...]) -> str | None:
    """Resolve a font file by explicit path.

    ``pygame.font.match_font`` is deliberately avoided: on some Windows
    installs its registry enumeration raises ``TypeError`` inside
    ``initsysfonts_win32`` and takes the whole app down.
    """
    for directory in _font_directories():
        for name in files:
            candidate = directory / name
            try:
                if candidate.is_file():
                    return str(candidate)
            except OSError:
                continue
    return None


class FontBook:
    """Cached font lookup + cached text rendering."""

    def __init__(self) -> None:
        self._paths: dict[bool, str | None] = {}
        self._fonts: dict[tuple[int, bool, bool], pygame.font.Font] = {}
        self._surfaces: dict[tuple, pygame.Surface] = {}

    # ------------------------------------------------------------------ fonts
    def _resolve(self, mono: bool) -> str | None:
        if mono in self._paths:
            return self._paths[mono]
        path = _find_font(MONO_FILES if mono else SANS_FILES)
        self._paths[mono] = path
        return path

    def font(self, size: int, bold: bool = False, mono: bool = False) -> pygame.font.Font:
        key = (size, bold, mono)
        cached = self._fonts.get(key)
        if cached is not None:
            return cached
        path = self._resolve(mono)
        font = pygame.font.Font(path, size)
        font.set_bold(bold)
        self._fonts[key] = font
        return font

    # ------------------------------------------------------------------ text
    def surface(
        self,
        text: str,
        size: int = 13,
        color: tuple[int, int, int] = TEXT,
        bold: bool = False,
        mono: bool = False,
    ) -> pygame.Surface:
        key = (text, size, color, bold, mono)
        cached = self._surfaces.get(key)
        if cached is not None:
            return cached
        surf = self.font(size, bold, mono).render(text, True, color)
        if len(self._surfaces) > _MAX_CACHE:
            self._surfaces.clear()
        self._surfaces[key] = surf
        return surf

    def width(self, text: str, size: int = 13, bold: bool = False, mono: bool = False) -> int:
        return self.font(size, bold, mono).size(text)[0]

    def height(self, size: int = 13, bold: bool = False, mono: bool = False) -> int:
        return self.font(size, bold, mono).get_height()

    def draw(
        self,
        target: pygame.Surface,
        text: str,
        pos: tuple[int, int],
        size: int = 13,
        color: tuple[int, int, int] = TEXT,
        bold: bool = False,
        mono: bool = False,
        align: str = "left",
        valign: str = "top",
    ) -> pygame.Rect:
        surf = self.surface(text, size, color, bold, mono)
        rect = surf.get_rect()
        x, y = pos
        if align == "center":
            rect.centerx = x
        elif align == "right":
            rect.right = x
        else:
            rect.left = x
        if valign == "center":
            rect.centery = y
        elif valign == "bottom":
            rect.bottom = y
        target.blit(surf, rect)
        return rect

    # --------------------------------------------------------------- formulas
    def formula_width(self, text: str, size: int = 13, bold: bool = False) -> int:
        sub_size = max(8, int(size * 0.72))
        total = 0
        for ch in text:
            if ch.isdigit():
                total += self.width(ch, sub_size, bold)
            else:
                total += self.width(ch, size, bold)
        return total

    def formula(
        self,
        target: pygame.Surface,
        text: str,
        pos: tuple[int, int],
        size: int = 13,
        color: tuple[int, int, int] = TEXT,
        sub_color: tuple[int, int, int] | None = None,
        bold: bool = False,
        align: str = "left",
        valign: str = "top",
    ) -> pygame.Rect:
        """Render ``H2SO4`` with subscripted digits, e.g. H<sub>2</sub>SO<sub>4</sub>."""
        sub_size = max(8, int(size * 0.72))
        total_w = self.formula_width(text, size, bold)
        top = self.height(size, bold)
        x, y = pos
        if align == "center":
            x -= total_w // 2
        elif align == "right":
            x -= total_w
        if valign == "center":
            y -= top // 2
        elif valign == "bottom":
            y -= top

        sub_color = sub_color or color
        cursor = x
        for ch in text:
            if ch.isdigit():
                surf = self.surface(ch, sub_size, sub_color, bold)
                target.blit(surf, (cursor, y + int(size * 0.28)))
                cursor += surf.get_width()
            else:
                surf = self.surface(ch, size, color, bold)
                target.blit(surf, (cursor, y))
                cursor += surf.get_width()
        return pygame.Rect(x, y, total_w, top)


# ---------------------------------------------------------------------------
# gradients
# ---------------------------------------------------------------------------
def vertical_gradient(
    size: tuple[int, int],
    top: tuple[int, int, int],
    bottom: tuple[int, int, int],
) -> pygame.Surface:
    width, height = size
    surf = pygame.Surface((1, max(1, height)))
    for y in range(max(1, height)):
        t = y / max(1, height - 1)
        surf.set_at(
            (0, y),
            (
                int(top[0] + (bottom[0] - top[0]) * t),
                int(top[1] + (bottom[1] - top[1]) * t),
                int(top[2] + (bottom[2] - top[2]) * t),
            ),
        )
    return pygame.transform.scale(surf, (max(1, width), max(1, height)))


def radial_gradient(
    size: tuple[int, int],
    centre: tuple[float, float],
    inner: tuple[int, int, int],
    outer: tuple[int, int, int],
    radius: float,
) -> pygame.Surface:
    """A cheap radial vignette built from concentric circles."""
    width, height = size
    surf = pygame.Surface((width, height))
    surf.fill(outer)
    steps = 48
    for i in range(steps, 0, -1):
        t = i / steps
        r = int(radius * t)
        if r <= 0:
            continue
        colour = (
            int(outer[0] + (inner[0] - outer[0]) * (1 - t)),
            int(outer[1] + (inner[1] - outer[1]) * (1 - t)),
            int(outer[2] + (inner[2] - outer[2]) * (1 - t)),
        )
        pygame.draw.circle(surf, colour, (int(centre[0]), int(centre[1])), r)
    return surf


def with_alpha(colour: tuple[int, int, int], alpha: int) -> tuple[int, int, int, int]:
    return (colour[0], colour[1], colour[2], alpha)


def mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def lighten(colour: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    return mix(colour, WHITE, amount)


def darken(colour: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    return mix(colour, (0, 0, 0), amount)
