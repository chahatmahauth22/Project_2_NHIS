"""
gui/tape_panel.py - CALCULATION TAPE tab (Phase 5)

Paper-tape style list of this session's completed calculations with a running
total. Entries can be reused/edited, copied, deleted, cleared and exported.
"""
from __future__ import annotations

from tkinter import messagebox

import customtkinter as ctk

from gui.buttons import Button3D
from gui.export_helper import popup_export_menu
from gui.widgets import Label, Tree, clear_tree, toast

HEADER = ("Time", "Expression", "Result", "Running total")


class TapePanel(ctk.CTkFrame):
    def __init__(self, master, app, on_use):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.on_use = on_use
        t = app.theme
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self.total_label = Label(self, t, "Running total: 0", 13, "bold", "accent")
        self.total_label.grid(row=0, column=0, sticky="w", padx=8, pady=(6, 2))

        holder, self.tree = Tree(self, t, ("Time", "Expression", "Result", "Total"), (70, 170, 90, 90), height=10)
        holder.grid(row=1, column=0, sticky="nsew", padx=6, pady=4)
        self.tree.bind("<Double-1>", lambda e: self.use_selected())

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=2, column=0, sticky="ew", padx=2, pady=(2, 6))
        self.export_btn = None
        actions = [("Reuse", self.use_selected), ("Copy", self.copy_selected),
                   ("Delete", self.delete_selected), ("Clear", self.clear_all), ("Export", None)]
        for c, (text, cmd) in enumerate(actions):
            bar.columnconfigure(c, weight=1, uniform="tp")
            cat = "danger" if text in ("Delete", "Clear") else "utility"
            b = Button3D(bar, t, text, cmd, category=cat, font_size=11, font_weight="bold", height=40, radius=10)
            b.grid(row=0, column=c, sticky="ew", padx=2)
            if text == "Export":
                self.export_btn = b
                b.set_command(self._export)

    # ---- data ----
    def refresh(self) -> None:
        tape = self.app.tape
        clear_tree(self.tree)
        for i, e in enumerate(tape.entries):
            self.tree.insert("", "end", iid=str(i), values=(
                e.time_text, e.expression, e.result, self.app.engine.format_value(e.running_total, True)))
        kids = self.tree.get_children()
        if kids:
            self.tree.see(kids[-1])
        self.total_label.configure(text="Running total: " + self.app.engine.format_value(tape.total, True))

    def _selected_index(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def use_selected(self) -> None:
        i = self._selected_index()
        if i is None:
            toast(self, self.app.theme, "Select a tape line first", error=True)
            return
        entry = self.app.tape.entries[i]
        self.on_use(entry.raw_expression)

    def copy_selected(self) -> None:
        i = self._selected_index()
        if i is None:
            toast(self, self.app.theme, "Select a tape line first", error=True)
            return
        self.clipboard_clear()
        self.clipboard_append(self.app.tape.entries[i].line())
        toast(self, self.app.theme, "Calculation copied")

    def delete_selected(self) -> None:
        sel = sorted((int(s) for s in self.tree.selection()), reverse=True)
        if not sel:
            toast(self, self.app.theme, "Select a tape line first", error=True)
            return
        for i in sel:
            self.app.tape.delete(i)
        self.refresh()

    def clear_all(self) -> None:
        if not self.app.tape.entries:
            return
        if messagebox.askyesno("Clear tape", "Remove every line from the calculation tape?", parent=self):
            self.app.tape.clear()
            self.refresh()

    def _export(self) -> None:
        popup_export_menu(self.export_btn, self.app, "Calculation Tape", HEADER,
                          lambda: self.app.tape.rows(lambda v: self.app.engine.format_value(v)),
                          "nexus_tape")
