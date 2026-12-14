"""
gui/history_panel.py - persistent HISTORY tab (Phase 5)

Backed by SQLite. Search, date filter, sort, reuse, delete selected, clear all
(with confirmation), export. Independent of the calculation tape.
"""
from __future__ import annotations

from tkinter import messagebox

import customtkinter as ctk

from core.errors import CalcError
from gui.buttons import Button3D
from gui.export_helper import popup_export_menu
from gui.widgets import Entry, Label, Option, Tree, clear_tree, toast

HEADER = ("Date and time", "Expression", "Result", "Mode")


def _short(stamp: str) -> str:
    """'2026-12-09 20:05:11' -> '12-09 20:05' (fits the narrow side panel)."""
    return stamp[5:16] if len(stamp) >= 16 else stamp


class HistoryPanel(ctk.CTkFrame):
    def __init__(self, master, app, on_use):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.on_use = on_use
        t = app.theme
        self._rows = []
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=4, pady=(6, 0))
        top.columnconfigure(0, weight=1)
        self.search_var = ctk.StringVar()
        self.search = Entry(top, t, placeholder="Search expressions or results", textvariable=self.search_var, width=10)
        self.search.grid(row=0, column=0, sticky="ew", padx=2)
        self.sort = Option(top, t, ["Newest first", "Oldest first"], command=lambda v: self.refresh(), width=128)
        self.sort.grid(row=0, column=1, padx=2)

        # Date filter row: the two date boxes share the free space, the two buttons keep a fixed
        # width, so the row always fits the panel (the Reset button used to be pushed out of view).
        dates = ctk.CTkFrame(self, fg_color="transparent")
        dates.grid(row=1, column=0, sticky="ew", padx=4, pady=4)
        dates.columnconfigure(0, weight=1, uniform="dt")
        dates.columnconfigure(1, weight=1, uniform="dt")
        dates.columnconfigure(2, weight=0, minsize=64)
        dates.columnconfigure(3, weight=0, minsize=64)
        self.d_from = Entry(dates, t, placeholder="From date", width=10)
        self.d_to = Entry(dates, t, placeholder="To date", width=10)
        self.d_from.grid(row=0, column=0, sticky="ew", padx=2)
        self.d_to.grid(row=0, column=1, sticky="ew", padx=2)
        Button3D(dates, t, "Apply", self.refresh, category="function", font_size=11, font_weight="bold",
                 width=64, height=38, radius=10).grid(row=0, column=2, padx=2)
        Button3D(dates, t, "Reset", self._reset_filters, category="utility", font_size=11, font_weight="bold",
                 width=64, height=38, radius=10).grid(row=0, column=3, padx=2)
        self.search_var.trace_add("write", lambda *a: self.refresh())

        holder, self.tree = Tree(self, t, ("When", "Expression", "Result", "Mode"), (98, 100, 86, 78), height=10)
        holder.grid(row=2, column=0, sticky="nsew", padx=6, pady=4)
        self.tree.bind("<Double-1>", lambda e: self.use_selected())

        self.status = Label(self, t, "", 11, "normal", "text_muted")
        self.status.grid(row=3, column=0, sticky="w", padx=8)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=4, column=0, sticky="ew", padx=2, pady=(2, 6))
        for c, (text, cmd, cat) in enumerate([("Reuse", self.use_selected, "utility"),
                                              ("Delete", self.delete_selected, "danger"),
                                              ("Clear all", self.clear_all, "danger"),
                                              ("Export", None, "utility")]):
            bar.columnconfigure(c, weight=1, uniform="hp")
            b = Button3D(bar, t, text, cmd, category=cat, font_size=11, font_weight="bold", height=40, radius=10)
            b.grid(row=0, column=c, sticky="ew", padx=2)
            if text == "Export":
                self.export_btn = b
                b.set_command(self._export)
        self.refresh()

    # ---- data ----
    def _reset_filters(self) -> None:
        self.search_var.set("")
        self.d_from.delete(0, "end")
        self.d_to.delete(0, "end")
        self.refresh()

    def refresh(self) -> None:
        try:
            self._rows = self.app.history.list(
                search=self.search_var.get(), date_from=self.d_from.get(), date_to=self.d_to.get(),
                newest_first=(self.sort.get() == "Newest first"))
            self.status.configure(text=f"{len(self._rows)} of {self.app.history.count()} calculations"
                                       + ("" if self.app.db.persistent else "  (not saved: memory only)"))
        except CalcError as err:
            self._rows = []
            self.status.configure(text=err.message)
        clear_tree(self.tree)
        for r in self._rows:
            self.tree.insert("", "end", iid=str(r.id), values=(_short(r.created_at), r.expression, r.result, r.mode))

    def _selected_rows(self):
        ids = {int(i) for i in self.tree.selection()}
        return [r for r in self._rows if r.id in ids]

    def use_selected(self) -> None:
        rows = self._selected_rows()
        if not rows:
            toast(self, self.app.theme, "Select a history line first", error=True)
            return
        self.on_use(rows[0].expression)

    def delete_selected(self) -> None:
        rows = self._selected_rows()
        if not rows:
            toast(self, self.app.theme, "Select a history line first", error=True)
            return
        if messagebox.askyesno("Delete", f"Delete {len(rows)} selected calculation(s)?", parent=self):
            self.app.history.delete([r.id for r in rows])
            self.refresh()

    def clear_all(self) -> None:
        if self.app.history.count() == 0:
            return
        if messagebox.askyesno("Clear history", "Permanently delete ALL saved calculations?\nThis cannot be undone.",
                               icon="warning", parent=self):
            self.app.history.clear()
            self.refresh()

    def _export(self) -> None:
        popup_export_menu(self.export_btn, self.app, "Calculation History", HEADER,
                          lambda: [(r.created_at, r.expression, r.result, r.mode) for r in self._rows],
                          "nexus_history")
