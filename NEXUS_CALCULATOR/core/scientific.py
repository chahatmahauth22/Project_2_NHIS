"""
core/scientific.py - scientific maths library (Phase 4)

Pure functions with friendly errors. Trig functions honour DEGREE / RADIAN mode.
`call_function(name, args, angle_mode)` is the only entry point the evaluator uses.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction
from typing import Callable, Dict, List, Optional, Tuple

from core.errors import CalcError

PI = math.pi
E = math.e
PHI = (1 + math.sqrt(5)) / 2

MAX_FACTORIAL = 3000
SNAP = 1e-12


def snap(x: float) -> float:
    """Remove floating-point dust such as sin(180 deg) = 1.2e-16."""
    if isinstance(x, float) and abs(x) < SNAP:
        return 0.0
    return x


def _real(x):
    if isinstance(x, complex):
        raise CalcError("Result is not a real number")
    return x


def _num(x, name="value"):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise CalcError(f"Invalid {name}")
    return x


def _as_int(x, what: str) -> int:
    _num(x)
    if isinstance(x, float):
        if not x.is_integer():
            raise CalcError(f"{what} must be a whole number")
        x = int(x)
    return x


# ---------------------------------------------------------------- angles
def to_radians(x: float, mode: str) -> float:
    return math.radians(x) if mode == "DEG" else x


def from_radians(x: float, mode: str) -> float:
    return math.degrees(x) if mode == "DEG" else x


# ---------------------------------------------------------------- trig
def _sin(x, mode):
    return snap(math.sin(to_radians(x, mode)))


def _cos(x, mode):
    return snap(math.cos(to_radians(x, mode)))


def _tan(x, mode):
    r = to_radians(x, mode)
    if abs(math.cos(r)) < 1e-14:
        raise CalcError("tan is undefined at this angle")
    return snap(math.tan(r))


def _asin(x, mode):
    if not -1 <= x <= 1:
        raise CalcError("asin needs a value between -1 and 1")
    return snap(from_radians(math.asin(x), mode))


def _acos(x, mode):
    if not -1 <= x <= 1:
        raise CalcError("acos needs a value between -1 and 1")
    return snap(from_radians(math.acos(x), mode))


def _atan(x, mode):
    return snap(from_radians(math.atan(x), mode))


# ---------------------------------------------------------------- roots / logs
def _sqrt(x):
    if x < 0:
        raise CalcError("Square root of a negative number is not real")
    if isinstance(x, int):
        r = math.isqrt(x)
        if r * r == x:
            return r
    return math.sqrt(x)


def _cbrt(x):
    r = math.copysign(abs(x) ** (1 / 3), x)
    rr = round(r)
    if isinstance(x, int) and rr ** 3 == x:
        return rr
    return r


def _root(x, n):
    _num(n)
    if n == 0:
        raise CalcError("Root degree cannot be zero")
    if x < 0:
        if isinstance(n, float) and not n.is_integer():
            raise CalcError("Even or fractional root of a negative number is not real")
        if int(n) % 2 == 0:
            raise CalcError("Even root of a negative number is not real")
        return -((-x) ** (1 / n))
    r = x ** (1 / n)
    rr = round(r)
    if isinstance(x, int) and isinstance(n, int) and n > 0 and rr ** n == x:
        return rr
    return r


def _ln(x):
    if x <= 0:
        raise CalcError("Logarithm needs a positive number")
    return math.log(x)


def _log(x, base=None):
    if x <= 0:
        raise CalcError("Logarithm needs a positive number")
    if base is None:
        return snap(math.log10(x))
    if base <= 0 or base == 1:
        raise CalcError("Logarithm base must be positive and not 1")
    return snap(math.log(x) / math.log(base))


def _exp(x):
    try:
        return math.exp(x)
    except OverflowError:
        raise CalcError("Result is too large")


# ---------------------------------------------------------------- integers
def factorial(n) -> int:
    n = _as_int(n, "Factorial input")
    if n < 0:
        raise CalcError("Factorial needs a non-negative whole number")
    if n > MAX_FACTORIAL:
        raise CalcError(f"Factorial is limited to {MAX_FACTORIAL}!")
    return math.factorial(n)


def _perm(n, r):
    n, r = _as_int(n, "n"), _as_int(r, "r")
    if n < 0 or r < 0 or r > n:
        raise CalcError("nPr needs 0 <= r <= n")
    return math.perm(n, r)


def _comb(n, r):
    n, r = _as_int(n, "n"), _as_int(r, "r")
    if n < 0 or r < 0 or r > n:
        raise CalcError("nCr needs 0 <= r <= n")
    return math.comb(n, r)


def _gcd(*args):
    if len(args) < 2:
        raise CalcError("gcd needs at least two numbers")
    return math.gcd(*[_as_int(a, "gcd input") for a in args])


def _lcm(*args):
    if len(args) < 2:
        raise CalcError("lcm needs at least two numbers")
    return math.lcm(*[_as_int(a, "lcm input") for a in args])


def _rand(*args):
    if len(args) == 0:
        return random.random()
    if len(args) == 2:
        lo, hi = args
        if lo > hi:
            raise CalcError("rand(a, b) needs a <= b")
        return random.uniform(lo, hi)
    raise CalcError("rand() takes no arguments or two (a, b)")


def _randint(a, b):
    a, b = _as_int(a, "a"), _as_int(b, "b")
    if a > b:
        raise CalcError("randint(a, b) needs a <= b")
    return random.randint(a, b)


def round_sig(x: float, digits: int):
    """Round to `digits` significant figures."""
    digits = _as_int(digits, "Significant figures")
    if digits < 1 or digits > 15:
        raise CalcError("Significant figures must be between 1 and 15")
    if x == 0:
        return 0
    exp = math.floor(math.log10(abs(x)))
    factor = 10 ** (digits - 1 - exp)
    r = round(x * factor) / factor
    return int(r) if isinstance(x, int) or float(r).is_integer() and abs(r) < 1e15 else r


def _round(x, nd=0):
    nd = _as_int(nd, "Decimal places")
    r = round(x, nd)
    return int(r) if nd <= 0 else r


# ---------------------------------------------------------------- registry
# name -> (min_args, max_args, implementation)
# implementation receives (args: list, angle_mode: str)
def _wrap(fn: Callable, needs_mode: bool = False):
    if needs_mode:
        return lambda a, m: fn(*a, m)
    return lambda a, m: fn(*a)


FUNCTIONS: Dict[str, Tuple[int, int, Callable]] = {
    "sin": (1, 1, _wrap(_sin, True)),
    "cos": (1, 1, _wrap(_cos, True)),
    "tan": (1, 1, _wrap(_tan, True)),
    "asin": (1, 1, _wrap(_asin, True)),
    "acos": (1, 1, _wrap(_acos, True)),
    "atan": (1, 1, _wrap(_atan, True)),
    "sinh": (1, 1, _wrap(lambda x: snap(math.sinh(x)))),
    "cosh": (1, 1, _wrap(math.cosh)),
    "tanh": (1, 1, _wrap(lambda x: snap(math.tanh(x)))),
    "sqrt": (1, 1, _wrap(_sqrt)),
    "cbrt": (1, 1, _wrap(_cbrt)),
    "root": (2, 2, _wrap(_root)),
    "abs": (1, 1, _wrap(abs)),
    "sign": (1, 1, _wrap(lambda x: (x > 0) - (x < 0))),
    "recip": (1, 1, None),          # filled below (needs zero check)
    "exp": (1, 1, _wrap(_exp)),
    "ln": (1, 1, _wrap(_ln)),
    "log": (1, 2, _wrap(_log)),
    "log2": (1, 1, _wrap(lambda x: _log(x, 2))),
    "fact": (1, 1, _wrap(factorial)),
    "perm": (2, 2, _wrap(_perm)),
    "npr": (2, 2, _wrap(_perm)),
    "comb": (2, 2, _wrap(_comb)),
    "ncr": (2, 2, _wrap(_comb)),
    "gcd": (2, 12, _wrap(_gcd)),
    "lcm": (2, 12, _wrap(_lcm)),
    "rand": (0, 2, _wrap(_rand)),
    "randint": (2, 2, _wrap(_randint)),
    "floor": (1, 1, _wrap(lambda x: math.floor(x))),
    "ceil": (1, 1, _wrap(lambda x: math.ceil(x))),
    "round": (1, 2, _wrap(_round)),
    "sq": (1, 1, _wrap(lambda x: x * x)),
    "cube": (1, 1, _wrap(lambda x: x * x * x)),
    "sigfig": (2, 2, _wrap(round_sig)),
}


def _recip(x):
    if x == 0:
        raise CalcError("Cannot divide by zero")
    if isinstance(x, int) and abs(x) == 1:
        return x
    return 1 / x


FUNCTIONS["recip"] = (1, 1, _wrap(_recip))


def call_function(name: str, args: List, angle_mode: str = "DEG"):
    spec = FUNCTIONS.get(name)
    if spec is None:
        raise CalcError(f"Unknown function '{name}'")
    lo, hi, impl = spec
    if not lo <= len(args) <= hi:
        want = f"{lo}" if lo == hi else f"{lo} to {hi}"
        raise CalcError(f"{name}() takes {want} argument(s)")
    for a in args:
        _num(a)
    try:
        return _real(impl(args, angle_mode))
    except (ValueError, ZeroDivisionError):
        raise CalcError(f"Invalid input for {name}()")
    except OverflowError:
        raise CalcError("Result is too large")


# ---------------------------------------------------------------- fractions
def decimal_to_fraction(x: float, max_denominator: int = 10000) -> Optional[Tuple[int, int]]:
    """Closest simple fraction, or None if it is not (nearly) exact."""
    if isinstance(x, int):
        return x, 1
    f = Fraction(x).limit_denominator(max_denominator)
    if abs(float(f) - x) > 1e-12 * max(1.0, abs(x)):
        return None
    return f.numerator, f.denominator


def fraction_text(x: float) -> Optional[str]:
    fr = decimal_to_fraction(x)
    if fr is None:
        return None
    n, d = fr
    return f"{n}" if d == 1 else f"{n}/{d}"


def fraction_to_decimal(text: str) -> float:
    """'3/4' -> 0.75 ; '1 1/2' (mixed number) -> 1.5."""
    t = text.strip()
    try:
        if " " in t and "/" in t:
            whole, frac = t.split(None, 1)
            n, d = frac.split("/")
            sign = -1 if whole.startswith("-") else 1
            return sign * (abs(int(whole)) + int(n) / int(d))
        if "/" in t:
            n, d = t.split("/")
            return int(n) / int(d)
        return float(t)
    except (ValueError, ZeroDivisionError):
        raise CalcError("Not a valid fraction")
