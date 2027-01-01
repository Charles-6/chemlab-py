"""Immediate-mode widgets for pygame.

Everything is drawn and handled in one call, state lives in a single ``UI``
instance, and widget identity is an explicit string id.  That keeps the panel
code declarative: no retained widget tree, no layout engine, no callbacks to
forget.
"""

from __future__ import annotations

import math

import pygame

from . import theme as T


class UI:
    def __init__(self, screen: pygame.Surface, fonts: T.FontBook) -> None:
        self.screen = screen
        self.fonts = fonts
        self.mouse = (0, 0)
        self.mouse_down = False
        self.clicks: list[tuple[int, int]] = []
        self.wheel = 0
        self.keys: list[pygame.event.Event] = []
        self.focus: str | None = None
        self.buffer: str = ""
        self.scroll: dict[str, float] = {}
        self._active: str | None = None
        self._click_used = False
        self._tooltip: str | None = None
        self.dt = 0.0

    # ------------------------------------------------------------- lifecycle
    def begin(self, events: list[pygame.event.Event], dt: float) -> None:
        self.clicks.clear()
        self.keys.clear()
        self.wheel = 0
        self._click_used = False
        self._tooltip = None
        self.dt = dt
        self.mouse = pygame.mouse.get_pos()
        # Button state is event-driven (not polled) so that synthetic events in
        # tests and real input behave identically.  Losing focus releases it.
        for event in events:
            if event.type == pygame.MOUSEMOTION:
                self.mouse = event.pos
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.mouse = event.pos
                self.mouse_down = True
                self.clicks.append(event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.mouse = event.pos
                self.mouse_down = False
            elif event.type == pygame.WINDOWFOCUSLOST:
                self.mouse_down = False
            elif event.type == pygame.MOUSEWHEEL:
                self.wheel += event.y
            elif event.type == pygame.KEYDOWN:
                self.keys.append(event)

        if not self.mouse_down:
            self._active = None

    def end(self) -> None:
        # A click that no widget claimed blurs the focused text field.
        if self.clicks and not self._click_used:
            self.blur()
        if self._tooltip:
            self._draw_tooltip(self._tooltip)

    # ------------------------------------------------------------------ input
    def clicked(self, rect: pygame.Rect, *, consume: bool = True) -> bool:
        for pos in self.clicks:
            if rect.collidepoint(pos):
                if consume:
                    if self._click_used:
                        return False
                    self._click_used = True
                return True
        return False

    def click_inside(self, rect: pygame.Rect) -> bool:
        return any(rect.collidepoint(p) for p in self.clicks)

    def take_click(self, rect: pygame.Rect) -> bool:
        """Claim a click inside ``rect`` unless a widget already claimed it."""
        if self._click_used or not self.click_inside(rect):
            return False
        self._click_used = True
        return True

    def hovered(self, rect: pygame.Rect) -> bool:
        return rect.collidepoint(self.mouse)

    def blur(self) -> None:
        self.focus = None
        self.buffer = ""

    def key_pressed(self, key: int) -> bool:
        return any(k.key == key for k in self.keys)

    def char_keys(self) -> list[str]:
        out = []
        for k in self.keys:
            if k.unicode and k.unicode.isprintable():
                out.append(k.unicode)
        return out

    def tooltip(self, text: str) -> None:
        self._tooltip = text

    # ---------------------------------------------------------------- drawing
    def panel(
        self,
        rect: pygame.Rect,
        fill: tuple[int, int, int] = T.PANEL,
        border: tuple[int, int, int] | None = T.BORDER,
        radius: int = 12,
        width: int = 1,
    ) -> None:
        pygame.draw.rect(self.screen, fill, rect, border_radius=radius)
        if border is not None and width > 0:
            pygame.draw.rect(self.screen, border, rect, width=width, border_radius=radius)

    def label(
        self,
        text: str,
        pos: tuple[int, int],
        size: int = 12,
        color: tuple[int, int, int] = T.TEXT,
        bold: bool = False,
        mono: bool = False,
        align: str = "left",
        valign: str = "center",
    ) -> pygame.Rect:
        return self.fonts.draw(
            self.screen, text, pos, size, color, bold, mono, align, valign
        )

    def formula(
        self,
        text: str,
        pos: tuple[int, int],
        size: int = 13,
        color: tuple[int, int, int] = T.TEXT,
        sub_color: tuple[int, int, int] | None = None,
        bold: bool = False,
        align: str = "left",
        valign: str = "center",
    ) -> pygame.Rect:
        return self.fonts.formula(
            self.screen, text, pos, size, color, sub_color, bold, align, valign
        )

    def button(
        self,
        rect: pygame.Rect,
        text: str,
        *,
        variant: str = "ghost",
        active: bool = False,
        enabled: bool = True,
        size: int = 12,
        bold: bool = False,
        mono: bool = False,
        icon: str | None = None,
    ) -> bool:
        """Draw a button and return True when clicked this frame."""
        palette = {
            "primary": (T.SKY_DEEP, T.SKY_DEEP, T.WHITE),
            "sky": (T.SKY, T.SKY, T.BG),
            "ghost": (T.PANEL_3, T.PANEL_4, T.TEXT),
            "success": ((16, 84, 62), T.EMERALD_DEEP, T.EMERALD),
            "danger": ((69, 26, 40), (190, 18, 60), T.ROSE),
            "warning": ((82, 57, 12), (217, 119, 6), T.AMBER),
            "indigo": ((49, 46, 129), T.INDIGO, T.WHITE),
            "plain": (T.PANEL, T.BORDER, T.TEXT_DIM),
        }
        base, hover, fg = palette.get(variant, palette["ghost"])
        hovered = enabled and self.hovered(rect)
        if not enabled:
            fill, text_color = T.PANEL, T.TEXT_FAINT
        elif active:
            fill, text_color = hover, fg
        else:
            fill = T.mix(base, hover, 0.55) if hovered else base
            text_color = fg
        pygame.draw.rect(self.screen, fill, rect, border_radius=8)
        border = T.mix(hover, T.WHITE, 0.15) if hovered and enabled else T.mix(base, T.WHITE, 0.08)
        pygame.draw.rect(self.screen, border, rect, width=1, border_radius=8)

        label = text
        width = self.fonts.width(label, size, bold, mono)
        x = rect.centerx
        if icon:
            icon_w = self.fonts.width(icon, size, True)
            total = icon_w + 4 + width
            ix = rect.centerx - total // 2
            self.fonts.draw(
                self.screen, icon, (ix, rect.centery), size, text_color, True, False,
                "left", "center",
            )
            x = ix + icon_w + 4 + width // 2
        if label:
            self.fonts.draw(
                self.screen, label, (x, rect.centery), size, text_color, bold, mono,
                "center", "center",
            )
        clicked = enabled and self.clicked(rect)
        return clicked

    def chip(
        self,
        rect: pygame.Rect,
        text: str,
        *,
        active: bool = False,
        size: int = 11,
        colour: tuple[int, int, int] = T.SKY,
    ) -> bool:
        hovered = self.hovered(rect)
        if active:
            fill, fg = colour, T.BG
        elif hovered:
            fill, fg = T.PANEL_4, T.TEXT
        else:
            fill, fg = T.PANEL_3, T.TEXT_DIM
        pygame.draw.rect(self.screen, fill, rect, border_radius=6)
        self.fonts.draw(self.screen, text, rect.center, size, fg, active, False, "center", "center")
        return self.clicked(rect)

    # ------------------------------------------------------------ number field
    def number_field(
        self,
        widget_id: str,
        rect: pygame.Rect,
        value: float,
        *,
        step: float = 0.01,
        lo: float = 0.0,
        hi: float = 1e9,
        decimals: int = 2,
        suffix: str = "",
        size: int = 12,
    ) -> float:
        focused = self.focus == widget_id
        hovered = self.hovered(rect)

        if self.clicked(rect):
            self.focus = widget_id
            # Start empty so the first keystroke replaces the old value, like a
            # native number input with its content selected.
            self.buffer = ""
            focused = True

        if focused:
            commit = False
            cancel = False
            for event in self.keys:
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    commit = True
                    break
                if event.key == pygame.K_ESCAPE:
                    cancel = True
                    break
                if event.key == pygame.K_BACKSPACE:
                    self.buffer = self.buffer[:-1]
                elif event.unicode and (event.unicode.isdigit() or event.unicode in ".-"):
                    if len(self.buffer) < 12:
                        self.buffer += event.unicode

            if cancel:
                self.blur()
                return value

            if hovered and self.wheel:
                try:
                    base = float(self.buffer or value)
                except ValueError:
                    base = value
                self.buffer = f"{_clamp(base + self.wheel * step, lo, hi):.{decimals}f}"

            try:
                parsed = float(self.buffer) if self.buffer not in ("", "-", ".") else value
            except ValueError:
                parsed = value
            value = _clamp(parsed, lo, hi)

            if commit:
                # Keep the typed value, drop the edit state.
                self.buffer = ""
                self.focus = None

        focused = self.focus == widget_id

        bg = T.PANEL_2 if not hovered else T.PANEL_3
        pygame.draw.rect(self.screen, bg, rect, border_radius=7)
        border = T.SKY if focused else (T.BORDER if hovered else T.BORDER_SOFT)
        pygame.draw.rect(self.screen, border, rect, width=1, border_radius=7)

        if focused and self.buffer:
            display, colour = self.buffer, T.WHITE
        else:
            display = f"{value:.{decimals}f}"
            colour = T.TEXT_DIM if focused else T.WHITE
        text_x = rect.left + 8
        self.fonts.draw(
            self.screen, display, (text_x, rect.centery), size, colour, True, True,
            "left", "center",
        )
        if suffix:
            self.fonts.draw(
                self.screen, suffix, (rect.right - 6, rect.centery), size - 1,
                T.TEXT_FAINT, False, False, "right", "center",
            )
        if focused and self.buffer and (pygame.time.get_ticks() // 500) % 2 == 0:
            caret_x = text_x + self.fonts.width(display, size, True, True) + 1
            pygame.draw.line(
                self.screen, T.SKY, (caret_x, rect.top + 5), (caret_x, rect.bottom - 5), 1
            )
        return value

    # ----------------------------------------------------------------- slider
    def slider(
        self,
        widget_id: str,
        rect: pygame.Rect,
        value: float,
        lo: float,
        hi: float,
        *,
        step: float = 1.0,
    ) -> float:
        track = pygame.Rect(rect.left, rect.centery - 2, rect.width, 4)
        pygame.draw.rect(self.screen, T.PANEL_3, track, border_radius=2)
        t = 0.0 if hi <= lo else _clamp((value - lo) / (hi - lo), 0.0, 1.0)
        filled = pygame.Rect(track.left, track.top, int(track.width * t), track.height)
        pygame.draw.rect(self.screen, T.SKY, filled, border_radius=2)

        knob_x = track.left + int(track.width * t)
        hovered = self.hovered(rect) or self._active == widget_id
        pygame.draw.circle(self.screen, T.WHITE if hovered else T.GLASS, (knob_x, track.centery), 6)
        pygame.draw.circle(self.screen, T.SKY, (knob_x, track.centery), 6, width=2)

        if self.clicked(rect) or (
            self._active == widget_id and self.mouse_down and hovered
        ):
            self._active = widget_id
            if rect.width > 0:
                ratio = _clamp((self.mouse[0] - rect.left) / rect.width, 0.0, 1.0)
                value = lo + ratio * (hi - lo)
                if step > 0:
                    value = round(value / step) * step
        return _clamp(value, lo, hi)

    # ------------------------------------------------------------ scroll area
    def begin_scroll(self, widget_id: str, rect: pygame.Rect, content_h: float) -> float:
        offset = self.scroll.get(widget_id, 0.0)
        max_offset = max(0.0, content_h - rect.height)
        if self.hovered(rect) and self.wheel:
            offset -= self.wheel * 48
        offset = _clamp(offset, 0.0, max_offset)
        self.scroll[widget_id] = offset
        self.screen.set_clip(rect)
        return offset

    def end_scroll(self, rect: pygame.Rect, content_h: float, offset: float) -> None:
        self.screen.set_clip(None)
        max_offset = max(0.0, content_h - rect.height)
        if max_offset <= 0:
            return
        bar_h = max(24, int(rect.height * rect.height / max(content_h, 1)))
        y = rect.top + int((rect.height - bar_h) * (offset / max_offset))
        pygame.draw.rect(
            self.screen, T.PANEL_3, (rect.right - 3, rect.top, 3, rect.height), border_radius=2
        )
        pygame.draw.rect(
            self.screen, T.BORDER, (rect.right - 3, y, 3, bar_h), border_radius=2
        )

    # ---------------------------------------------------------------- tooltip
    def _draw_tooltip(self, text: str) -> None:
        if not text:
            return
        surf = self.fonts.surface(text, 11, T.TEXT)
        pad = 6
        rect = pygame.Rect(
            self.mouse[0] + 14, self.mouse[1] + 16,
            surf.get_width() + pad * 2, surf.get_height() + pad,
        )
        screen_rect = self.screen.get_rect()
        if rect.right > screen_rect.right - 4:
            rect.right = screen_rect.right - 4
        if rect.bottom > screen_rect.bottom - 4:
            rect.bottom = screen_rect.bottom - 4
        pygame.draw.rect(self.screen, (10, 15, 27), rect, border_radius=6)
        pygame.draw.rect(self.screen, T.BORDER, rect, width=1, border_radius=6)
        self.screen.blit(surf, (rect.left + pad, rect.top + pad // 2))


# ---------------------------------------------------------------------------
def _clamp(value: float, lo: float, hi: float) -> float:
    return lo if value <= lo else hi if value >= hi else value


def draw_badge(
    ui: UI, rect: pygame.Rect, text: str, colour: tuple[int, int, int], size: int = 10
) -> None:
    pygame.draw.rect(ui.screen, T.mix(colour, T.BG, 0.7), rect, border_radius=4)
    ui.fonts.draw(ui.screen, text, rect.center, size, colour, True, False, "center", "center")


def draw_divider(ui: UI, x1: int, x2: int, y: int, colour: tuple[int, int, int] = T.BORDER_SOFT) -> None:
    pygame.draw.line(ui.screen, colour, (x1, y), (x2, y), 1)


def draw_spinner(ui: UI, center: tuple[int, int], radius: int, phase: float, colour: tuple[int, int, int]) -> None:
    for i in range(3):
        angle = phase * 3.0 + i * (2 * math.pi / 3)
        x = center[0] + math.cos(angle) * radius * 0.6
        y = center[1] + math.sin(angle) * radius * 0.6
        pygame.draw.circle(ui.screen, colour, (int(x), int(y)), 2)
