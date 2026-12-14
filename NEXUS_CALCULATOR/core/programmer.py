"""
core/programmer.py - programmer calculator logic (Phase 6)

Integers are treated as signed two's-complement values of a chosen word size
(8, 16, 32 or 64 bits), the way a real programmer calculator behaves.
"""
from __future__ import annotations

import re
from typing import Dict

from core.errors import CalcError

BASES = {"BIN": 2, "OCT": 8, "DEC": 10, "HEX": 16}
WORD_SIZES = (8, 16, 32, 64)
OPERATIONS = ("AND", "OR", "XOR", "NOT", "Left shift", "Right shift")

_DIGITS = "0123456789ABCDEF"
_PREFIX = {"0b": 2, "0o": 8, "0x": 16}


def parse_int(text: str, base: int) -> int:
    """Read an integer written in `base` (optional 0b/0o/0x prefix, '_' and spaces allowed)."""
    t = text.strip().replace("_", "").replace(" ", "").upper()
    if not t:
        raise CalcError("Enter a value", "incomplete")
    sign = 1
    if t[0] in "+-":
        sign = -1 if t[0] == "-" else 1
        t = t[1:]
    low = t.lower()
    for prefix, b in _PREFIX.items():
        if low.startswith(prefix):
            if b != base:
                raise CalcError(f"'{prefix}' prefix does not match the selected base")
            t = t[2:]
            break
    if not t:
        raise CalcError("Enter a value", "incomplete")
    valid = _DIGITS[:base]
    if any(ch not in valid for ch in t):
        raise CalcError(f"Invalid digit for base {base}")
    return sign * int(t, base)


def wrap(n: int, bits: int) -> int:
    """Wrap n into the signed range of a `bits`-bit word."""
    mask = (1 << bits) - 1
    n &= mask
    return n - (1 << bits) if n >> (bits - 1) else n


def fits(n: int, bits: int) -> bool:
    return -(1 << (bits - 1)) <= n < (1 << (bits - 1))


def to_base(n: int, base: int, bits: int = 64) -> str:
    """Text of n in `base`. Negative numbers show their two's-complement form
    for BIN / OCT / HEX and a minus sign for DEC."""
    if base == 10:
        return str(n)
    value = n & ((1 << bits) - 1) if n < 0 else n
    if base == 2:
        return format(value, "b")
    if base == 8:
        return format(value, "o")
    return format(value, "X")


def all_bases(n: int, bits: int = 64) -> Dict[str, str]:
    out = {name: to_base(n, b, bits) for name, b in BASES.items()}
    out["BIN"] = _group(out["BIN"], 4)
    out["HEX"] = _group(out["HEX"], 4)
    return out


def _group(text: str, size: int) -> str:
    text = text[::-1]
    return " ".join(text[i:i + size] for i in range(0, len(text), size))[::-1]


def apply(op: str, a: int, b: int, bits: int = 64) -> int:
    if not fits(a, bits):
        raise CalcError(f"First value does not fit in {bits} bits")
    if op == "NOT":
        return wrap(~a, bits)
    if op in ("Left shift", "Right shift"):
        if b < 0 or b >= bits:
            raise CalcError(f"Shift count must be between 0 and {bits - 1}")
        return wrap(a << b, bits) if op == "Left shift" else a >> b
    if not fits(b, bits):
        raise CalcError(f"Second value does not fit in {bits} bits")
    if op == "AND":
        return wrap(a & b, bits)
    if op == "OR":
        return wrap(a | b, bits)
    if op == "XOR":
        return wrap(a ^ b, bits)
    raise CalcError(f"Unknown operation '{op}'")
