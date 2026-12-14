"""
gui/buttons.py  -  Button3D (Phase 2)

A calculator button drawn on a tkinter Canvas so it can have:
  * a raised body (face + darker edge + layered drop shadow),
  * rounded corners and a thin gloss line,
  * hover: lighter face, higher elevation, accent glow outline,
  * press: face sinks down, elevation drops, instant feedback,
  * smooth animation (easing towards target values every ~16 ms).

Everything is plain Python / Tkinter. Colours come from ThemeManager, so the
button re-draws itself whenever the theme or accent changes.
"""
from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional

from gui.themes import ThemeManager, lerp_color

FONT_FAMILY = "Segoe UI"  # Windows 11 system font; Tk falls back if missing


class Button3D(tk.Canvas):
    click_hook = None            # optional callable, e.g. sound feedback (set by the app)
    MAX_DEPTH = 6                # px of visible side wall at full elevation
    MARGIN = 3                   # transparent breathing room around the button
    ELEV_REST = 0.5
    ELEV_HOVER = 1.0
    ELEV_PRESSED = 0.0
    FRAME_MS = 16                # ~60 fps
    SMOOTHING = 0.32             # easing speed for hover / release
    SMOOTHING_PRESS = 0.55       # presses react faster

    def __init__(
        self,
        master,
        theme: ThemeManager,
        text: str,
        command: Optional[Callable[[], None]] = None,
        category: str = "number",
        bg_key: str = "panel",
        font_size: int = 16,
        font_weight: str = "normal",
        width: int = 80,
        height: int = 60,
        radius: int = 14,
    ):
        super().__init__(
            master,
            width=width,
            height=height,
            bg=theme.color(bg_key),
            highlightthickness=0,
            bd=0,
            takefocus=0,
            cursor="hand2",
        )
        self._theme = theme
        self._text = text
        self._command = command
        self._category = category
        self._bg_key = bg_key
        self._radius = radius
        self._font = (FONT_FAMILY, font_size, font_weight)

        # animated values (current) and where they are heading (target)
        self._elev = self.ELEV_REST
        self._hover = 0.0
        self._press = 0.0
        self._t_elev = self.ELEV_REST
        self._t_hover = 0.0
        self._t_press = 0.0

        self._hovering = False
        self._pressed = False
        self._flashing = False
        self._job = None
        self._flash_job = None

        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Destroy>", self._on_destroy)

        theme.subscribe(self.apply_theme)

    # ---- public API ------------------------------------------------------
    def set_text(self, text: str) -> None:
        self._text = text
        self._draw()

    def set_command(self, command: Optional[Callable[[], None]]) -> None:
        self._command = command

    def set_category(self, category: str) -> None:
        """Change the colour treatment (used to highlight the active mode button)."""
        if category != self._category:
            self._category = category
            self._draw()

    def apply_theme(self) -> None:
        """Called by ThemeManager on every colour change."""
        self.configure(bg=self._theme.color(self._bg_key))
        self._draw()

    def flash(self, ms: int = 90) -> None:
        """Show the pressed look briefly (used when a keyboard key mirrors this button)."""
        if self._flash_job is not None:
            self.after_cancel(self._flash_job)
        self._flashing = True
        self._update_targets(fast=True)
        self._flash_job = self.after(ms, self._end_flash)

    # ---- mouse events ----------------------------------------------------
    def _on_enter(self, _e) -> None:
        self._hovering = True
        self._update_targets()

    def _on_leave(self, _e) -> None:
        self._hovering = False
        self._update_targets()

    def _on_press(self, _e) -> None:
        self._pressed = True
        self._update_targets(fast=True)

    def _on_release(self, e) -> None:
        was_pressed = self._pressed
        self._pressed = False
        inside = 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height()
        self._hovering = inside
        self._update_targets()
        if was_pressed and inside and self._command:
            if Button3D.click_hook is not None:
                try:
                    Button3D.click_hook()
                except Exception:
                    pass
            self._command()

    def _end_flash(self) -> None:
        self._flash_job = None
        self._flashing = False
        self._update_targets()

    def _on_destroy(self, e) -> None:
        if e.widget is not self:
            return
        self._theme.unsubscribe(self.apply_theme)
        for job in (self._job, self._flash_job):
            if job is not None:
                try:
                    self.after_cancel(job)
                except Exception:
                    pass
        self._job = self._flash_job = None

    # ---- animation -------------------------------------------------------
    def _update_targets(self, fast: bool = False) -> None:
        pressed_look = (self._pressed and self._hovering) or self._flashing
        if pressed_look:
            self._t_elev, self._t_hover, self._t_press = self.ELEV_PRESSED, 1.0, 1.0
        elif self._hovering:
            self._t_elev, self._t_hover, self._t_press = self.ELEV_HOVER, 1.0, 0.0
        else:
            self._t_elev, self._t_hover, self._t_press = self.ELEV_REST, 0.0, 0.0
        self._fast = fast
        if self._job is None:
            self._job = self.after(0, self._tick)

    def _tick(self) -> None:
        self._job = None
        k = self.SMOOTHING_PRESS if (self._pressed or self._flashing) else self.SMOOTHING
        moving = False
        for attr, target in (("_elev", self._t_elev), ("_hover", self._t_hover), ("_press", self._t_press)):
            cur = getattr(self, attr)
            diff = target - cur
            new = target if abs(diff) < 0.015 else cur + diff * k
            if new != target:
                moving = True
            setattr(self, attr, new)
        self._draw()
        if moving:
            self._job = self.after(self.FRAME_MS, self._tick)

    # ---- drawing ---------------------------------------------------------
    def _rrect(self, x0, y0, x1, y1, r, **kw):
        """Rounded rectangle via a smoothed polygon."""
        pts = [
            x0 + r, y0, x0 + r, y0, x1 - r, y0, x1 - r, y0, x1, y0,
            x1, y0 + r, x1, y0 + r, x1, y1 - r, x1, y1 - r, x1, y1,
            x1 - r, y1, x1 - r, y1, x0 + r, y1, x0 + r, y1, x0, y1,
            x0, y1 - r, x0, y1 - r, x0, y0 + r, x0, y0 + r, x0, y0,
        ]
        return self.create_polygon(pts, smooth=True, **kw)

    def _draw(self) -> None:
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 24 or h < 24:
            return

        st = self._theme.button_style(self._category)
        bg = self._theme.color(self._bg_key)

        m, depth_max = self.MARGIN, self.MAX_DEPTH
        depth = depth_max * self._elev
        body_h = max(10, h - 2 * m - depth_max)
        x0, x1 = m, w - m
        base_y0 = m + depth_max                      # the resting plate never moves
        r = min(self._radius, body_h / 2, (x1 - x0) / 2)

        # 1) layered drop shadow (soft outer, tighter inner)
        self._rrect(x0 - 1, base_y0 + 1, x1 + 1, base_y0 + body_h + 3, r + 1,
                    fill=lerp_color(bg, st.shadow, 0.35), outline="")
        self._rrect(x0, base_y0 + 1, x1, base_y0 + body_h + 1.5, r,
                    fill=lerp_color(bg, st.shadow, 0.75), outline="")

        # 2) darker base / side wall
        self._rrect(x0, base_y0, x1, base_y0 + body_h, r, fill=st.edge, outline="")

        # 3) face - rises with elevation, sinks when pressed
        face = lerp_color(st.face, st.hover, self._hover)
        face = lerp_color(face, st.pressed, self._press)
        fy0 = base_y0 - depth
        fy1 = fy0 + body_h
        outline = lerp_color(face, st.edge, 0.35)
        outline = lerp_color(outline, st.glow, self._hover * 0.9)
        self._rrect(x0, fy0, x1, fy1, r, fill=face, outline=outline,
                    width=2 if self._hover > 0.6 else 1)

        # 4) gloss line along the top edge (fades while pressed)
        self.create_line(x0 + r * 0.8, fy0 + 1.5, x1 - r * 0.8, fy0 + 1.5,
                         fill=lerp_color(st.highlight, face, self._press))

        # 5) label
        self.create_text((x0 + x1) / 2, (fy0 + fy1) / 2, text=self._text,
                         fill=st.text, font=self._font)
