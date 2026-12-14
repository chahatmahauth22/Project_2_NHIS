"""
gui/themes.py  -  NEXUS theme engine (Phase 2)

Responsibilities
----------------
* Colour maths (hex <-> rgb, blending, lighten/darken, contrast checks).
* Two complete palettes: DARK and LIGHT.
* ThemeManager: holds the live palette, lets widgets subscribe to changes,
  switches mode / accent at runtime and animates the colour transition.

This module imports ONLY the standard library (no tkinter), so it can be
unit-tested without a display.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

log = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Colour helpers
# --------------------------------------------------------------------------
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def is_valid_hex(value: object) -> bool:
    """True only for strings like '#1a2b3c'."""
    return isinstance(value, str) and _HEX_RE.match(value) is not None


def hex_to_rgb(color: str) -> Tuple[int, int, int]:
    c = color.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def rgb_to_hex(rgb) -> str:
    r, g, b = (max(0, min(255, int(round(v)))) for v in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def lerp_color(a: str, b: str, t: float) -> str:
    """Blend colour a -> b. t=0 gives a, t=1 gives b."""
    t = max(0.0, min(1.0, t))
    ra, rb = hex_to_rgb(a), hex_to_rgb(b)
    return rgb_to_hex(tuple(x + (y - x) * t for x, y in zip(ra, rb)))


def lighten(color: str, amount: float) -> str:
    return lerp_color(color, "#ffffff", amount)


def darken(color: str, amount: float) -> str:
    return lerp_color(color, "#000000", amount)


def relative_luminance(color: str) -> float:
    """WCAG relative luminance (0 = black, 1 = white)."""
    def channel(v: int) -> float:
        v = v / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = hex_to_rgb(color)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(a: str, b: str) -> float:
    """WCAG contrast ratio between two colours (1 .. 21)."""
    la, lb = relative_luminance(a), relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def contrast_text(background: str, dark: str = "#0B0D10", light: str = "#FFFFFF") -> str:
    """Pick whichever of dark/light text is more readable on `background`."""
    if contrast_ratio(background, dark) >= contrast_ratio(background, light):
        return dark
    return light


def _readable(fg: str, bg: str, fallback: str, minimum: float = 3.0) -> str:
    """Use fg if it has enough contrast on bg, otherwise use the fallback."""
    return fg if contrast_ratio(fg, bg) >= minimum else fallback


# --------------------------------------------------------------------------
# Palettes
# --------------------------------------------------------------------------
MODES = ("dark", "light")

DEFAULT_ACCENT = {"dark": "#3BA7FF", "light": "#1F5FD1"}  # electric blue / deep blue

_BASE: Dict[str, Dict[str, str]] = {
    "dark": dict(
        bg="#0F1115",          # deep charcoal window background
        panel="#171A20",       # main panels
        panel_alt="#1E222A",   # display panel (slightly lighter)
        border="#2A2F39",
        text="#ECEEF2",        # off-white
        text_muted="#8B93A1",
        accent2="#9B7BD4",     # muted purple
        success="#5FD38D",
        error="#FF6B6B",
        num="#262B34",         # layered dark greys for buttons
        op="#2E3440",
        func="#242A36",
        util="#2A2F39",
        danger="#3A2529",
    ),
    "light": dict(
        bg="#F2F3F6",          # soft off-white
        panel="#FFFFFF",
        panel_alt="#F6F7FA",
        border="#D9DDE5",
        text="#1C1F26",        # deep charcoal
        text_muted="#6B7280",
        accent2="#7A5BB5",
        success="#1E7B45",
        error="#B3261E",
        num="#ECEEF3",
        op="#E0E5EE",
        func="#E7E9F1",
        util="#DFE3EA",
        danger="#F7DEDC",
    ),
}


# name -> (dark background, accent, second accent).  All other dark shades are derived from the background.
PRESETS: Dict[str, Optional[Tuple[str, str, str]]] = {
    "Default": None,
    "Ocean": ("#0A1722", "#2BC4F2", "#6C8EF5"),
    "Forest": ("#0C1410", "#4ADE80", "#D4A95A"),
    "Sunset": ("#190F12", "#FF8A4C", "#F5546B"),
    "Rose": ("#180F15", "#FF6FA5", "#B58CF5"),
    "Lavender": ("#120F1C", "#A78BFA", "#5EEAD4"),
    "Terminal": ("#080C08", "#39FF14", "#B6E36B"),
    "AMOLED black": ("#000000", "#4FC3F7", "#BB86FC"),
}


def default_accent(mode: str, preset: str = "Default") -> str:
    spec = PRESETS.get(preset)
    if not spec:
        return DEFAULT_ACCENT[mode]
    return spec[1] if mode == "dark" else darken(spec[1], 0.32)


def _preset_overrides(mode: str, spec: Tuple[str, str, str]) -> Dict[str, str]:
    bg, _acc, acc2 = spec
    if mode == "dark":
        return dict(bg=bg, panel=lighten(bg, 0.05), panel_alt=lighten(bg, 0.09), border=lighten(bg, 0.17),
                    num=lighten(bg, 0.13), op=lighten(bg, 0.19), func=lighten(bg, 0.11), util=lighten(bg, 0.15),
                    danger=lerp_color(bg, "#FF4444", 0.22), accent2=acc2)
    return dict(accent2=darken(acc2, 0.3))


def build_palette(mode: str, accent: Optional[str] = None, preset: str = "Default") -> Dict[str, str]:
    """Return a full colour dictionary for `mode`, optionally with a custom accent and a preset look."""
    if mode not in MODES:
        raise ValueError(f"Unknown theme mode: {mode!r}")
    p = dict(_BASE[mode])
    spec = PRESETS.get(preset)
    if spec:
        p.update(_preset_overrides(mode, spec))
    acc = accent if is_valid_hex(accent) else default_accent(mode, preset)
    p["accent"] = acc

    # Button faces + the text colour used on each face
    p["eq"] = acc
    p["eq_fg"] = contrast_text(acc)
    p["num_fg"] = p["text"]
    p["util_fg"] = p["text"]
    p["op_fg"] = _readable(acc, p["op"], p["text"])
    p["func_fg"] = _readable(p["accent2"], p["func"], p["text"])
    p["danger_fg"] = _readable(p["error"], p["danger"], p["text"])
    return p


# --------------------------------------------------------------------------
# Button styles
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class ButtonStyle:
    face: str        # resting top surface
    hover: str       # top surface while hovered
    pressed: str     # top surface while pressed
    edge: str        # darker side/base of the 3D body
    shadow: str      # drop shadow colour (full strength)
    highlight: str   # thin gloss line along the top edge
    glow: str        # hover outline colour
    text: str


# category -> (face key, text key) inside the palette
_CATEGORY_KEYS = {
    "number": ("num", "num_fg"),
    "operator": ("op", "op_fg"),
    "function": ("func", "func_fg"),
    "utility": ("util", "util_fg"),
    "danger": ("danger", "danger_fg"),
    "equals": ("eq", "eq_fg"),
}
CATEGORIES = tuple(_CATEGORY_KEYS)


# --------------------------------------------------------------------------
# Theme manager
# --------------------------------------------------------------------------
class ThemeManager:
    """
    Holds the current palette. Widgets call `subscribe(callback)` and are told
    whenever colours change (including every frame of the transition).
    """

    ANIM_STEPS = 10
    ANIM_INTERVAL_MS = 16

    def __init__(self, mode: str = "dark", accent: Optional[str] = None, preset: str = "Default"):
        self._preset = preset if preset in PRESETS else "Default"
        self._mode = mode if mode in MODES else "dark"
        self._accent = accent if is_valid_hex(accent) else None
        self._palette = build_palette(self._mode, self._accent, self._preset)
        self._listeners: List[Callable[[], None]] = []
        self._root = None          # any tkinter widget, only used for after()
        self._anim_job = None

    # ---- setup ---------------------------------------------------------
    def attach(self, root) -> None:
        """Give the manager a tkinter widget so it can schedule animation frames."""
        self._root = root

    # ---- read access ---------------------------------------------------
    @property
    def mode(self) -> str:
        return self._mode

    @property
    def is_dark(self) -> bool:
        return self._mode == "dark"

    @property
    def accent_override(self) -> Optional[str]:
        """The user's custom accent, or None when using the default."""
        return self._accent

    @property
    def accent(self) -> str:
        return self._accent or default_accent(self._mode, self._preset)

    @property
    def palette(self) -> Dict[str, str]:
        """Current palette (may be mid-transition)."""
        return self._palette

    def color(self, key: str) -> str:
        return self._palette[key]

    def button_style(self, category: str) -> ButtonStyle:
        if category not in _CATEGORY_KEYS:
            raise ValueError(f"Unknown button category: {category!r}")
        face_key, fg_key = _CATEGORY_KEYS[category]
        p = self._palette
        face = p[face_key]
        dark = self._mode == "dark"

        if category == "equals":
            hover = lighten(face, 0.14)
            tint = p["accent"]
        else:
            tint = p["error"] if category == "danger" else p["accent"]
            hover = lerp_color(face, tint, 0.22)

        return ButtonStyle(
            face=face,
            hover=hover,
            pressed=darken(face, 0.14 if dark else 0.10),
            edge=darken(face, 0.45 if dark else 0.28),
            shadow=lerp_color(p["panel"], "#000000", 0.60 if dark else 0.20),
            highlight=lighten(face, 0.16 if dark else 0.60),
            glow=tint,
            text=p[fg_key],
        )

    # ---- subscriptions -------------------------------------------------
    def subscribe(self, callback: Callable[[], None]) -> None:
        if callback not in self._listeners:
            self._listeners.append(callback)

    def unsubscribe(self, callback: Callable[[], None]) -> None:
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _notify(self) -> None:
        for cb in list(self._listeners):
            try:
                cb()
            except Exception:  # one broken widget must not freeze the theme
                log.exception("Theme listener failed")

    # ---- changing the theme -------------------------------------------
    def set_mode(self, mode: str, animate: bool = True) -> None:
        if mode not in MODES:
            raise ValueError(f"Unknown theme mode: {mode!r}")
        self._mode = mode
        self._transition_to(build_palette(mode, self._accent, self._preset), animate)

    @property
    def preset(self) -> str:
        return self._preset

    def set_preset(self, name: str, animate: bool = True) -> None:
        self._preset = name if name in PRESETS else "Default"
        self._transition_to(build_palette(self._mode, self._accent, self._preset), animate)

    def toggle(self, animate: bool = True) -> str:
        self.set_mode("light" if self._mode == "dark" else "dark", animate)
        return self._mode

    def set_accent(self, accent: Optional[str], animate: bool = True) -> None:
        """Set a custom accent (hex) or None to return to the default."""
        self._accent = accent if is_valid_hex(accent) else None
        self._transition_to(build_palette(self._mode, self._accent, self._preset), animate)

    def _transition_to(self, target: Dict[str, str], animate: bool) -> None:
        if self._anim_job is not None and self._root is not None:
            try:
                self._root.after_cancel(self._anim_job)
            except Exception:
                pass
            self._anim_job = None

        if not animate or self._root is None:
            self._palette = target
            self._notify()
            return

        start = dict(self._palette)

        def step(i: int) -> None:
            t = i / self.ANIM_STEPS
            eased = t * t * (3 - 2 * t)  # smoothstep
            self._palette = {k: lerp_color(start[k], target[k], eased) for k in target}
            self._notify()
            if i < self.ANIM_STEPS:
                self._anim_job = self._root.after(self.ANIM_INTERVAL_MS, lambda: step(i + 1))
            else:
                self._anim_job = None

        step(1)
