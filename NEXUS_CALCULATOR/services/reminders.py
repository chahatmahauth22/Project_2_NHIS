"""services/reminders.py - alarms and the Pomodoro study timer (pure logic, no GUI)."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Tuple

REPEATS = ("Once", "Daily", "Weekdays", "Weekends")


def parse_hhmm(text: str) -> Optional[str]:
    """'7:05', '07:05', '7.05 pm', '1930' -> '07:05' / '19:30'; None if invalid."""
    t = (text or "").strip().lower().replace(".", ":")
    m = re.fullmatch(r"(\d{1,2})(?::?(\d{2}))?\s*(am|pm)?", t)
    if not m:
        return None
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if ap:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if ap == "pm" else 0)
    if not (0 <= h <= 23 and 0 <= mi <= 59):
        return None
    return f"{h:02d}:{mi:02d}"


def alarms_due(alarms: List[Dict], now: datetime) -> Tuple[List[Dict], bool]:
    """Return (alarms that ring now, whether the list changed).  Each alarm rings once per minute-match."""
    due, changed = [], False
    hhmm, today = now.strftime("%H:%M"), now.strftime("%Y-%m-%d")
    wd = now.weekday()
    for a in alarms:
        if not a.get("enabled", True) or a.get("time") != hhmm or a.get("last") == today + " " + hhmm:
            continue
        rep = a.get("repeat", "Once")
        if rep == "Weekdays" and wd >= 5 or rep == "Weekends" and wd < 5:
            continue
        a["last"] = today + " " + hhmm
        if rep == "Once":
            a["enabled"] = False
        due.append(a)
        changed = True
    return due, changed


@dataclass
class PomodoroConfig:
    focus: int = 25
    short_break: int = 5
    long_break: int = 15
    rounds: int = 4


class Pomodoro:
    """Focus -> short break -> focus ... -> long break.  Uses a clock function so tests can fake time."""

    def __init__(self, config: Optional[PomodoroConfig] = None, clock=time.monotonic):
        self.cfg = config or PomodoroConfig()
        self.clock = clock
        self.phase = "focus"
        self.round = 1
        self.completed_focus = 0
        self.running = False
        self._remaining = self.cfg.focus * 60.0
        self._started = 0.0

    def _length(self, phase: str) -> float:
        return {"focus": self.cfg.focus, "short": self.cfg.short_break, "long": self.cfg.long_break}[phase] * 60.0

    def configure(self, cfg: PomodoroConfig) -> None:
        self.cfg = cfg
        if not self.running:
            self._remaining = self._length(self.phase)

    def start(self) -> None:
        if not self.running:
            self.running, self._started = True, self.clock()

    def pause(self) -> None:
        if self.running:
            self._remaining = self.remaining()
            self.running = False

    def reset(self) -> None:
        self.running = False
        self.phase, self.round = "focus", 1
        self._remaining = self._length("focus")

    def skip(self) -> None:
        self._advance()

    def remaining(self) -> float:
        if not self.running:
            return self._remaining
        return max(0.0, self._remaining - (self.clock() - self._started))

    def label(self) -> str:
        return {"focus": f"Focus  {self.round}/{self.cfg.rounds}", "short": "Short break", "long": "Long break"}[self.phase]

    def tick(self) -> Optional[str]:
        """Call every second.  Returns a message when a phase has just finished, else None."""
        if self.running and self.remaining() <= 0:
            finished = self.phase
            self._advance(auto=True)
            if finished == "focus":
                return "Focus session complete! Time for a " + ("long" if self.phase == "long" else "short") + " break."
            return "Break over. Back to focus!"
        return None

    def _advance(self, auto: bool = False) -> None:
        if self.phase == "focus":
            self.completed_focus += 1
            if self.round >= self.cfg.rounds:
                self.phase, self.round = "long", 1
            else:
                self.phase = "short"
        else:
            if self.phase == "short":
                self.round += 1
            self.phase = "focus"
        self._remaining = self._length(self.phase)
        self._started = self.clock()
        if not auto:
            self.running = False
