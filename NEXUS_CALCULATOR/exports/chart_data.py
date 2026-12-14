"""exports/chart_data.py - pick something sensible to chart from an exported table."""
from __future__ import annotations

import re
from typing import List, Optional, Sequence, Tuple

_NUM = re.compile(r"^[\s₹$€£+-]*\d[\d,]*(\.\d+)?\s*%?\s*$|^[\s+-]*\.\d+\s*$")


def to_number(value) -> Optional[float]:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    s = str(value).strip().replace("−", "-")
    if not _NUM.match(s):
        return None
    try:
        return float(re.sub(r"[₹$€£,%\s]", "", s))
    except ValueError:
        return None


def pick_series(header: Sequence[str], rows: Sequence[Sequence], max_series: int = 3,
                max_points: int = 400) -> Optional[Tuple[List[str], List[Tuple[str, List[float]]], int]]:
    """Return (x labels, [(series name, values)], label column index) or None when nothing is chartable."""
    if len(rows) < 2 or not header:
        return None
    cols = list(zip(*[list(r) + [""] * (len(header) - len(r)) for r in rows]))
    numeric = [i for i, c in enumerate(cols) if all(to_number(v) is not None for v in c)]
    label_col = 0
    if numeric and 0 in numeric:                        # first column is a 1,2,3 counter or similar: it is the x axis
        numeric = [i for i in numeric if i != 0]
    elif 0 not in numeric and not numeric:
        return None
    numeric = numeric[:max_series]
    if not numeric:
        return None
    step = max(1, len(rows) // max_points)
    idx = list(range(0, len(rows), step))
    labels = [str(cols[label_col][i]) for i in idx]
    series = [(str(header[i]), [to_number(cols[i][j]) for j in idx]) for i in numeric]
    return labels, series, label_col
