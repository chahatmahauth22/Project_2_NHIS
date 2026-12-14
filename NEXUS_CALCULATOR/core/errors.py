"""
core/errors.py - one exception type used by the whole calculation core.

`kind` lets the GUI decide how to react:
    "error"      -> the input is wrong (show red, friendly message)
    "incomplete" -> the user is still typing (e.g. "12+") - do not shout at them
"""
from __future__ import annotations


class CalcError(Exception):
    def __init__(self, message: str, kind: str = "error"):
        super().__init__(message)
        self.message = message
        self.kind = kind

    @property
    def incomplete(self) -> bool:
        return self.kind == "incomplete"
