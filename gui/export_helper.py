"""
gui/export_helper.py - one shared "Export..." pop-up menu (Phase 10).

Offers PDF, TXT, CSV and Excel-compatible CSV, asks where to save, and
reports success or a friendly error. Used by the tape, history and the
financial schedule.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Callable, Sequence

from core.errors import CalcError
from exports.data_export import export_csv, export_txt
from exports.pdf_export import export_pdf
from exports.xlsx_export import export_xlsx
from gui.widgets import toast

FORMATS = [
    ("PDF document (with chart)", ".pdf", "pdf"),
    ("Excel workbook (with chart)", ".xlsx", "xlsx"),
    ("Text file", ".txt", "txt"),
    ("CSV file", ".csv", "csv"),
    ("Excel-compatible CSV", ".csv", "xlsx_csv"),
]


def export_to_file(parent, app, title: str, header: Sequence[str], rows: Sequence[Sequence],
                   kind: str, ext: str, default_name: str) -> bool:
    if not rows:
        messagebox.showinfo("Nothing to export", "There is nothing to export yet.", parent=parent)
        return False
    path = filedialog.asksaveasfilename(parent=parent, title=f"Export {title}", defaultextension=ext,
                                        initialfile=default_name + ext,
                                        filetypes=[(kind.upper(), "*" + ext), ("All files", "*.*")])
    if not path:
        return False
    try:
        if kind == "pdf":
            export_pdf(path, title, header, rows)
        elif kind == "xlsx":
            export_xlsx(path, title, header, rows)
        elif kind == "txt":
            export_txt(path, title, header, rows)
        else:
            export_csv(path, header, rows, excel=(kind == "xlsx_csv"))
    except CalcError as err:
        messagebox.showerror("Export failed", err.message, parent=parent)
        return False
    toast(parent, app.theme, "Exported successfully")
    return True


def popup_export_menu(widget, app, title: str, header: Sequence[str],
                      rows_getter: Callable[[], Sequence[Sequence]], default_name: str) -> None:
    menu = tk.Menu(widget, tearoff=0)
    for label, ext, kind in FORMATS:
        menu.add_command(
            label=label,
            command=lambda e=ext, k=kind: export_to_file(widget, app, title, header, rows_getter(), k, e, default_name))
    x = widget.winfo_rootx()
    y = widget.winfo_rooty() + widget.winfo_height()
    try:
        menu.tk_popup(x, y)
    finally:
        menu.grab_release()
