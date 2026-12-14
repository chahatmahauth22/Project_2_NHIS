"""
exports/pdf_export.py - PDF export with ReportLab (Phase 10)

The built-in PDF fonts cannot draw every maths symbol, so symbols are
converted to plain equivalents before drawing (e.g. the minus sign becomes '-').
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterable, Sequence

from core.errors import CalcError

_TRANSLIT = {"−": "-", "×": "x", "÷": "/", "√": "sqrt", "π": "pi", "φ": "phi",
             "²": "^2", "³": "^3", "°": " deg", "→": "->", "≈": "~", "☀": "", "☾": ""}


def _pdf_text(value) -> str:
    s = str(value)
    for k, v in _TRANSLIT.items():
        s = s.replace(k, v)
    return s.encode("cp1252", "replace").decode("cp1252")


def _chart_image(title, header, rows):
    """A PNG chart (in memory) of the table's numbers, or None if there is nothing worth plotting."""
    try:
        import io

        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from exports.chart_data import pick_series
    except ImportError:
        return None
    picked = pick_series(header, rows)
    if not picked:
        return None
    labels, series, _ = picked
    fig, ax = plt.subplots(figsize=(7.2, 3.3), dpi=130)
    x = list(range(len(labels)))
    for name, vals in series:
        if len(labels) <= 12:
            ax.bar([i + 0.8 / len(series) * series.index((name, vals)) for i in x], vals, width=0.8 / len(series), label=name)
        else:
            ax.plot(x, vals, label=name, linewidth=1.8)
    step = max(1, len(labels) // 10)
    ax.set_xticks(x[::step] if len(labels) > 12 else [i + 0.4 - 0.4 / len(series) for i in x])
    ax.set_xticklabels(labels[::step] if len(labels) > 12 else labels, rotation=30, ha="right", fontsize=7)
    ax.set_title(_pdf_text(title), fontsize=10)
    ax.grid(alpha=0.25)
    if len(series) > 1:
        ax.legend(fontsize=7)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf


def export_pdf(path, title: str, header: Sequence[str], rows: Iterable[Sequence]) -> Path:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError:
        raise CalcError("PDF export needs the 'reportlab' package (pip install reportlab)")

    data = [[_pdf_text(h) for h in header]] + [[_pdf_text(c) for c in r] for r in rows]
    styles = getSampleStyleSheet()
    try:
        doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                                topMargin=15 * mm, bottomMargin=15 * mm, title=_pdf_text(title))
        table = Table(data, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F5FD1")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F3F6")]),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#C9CEDA")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story = [
            Paragraph(_pdf_text(title), styles["Title"]),
            Paragraph(f"Exported {datetime.now():%Y-%m-%d %H:%M:%S} by NEXUS Calculator", styles["Normal"]),
            Spacer(1, 6 * mm),
        ]
        chart = _chart_image(title, header, data[1:])
        if chart is not None:
            from reportlab.platypus import Image
            story += [Image(chart, width=170 * mm, height=78 * mm), Spacer(1, 6 * mm)]
        doc.build(story + [table])
    except OSError as exc:
        raise CalcError(f"Could not write file: {exc.strerror or exc}")
    return Path(path)
