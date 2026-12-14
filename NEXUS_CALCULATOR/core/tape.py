"""
core/tape.py - the CALCULATION TAPE (Phase 5)

Behaves like the paper tape on a business calculator: every completed
operation is appended in order with a timestamp and a running total.
It lives only for the current session and is deliberately separate from the
SQLite-backed history.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Union

Number = Union[int, float]


@dataclass
class TapeEntry:
    timestamp: datetime
    expression: str
    result: str
    value: Optional[Number]
    running_total: Optional[Number]
    raw_expression: str = ""          # exactly what the user typed (for edit / reuse)

    @property
    def time_text(self) -> str:
        return self.timestamp.strftime("%H:%M:%S")

    def line(self) -> str:
        return f"{self.expression} = {self.result}"


class Tape:
    def __init__(self):
        self.entries: List[TapeEntry] = []

    def add(self, expression: str, result: str, value: Optional[Number], raw: str = "") -> TapeEntry:
        entry = TapeEntry(datetime.now(), expression, result, value, None, raw or expression)
        self.entries.append(entry)
        self._recompute()
        return entry

    def delete(self, index: int) -> None:
        if 0 <= index < len(self.entries):
            del self.entries[index]
            self._recompute()

    def clear(self) -> None:
        self.entries.clear()

    def _recompute(self) -> None:
        """Running total = sum of every numeric result up to that line."""
        total: Number = 0
        for e in self.entries:
            if e.value is not None:
                total += e.value
            e.running_total = total

    @property
    def total(self) -> Number:
        return self.entries[-1].running_total if self.entries else 0

    def rows(self, total_formatter=str):
        """Rows for export: (time, expression, result, running total)."""
        return [(e.timestamp.strftime("%Y-%m-%d %H:%M:%S"), e.expression, e.result,
                 total_formatter(e.running_total)) for e in self.entries]
