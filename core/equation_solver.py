"""
core/equation_solver.py - SymPy-powered algebra and calculus (Phase 8)

SAFETY: user text is parsed with NEXUS's own parser and the resulting AST is
converted to SymPy objects node by node. SymPy's string parser (which uses
eval) is never used on user input.

HONESTY ABOUT STEPS: only linear and quadratic equations get a worked
explanation, and those steps are computed from the real coefficients. For
everything else the app shows the result SymPy returned and says so - it does
not pretend to show verified step-by-step working.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import List, Optional

import sympy as sp

from core.errors import CalcError
from core.parser import normalize, parse

TIMEOUT_SECONDS = 15


@dataclass
class SolverResult:
    title: str
    lines: List[str] = field(default_factory=list)      # the answer(s)
    steps: List[str] = field(default_factory=list)      # computed working (linear/quadratic only)
    note: str = ""

    def as_text(self) -> str:
        out = [self.title, ""] + self.lines
        if self.steps:
            out += ["", "Worked steps (computed from the coefficients):"] + [f"  {s}" for s in self.steps]
        if self.note:
            out += ["", self.note]
        return "\n".join(out)


# ------------------------------------------------------------------ AST -> SymPy
def ast_to_sympy(node):
    k = node[0]
    if k == "num":
        v = node[1]
        return sp.Integer(v) if isinstance(v, int) else sp.Rational(repr(v))
    if k == "name":
        n = node[1]
        low = n.lower()
        if low == "pi":
            return sp.pi
        if low == "e":
            return sp.E
        if low == "phi":
            return sp.GoldenRatio
        if low == "ans":
            raise CalcError("'ans' cannot be used in the solver")
        return sp.Symbol(n)
    if k == "group":
        return ast_to_sympy(node[1])
    if k == "neg":
        return -ast_to_sympy(node[1])
    if k == "pos":
        return ast_to_sympy(node[1])
    if k == "pct":
        return ast_to_sympy(node[1]) / 100
    if k == "fact":
        return sp.factorial(ast_to_sympy(node[1]))
    if k == "bin":
        a, b = ast_to_sympy(node[2]), ast_to_sympy(node[3])
        op = node[1]
        return {"+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b,
                "/": lambda: a / b, "^": lambda: a ** b, "mod": lambda: sp.Mod(a, b)}[op]()
    if k == "call":
        name, args = node[1], [ast_to_sympy(a) for a in node[2]]
        table = {
            "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "asin": sp.asin, "acos": sp.acos,
            "atan": sp.atan, "sinh": sp.sinh, "cosh": sp.cosh, "tanh": sp.tanh,
            "sqrt": sp.sqrt, "abs": sp.Abs, "exp": sp.exp, "ln": sp.log,
            "cbrt": lambda x: sp.Pow(x, sp.Rational(1, 3)),
            "sq": lambda x: x ** 2, "cube": lambda x: x ** 3, "recip": lambda x: 1 / x,
            "fact": sp.factorial, "floor": sp.floor, "ceil": sp.ceiling, "sign": sp.sign,
        }
        if name == "log":
            return sp.log(args[0], 10) if len(args) == 1 else sp.log(args[0], args[1])
        if name == "log2":
            return sp.log(args[0], 2)
        if name == "root" and len(args) == 2:
            return sp.Pow(args[0], 1 / args[1])
        if name in table and len(args) == 1:
            return table[name](args[0])
        raise CalcError(f"'{name}' is not supported in the solver")
    raise CalcError("Unsupported expression")


def to_sympy(text: str):
    return ast_to_sympy(parse(normalize(text)))


def _eq_from_text(text: str):
    """'x^2-5x+6=0' -> sp.Eq ; 'x^2-4' -> expression treated as '= 0'."""
    if "=" in text:
        left, _, right = text.partition("=")
        if "=" in right:
            raise CalcError("Only one '=' is allowed in an equation")
        if not left.strip() or not right.strip():
            raise CalcError("Both sides of '=' need a value", "incomplete")
        return sp.Eq(to_sympy(left), to_sympy(right))
    return sp.Eq(to_sympy(text), 0)


def pretty(expr) -> str:
    return str(expr).replace("**", "^").replace("*", "·")


def _symbol(name: str) -> sp.Symbol:
    name = (name or "x").strip() or "x"
    if not name.isidentifier():
        raise CalcError("Variable must be a single name such as x")
    return sp.Symbol(name)


# ------------------------------------------------------------------ operations
def solve_equations(text: str, variable: str = "x") -> SolverResult:
    parts = [p.strip() for p in text.replace("\n", ";").split(";") if p.strip()]
    if not parts:
        raise CalcError("Enter an equation", "incomplete")
    if len(parts) > 6:
        raise CalcError("Up to 6 simultaneous equations are supported")
    eqs = [_eq_from_text(p) for p in parts]

    if len(eqs) == 1:
        eq = eqs[0]
        var = _symbol(variable)
        if var not in eq.free_symbols:
            free = sorted(eq.free_symbols, key=str)
            if len(free) == 1:
                var = free[0]
            elif not free:
                return SolverResult("Solve", [f"{pretty(eq.lhs)} = {pretty(eq.rhs)} is "
                                               f"{'always true' if sp.simplify(eq.lhs - eq.rhs) == 0 else 'never true'}"])
        sols = sp.solve(eq, var)
        lines = [f"{var} = {pretty(s)}" + _approx(s) for s in sols] or ["No solution found"]
        res = SolverResult(f"Solve {pretty(eq.lhs)} = {pretty(eq.rhs)} for {var}", lines)
        res.steps = _worked_steps(eq, var)
        if not res.steps:
            res.note = "Result computed by SymPy. No step-by-step breakdown is available for this type of equation."
        return res

    symbols = sorted(set().union(*[e.free_symbols for e in eqs]), key=str)
    if not symbols:
        raise CalcError("These equations contain no variables")
    sols = sp.solve(eqs, symbols, dict=True)
    if not sols:
        return SolverResult("Simultaneous equations", ["No solution (the system is inconsistent)"])
    lines = []
    for i, sol in enumerate(sols, 1):
        prefix = f"Solution {i}: " if len(sols) > 1 else ""
        lines.append(prefix + ",  ".join(f"{k} = {pretty(v)}{_approx(v)}" for k, v in sol.items()))
    return SolverResult("Simultaneous equations", lines,
                        note="Result computed by SymPy. No step-by-step breakdown is shown for systems.")


def _approx(value) -> str:
    try:
        if value.free_symbols or value.is_Integer or value.is_Rational and value.q == 1:
            return ""
        approx = sp.N(value, 8)
        return f"   (≈ {approx})" if approx.is_real else ""
    except Exception:
        return ""


def _worked_steps(eq, var) -> List[str]:
    """Real working for linear and quadratic equations in one variable."""
    expr = sp.expand(eq.lhs - eq.rhs)
    try:
        poly = sp.Poly(expr, var)
    except sp.PolynomialError:
        return []
    if poly.free_symbols_in_domain or len(expr.free_symbols - {var}) > 0:
        return []
    deg = poly.degree()
    coeffs = poly.all_coeffs()
    if deg == 1:
        a, b = coeffs
        return [f"Move everything to one side:  {pretty(expr)} = 0",
                f"Isolate {var}:  {var} = -({pretty(b)}) / {pretty(a)}",
                f"{var} = {pretty(sp.nsimplify(-b / a))}"]
    if deg == 2:
        a, b, c = coeffs
        disc = sp.simplify(b ** 2 - 4 * a * c)
        steps = [f"Write as a{var}² + b{var} + c = 0 with a = {pretty(a)}, b = {pretty(b)}, c = {pretty(c)}",
                 f"Discriminant D = b² - 4ac = ({pretty(b)})² - 4({pretty(a)})({pretty(c)}) = {pretty(disc)}"]
        if disc > 0:
            steps.append(f"D > 0, so there are two real roots:  {var} = (-b ± √D) / 2a")
        elif disc == 0:
            steps.append(f"D = 0, so there is one repeated real root:  {var} = -b / 2a")
        else:
            steps.append("D < 0, so there are no real roots (two complex roots)")
        roots = sp.solve(expr, var)
        steps.append("Roots:  " + ",  ".join(f"{var} = {pretty(r)}" for r in roots))
        return steps
    return []


def simplify_expr(text: str) -> SolverResult:
    e = to_sympy(text)
    return SolverResult("Simplify", [f"{pretty(e)}   →   {pretty(sp.simplify(e))}"],
                        note="Result computed by SymPy.")


def factor_expr(text: str) -> SolverResult:
    e = to_sympy(text)
    return SolverResult("Factorise", [f"{pretty(e)}   →   {pretty(sp.factor(e))}"],
                        note="Result computed by SymPy.")


def expand_expr(text: str) -> SolverResult:
    e = to_sympy(text)
    return SolverResult("Expand", [f"{pretty(e)}   →   {pretty(sp.expand(e))}"],
                        note="Result computed by SymPy.")


def differentiate(text: str, variable: str = "x", order: int = 1) -> SolverResult:
    e, v = to_sympy(text), _symbol(variable)
    if not 1 <= order <= 5:
        raise CalcError("Derivative order must be between 1 and 5")
    d = sp.diff(e, v, order)
    return SolverResult(f"Derivative d{'^' + str(order) if order > 1 else ''}/d{v}{'^' + str(order) if order > 1 else ''}",
                        [f"{pretty(d)}"], note="Result computed by SymPy.")


def integrate_expr(text: str, variable: str = "x", lower: str = "", upper: str = "") -> SolverResult:
    e, v = to_sympy(text), _symbol(variable)
    if lower.strip() or upper.strip():
        if not (lower.strip() and upper.strip()):
            raise CalcError("Give both limits for a definite integral, or neither")
        lo, hi = to_sympy(lower), to_sympy(upper)
        r = sp.integrate(e, (v, lo, hi))
        if r.has(sp.Integral):
            return SolverResult("Definite integral", ["SymPy could not find a closed form"])
        return SolverResult(f"Definite integral from {pretty(lo)} to {pretty(hi)}",
                            [pretty(r) + _approx(r)], note="Result computed by SymPy.")
    r = sp.integrate(e, v)
    if r.has(sp.Integral):
        return SolverResult("Indefinite integral", ["SymPy could not find a closed form"])
    return SolverResult("Indefinite integral", [pretty(r) + " + C"], note="Result computed by SymPy.")


def limit_expr(text: str, variable: str, point: str, direction: str = "both sides") -> SolverResult:
    e, v = to_sympy(text), _symbol(variable)
    if not point.strip():
        raise CalcError("Enter the point the variable approaches (use oo for infinity)", "incomplete")
    pt = sp.oo if point.strip().lower() in ("oo", "inf", "infinity", "∞") else (
        -sp.oo if point.strip().lower() in ("-oo", "-inf", "-infinity", "-∞") else to_sympy(point))
    dirs = {"both sides": "+-", "from the right (+)": "+", "from the left (-)": "-"}
    r = sp.limit(e, v, pt, dirs.get(direction, "+-"))
    return SolverResult(f"Limit as {v} → {pretty(pt)}", [pretty(r) + _approx(r)],
                        note="Result computed by SymPy.")


def run_with_timeout(fn, *args, **kwargs):
    """Run a SymPy job in a worker thread so a hard problem cannot freeze the app forever."""
    box = {}

    def work():
        try:
            box["value"] = fn(*args, **kwargs)
        except BaseException as exc:  # noqa
            box["error"] = exc

    t = threading.Thread(target=work, daemon=True)
    t.start()
    t.join(TIMEOUT_SECONDS)
    if t.is_alive():
        raise CalcError(f"This took longer than {TIMEOUT_SECONDS} seconds and was stopped")
    if "error" in box:
        err = box["error"]
        if isinstance(err, CalcError):
            raise err
        if isinstance(err, (sp.SympifyError, NotImplementedError, ValueError, TypeError, ZeroDivisionError)):
            raise CalcError("SymPy could not handle this expression")
        raise CalcError("Could not solve this problem")
    return box["value"]
