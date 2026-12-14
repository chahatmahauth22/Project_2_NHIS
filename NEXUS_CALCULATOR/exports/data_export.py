"""
exports/data_export.py - TXT / CSV / Excel-compatible CSV export (Phase 10)

Rows are plain tuples, e.g. (timestamp, expression, result, total).
Uses only the standard library (csv), so exporting never needs pandas.
"""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Iterable, Sequence

from core.errors import CalcError


def _safe_cell(text: str) -> str:
    """Stop spreadsheets from treating text as a formula (CSV injection)."""
    s = str(text)
    if s[:1] in ("=", "@") or (s[:1] in "+-" and not _is_number(s)):
        return "'" + s
    return s


def _is_number(s: str) -> bool:
    try:
        float(s.replace(",", ""))
        return True
    except ValueError:
        return False


def export_csv(path, header: Sequence[str], rows: Iterable[Sequence], excel: bool = False) -> Path:
    """Write CSV. excel=True adds a UTF-8 BOM so Excel shows symbols like x and / correctly."""
    path = Path(path)
    try:
        with open(path, "w", newline="", encoding="utf-8-sig" if excel else "utf-8") as f:
            w = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
            w.writerow(header)
            for row in rows:
                w.writerow([_safe_cell(c) for c in row])
    except OSError as exc:
        raise CalcError(f"Could not write file: {exc.strerror or exc}")
    return path


def export_txt(path, title: str, header: Sequence[str], rows: Iterable[Sequence]) -> Path:
    rows = [tuple(str(c) for c in r) for r in rows]
    widths = [len(h) for h in header]
    for r in rows:
        for i, c in enumerate(r):
            widths[i] = max(widths[i], len(c))
    line = lambda cells: "  ".join(str(c).ljust(widths[i]) for i, c in enumerate(cells)).rstrip()
    out = [title, f"Exported {datetime.now():%Y-%m-%d %H:%M:%S}", "", line(header),
           "  ".join("-" * w for w in widths)]
    out += [line(r) for r in rows]
    try:
        Path(path).write_text("\n".join(out) + "\n", encoding="utf-8")
    except OSError as exc:
        raise CalcError(f"Could not write file: {exc.strerror or exc}")
    return Path(path)
