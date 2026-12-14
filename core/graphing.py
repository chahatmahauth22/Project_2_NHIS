"""
core/graphing.py - sampling equations for the graph plotter (Phase 8)

Equations are parsed by the SAME safe parser as the calculator (no eval).
Trigonometry on graphs always uses RADIANS, as is standard for plotting.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

import numpy as np

from core.engine import evaluate_ast
from core.errors import CalcError
from core.parser import parse, normalize

MAX_EQUATIONS = 6
MAX_POINTS = 4000
Y_LIMIT = 1e6        # points beyond this are treated as "off the chart" (asymptotes)

# colours that stay readable on both dark and light plot backgrounds
GRAPH_COLORS = ["#3BA7FF", "#FF6B6B", "#5FD38D", "#E6A23C", "#B58CF0", "#26C6DA"]


def parse_equation(text: str):
    """'y = x² + 2x + 1', 'f(x)=x^2', or just 'x^2' -> (label, ast)."""
    raw = text.strip()
    if not raw:
        raise CalcError("Enter an equation", "incomplete")
    body = raw
    m = re.match(r"^\s*(?:y|f\s*\(\s*x\s*\))\s*=(?!=)(.*)$", raw, re.I | re.S)
    if m:
        body = m.group(1)
    elif "=" in raw:
        raise CalcError("Use the form y = ... (solve other equations in the Solver tab)")
    if not body.strip():
        raise CalcError("Nothing after '='", "incomplete")
    node = parse(normalize(body))
    return raw, node


def sample(node, xmin: float, xmax: float, points: int = 800,
           variables: Optional[Dict[str, float]] = None) -> Tuple[np.ndarray, np.ndarray]:
    if not (np.isfinite(xmin) and np.isfinite(xmax)) or xmin >= xmax:
        raise CalcError("x-range must have min < max")
    points = max(20, min(int(points), MAX_POINTS))
    xs = np.linspace(xmin, xmax, points)
    ys = np.full(points, np.nan)
    env = dict(variables or {})
    for i, x in enumerate(xs):
        env["x"] = float(x)
        try:
            y = evaluate_ast(node, env, "RAD")
            y = float(y)
            if abs(y) <= Y_LIMIT:
                ys[i] = y
        except (CalcError, OverflowError, ValueError):
            pass
    return xs, ys


def uses_only_x(node, variables: Dict[str, float]) -> None:
    """Raise CalcError if the equation mentions a variable that is not defined."""
    try:
        env = dict(variables)
        env["x"] = 1.0
        evaluate_ast(node, env, "RAD")
    except CalcError as err:
        if err.message.startswith("Undefined variable"):
            raise
