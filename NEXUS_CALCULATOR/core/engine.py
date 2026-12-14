"""
core/engine.py - calculation engine (Phases 3-5)

* evaluate_ast(): walks a parsed AST (from core.parser) and computes a number.
* Engine: the object the GUI talks to. Keeps angle mode, variables, memory,
  last answer and display-format options; offers evaluate() and preview().

No GUI code and no eval() anywhere in here.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Union

from core import scientific as sci
from core.errors import CalcError
from core.parser import (CONSTANT_NAMES, RESERVED, auto_close, normalize,
                         parse, prettify)

Number = Union[int, float]

MAX_INT_DIGITS = 400          # bigger integers are converted to float (or rejected)
MAX_POW_DIGITS = 5000         # refuse a ** b if the result would have more digits than this
FLOAT_MAX = 1.7976931348623157e308


# ====================================================================== maths
def _check(x: Number) -> Number:
    """Reject nan / inf, and shrink absurdly long integers to floats."""
    if isinstance(x, float):
        if math.isnan(x):
            raise CalcError("Result is not a number")
        if math.isinf(x):
            raise CalcError("Result is too large")
        return x
    if x.bit_length() > MAX_INT_DIGITS * 3.33:
        try:
            return _check(float(x))
        except OverflowError:
            raise CalcError("Result is too large")
    return x


def _div(a: Number, b: Number) -> Number:
    if b == 0:
        raise CalcError("Cannot divide by zero")
    if isinstance(a, int) and isinstance(b, int) and a % b == 0:
        return a // b
    try:
        return a / b
    except OverflowError:
        raise CalcError("Result is too large")


def _mod(a: Number, b: Number) -> Number:
    if b == 0:
        raise CalcError("Cannot take a remainder with zero")
    return a % b


def _pow(a: Number, b: Number) -> Number:
    if a == 0 and b < 0:
        raise CalcError("Cannot divide by zero")
    if a == 0 and b == 0:
        return 1
    if isinstance(a, int) and isinstance(b, int) and b >= 0:
        if abs(a) > 1 and b * math.log10(abs(a)) > MAX_POW_DIGITS:
            raise CalcError("Result is too large")
        return a ** b
    if a < 0 and not float(b).is_integer():
        raise CalcError("Result is not a real number")
    try:
        r = math.pow(a, b)
    except OverflowError:
        raise CalcError("Result is too large")
    except (ValueError, ZeroDivisionError):
        raise CalcError("Invalid power")
    if isinstance(a, int) and isinstance(b, int):          # negative integer exponent
        return r
    return r


def evaluate_ast(node, variables: Optional[Dict[str, Number]] = None,
                 angle_mode: str = "DEG", answer: Number = 0) -> Number:
    """Compute the value of an AST node."""
    variables = variables or {}

    def ev(n) -> Number:
        kind = n[0]
        if kind == "num":
            return n[1]
        if kind == "name":
            name = n[1]
            if name in variables:
                return variables[name]
            low = name.lower()
            if low == "pi":
                return sci.PI
            if low == "e":
                return sci.E
            if low == "phi":
                return sci.PHI
            if low == "ans":
                return answer
            raise CalcError(f"Undefined variable '{name}'")
        if kind == "group":
            return ev(n[1])
        if kind == "neg":
            return _check(-ev(n[1]))
        if kind == "pos":
            return ev(n[1])
        if kind == "pct":
            return _div(ev(n[1]), 100)
        if kind == "fact":
            return _check(sci.factorial(ev(n[1])))
        if kind == "bin":
            op, left, right = n[1], n[2], n[3]
            a = ev(left)
            # calculator-style percent:  200 + 10%  ->  200 + 20
            if op in "+-" and right[0] == "pct":
                b = _div(a * ev(right[1]), 100)
            else:
                b = ev(right)
            if op == "+":
                return _check(a + b)
            if op == "-":
                return _check(a - b)
            if op == "*":
                return _check(a * b)
            if op == "/":
                return _check(_div(a, b))
            if op == "mod":
                return _check(_mod(a, b))
            if op == "^":
                return _check(_pow(a, b))
            raise CalcError(f"Unknown operator '{op}'")
        if kind == "call":
            args = [ev(a) for a in n[2]]
            return _check(sci.call_function(n[1], args, angle_mode))
        raise CalcError("Unsupported expression")

    try:
        return _check(ev(node))
    except RecursionError:
        raise CalcError("Expression is too complex")
    except OverflowError:
        raise CalcError("Result is too large")


# ================================================================== formatting
def format_number(value: Number, sig: int = 12, decimals: Optional[int] = None,
                  sci_notation: bool = False, grouped: bool = False) -> str:
    """Turn a number into display text.

    sig        significant digits for non-integers (default 12 hides 0.1+0.2 noise)
    decimals   fixed number of decimal places (overrides sig) or None for automatic
    sci_notation  force scientific notation
    grouped    add thousands separators (for display only - never for re-parsing)
    """
    if isinstance(value, bool):
        value = int(value)
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        value = int(value)

    if sci_notation:
        return _sci_text(value, sig)

    if isinstance(value, int):
        if abs(value) >= 10 ** 15:
            return _sci_text(value, sig)
        if decimals:
            text = f"{value:,.{decimals}f}" if grouped else f"{value:.{decimals}f}"
            return text
        return f"{value:,}" if grouped else str(value)

    if decimals is not None:
        text = f"{value:,.{decimals}f}" if grouped else f"{value:.{decimals}f}"
        if float(text.replace(",", "")) == 0:
            text = text.lstrip("-")
        return text

    text = f"{value:.{sig}g}"
    if "e" in text:
        return _tidy_exp(text)
    if grouped and "." in text:
        whole, frac = text.split(".")
        return f"{int(whole):,}" + "." + frac if whole not in ("-0", "0") else text
    return text


def _sci_text(value: Number, sig: int) -> str:
    if value == 0:
        return "0"
    try:
        text = f"{float(value):.{max(sig - 1, 0)}e}"
    except OverflowError:
        raise CalcError("Result is too large")
    return _tidy_exp(text)


def _tidy_exp(text: str) -> str:
    mant, exp = text.split("e")
    if "." in mant:
        mant = mant.rstrip("0").rstrip(".")
    return f"{mant}e{int(exp):+d}".replace("e+", "e+")


# ====================================================================== Engine
@dataclass
class EvalResult:
    value: Number
    text: str                     # plain text, safe to feed back into the parser
    pretty: str = ""              # same value with thousands separators
    assigned: Optional[str] = None


@dataclass
class Preview:
    ok: bool = False
    text: str = ""                # formatted result (grouped) when ok
    error: str = ""
    incomplete: bool = False
    pretty_expr: str = ""
    subexpressions: List[Tuple[str, str]] = field(default_factory=list)


_ASSIGN_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(?!=)\s*(.*)$", re.S)


class Engine:
    def __init__(self):
        self.angle_mode = "DEG"
        self.variables: Dict[str, Number] = {}
        self.memory: Number = 0
        self.memory_used = False
        self.last_answer: Number = 0
        self.sig_digits = 12
        self.decimals: Optional[int] = None
        self.sci_notation = False

    # ---- formatting ----
    def format_value(self, value: Number, grouped: bool = False) -> str:
        return format_number(value, self.sig_digits, self.decimals, self.sci_notation, grouped)

    # ---- core evaluation ----
    def _compute(self, text: str) -> Number:
        plain = normalize(text.strip())
        if plain and (plain[-1] in "+-*/^(," or re.search(r"(?<![A-Za-z])mod$", plain)):
            raise CalcError("Expression is incomplete", "incomplete")   # e.g. '(2+' or 'sin('
        src = auto_close(plain)
        node = parse(src)
        return evaluate_ast(node, self.variables, self.angle_mode, self.last_answer)

    def evaluate(self, text: str, remember: bool = True) -> EvalResult:
        """Evaluate a full expression (or an assignment like 'x = 5*3')."""
        m = _ASSIGN_RE.match(text)
        if m:
            name, rhs = m.group(1), m.group(2)
            self._check_name(name)
            if not rhs.strip():
                raise CalcError("Nothing to assign", "incomplete")
            value = self._compute(rhs)
            self.variables[name] = value
            plain = self.format_value(value)
            return EvalResult(value, plain, self.format_value(value, True), assigned=name)
        value = self._compute(text)
        if remember:
            self.last_answer = value
        return EvalResult(value, self.format_value(value), self.format_value(value, True))

    def value_of(self, text: str) -> Number:
        """Value of an expression WITHOUT assigning variables or changing Ans."""
        m = _ASSIGN_RE.match(text)
        return self._compute(m.group(2) if m else text)

    def preview(self, text: str) -> Preview:
        """Non-destructive live evaluation used while typing."""
        pv = Preview()
        if not text.strip():
            return pv
        pv.pretty_expr = prettify(text)
        body = text
        m = _ASSIGN_RE.match(text)
        if m:
            body = m.group(2)
        try:
            src = auto_close(normalize(body.strip()))
            node = parse(src)
            value = evaluate_ast(node, self.variables, self.angle_mode, self.last_answer)
            pv.ok = True
            pv.text = self.format_value(value, True)
            pv.subexpressions = self._subexpressions(src, node)
        except CalcError as err:
            pv.error = err.message
            pv.incomplete = err.incomplete
        return pv

    def _subexpressions(self, src: str, root) -> List[Tuple[str, str]]:
        found: List[Tuple[str, str]] = []
        seen = set()

        def walk(n, top=False):
            if not isinstance(n, tuple):
                return
            kind = n[0]
            span = None
            if kind == "group":
                span = n[2]
            elif kind == "call":
                span = None
            if kind == "group" and not top:
                text = src[span[0]:span[1]].strip()
                self._add_sub(found, seen, text)
            if kind == "call":
                a, b = n[3]
                # call text = name + "(" + args + ")"
                start = src.rfind(n[1], 0, a)
                text = src[start:b + 1].strip() if start >= 0 else ""
                self._add_sub(found, seen, text)
            for child in n[1:]:
                if isinstance(child, tuple):
                    walk(child)
                elif isinstance(child, list):
                    for c in child:
                        walk(c)

        walk(root, top=True)
        return found[:8]

    def _add_sub(self, found, seen, text: str) -> None:
        if not text or text in seen:
            return
        try:
            node = parse(text)
            if node[0] == "num":
                return
            val = evaluate_ast(node, self.variables, self.angle_mode, self.last_answer)
        except CalcError:
            return
        seen.add(text)
        found.append((prettify(text), self.format_value(val, True)))

    # ---- variables ----
    @staticmethod
    def _check_name(name: str) -> None:
        if name.lower() in RESERVED or name.lower() in CONSTANT_NAMES:
            raise CalcError(f"'{name}' is a reserved name")

    def set_variable(self, name: str, expression: str) -> Number:
        name = name.strip()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise CalcError("Variable names use letters, digits and _ (not starting with a digit)")
        self._check_name(name)
        value = self._compute(expression)
        self.variables[name] = value
        return value

    def delete_variable(self, name: str) -> None:
        if name not in self.variables:
            raise CalcError(f"Undefined variable '{name}'")
        del self.variables[name]

    # ---- memory ----
    def memory_clear(self) -> None:
        self.memory, self.memory_used = 0, False

    def memory_store(self, value: Number) -> None:
        self.memory, self.memory_used = value, True

    def memory_add(self, value: Number) -> None:
        self.memory, self.memory_used = _check(self.memory + value), True

    def memory_subtract(self, value: Number) -> None:
        self.memory, self.memory_used = _check(self.memory - value), True

    def memory_recall(self) -> Number:
        return self.memory
