"""core/statistics_tools.py - descriptive statistics, regression, probability, counting."""
from __future__ import annotations

import math
import re
import statistics as st
from typing import List, Sequence, Tuple

from core.errors import CalcError


def parse_numbers(text: str, name: str = "data") -> List[float]:
    toks = [t for t in re.split(r"[,\s;]+", (text or "").strip()) if t]
    out = []
    for t in toks:
        try:
            out.append(float(t))
        except ValueError:
            raise CalcError(f"'{t}' is not a number in {name}")
    if not out:
        raise CalcError(f"Type some numbers for {name}, separated by spaces or commas")
    return out


def g(x: float) -> str:
    """Compact number: 12.0 -> 12, 3.14159265 -> 3.141593."""
    if x == int(x) and abs(x) < 1e15:
        return str(int(x))
    return f"{x:.6g}" if abs(x) >= 1e-4 else f"{x:.4e}"


def percentile(sorted_x: Sequence[float], p: float) -> float:
    """Linear interpolation, the same as Excel's QUARTILE.INC / PERCENTILE.INC."""
    k = (len(sorted_x) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    return sorted_x[lo] + (sorted_x[hi] - sorted_x[lo]) * (k - lo)


def describe(text: str):
    x = parse_numbers(text)
    n = len(x)
    s = sorted(x)
    mean = sum(x) / n
    var_p = sum((v - mean) ** 2 for v in x) / n
    var_s = sum((v - mean) ** 2 for v in x) / (n - 1) if n > 1 else float("nan")
    counts = {}
    for v in x:
        counts[v] = counts.get(v, 0) + 1
    top = max(counts.values())
    modes = [v for v, c in counts.items() if c == top] if top > 1 else []
    q1, q2, q3 = (percentile(s, p) for p in (0.25, 0.5, 0.75))
    sd_p = math.sqrt(var_p)
    L = [f"Count (n)            : {n}", f"Sum                  : {g(sum(x))}", f"Sum of squares       : {g(sum(v * v for v in x))}",
         f"Mean                 : {g(mean)}", f"Median               : {g(q2)}",
         "Mode                 : " + (", ".join(g(m) for m in sorted(modes)) + f"  (appears {top} times)" if modes else "none (all values different)"),
         f"Minimum / Maximum    : {g(s[0])} / {g(s[-1])}", f"Range                : {g(s[-1] - s[0])}",
         f"Q1 / Q3 / IQR        : {g(q1)} / {g(q3)} / {g(q3 - q1)}",
         f"Variance (population): {g(var_p)}", f"Std dev  (population): {g(sd_p)}"]
    if n > 1:
        L += [f"Variance (sample)    : {g(var_s)}", f"Std dev  (sample)    : {g(math.sqrt(var_s))}"]
    if mean != 0:
        L.append(f"Coeff. of variation  : {g(sd_p / abs(mean) * 100)} %")
    if all(v > 0 for v in x):
        L += [f"Geometric mean       : {g(st.geometric_mean(x))}", f"Harmonic mean        : {g(st.harmonic_mean(x))}"]
    if n > 2 and sd_p > 0:
        m3 = sum((v - mean) ** 3 for v in x) / n
        m4 = sum((v - mean) ** 4 for v in x) / n
        L += [f"Skewness             : {g(m3 / sd_p ** 3)}", f"Excess kurtosis      : {g(m4 / sd_p ** 4 - 3)}"]
    L += ["", "Mean deviation about mean: " + g(sum(abs(v - mean) for v in x) / n),
          "Sorted data: " + " ".join(g(v) for v in s[:60]) + (" ..." if n > 60 else "")]
    if len(counts) <= 30:
        cum = 0
        rows = []
        for v in sorted(counts):
            cum += counts[v]
            rows.append((g(v), counts[v], f"{counts[v] / n * 100:.1f}%", f"{cum / n * 100:.1f}%"))
        return "\n".join(L), ("Value", "Frequency", "Relative", "Cumulative"), rows
    return "\n".join(L), ("No.", "Value"), [(i + 1, g(v)) for i, v in enumerate(x)]


def regression(x_text: str, y_text: str, predict: str = ""):
    x, y = parse_numbers(x_text, "x values"), parse_numbers(y_text, "y values")
    if len(x) != len(y):
        raise CalcError(f"You typed {len(x)} x values but {len(y)} y values. They must match")
    if len(x) < 2:
        raise CalcError("Give at least 2 pairs")
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    if sxx == 0:
        raise CalcError("All x values are equal, so a line cannot be fitted")
    slope = sxy / sxx
    icpt = my - slope * mx
    r = sxy / math.sqrt(sxx * syy) if syy > 0 else float("nan")
    L = [f"Pairs (n)            : {n}", f"Mean of x / y        : {g(mx)} / {g(my)}",
         f"Regression line y on x: y = {g(slope)} x {'+' if icpt >= 0 else '-'} {g(abs(icpt))}",
         f"Slope (b)            : {g(slope)}", f"Intercept (a)        : {g(icpt)}",
         f"Correlation r        : {g(r)}", f"R squared            : {g(r * r)}",
         f"Covariance (pop.)    : {g(sxy / n)}"]
    if sxy != 0:
        L.append(f"Regression x on y    : x = {g(sxy / syy)} y {'+' if mx - sxy / syy * my >= 0 else '-'} {g(abs(mx - sxy / syy * my))}")
    if predict.strip():
        try:
            p = float(predict)
        except ValueError:
            raise CalcError("The value to predict must be a number")
        L.append(f"Prediction: x = {g(p)}  ->  y = {g(slope * p + icpt)}")
    return "\n".join(L), ("x", "y"), [(g(a), g(b)) for a, b in zip(x, y)]


def _f(v: str, name: str) -> float:
    try:
        return float(v)
    except ValueError:
        raise CalcError(f"'{name}' must be a number")


def binomial(n: str, p: str, k: str) -> str:
    N, K = int(_f(n, "n")), int(_f(k, "k"))
    P = _f(p, "p")
    if N < 0 or N > 1000 or not 0 <= P <= 1 or not 0 <= K <= N:
        raise CalcError("Need 0 ≤ k ≤ n ≤ 1000 and 0 ≤ p ≤ 1")
    pmf = lambda i: math.comb(N, i) * P ** i * (1 - P) ** (N - i)
    cdf = sum(pmf(i) for i in range(K + 1))
    return (f"Binomial  n = {N}, p = {g(P)}, k = {K}\nFormula: P(X=k) = nCk · p^k · (1−p)^(n−k)\n\n"
            f"P(X = {K})   = {pmf(K):.8g}\nP(X ≤ {K})   = {cdf:.8g}\nP(X ≥ {K})   = {1 - cdf + pmf(K):.8g}\n"
            f"Mean = np = {g(N * P)}   Variance = npq = {g(N * P * (1 - P))}   SD = {g(math.sqrt(N * P * (1 - P)))}")


def poisson(lam: str, k: str) -> str:
    L, K = _f(lam, "λ"), int(_f(k, "k"))
    if L <= 0 or K < 0 or K > 500:
        raise CalcError("Need λ > 0 and 0 ≤ k ≤ 500")
    pmf = lambda i: math.exp(-L) * L ** i / math.factorial(i)
    cdf = sum(pmf(i) for i in range(K + 1))
    return (f"Poisson  λ = {g(L)}, k = {K}\nFormula: P(X=k) = e^(−λ) λ^k / k!\n\nP(X = {K}) = {pmf(K):.8g}\n"
            f"P(X ≤ {K}) = {cdf:.8g}\nP(X ≥ {K}) = {1 - cdf + pmf(K):.8g}\nMean = Variance = λ = {g(L)}")


def normal(mu: str, sigma: str, x1: str, x2: str = "") -> str:
    m, s, a = _f(mu, "mean"), _f(sigma, "standard deviation"), _f(x1, "x")
    if s <= 0:
        raise CalcError("Standard deviation must be greater than zero")
    cdf = lambda v: 0.5 * (1 + math.erf((v - m) / (s * math.sqrt(2))))
    z = (a - m) / s
    L = [f"Normal  mean = {g(m)}, SD = {g(s)}", f"z-score of {g(a)} = (x − μ)/σ = {g(z)}", "",
         f"P(X < {g(a)}) = {cdf(a):.6f}", f"P(X > {g(a)}) = {1 - cdf(a):.6f}"]
    if x2.strip():
        b = _f(x2, "second x")
        lo, hi = min(a, b), max(a, b)
        L.append(f"P({g(lo)} < X < {g(hi)}) = {cdf(hi) - cdf(lo):.6f}")
    L.append("\nRule of thumb: 68% within 1 SD, 95% within 2 SD, 99.7% within 3 SD")
    return "\n".join(L)


def counting(n: str, r: str) -> str:
    N, R = int(_f(n, "n")), int(_f(r, "r"))
    if N < 0 or R < 0 or R > N or N > 500:
        raise CalcError("Need 0 ≤ r ≤ n ≤ 500")
    return (f"n = {N}, r = {R}\n\nnPr = n!/(n−r)!      = {math.perm(N, R)}\nnCr = n!/(r!(n−r)!)  = {math.comb(N, R)}\n"
            f"n!                   = {math.factorial(N) if N <= 60 else 'very large'}\n"
            f"Circular arrangements of n = (n−1)! = {math.factorial(N - 1) if 1 <= N <= 60 else '-'}\n"
            f"With repetition n^r  = {N ** R}")
