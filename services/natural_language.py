"""
services/natural_language.py - natural-language calculations (Phase 9)

A rule-based interpreter: it recognises a fixed set of phrases, extracts the
numbers, and then runs them through the SAME validated engine / financial /
unit modules as the rest of the app. No AI service and no internet needed.

If a request is not understood, or lacks details (e.g. an interest rate), the
result says so instead of guessing.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Callable, List, Optional

from core import financial, unit_converter
from core.engine import Engine
from core.errors import CalcError

NUM = r"(-?\d[\d,]*(?:\.\d+)?)"


@dataclass
class NLResult:
    ok: bool
    title: str = ""
    answer: str = ""
    details: List[str] = field(default_factory=list)
    expression: str = ""            # expression/summary suitable for tape & history

    def as_text(self) -> str:
        lines = [self.title, f"Answer: {self.answer}"] if self.ok else [self.answer]
        lines += self.details
        return "\n".join(l for l in lines if l)


def _n(text: str) -> str:
    return text.replace(",", "")


def _fmt_out(res: financial.FinResult, *keys: str) -> str:
    wanted = [(k, v) for k, v in res.outputs if not keys or k in keys]
    return ", ".join(f"{k}: {v}" for k, v in wanted)


def _from_fin(res: financial.FinResult, expression: str, headline: Optional[str] = None) -> NLResult:
    head = headline or res.outputs[-1][0]
    answer = dict(res.outputs).get(head, res.outputs[-1][1])
    details = ["Formula: " + res.formulas[0]] + [f"{k}: {v}" for k, v in res.outputs]
    return NLResult(True, res.title, f"{head} = {answer}", details, expression)


class NaturalLanguage:
    def __init__(self, engine: Optional[Engine] = None):
        self.engine = engine or Engine()
        # (pattern, handler) in priority order
        self.rules: List = [
            (r"(?:calculate|compute|find|what(?:'s| is))?\s*(?:the\s*)?%s\s*(?:%%|percent)\s*gst\s*(?:on|of|for)\s*(?:rs\.?|₹|inr|\$)?\s*%s" % (NUM, NUM), self._gst_add),
            (r"(?:calculate|compute|find)?\s*gst\s*(?:of|at)\s*%s\s*(?:%%|percent)\s*(?:on|of|for)\s*(?:rs\.?|₹|inr|\$)?\s*%s" % (NUM, NUM), self._gst_add),
            (r"add\s*%s\s*(?:%%|percent)\s*gst\s*to\s*(?:rs\.?|₹|inr|\$)?\s*%s" % (NUM, NUM), self._gst_add),
            (r"remove\s*%s\s*(?:%%|percent)\s*gst\s*from\s*(?:rs\.?|₹|inr|\$)?\s*%s" % (NUM, NUM), self._gst_remove),
            (r"(?:calculate|compute|find)?\s*(?:a\s*)?discount\s*of\s*%s\s*(?:%%|percent)\s*on\s*(?:rs\.?|₹|inr|\$)?\s*%s" % (NUM, NUM), self._discount),
            (r"(?:increase|raise)\s*%s\s*by\s*%s\s*(?:%%|percent)" % (NUM, NUM), self._increase),
            (r"(?:decrease|reduce|cut)\s*%s\s*by\s*%s\s*(?:%%|percent)" % (NUM, NUM), self._decrease),
            (r"(?:what(?:'s| is)\s*)?%s\s*(?:%%|percent)\s*of\s*%s" % (NUM, NUM), self._percent_of),
            (r"(?:calculate|compute|find|what is)?\s*(?:the\s*)?compound\s*interest\s*(?:on|of|for)\s*(?:rs\.?|₹|inr|\$)?\s*%s(.*)" % NUM, self._compound),
            (r"(?:calculate|compute|find|what is)?\s*(?:the\s*)?simple\s*interest\s*(?:on|of|for)\s*(?:rs\.?|₹|inr|\$)?\s*%s(.*)" % NUM, self._simple),
            (r"(?:calculate|compute|find|what is)?\s*(?:the\s*)?emi\s*(?:for|on|of)\s*(?:a\s*)?(?:loan\s*of\s*)?(?:rs\.?|₹|inr|\$)?\s*%s(.*)" % NUM, self._emi),
            (r"(?:calculate|compute|find|what is)?\s*(?:the\s*)?sip\s*(?:of|for)\s*(?:rs\.?|₹|inr|\$)?\s*%s(.*)" % NUM, self._sip),
            (r"(?:convert\s*)?%s\s*([a-z°/²³ ]+?)\s*(?:into|to|in|=)\s*([a-z°/²³ ]+)" % NUM, self._convert),
        ]

    # ------------------------------------------------------------------ public
    def interpret(self, text: str) -> NLResult:
        raw = text.strip()
        if not raw:
            return NLResult(False, answer="Type a request, e.g. 'What is 25% of 800?'")
        t = raw.lower().strip(" ?.!")
        t = re.sub(r"\s+", " ", t)
        for pattern, handler in self.rules:
            m = re.fullmatch(pattern, t)
            if m:
                try:
                    return handler(m)
                except CalcError as err:
                    return NLResult(False, answer=err.message)
        return self._plain_maths(t, raw)

    # ------------------------------------------------------------------ handlers
    def _gst_add(self, m):
        rate, amount = _n(m.group(1)), _n(m.group(2))
        res = financial.gst(amount, rate, "Add GST")
        return _from_fin(res, f"{rate}% GST on {amount}", "GST amount")

    def _gst_remove(self, m):
        rate, amount = _n(m.group(1)), _n(m.group(2))
        res = financial.gst(amount, rate, "Remove GST")
        return _from_fin(res, f"remove {rate}% GST from {amount}", "Price before GST")

    def _discount(self, m):
        pct_, price = _n(m.group(1)), _n(m.group(2))
        res = financial.discount(price, pct_)
        return _from_fin(res, f"{pct_}% discount on {price}", "Final price")

    def _increase(self, m):
        base, p = _n(m.group(1)), _n(m.group(2))
        value = Decimal(base) * (1 + Decimal(p) / 100)
        return NLResult(True, "Increase by percentage", f"{financial.money(value)}",
                        [f"{base} + {p}% of {base}"], f"{base} increased by {p}%")

    def _decrease(self, m):
        base, p = _n(m.group(1)), _n(m.group(2))
        value = Decimal(base) * (1 - Decimal(p) / 100)
        return NLResult(True, "Decrease by percentage", f"{financial.money(value)}",
                        [f"{base} - {p}% of {base}"], f"{base} decreased by {p}%")

    def _percent_of(self, m):
        p, base = _n(m.group(1)), _n(m.group(2))
        res = self.engine.evaluate(f"{base} * {p} / 100", remember=False)
        return NLResult(True, "Percentage of a number", res.pretty,
                        [f"{p}% of {base} = {base} x {p} / 100"], f"{p}% of {base}")

    def _need(self, rest: str, what: str, example: str):
        raise CalcError(f"I need {what}. Try: '{example}'")

    def _rate_time(self, rest: str):
        rate = re.search(r"(?:at|@|rate of)?\s*%s\s*(?:%%|percent)" % NUM, rest)
        years = re.search(r"(?:for|over|in)\s*%s\s*(years?|yrs?|months?)" % NUM, rest)
        r = _n(rate.group(1)) if rate else None
        t = None
        if years:
            t = Decimal(_n(years.group(1)))
            if years.group(2).startswith("month"):
                t = t / 12
        return r, t

    def _compound(self, m):
        principal, rest = _n(m.group(1)), m.group(2)
        r, t = self._rate_time(rest)
        if r is None or t is None:
            self._need(rest, "an interest rate and a time period", "compound interest on 50000 at 8% for 3 years")
        res = financial.compound_interest(principal, r, t)
        return _from_fin(res, f"compound interest on {principal} at {r}% for {t} years", "Compound interest")

    def _simple(self, m):
        principal, rest = _n(m.group(1)), m.group(2)
        r, t = self._rate_time(rest)
        if r is None or t is None:
            self._need(rest, "an interest rate and a time period", "simple interest on 50000 at 8% for 3 years")
        res = financial.simple_interest(principal, r, t)
        return _from_fin(res, f"simple interest on {principal} at {r}% for {t} years", "Interest")

    def _emi(self, m):
        principal, rest = _n(m.group(1)), m.group(2)
        r, t = self._rate_time(rest)
        if r is None or t is None:
            self._need(rest, "an interest rate and a loan period", "emi for 500000 at 9% for 5 years")
        res = financial.emi(principal, r, t)
        return _from_fin(res, f"EMI for {principal} at {r}% for {t} years", "Monthly EMI")

    def _sip(self, m):
        amount, rest = _n(m.group(1)), m.group(2)
        r, t = self._rate_time(rest)
        if r is None or t is None:
            self._need(rest, "an expected return and a time period", "sip of 5000 monthly at 12% for 10 years")
        res = financial.sip(amount, r, t)
        return _from_fin(res, f"SIP {amount}/month at {r}% for {t} years", "Future value")

    def _convert(self, m):
        value = float(_n(m.group(1)))
        a = unit_converter.find_unit(m.group(2))
        b = unit_converter.find_unit(m.group(3))
        if a is None or b is None:
            bad = m.group(2) if a is None else m.group(3)
            if re.fullmatch(r"[a-z]{3}", bad.strip()) or re.fullmatch(r"[a-z]{3}", m.group(3).strip()):
                raise CalcError("Currency conversion needs exchange rates - use the Currency tab")
            raise CalcError(f"I don't recognise the unit '{bad.strip()}'")
        if a[0] != b[0]:
            raise CalcError(f"Cannot convert {a[0].lower()} ({a[1]}) to {b[0].lower()} ({b[1]})")
        out = unit_converter.convert(a[0], value, a[1], b[1])
        shown = self.engine.format_value(out, grouped=True)
        return NLResult(True, f"{a[0]} conversion", f"{shown} {b[1]}",
                        [f"{self.engine.format_value(value, True)} {a[1]} = {shown} {b[1]}"],
                        f"{m.group(1)} {a[1]} to {b[1]}")

    # ------------------------------------------------------------------ plain maths in words
    _WORDS = [
        (r"\bto the power of\b", "^"), (r"\braised to\b", "^"), (r"\bsquared\b", "^2"), (r"\bcubed\b", "^3"),
        (r"\bmultiplied by\b", "*"), (r"\btimes\b", "*"), (r"\bdivided by\b", "/"), (r"\bover\b", "/"),
        (r"\bplus\b", "+"), (r"\bminus\b", "-"), (r"\bmod(?:ulo)?\b", "mod"), (r"\bx\b", "*"),
        (r"\bsquare root of ([\d.]+)", r"sqrt(\1)"), (r"\bcube root of ([\d.]+)", r"cbrt(\1)"),
        (r"\bfactorial of ([\d]+)", r"fact(\1)"), (r"\blog of ([\d.]+)", r"log(\1)"),
        (r"\bnatural log of ([\d.]+)", r"ln(\1)"), (r"\bpercent\b", "%"),
    ]

    def _plain_maths(self, t: str, raw: str) -> NLResult:
        expr = re.sub(r"^(?:please\s*)?(?:calculate|compute|evaluate|solve|what(?:'s| is)|how much is|find)\s*", "", t)
        expr = expr.replace("=", "").strip()
        for pat, rep in self._WORDS:
            expr = re.sub(pat, rep, expr)
        if not re.search(r"\d", expr):
            return NLResult(False, answer="Sorry, I couldn't understand that. Try 'Calculate 18% GST on 5000', "
                                          "'What is 25% of 800?' or 'Convert 100 kilometres into miles'.")
        try:
            res = self.engine.evaluate(expr.replace(",", ""), remember=False)
        except CalcError:
            return NLResult(False, answer="Sorry, I couldn't understand that. Try 'Calculate 18% GST on 5000', "
                                          "'What is 25% of 800?' or 'Convert 100 kilometres into miles'.")
        return NLResult(True, "Calculation", res.pretty, [f"Interpreted as: {expr}"], expr)
