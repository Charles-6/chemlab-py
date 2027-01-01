"""Apparatus silhouettes.

Every vessel shape is a union of polygons / circles.  The union is rasterised
once into an alpha mask; that mask both clips the liquid fill and provides a
single seamless glass outline, which is why overlapping primitives (flask neck
+ round body) do not show seams.
"""

from __future__ import annotations

import math

import pygame

from . import theme as T

_MASKS: dict[tuple[str, int, int], pygame.Surface] = {}
_OUTLINES: dict[tuple[str, int, int], tuple[tuple[int, int], ...]] = {}
_MASK_BY_KEY: dict[tuple[str, int, int], pygame.mask.Mask] = {}


# ---------------------------------------------------------------------------
# primitives
# ---------------------------------------------------------------------------
def _poly(points: list[tuple[float, float]]) -> tuple:
    return ("poly", tuple(points))


def _circle(cx: float, cy: float, r: float) -> tuple:
    return ("circle", (cx, cy, r))


def _rrect(x: float, y: float, w: float, h: float, radius: int) -> tuple:
    return ("rrect", (x, y, w, h), radius)


def _arc(cx: float, cy: float, r: float, a0: float, a1: float, steps: int = 10):
    pts = []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


# ---------------------------------------------------------------------------
# shape definitions
# ---------------------------------------------------------------------------
def _beaker(w: float, h: float) -> list[tuple]:
    r = min(7.0, w * 0.10)
    pts = [
        (2, 0), (w - 2, 0), (w - 2, h - r - 2),
        *_arc(w - r - 2, h - r - 2, r, 0, 90, 6),
        *_arc(r + 2, h - r - 2, r, 90, 180, 6),
        (2, h - r - 2),
    ]
    return [_poly(pts)]


def _erlenmeyer(w: float, h: float) -> list[tuple]:
    neck_l, neck_r = w * 0.34, w * 0.66
    shoulder = h * 0.34
    r = min(6.0, w * 0.08)
    pts = [
        (neck_l, 3), (neck_r, 3), (neck_r, shoulder),
        (w - 3, h - r - 3),
        *_arc(w - r - 3, h - r - 3, r, 0, 90, 6),
        *_arc(r + 3, h - r - 3, r, 90, 180, 6),
        (3, h - r - 3),
        (neck_l, shoulder),
    ]
    return [_poly(pts)]


def _round_flask(w: float, h: float) -> list[tuple]:
    r = min(w * 0.46, h * 0.36)
    cy = h - r - 3
    neck_w = w * 0.20
    return [
        _circle(w / 2, cy, r),
        _rrect(w / 2 - neck_w / 2, 2, neck_w, cy - 2, 0),
    ]


def _test_tube(w: float, h: float) -> list[tuple]:
    r = (w - 4) / 2
    cy = h - 2 - r
    pts = [(2, 0), (w - 2, 0), (w - 2, cy), *_arc(w / 2, cy, r, 0, 180, 12)]
    return [_poly(pts)]


def _grad_cylinder(w: float, h: float) -> list[tuple]:
    r = min(5.0, w * 0.14)
    pts = [
        (w * 0.28, 0), (w * 0.72, 0), (w * 0.72, h - r - 4),
        *_arc(w * 0.72 - r, h - r - 4, r, 0, 90, 5),
        *_arc(w * 0.28 + r, h - r - 4, r, 90, 180, 5),
        (w * 0.28, h - r - 4),
    ]
    return [_poly(pts)]


def _burette(w: float, h: float) -> list[tuple]:
    pts = [
        (w * 0.36, 0), (w * 0.64, 0), (w * 0.64, h - 14),
        (w * 0.56, h - 4), (w * 0.5, h), (w * 0.44, h - 4), (w * 0.36, h - 14),
    ]
    return [_poly(pts)]


def _pipette(w: float, h: float) -> list[tuple]:
    pts = [
        (w * 0.36, 0), (w * 0.64, 0), (w * 0.64, h - 22),
        (w * 0.55, h - 5), (w * 0.5, h), (w * 0.45, h - 5), (w * 0.36, h - 22),
    ]
    return [_poly(pts)]


def _volumetric(w: float, h: float) -> list[tuple]:
    body_r = w * 0.36
    cy = h - body_r - 3
    neck_w = w * 0.16
    # neck + a cone that blends into the body, then the round body itself.
    cone = _poly([
        (w / 2 - neck_w / 2, h * 0.26),
        (w / 2 + neck_w / 2, h * 0.26),
        (w / 2 + body_r * 0.75, cy),
        (w / 2 - body_r * 0.75, cy),
    ])
    return [
        _rrect(w / 2 - neck_w / 2, 2, neck_w, h * 0.30, 0),
        cone,
        _circle(w / 2, cy, body_r),
    ]


def _dewar(w: float, h: float) -> list[tuple]:
    return [_rrect(2, 4, w - 4, h - 6, 9)]


def _condenser(w: float, h: float) -> list[tuple]:
    return [_rrect(w * 0.28, 2, w * 0.44, h - 6, 7)]


def _grinder(w: float, h: float) -> list[tuple]:
    r = w * 0.44
    cy = h * 0.34
    pts = [(2, cy), *_arc(w / 2, cy, r, 180, 0, 14)]
    return [_poly(pts)]


_BUILDERS = {
    "beaker_250": _beaker,
    "erlenmeyer_250": _erlenmeyer,
    "round_flask": _round_flask,
    "test_tube": _test_tube,
    "grad_cylinder": _grad_cylinder,
    "burette": _burette,
    "pipette": _pipette,
    "volumetric_flask": _volumetric,
    "dewar_flask": _dewar,
    "condenser": _condenser,
    "grinder": _grinder,
}


# ---------------------------------------------------------------------------
# masks & outlines
# ---------------------------------------------------------------------------
def body_mask(type_id: str, w: int, h: int) -> pygame.Surface:
    key = (type_id, w, h)
    cached = _MASKS.get(key)
    if cached is not None:
        return cached

    builder = _BUILDERS.get(type_id)
    surf = pygame.Surface((max(1, w), max(1, h)), pygame.SRCALPHA)
    if builder is None:
        pygame.draw.rect(surf, (255, 255, 255, 255), (2, 0, max(1, w - 4), max(1, h - 2)), border_radius=6)
    else:
        for part in builder(w, h):
            kind = part[0]
            if kind == "poly":
                pygame.draw.polygon(surf, (255, 255, 255, 255), part[1])
            elif kind == "circle":
                cx, cy, r = part[1]
                pygame.draw.circle(surf, (255, 255, 255, 255), (int(cx), int(cy)), int(r))
            elif kind == "rrect":
                x, y, rw, rh = part[1]
                pygame.draw.rect(
                    surf, (255, 255, 255, 255),
                    (int(x), int(y), int(rw), int(rh)),
                    border_radius=part[2] if len(part) > 2 else 0,
                )
    _MASKS[key] = surf
    return surf


def body_mask_obj(type_id: str, w: int, h: int) -> pygame.mask.Mask:
    key = (type_id, w, h)
    cached = _MASK_BY_KEY.get(key)
    if cached is not None:
        return cached
    mask = pygame.mask.from_surface(body_mask(type_id, w, h), 127)
    _MASK_BY_KEY[key] = mask
    return mask


def body_outline(type_id: str, w: int, h: int) -> tuple[tuple[int, int], ...]:
    key = (type_id, w, h)
    cached = _OUTLINES.get(key)
    if cached is not None:
        return cached
    try:
        points = tuple(body_mask_obj(type_id, w, h).outline())
    except ValueError:
        points = ()
    _OUTLINES[key] = points
    return points


# ---------------------------------------------------------------------------
# liquid & sediment rendering
# ---------------------------------------------------------------------------
def render_liquid(
    type_id: str,
    w: int,
    h: int,
    fill_ratio: float,
    rgba: tuple[int, int, int, int],
    *,
    phase: float = 0.0,
    bubbles: int = 0,
    bubble_speed: float = 1.0,
) -> pygame.Surface:
    """A shape-masked liquid column with a meniscus and rising bubbles."""
    w, h = max(1, w), max(1, h)
    fill = max(0.0, min(0.98, fill_ratio))
    fill_h = max(2, int(h * fill))
    surf = pygame.Surface((w, h), pygame.SRCALPHA)

    top = h - fill_h
    pygame.draw.rect(surf, rgba, (0, top, w, fill_h))

    # meniscus: brighter band along the surface
    lighter = (
        min(255, rgba[0] + 45),
        min(255, rgba[1] + 45),
        min(255, rgba[2] + 45),
        min(255, rgba[3] + 40),
    )
    pygame.draw.rect(surf, lighter, (0, top, w, max(1, int(h * 0.012))))

    if bubbles > 0:
        for index in range(bubbles):
            speed = (26.0 if bubble_speed > 1.5 else 17.0) * bubble_speed
            travel = (phase * speed + index * 13.7) % max(1.0, fill_h - 3)
            bx = int((index * 37 + 11) % max(1, w - 5)) + 2
            by = int(h - 2 - travel)
            radius = 2 if index % 3 else 3
            pygame.draw.circle(surf, (245, 250, 255, 200), (bx, by), radius)
            pygame.draw.circle(surf, (186, 230, 253, 120), (bx, by), radius, width=1)

    # clip to the glass silhouette
    surf.blit(body_mask(type_id, w, h), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return surf


def render_sediment(
    type_id: str,
    w: int,
    h: int,
    solid_mass_g: float,
    colour: tuple[int, int, int],
) -> pygame.Surface:
    """A small mound of undissolved solid at the bottom of the vessel."""
    w, h = max(1, w), max(1, h)
    thickness = max(2, min(int(h * 0.11), 3 + int(math.sqrt(max(0.0, solid_mass_g)) * 3)))
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    base = h - 3
    pts = []
    steps = 12
    for i in range(steps + 1):
        x = (w - 6) * i / steps + 3
        bump = math.sin(i / steps * math.pi) * thickness * 0.9
        pts.append((x, base - thickness - bump))
    pts += [(w - 3, base), (3, base)]
    pygame.draw.polygon(surf, colour, pts)
    for i in range(6):
        cx = 5 + (i * 31) % max(1, w - 10)
        cy = base - thickness // 2 - (i % 2) * 2
        pygame.draw.circle(surf, T.lighten(colour, 0.12), (cx, cy), 1 + i % 2)
    surf.blit(body_mask(type_id, w, h), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return surf


def draw_tint(screen: pygame.Surface, type_id: str, rect: pygame.Rect) -> None:
    """Faint glass fill (drawn *under* the liquid)."""
    w, h = max(1, rect.width), max(1, rect.height)
    mask = body_mask(type_id, w, h)
    tint = pygame.Surface((w, h), pygame.SRCALPHA)
    tint.fill((15, 23, 42, 40))
    tint.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    screen.blit(tint, rect.topleft)


def draw_outline(
    screen: pygame.Surface,
    type_id: str,
    rect: pygame.Rect,
    *,
    colour: tuple[int, int, int] = T.GLASS,
    width: int = 2,
) -> None:
    """Stroke the union outline (drawn *over* the liquid)."""
    points = body_outline(type_id, max(1, rect.width), max(1, rect.height))
    if len(points) > 2:
        shifted = [(rect.x + x, rect.y + y) for x, y in points]
        pygame.draw.lines(screen, colour, True, shifted, width)


def draw_glass(
    screen: pygame.Surface,
    type_id: str,
    rect: pygame.Rect,
    *,
    outline: tuple[int, int, int] = T.GLASS,
    width: int = 2,
) -> None:
    """Tint + outline in one call (used for empty vessels)."""
    draw_tint(screen, type_id, rect)
    draw_outline(screen, type_id, rect, colour=outline, width=width)


def interior_rect(type_id: str, rect: pygame.Rect) -> pygame.Rect:
    mask = body_mask_obj(type_id, rect.width, rect.height)
    bounds = mask.get_bounding_rects()
    if not bounds:
        return rect
    box = bounds[0]
    return pygame.Rect(rect.x + box.x, rect.y + box.y, box.width, box.height)
