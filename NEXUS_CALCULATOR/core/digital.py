"""core/digital.py - number systems and Boolean logic (no eval: expressions are parsed safely)."""
from __future__ import annotations

import itertools
import re
from fractions import Fraction
from typing import List, Tuple

from core.errors import CalcError

DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
BASES = {"Binary (2)": 2, "Octal (8)": 8, "Decimal (10)": 10, "Hexadecimal (16)": 16}


def parse_in_base(text: str, base: int) -> Fraction:
    t = (text or "").strip().upper().replace("_", "").replace(" ", "")
    if not t:
        raise CalcError("Type a number first")
    neg = t.startswith("-")
    t = t.lstrip("+-")
    for pre in ("0X", "0B", "0O"):
        if t.startswith(pre) and base in (16, 2, 8):
            t = t[2:]
    whole, _, frac = t.partition(".")
    try:
        v = Fraction(int(whole or "0", base))
        for i, ch in enumerate(frac, 1):
            d = DIGITS.index(ch)
            if d >= base:
                raise ValueError
            v += Fraction(d, base ** i)
        if whole:
            for ch in whole:
                if DIGITS.index(ch) >= base:
                    raise ValueError
    except ValueError:
        raise CalcError(f"'{text}' is not a valid base-{base} number")
    return -v if neg else v


def to_base(v: Fraction, base: int, places: int = 12) -> str:
    neg = v < 0
    v = abs(v)
    whole = int(v)
    frac = v - whole
    s = ""
    w = whole
    while True:
        s = DIGITS[w % base] + s
        w //= base
        if w == 0:
            break
    if frac:
        s += "."
        n = 0
        while frac and n < places:
            frac *= base
            d = int(frac)
            s += DIGITS[d]
            frac -= d
            n += 1
        if frac:
            s += "…"
    return ("-" if neg else "") + s


def convert(text: str, from_base: str, bits: str = "8") -> str:
    base = BASES.get(from_base, 10)
    v = parse_in_base(text, base)
    L = [f"Input: {text.strip()}  (base {base})", ""]
    for name, b in BASES.items():
        L.append(f"{name:<18}: {to_base(v, b)}")
    for b in (3, 5, 7, 12, 32):
        L.append(f"{'Base ' + str(b):<18}: {to_base(v, b)}")
    if v.denominator == 1:
        n = int(bits)
        iv = int(v)
        lo, hi = -(1 << (n - 1)), (1 << n) - 1
        if lo <= iv <= hi:
            L += ["", f"{n}-bit representation:", f"  unsigned / two's complement : {format(iv & ((1 << n) - 1), f'0{n}b')}"]
            if iv < 0:
                L.append(f"  (= ones' complement of |{iv}| plus 1)")
            L.append(f"  hexadecimal                 : {format(iv & ((1 << n) - 1), f'0{(n + 3) // 4}X')}")
            oc = ((~abs(iv)) & ((1 << n) - 1)) if iv < 0 else iv
            L.append(f"  ones' complement            : {format(oc, f'0{n}b')}")
            L.append(f"  signed range for {n} bits    : {lo} to {(1 << (n - 1)) - 1}")
        else:
            L += ["", f"Does not fit in {n} bits (range {lo} to {hi}). Pick a larger size."]
    return "\n".join(L)


def arithmetic(a: str, b: str, base_name: str, op: str) -> str:
    base = BASES.get(base_name, 2)
    x, y = parse_in_base(a, base), parse_in_base(b, base)
    if op == "+":
        r = x + y
    elif op == "−":
        r = x - y
    elif op == "×":
        r = x * y
    else:
        if y == 0:
            raise CalcError("Cannot divide by zero")
        r = x / y
    L = [f"{to_base(x, base)} {op} {to_base(y, base)}  (base {base})", "", f"Result in base {base}: {to_base(r, base)}", ""]
    for name, bb in BASES.items():
        L.append(f"{name:<18}: {to_base(r, bb)}")
    if op == "÷" and x.denominator == 1 and y.denominator == 1:
        q, rem = divmod(int(x), int(y))
        L.append(f"\nInteger division: quotient {to_base(Fraction(q), base)}, remainder {to_base(Fraction(rem), base)}")
    return "\n".join(L)


# ------------------------------------------------------------------ Boolean logic
GATES = {
    "AND": lambda a, b: a & b, "OR": lambda a, b: a | b, "XOR": lambda a, b: a ^ b,
    "NAND": lambda a, b: 1 - (a & b), "NOR": lambda a, b: 1 - (a | b), "XNOR": lambda a, b: 1 - (a ^ b),
}
GATE_NOTES = {
    "AND": "Output is 1 only when ALL inputs are 1.   Y = A · B",
    "OR": "Output is 1 when ANY input is 1.   Y = A + B",
    "XOR": "Output is 1 when the inputs are DIFFERENT.   Y = A ⊕ B",
    "NAND": "AND followed by NOT (universal gate).   Y = (A · B)'",
    "NOR": "OR followed by NOT (universal gate).   Y = (A + B)'",
    "XNOR": "Output is 1 when the inputs are the SAME.   Y = (A ⊕ B)'",
    "NOT": "Inverts the input.   Y = A'",
}


def gate_table(gate: str):
    if gate == "NOT":
        rows = [(0, 1), (1, 0)]
        return GATE_NOTES["NOT"], ("A", "Y"), rows
    f = GATES[gate]
    rows = [(a, b, f(a, b)) for a in (0, 1) for b in (0, 1)]
    return GATE_NOTES[gate], ("A", "B", "Y"), rows


_TOK = re.compile(r"\s*(NAND|NOR|XNOR|XOR|AND|OR|NOT|TRUE|FALSE|[A-Za-z]\w*|[01]|[()!~&|^+*·⊕'])", re.I)
_WORDS = {"NAND", "NOR", "XNOR", "XOR", "AND", "OR", "NOT", "TRUE", "FALSE"}


def _tokens(s: str) -> List[str]:
    out, pos = [], 0
    s = s.strip()
    while pos < len(s):
        m = _TOK.match(s, pos)
        if not m:
            raise CalcError(f"Unexpected character '{s[pos:].strip()[:1]}' in the expression")
        out.append(m.group(1))
        pos = m.end()
    return out


class _Parser:
    """OR/NOR < XOR/XNOR < AND/NAND < NOT, with parentheses.  Builds a tuple tree."""

    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self):
        return self.t[self.i].upper() if self.i < len(self.t) else None

    def eat(self):
        v = self.t[self.i]
        self.i += 1
        return v

    def parse(self):
        node = self.or_()
        if self.i != len(self.t):
            raise CalcError("Unexpected extra text near '" + self.t[self.i] + "'")
        return node

    def or_(self):
        n = self.xor()
        while self.peek() in ("OR", "NOR", "|", "+"):
            op = self.eat().upper()
            n = ("NOR" if op == "NOR" else "OR", n, self.xor())
        return n

    def xor(self):
        n = self.and_()
        while self.peek() in ("XOR", "XNOR", "^", "⊕"):
            op = self.eat().upper()
            n = ("XNOR" if op == "XNOR" else "XOR", n, self.and_())
        return n

    def and_(self):
        n = self.not_()
        while True:
            p = self.peek()
            if p in ("AND", "NAND", "&", "*", "·"):
                op = self.eat().upper()
                n = ("NAND" if op == "NAND" else "AND", n, self.not_())
            elif p is not None and (p in ("(", "NOT", "!", "~", "0", "1", "TRUE", "FALSE") or
                                    (p not in _WORDS and p[0].isalpha())):
                n = ("AND", n, self.not_())                    # implicit AND:  A'B  or  A(B+C)
            else:
                return n

    def not_(self):
        if self.peek() in ("NOT", "!", "~"):
            self.eat()
            return self.postfix(("NOT", self.not_()))
        return self.atom()

    def postfix(self, n):
        while self.peek() == "'":
            self.eat()
            n = ("NOT", n)
        return n

    def atom(self):
        p = self.peek()
        if p is None:
            raise CalcError("The expression ends too early")
        if p == "(":
            self.eat()
            n = self.or_()
            if self.peek() != ")":
                raise CalcError("Missing closing bracket )")
            self.eat()
            return self.postfix(n)
        tok = self.eat()
        if tok.upper() in _WORDS - {"TRUE", "FALSE"} or tok in ")'":
            raise CalcError(f"'{tok}' is not expected here")
        if tok in ("1", "0") or tok.upper() in ("TRUE", "FALSE"):
            return self.postfix(("CONST", 1 if tok in ("1",) or tok.upper() == "TRUE" else 0))
        return self.postfix(("VAR", tok.upper()))


def _vars(n, acc):
    if n[0] == "VAR":
        acc.add(n[1])
    elif n[0] != "CONST":
        for c in n[1:]:
            _vars(c, acc)


def _eval(n, env):
    k = n[0]
    if k == "CONST":
        return n[1]
    if k == "VAR":
        return env[n[1]]
    if k == "NOT":
        return 1 - _eval(n[1], env)
    a, b = _eval(n[1], env), _eval(n[2], env)
    return GATES[k](a, b)


def truth_table(expr: str):
    tree = _Parser(_tokens(expr)).parse()
    acc: set = set()
    _vars(tree, acc)
    names = sorted(acc)
    if len(names) > 6:
        raise CalcError("Up to 6 variables are supported")
    rows = []
    for combo in itertools.product((0, 1), repeat=len(names)):
        rows.append(combo + (_eval(tree, dict(zip(names, combo))),))
    minterms = [i for i, r in enumerate(rows) if r[-1] == 1]
    maxterms = [i for i, r in enumerate(rows) if r[-1] == 0]
    L = [f"Expression: {expr.strip()}", f"Variables : {', '.join(names) if names else '(none)'}", ""]
    L.append("  ".join(names + ["Y"]))
    L.append("-" * (3 * (len(names) + 1)))
    for r in rows:
        L.append("  ".join(str(v) for v in r))
    L += ["", f"Minterms  Σm({', '.join(map(str, minterms))})" if minterms else "Minterms  none (always 0)",
          f"Maxterms  ΠM({', '.join(map(str, maxterms))})" if maxterms else "Maxterms  none (always 1)"]
    if rows and not minterms:
        L.append("Result: contradiction (always 0)")
    elif rows and not maxterms:
        L.append("Result: tautology (always 1)")
    if names and minterms and maxterms:
        try:
            from sympy import symbols
            from sympy.logic.boolalg import SOPform
            syms = symbols(" ".join(names))
            syms = (syms,) if not isinstance(syms, tuple) else syms
            sop = SOPform(list(syms), minterms)
            txt = str(sop).replace("&", "·").replace("|", "+").replace("~", "¬")
            L.append(f"Simplified (sum of products): {txt}")
        except Exception:
            pass
    return "\n".join(L), tuple(names + ["Y"]), rows
