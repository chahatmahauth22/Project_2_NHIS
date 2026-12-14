"""exports/xlsx_export.py - Excel workbook with a formatted table and an automatic chart."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterable, Sequence

from core.errors import CalcError
from exports.chart_data import pick_series, to_number


def export_xlsx(path, title: str, header: Sequence[str], rows: Iterable[Sequence]) -> Path:
    try:
        from openpyxl import Workbook
        from openpyxl.chart import BarChart, LineChart, Reference
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise CalcError("Excel export needs the 'openpyxl' package (pip install openpyxl)")
    rows = [list(r) for r in rows]
    wb = Workbook()
    ws = wb.active
    ws.title = (title[:28] or "NEXUS").replace("/", "-").replace(":", "-").replace("?", "")
    ws["A1"] = title
    ws["A1"].font = Font(size=14, bold=True)
    ws["A2"] = f"Exported {datetime.now():%Y-%m-%d %H:%M} by NEXUS Calculator"
    ws["A2"].font = Font(italic=True, color="666666")
    top = 4
    for c, h in enumerate(header, 1):
        cell = ws.cell(row=top, column=c, value=str(h))
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F5FD1")
        cell.alignment = Alignment(horizontal="center")
    for r, row in enumerate(rows, top + 1):
        for c, v in enumerate(row, 1):
            n = to_number(v)
            ws.cell(row=r, column=c, value=n if n is not None else str(v))
    for c in range(1, len(header) + 1):
        width = max(len(str(header[c - 1])), *(len(str(r[c - 1])) for r in rows if c - 1 < len(r))) if rows else 10
        ws.column_dimensions[get_column_letter(c)].width = min(max(width + 3, 10), 45)
    picked = pick_series(header, rows)
    if picked:
        labels, series, label_col = picked
        n = len(rows)
        chart = LineChart() if n > 12 or "balance" in " ".join(h.lower() for h in header) else BarChart()
        chart.title = title
        chart.height, chart.width = 9, 18
        for col in range(1, len(header) + 1):
            if str(header[col - 1]) in [s[0] for s in series]:
                chart.add_data(Reference(ws, min_col=col, min_row=top, max_row=top + n), titles_from_data=True)
        chart.set_categories(Reference(ws, min_col=label_col + 1, min_row=top + 1, max_row=top + n))
        ws.add_chart(chart, f"{get_column_letter(len(header) + 2)}{top}")
    try:
        wb.save(str(path))
    except OSError as exc:
        raise CalcError(f"Could not write file: {exc.strerror or exc}")
    return Path(path)
