"""
core/financial.py - financial calculators (Phase 6)

All money maths uses decimal.Decimal (no binary-float drift). Every calculator
returns a FinResult with the formula used, a step-by-step breakdown and the
final outputs, so the GUI can display exactly how the answer was obtained.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
from typing import Callable, Dict, List, Optional, Tuple

from core.errors import CalcError

getcontext().prec = 40
TWO = Decimal("0.01")
HUNDRED = Decimal(100)


def money(x: Decimal) -> str:
    q = x.quantize(TWO, rounding=ROUND_HALF_UP)
    return f"{q:,.2f}"


def pct(x: Decimal) -> str:
    q = x.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP).normalize()
    return f"{q:f}%"


def dec(value, name: str, minimum: Optional[Decimal] = None, positive: bool = False) -> Decimal:
    """Parse user input into a Decimal with friendly errors."""
    try:
        d = Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, ValueError):
        raise CalcError(f"'{name}' must be a number")
    if not d.is_finite():
        raise CalcError(f"'{name}' must be a finite number")
    if positive and d <= 0:
        raise CalcError(f"'{name}' must be greater than zero")
    if minimum is not None and d < minimum:
        raise CalcError(f"'{name}' cannot be less than {minimum}")
    return d


@dataclass
class FinResult:
    title: str
    formulas: List[str]
    steps: List[str] = field(default_factory=list)
    outputs: List[Tuple[str, str]] = field(default_factory=list)
    table: Optional[List[Tuple]] = None           # optional schedule rows
    table_header: Optional[Tuple] = None

    def as_text(self) -> str:
        lines = [self.title, "=" * len(self.title), "", "Formula:"]
        lines += [f"  {f}" for f in self.formulas]
        if self.steps:
            lines += ["", "Working:"] + [f"  {s}" for s in self.steps]
        lines += ["", "Result:"] + [f"  {k}: {v}" for k, v in self.outputs]
        if self.table:
            lines += ["", "Schedule:"]
            if self.table_header:
                lines.append("  " + " | ".join(str(h) for h in self.table_header))
            for row in self.table[:24]:
                lines.append("  " + " | ".join(str(c) for c in row))
            if len(self.table) > 24:
                lines.append(f"  ... {len(self.table) - 24} more rows (export to see all)")
        return "\n".join(lines)


# ------------------------------------------------------------------ calculators
def simple_interest(principal, rate, years) -> FinResult:
    p = dec(principal, "Principal", positive=True)
    r = dec(rate, "Rate (% per year)", Decimal(0))
    t = dec(years, "Time (years)", positive=True)
    si = p * r * t / HUNDRED
    return FinResult(
        "Simple Interest",
        ["SI = P x R x T / 100", "Amount = P + SI"],
        [f"SI = {money(p)} x {r} x {t} / 100 = {money(si)}"],
        [("Interest", money(si)), ("Total amount", money(p + si))],
    )


_FREQ = {"Yearly": 1, "Half-yearly": 2, "Quarterly": 4, "Monthly": 12}


def compound_interest(principal, rate, years, frequency="Yearly") -> FinResult:
    p = dec(principal, "Principal", positive=True)
    r = dec(rate, "Rate (% per year)", Decimal(0))
    t = dec(years, "Time (years)", positive=True)
    n = Decimal(_FREQ.get(frequency, 1))
    growth = (Decimal(1) + r / (HUNDRED * n)) ** (n * t)
    amount = p * growth
    ci = amount - p
    return FinResult(
        "Compound Interest",
        ["A = P x (1 + R / (100 x n)) ^ (n x T)", "CI = A - P"],
        [f"n = {n} ({frequency.lower()} compounding)",
         f"Growth factor = (1 + {r} / {100 * n}) ^ ({n * t}) = {growth.quantize(Decimal('0.000001'))}",
         f"A = {money(p)} x factor = {money(amount)}"],
        [("Compound interest", money(ci)), ("Total amount", money(amount))],
    )


def emi(principal, rate, years) -> FinResult:
    p = dec(principal, "Loan amount", positive=True)
    annual = dec(rate, "Interest rate (% per year)", Decimal(0))
    y = dec(years, "Tenure (years)", positive=True)
    months = int((y * 12).to_integral_value(rounding=ROUND_HALF_UP))
    if months < 1:
        raise CalcError("Tenure must be at least one month")
    r = annual / 12 / HUNDRED
    if r == 0:
        payment = p / months
    else:
        f = (Decimal(1) + r) ** months
        payment = p * r * f / (f - 1)
    total = payment * months
    # amortisation schedule
    balance, rows = p, []
    for m in range(1, months + 1):
        interest = balance * r
        principal_part = payment - interest
        balance = balance - principal_part if m < months else Decimal(0)
        rows.append((m, money(payment), money(principal_part), money(interest), money(max(balance, Decimal(0)))))
    return FinResult(
        "EMI Calculator",
        ["EMI = P x r x (1+r)^n / ((1+r)^n - 1)",
         "r = annual rate / 12 / 100,  n = months"],
        [f"r = {annual} / 12 / 100 = {r.quantize(Decimal('0.00000001'))}", f"n = {months} months"],
        [("Monthly EMI", money(payment)), ("Total interest", money(total - p)),
         ("Total payment", money(total))],
        rows, ("Month", "EMI", "Principal", "Interest", "Balance"),
    )


def loan_repayment(principal, rate, monthly_payment) -> FinResult:
    """How long a fixed monthly payment takes to clear a loan."""
    import math
    p = dec(principal, "Loan amount", positive=True)
    annual = dec(rate, "Interest rate (% per year)", Decimal(0))
    pay = dec(monthly_payment, "Monthly payment", positive=True)
    r = annual / 12 / HUNDRED
    if r == 0:
        n = p / pay
    else:
        if pay <= p * r:
            raise CalcError(f"Payment is too small: it must exceed the monthly interest of {money(p * r)}")
        n = Decimal(-math.log(1 - float(p * r / pay)) / math.log(1 + float(r)))
    months = int(n.to_integral_value(rounding="ROUND_CEILING"))
    balance, total_paid, rows = p, Decimal(0), []
    for m in range(1, months + 1):
        interest = balance * r
        due = balance + interest
        paid = min(pay, due)
        balance = due - paid
        total_paid += paid
        if m % 12 == 0 or m == months:
            rows.append((m, money(paid), money(max(balance, Decimal(0)))))
    years, rem = divmod(months, 12)
    return FinResult(
        "Loan Repayment",
        ["n = -ln(1 - P x r / M) / ln(1 + r)", "P = loan, M = monthly payment, r = monthly rate"],
        [f"r = {annual} / 12 / 100 = {r.quantize(Decimal('0.00000001'))}"],
        [("Months to repay", f"{months} ({years} years {rem} months)"),
         ("Total paid", money(total_paid)), ("Total interest", money(total_paid - p))],
        rows, ("Month", "Last payment", "Balance (at year end / final)"),
    )


def sip(monthly, annual_rate, years) -> FinResult:
    m = dec(monthly, "Monthly investment", positive=True)
    a = dec(annual_rate, "Expected return (% per year)", Decimal(0))
    y = dec(years, "Time (years)", positive=True)
    n = int((y * 12).to_integral_value(rounding=ROUND_HALF_UP))
    if n < 1:
        raise CalcError("Time must be at least one month")
    i = a / 12 / HUNDRED
    fv = m * n if i == 0 else m * (((Decimal(1) + i) ** n - 1) / i) * (Decimal(1) + i)
    invested = m * n
    return FinResult(
        "SIP Calculator",
        ["FV = M x [((1+i)^n - 1) / i] x (1+i)", "i = annual rate / 12 / 100,  n = months"],
        [f"i = {a} / 12 / 100 = {i.quantize(Decimal('0.00000001'))}", f"n = {n} months"],
        [("Total invested", money(invested)), ("Estimated returns", money(fv - invested)),
         ("Future value", money(fv))],
    )


def cagr(begin, end, years) -> FinResult:
    b = dec(begin, "Beginning value", positive=True)
    e = dec(end, "Ending value", positive=True)
    y = dec(years, "Years", positive=True)
    rate = (e / b) ** (Decimal(1) / y) - 1
    return FinResult(
        "CAGR Calculator",
        ["CAGR = (End / Begin) ^ (1 / years) - 1"],
        [f"({e} / {b}) ^ (1 / {y}) - 1"],
        [("CAGR", pct(rate * 100)), ("Absolute growth", pct((e / b - 1) * 100))],
    )


def profit_loss(cost, selling) -> FinResult:
    c = dec(cost, "Cost price", positive=True)
    s = dec(selling, "Selling price", Decimal(0))
    diff = s - c
    label = "Profit" if diff >= 0 else "Loss"
    return FinResult(
        "Profit and Loss",
        ["Profit / Loss = Selling price - Cost price", "Percentage = (Profit or Loss / Cost price) x 100"],
        [f"{money(s)} - {money(c)} = {money(diff)}"],
        [(label, money(abs(diff))), (f"{label} %", pct(abs(diff) / c * 100))],
    )


def discount(price, percent) -> FinResult:
    p = dec(price, "Original price", positive=True)
    d = dec(percent, "Discount %", Decimal(0))
    if d > 100:
        raise CalcError("Discount cannot exceed 100%")
    saved = p * d / HUNDRED
    return FinResult(
        "Discount Calculator",
        ["Discount = Price x Discount% / 100", "Final price = Price - Discount"],
        [f"{money(p)} x {d} / 100 = {money(saved)}"],
        [("You save", money(saved)), ("Final price", money(p - saved))],
    )


def percent_change(old, new) -> FinResult:
    o = dec(old, "Old value")
    n = dec(new, "New value")
    if o == 0:
        raise CalcError("Old value cannot be zero")
    change = (n - o) / abs(o) * 100
    label = "Increase" if change >= 0 else "Decrease"
    return FinResult(
        "Percentage Increase / Decrease",
        ["Change % = (New - Old) / |Old| x 100"],
        [f"({n} - {o}) / {abs(o)} x 100"],
        [(label, pct(abs(change))), ("Difference", f"{(n - o):,.2f}")],
    )


def gst(amount, rate, mode="Add GST") -> FinResult:
    a = dec(amount, "Amount", positive=True)
    r = dec(rate, "GST rate %", Decimal(0))
    if mode == "Remove GST":
        base = a * HUNDRED / (HUNDRED + r)
        tax = a - base
        formulas = ["Base = Amount x 100 / (100 + GST%)", "GST = Amount - Base"]
        steps = [f"{money(a)} x 100 / {100 + r} = {money(base)}"]
        outs = [("Price before GST", money(base)), ("GST amount", money(tax)), ("Price incl. GST", money(a))]
    else:
        tax = a * r / HUNDRED
        base = a
        formulas = ["GST = Amount x GST% / 100", "Total = Amount + GST"]
        steps = [f"{money(a)} x {r} / 100 = {money(tax)}"]
        outs = [("Price before GST", money(a)), ("GST amount", money(tax)), ("Total incl. GST", money(a + tax))]
    half = tax / 2
    outs += [("CGST (half)", money(half)), ("SGST (half)", money(half))]
    return FinResult("GST Calculator", formulas, steps, outs)


# ------------------------------------------------------------------ registry for the GUI
@dataclass
class Field:
    key: str
    label: str
    default: str = ""
    choices: Optional[List[str]] = None


@dataclass
class Calc:
    key: str
    name: str
    fields: List[Field]
    run: Callable[..., FinResult]


CALCULATORS: List[Calc] = [
    Calc("simple", "Simple interest",
         [Field("principal", "Principal", "50000"), Field("rate", "Rate (% per year)", "8"),
          Field("years", "Time (years)", "3")], simple_interest),
    Calc("compound", "Compound interest",
         [Field("principal", "Principal", "50000"), Field("rate", "Rate (% per year)", "8"),
          Field("years", "Time (years)", "3"),
          Field("frequency", "Compounding", "Yearly", list(_FREQ))], compound_interest),
    Calc("emi", "EMI calculator",
         [Field("principal", "Loan amount", "500000"), Field("rate", "Interest rate (% per year)", "9"),
          Field("years", "Tenure (years)", "5")], emi),
    Calc("loan", "Loan repayment",
         [Field("principal", "Loan amount", "500000"), Field("rate", "Interest rate (% per year)", "9"),
          Field("monthly_payment", "Monthly payment", "12000")], loan_repayment),
    Calc("sip", "SIP calculator",
         [Field("monthly", "Monthly investment", "5000"), Field("annual_rate", "Expected return (% per year)", "12"),
          Field("years", "Time (years)", "10")], sip),
    Calc("cagr", "CAGR calculator",
         [Field("begin", "Beginning value", "100000"), Field("end", "Ending value", "250000"),
          Field("years", "Years", "5")], cagr),
    Calc("profit", "Profit and loss",
         [Field("cost", "Cost price", "800"), Field("selling", "Selling price", "1000")], profit_loss),
    Calc("discount", "Discount",
         [Field("price", "Original price", "2000"), Field("percent", "Discount %", "15")], discount),
    Calc("change", "% increase / decrease",
         [Field("old", "Old value", "500"), Field("new", "New value", "600")], percent_change),
    Calc("gst", "GST calculator",
         [Field("amount", "Amount", "5000"), Field("rate", "GST rate %", "18"),
          Field("mode", "Mode", "Add GST", ["Add GST", "Remove GST"])], gst),
]
CALC_BY_NAME = {c.name: c for c in CALCULATORS}
