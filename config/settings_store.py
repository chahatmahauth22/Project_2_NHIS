"""
config/settings_store.py  -  persistent user preferences

Stored as JSON:
  Windows : %APPDATA%\\NEXUS\\settings.json
  others  : ~/.nexus/settings.json

Loading never raises: a missing, unreadable or corrupted file gives defaults,
and every value is validated before it is accepted.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from gui.themes import MODES, is_valid_hex

log = logging.getLogger(__name__)

DEFAULTS: Dict[str, Any] = {
    "theme": "dark",
    "accent": None,        # None = theme default accent
    "width": 1200,
    "height": 820,
    "font_size": 38,       # display font (max size, shrinks for long input)
    "precision": 12,       # significant digits
    "decimals": None,      # None = automatic, else fixed decimal places
    "angle": "DEG",
    "sci": False,          # scientific notation for results
    "sound": False,
    "topmost": False,
    "splash": True,
    "panel_open": True,
    "sci_pad": False,
    "last_mode": "Calc",
    "groq_key": "",        # API key for the AI assistant (optional)
    "ai_model": "llama-3.3-70b-versatile",
    "voice_lang": "en-IN",
    "mic_device": -1,       # -1 = system default microphone
    "offline_voice": False,
    "web_search": "Auto",   # AI: "Auto" (only when the question needs fresh facts) | "Always" | "Never"
    "theme_preset": "Default",
    "layout": "Desktop",    # "Desktop" | "Compact" (phone-style)
    "pin_hash": "",         # salted hash of the lock PIN; "" = no lock
    "alarms": [],
    "pomodoro": [25, 5, 15, 4],
    "speak_answers": True,
}


def _int_between(lo: int, hi: int) -> Callable[[Any], bool]:
    return lambda v: isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


_VALID: Dict[str, Callable[[Any], bool]] = {
    "theme": lambda v: v in MODES,
    "accent": lambda v: v is None or is_valid_hex(v),
    "width": _int_between(360, 4000),
    "height": _int_between(560, 4000),
    "font_size": _int_between(24, 56),
    "precision": _int_between(6, 15),
    "decimals": lambda v: v is None or _int_between(0, 10)(v),
    "angle": lambda v: v in ("DEG", "RAD"),
    "sci": lambda v: isinstance(v, bool),
    "sound": lambda v: isinstance(v, bool),
    "topmost": lambda v: isinstance(v, bool),
    "splash": lambda v: isinstance(v, bool),
    "panel_open": lambda v: isinstance(v, bool),
    "sci_pad": lambda v: isinstance(v, bool),
    "last_mode": lambda v: isinstance(v, str) and 0 < len(v) <= 20,
    "groq_key": lambda v: isinstance(v, str) and len(v) <= 200,
    "ai_model": lambda v: isinstance(v, str) and 0 < len(v) <= 80,
    "voice_lang": lambda v: v in ("en-IN", "en-US", "en-GB", "hi-IN"),
    "speak_answers": lambda v: isinstance(v, bool),
    "offline_voice": lambda v: isinstance(v, bool),
    "web_search": lambda v: v in ("Auto", "Always", "Never"),
    "theme_preset": lambda v: isinstance(v, str) and 0 < len(v) <= 30,
    "layout": lambda v: v in ("Desktop", "Compact"),
    "pin_hash": lambda v: isinstance(v, str) and len(v) <= 200,
    "alarms": lambda v: isinstance(v, list) and len(v) <= 50 and all(
        isinstance(a, dict) and isinstance(a.get("time"), str) for a in v),
    "pomodoro": lambda v: isinstance(v, list) and len(v) == 4 and all(isinstance(x, int) and 1 <= x <= 180 for x in v),
    "mic_device": lambda v: isinstance(v, int) and not isinstance(v, bool) and -1 <= v <= 512,
}


def default_settings_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home())
        return base / "NEXUS" / "settings.json"
    return Path.home() / ".nexus" / "settings.json"


def _clean(raw: Any) -> Dict[str, Any]:
    """Keep only valid values; anything else falls back to the default."""
    data = dict(DEFAULTS)
    if not isinstance(raw, dict):
        return data
    for key, ok in _VALID.items():
        if key in raw and ok(raw[key]):
            data[key] = raw[key]
    return data


class SettingsStore:
    def __init__(self, path: Optional[os.PathLike] = None):
        self.path = Path(path) if path else default_settings_path()
        self.data: Dict[str, Any] = dict(DEFAULTS)
        self.load()

    def load(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raw = None
        except (OSError, ValueError) as exc:
            log.warning("Settings file ignored (%s)", exc)
            raw = None
        self.data = _clean(raw)

    def save(self) -> bool:
        """Write settings atomically. Returns False if the disk write failed."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(_clean(self.data), indent=2), encoding="utf-8")
            os.replace(tmp, self.path)
            return True
        except OSError as exc:
            log.warning("Could not save settings (%s)", exc)
            return False

    def reset(self) -> None:
        self.data = dict(DEFAULTS)
