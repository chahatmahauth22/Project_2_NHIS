"""core/matrix_tools.py - exact matrix maths (uses sympy, so results are fractions, not rounded decimals)."""
from __future__ import annotations

import re
from typing import List

from core.errors import CalcError


def _sp():
    try:
        import sympy
    except ImportError:
        raise CalcError("Matrix tools need the 'sympy' package (pip install sympy)")
    return sympy


def parse_matrix(text: str, name: str = "A"):
    """Rows separated by new lines or ';', numbers by spaces or commas.  Fractions like 1/2 are fine."""
    sp = _sp()
    rows: List[list] = []
    for line in re.split(r"[\n;]+", (text or "").strip()):
        toks = [t for t in re.split(r"[,\s]+", line.strip()) if t]
        if not toks:
            continue
        row = []
        for t in toks:
            try:
                row.append(sp.Rational(t))
            except Exception:
                raise CalcError(f"'{t}' is not a number (matrix {name})")
        rows.append(row)
    if not rows:
        raise CalcError(f"Matrix {name} is empty. Type one row per line, e.g.\n1 2\n3 4")
    if len({len(r) for r in rows}) != 1:
        raise CalcError(f"Every row of matrix {name} needs the same number of values")
    if len(rows) > 8 or len(rows[0]) > 8:
        raise CalcError("Matrices up to 8 x 8 are supported")
    return sp.Matrix(rows)


def _cell(x) -> str:
    return str(x)


def fmt(M, title: str = "") -> str:
    """Aligned text for a matrix, plus a decimal version when it contains fractions."""
    sp = _sp()
    cells = [[_cell(M[i, j]) for j in range(M.cols)] for i in range(M.rows)]
    width = max(len(c) for r in cells for c in r)
    lines = ["[ " + "  ".join(c.rjust(width) for c in r) + " ]" for r in cells]
    out = (title + "\n" if title else "") + "\n".join(lines)
    if any(not x.is_integer for x in M if x.is_number):
        dec = [[f"{float(sp.N(M[i, j])):.6g}" for j in range(M.cols)] for i in range(M.rows)]
        w2 = max(len(c) for r in dec for c in r)
        out += "\n  decimal:\n" + "\n".join("  [ " + "  ".join(c.rjust(w2) for c in r) + " ]" for r in dec)
    return out


def _square(M, name="A"):
    if M.rows != M.cols:
        raise CalcError(f"This operation needs a square matrix, but {name} is {M.rows} x {M.cols}")


def two_matrices(a_text: str, b_text: str, op: str) -> str:
    A, B = parse_matrix(a_text, "A"), parse_matrix(b_text, "B")
    if op in ("A + B", "A − B"):
        if A.shape != B.shape:
            raise CalcError(f"A is {A.rows} x {A.cols} and B is {B.rows} x {B.cols}: they must be the same size to add or subtract")
        R = A + B if op == "A + B" else A - B
    elif op == "A × B":
        if A.cols != B.rows:
            raise CalcError(f"A has {A.cols} columns but B has {B.rows} rows. For A × B, columns of A must equal rows of B")
        R = A * B
    else:
        if B.shape != A.shape:
            raise CalcError("A and B must be the same size")
        R = A.multiply_elementwise(B)
    return fmt(A, "A =") + "\n\n" + fmt(B, "B =") + f"\n\n{op} =\n" + fmt(R)


def one_matrix(text: str, op: str, power: str = "2") -> str:
    sp = _sp()
    A = parse_matrix(text, "A")
    head = fmt(A, f"A  ({A.rows} x {A.cols})")
    if op == "Determinant":
        _square(A)
        body = f"det(A) = {A.det()}"
    elif op == "Inverse":
        _square(A)
        d = A.det()
        if d == 0:
            raise CalcError("det(A) = 0, so the matrix is singular and has no inverse")
        body = f"det(A) = {d}\n\n" + fmt(A.inv(), "A⁻¹ =")
    elif op == "Transpose":
        body = fmt(A.T, "Aᵀ =")
    elif op == "Rank":
        body = f"rank(A) = {A.rank()}"
    elif op == "Trace":
        _square(A)
        body = f"trace(A) = {A.trace()}"
    elif op == "Power (Aⁿ)":
        _square(A)
        try:
            n = int(str(power).strip())
        except ValueError:
            raise CalcError("The power n must be a whole number, e.g. 3")
        if abs(n) > 50:
            raise CalcError("Use a power between -50 and 50")
        if n < 0 and A.det() == 0:
            raise CalcError("A negative power needs an invertible matrix (det ≠ 0)")
        body = fmt(A ** n, f"A^{n} =")
    elif op == "Eigenvalues":
        _square(A)
        ev = A.eigenvals()
        lines = [f"λ = {k}   (≈ {sp.N(k, 6)})   multiplicity {v}" for k, v in ev.items()]
        body = "Eigenvalues:\n" + "\n".join(lines) + f"\n\nTrace = {A.trace()} = sum of eigenvalues\nDeterminant = {A.det()} = product of eigenvalues"
    elif op == "Row-reduced (RREF)":
        R, piv = A.rref()
        body = fmt(R, "RREF =") + f"\n\nPivot columns: {[p + 1 for p in piv]}"
    elif op == "Adjoint (adjugate)":
        _square(A)
        body = fmt(A.adjugate(), "adj(A) =")
    else:                                                     # Characteristic polynomial
        _square(A)
        lam = sp.Symbol("λ")
        body = "det(A − λI) = " + str(sp.expand(A.charpoly(lam).as_expr()))
    return head + "\n\n" + body


def linear_system(a_text: str, b_text: str) -> str:
    sp = _sp()
    A = parse_matrix(a_text, "A (coefficients)")
    b = parse_matrix(b_text, "b (constants)")
    if b.cols != 1:                                          # a single row typed -> make it a column
        if b.rows == 1:
            b = b.T
        else:
            raise CalcError("b must be one column: one number per equation")
    if b.rows != A.rows:
        raise CalcError(f"A has {A.rows} equations but b has {b.rows} values")
    syms = sp.symbols(f"x1:{A.cols + 1}")
    sol = sp.linsolve((A, b), *syms)
    head = fmt(A, "A =") + "\n\n" + fmt(b, "b =") + "\n\n"
    if sol == sp.EmptySet:
        return head + "No solution: the equations contradict each other."
    s = list(sol)[0]
    free = set().union(*[e.free_symbols for e in s]) if s else set()
    lines = [f"{v} = {e}" for v, e in zip(syms, s)]
    if free:
        return head + "Infinitely many solutions (free variables: " + ", ".join(map(str, sorted(free, key=str))) + "):\n" + "\n".join(lines)
    return head + "Unique solution:\n" + "\n".join(lines) + "\n\n" + "  ".join(f"{v} ≈ {float(sp.N(e)):.6g}" for v, e in zip(syms, s))
