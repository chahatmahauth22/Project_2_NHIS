"""
core/parser.py - SAFE expression parser (Phase 3)

Turns text into an AST (nested tuples). It never calls eval()/exec(); the only
things it can ever produce are numbers, variables, constants, operators and
calls to a fixed whitelist of function names, so user input cannot run code.

AST nodes
---------
("num", value)                 int or float literal
("name", identifier)           variable or constant
("bin", op, left, right)       op in + - * / ^ mod
("neg", node) / ("pos", node)
("pct", node)                  postfix %
("fact", node)                 postfix !
("group", node, (start, end))  parenthesised sub-expression + its text span
("call", fname, [args], (start, end))

Precedence (low -> high):  + -   <   * / mod, implicit multiplication
                           <   unary + -   <   ^ (right-assoc)   <   ! %
"""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

from core.errors import CalcError

MAX_LENGTH = 500
MAX_DEPTH = 60

# Functions the parser recognises (the evaluator owns the implementations)
FUNCTION_NAMES = {
    "sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh",
    "sqrt", "cbrt", "root", "abs", "recip", "exp", "ln", "log", "log2",
    "fact", "perm", "npr", "comb", "ncr", "gcd", "lcm", "rand", "randint",
    "floor", "ceil", "round", "sq", "cube", "mod", "sigfig", "sign",
}
CONSTANT_NAMES = {"pi", "e", "phi", "ans"}
RESERVED = FUNCTION_NAMES | CONSTANT_NAMES | {"mod"}

_NUM_RE = re.compile(r"(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_ID_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

# Friendly symbols -> plain ASCII before tokenizing
_REPLACE = {
    "×": "*", "·": "*", "÷": "/", "−": "-", "–": "-", "—": "-",
    "²": "^2", "³": "^3", "√": "sqrt", "∛": "cbrt", "π": "pi", "φ": "phi",
    "**": "^", "，": ",",
}


def normalize(text: str) -> str:
    for k, v in _REPLACE.items():
        text = text.replace(k, v)
    return text


class Token:
    __slots__ = ("kind", "value", "pos")

    def __init__(self, kind: str, value, pos: int):
        self.kind, self.value, self.pos = kind, value, pos

    def __repr__(self):  # pragma: no cover
        return f"Token({self.kind},{self.value!r})"


def tokenize(text: str) -> List[Token]:
    if len(text) > MAX_LENGTH:
        raise CalcError(f"Expression is too long (max {MAX_LENGTH} characters)")
    tokens: List[Token] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        m = _NUM_RE.match(text, i)
        if m:
            raw = m.group(0)
            try:
                value = float(raw) if re.search(r"[.eE]", raw) else int(raw)
            except (ValueError, OverflowError):
                raise CalcError(f"Invalid number '{raw}'")
            tokens.append(Token("num", value, i))
            i = m.end()
            continue
        m = _ID_RE.match(text, i)
        if m:
            tokens.append(Token("id", m.group(0), i))
            i = m.end()
            continue
        if ch in "+-*/^%!":
            tokens.append(Token("op", ch, i))
        elif ch == "(":
            tokens.append(Token("lp", ch, i))
        elif ch == ")":
            tokens.append(Token("rp", ch, i))
        elif ch == ",":
            tokens.append(Token("comma", ch, i))
        else:
            raise CalcError(f"Unexpected character '{ch}'")
        i += 1
    tokens.append(Token("eof", None, n))
    return tokens


class _Parser:
    def __init__(self, text: str):
        self.text = text
        self.toks = tokenize(text)
        self.i = 0
        self.depth = 0

    # -- helpers -----------------------------------------------------------
    @property
    def cur(self) -> Token:
        return self.toks[self.i]

    def peek(self, k: int = 1) -> Token:
        return self.toks[min(self.i + k, len(self.toks) - 1)]

    def advance(self) -> Token:
        t = self.toks[self.i]
        self.i += 1
        return t

    def is_op(self, *ops: str) -> bool:
        return self.cur.kind == "op" and self.cur.value in ops

    def starts_operand(self, t: Token) -> bool:
        return t.kind in ("num", "id", "lp")

    def enter(self) -> None:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise CalcError("Expression is nested too deeply")

    def leave(self) -> None:
        self.depth -= 1

    # -- grammar -----------------------------------------------------------
    def parse(self):
        if self.cur.kind == "eof":
            raise CalcError("Empty expression", "incomplete")
        node = self.additive()
        if self.cur.kind == "rp":
            raise CalcError("Unmatched closing bracket ')'")
        if self.cur.kind == "comma":
            raise CalcError("Unexpected comma")
        if self.cur.kind != "eof":
            raise CalcError("Missing operator between values")
        return node

    def additive(self):
        node = self.multiplicative()
        while self.is_op("+", "-"):
            op = self.advance().value
            right = self.multiplicative()
            node = ("bin", op, node, right)
        return node

    def multiplicative(self):
        node = self.unary()
        while True:
            if self.is_op("*", "/"):
                op = self.advance().value
                node = ("bin", op, node, self.unary())
            elif self.is_op("%") and self.starts_operand(self.peek()):
                self.advance()                       # "10 % 3" -> modulus
                node = ("bin", "mod", node, self.unary())
            elif self.cur.kind == "id" and self.cur.value.lower() == "mod":
                self.advance()
                node = ("bin", "mod", node, self.unary())
            elif self.cur.kind == "id" or self.cur.kind == "lp":
                # implicit multiplication: 2pi, 3(4+1), x y, (a)(b)
                node = ("bin", "*", node, self.unary())
            else:
                return node

    def unary(self):
        if self.is_op("-"):
            self.advance()
            self.enter()
            try:
                return ("neg", self.unary())
            finally:
                self.leave()
        if self.is_op("+"):
            self.advance()
            self.enter()
            try:
                return ("pos", self.unary())
            finally:
                self.leave()
        return self.power()

    def power(self):
        base = self.postfix()
        if self.is_op("^"):
            self.advance()
            self.enter()
            try:
                exp = self.unary()       # right-associative, allows 2^-3
            finally:
                self.leave()
            return ("bin", "^", base, exp)
        return base

    def postfix(self):
        node = self.primary()
        while True:
            if self.is_op("!"):
                self.advance()
                node = ("fact", node)
            elif self.is_op("%") and not self.starts_operand(self.peek()):
                self.advance()
                node = ("pct", node)
            else:
                return node

    def primary(self):
        t = self.cur
        if t.kind == "num":
            self.advance()
            return ("num", t.value)
        if t.kind == "id":
            return self.identifier()
        if t.kind == "lp":
            start = t.pos + 1
            self.advance()
            self.enter()
            try:
                if self.cur.kind == "rp":
                    raise CalcError("Empty brackets '()'")
                inner = self.additive()
            finally:
                self.leave()
            if self.cur.kind != "rp":
                raise CalcError("Missing closing bracket ')'", "incomplete")
            end = self.cur.pos
            self.advance()
            return ("group", inner, (start, end))
        if t.kind == "eof":
            raise CalcError("Expression is incomplete", "incomplete")
        if t.kind == "rp":
            raise CalcError("Unmatched closing bracket ')'")
        if t.kind == "comma":
            raise CalcError("Unexpected comma")
        raise CalcError(f"Unexpected '{t.value}'")

    def identifier(self):
        t = self.advance()
        name = t.value
        low = name.lower()
        if low in FUNCTION_NAMES and low != "mod":
            if self.cur.kind != "lp":
                raise CalcError(f"'{low}' needs brackets, e.g. {low}(x)")
            start = self.cur.pos + 1
            self.advance()
            args = []
            self.enter()
            try:
                if self.cur.kind == "rp":
                    pass                                   # zero-argument call, e.g. rand()
                else:
                    args.append(self.additive())
                    while self.cur.kind == "comma":
                        self.advance()
                        args.append(self.additive())
            finally:
                self.leave()
            if self.cur.kind != "rp":
                raise CalcError("Missing closing bracket ')'", "incomplete")
            end = self.cur.pos
            self.advance()
            return ("call", low, args, (start, end))
        if low == "mod":
            raise CalcError("'mod' needs a value on both sides, e.g. 10 mod 3")
        return ("name", name)


def parse(text: str):
    """Parse `text` into an AST. Raises CalcError on bad input."""
    return _Parser(normalize(text)).parse()


def auto_close(text: str) -> str:
    """Append missing ')' so 'sin(30' behaves like 'sin(30)'."""
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
    return text + ")" * depth


def prettify(text: str) -> str:
    """Make an expression look nice for display (does not change its meaning)."""
    out = text
    out = out.replace("**", "^")
    out = re.sub(r"(?<![A-Za-z])pi(?![A-Za-z0-9_])", "π", out)
    out = re.sub(r"(?<![A-Za-z])phi(?![A-Za-z0-9_])", "φ", out)
    out = out.replace("*", "×").replace("/", "÷")
    out = re.sub(r"(?<=[\w)])\s*-\s*", " − ", out)
    out = out.replace("^2", "²").replace("^3", "³")
    out = re.sub(r"\s*([+×÷])\s*", r" \1 ", out)
    return re.sub(r"\s{2,}", " ", out).strip()
