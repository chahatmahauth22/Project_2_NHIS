"""gui/pages/formula_page.py - searchable formula sheet for NIMCET / CAT / MCA."""
from __future__ import annotations

import customtkinter as ctk

from core import formulas
from gui.buttons import Button3D
from gui.pages.tools_pages import BasePage, title_block
from gui.widgets import Entry, Frame, Label, Option, TextBox, Tree, clear_tree, set_text, toast


class FormulaPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        t = self.theme
        title_block(self, t, "Formula Sheet",
                    f"{len(formulas.F)} formulas with worked examples: algebra, trigonometry, calculus, probability, "
                    "aptitude and computer awareness. Type to search.")
        self.rowconfigure(1, weight=1)
        card = Frame(self, t, "panel", 16, border=True)
        card.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        card.columnconfigure(0, weight=1)
        card.rowconfigure(1, weight=1)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 6))
        top.columnconfigure(0, weight=1)
        self.q = ctk.StringVar()
        self.search = Entry(top, t, placeholder="Search: sine rule, AP sum, integral, binary ...", textvariable=self.q, width=10)
        self.search.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.cat = Option(top, t, ["All"] + formulas.CATEGORIES, command=lambda v: self.refresh(), width=230)
        self.cat.grid(row=0, column=1, padx=(0, 8))
        self.count = Label(top, t, "", 12, "normal", "text_muted")
        self.count.grid(row=0, column=2, padx=(0, 6))

        holder, self.tree = Tree(card, t, ("Category", "Topic", "Formula"), (150, 190, 520), height=12, selectmode="browse")
        holder.grid(row=1, column=0, sticky="nsew", padx=14, pady=4)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._show())
        self.detail = TextBox(card, t, height=150, mono=False, size=15)
        self.detail.grid(row=2, column=0, sticky="ew", padx=14, pady=(6, 6))
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.grid(row=3, column=0, sticky="w", padx=14, pady=(0, 14))
        Button3D(row, t, "Copy formula", self._copy, category="function", font_size=12, font_weight="bold",
                 width=130, height=38, radius=10).grid(row=0, column=0, padx=(0, 6))
        Button3D(row, t, "Clear search", self._clear, category="utility", font_size=12, font_weight="bold",
                 width=120, height=38, radius=10).grid(row=0, column=1)
        self._rows = []
        self.q.trace_add("write", lambda *a: self.refresh())
        self.refresh()

    def on_show(self) -> None:
        self.search.focus_set()

    def _clear(self) -> None:
        self.q.set("")
        self.cat.set("All")
        self.refresh()

    def refresh(self) -> None:
        self._rows = formulas.search(self.q.get(), self.cat.get())
        clear_tree(self.tree)
        for i, (c, topic, f, _ex) in enumerate(self._rows):
            self.tree.insert("", "end", iid=str(i), values=(c, topic, f))
        self.count.configure(text=f"{len(self._rows)} found")
        if self._rows:
            self.tree.selection_set("0")
        else:
            set_text(self.detail, "No formula matches. Try a shorter word, e.g. 'area' or 'sum'.")

    def _show(self) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        c, topic, f, ex = self._rows[int(sel[0])]
        set_text(self.detail, f"{c}  ›  {topic}\n\n{f}\n\nExample:  {ex}")

    def _copy(self) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        _c, topic, f, ex = self._rows[int(sel[0])]
        self.clipboard_clear()
        self.clipboard_append(f"{topic}: {f}   (e.g. {ex})")
        toast(self, self.theme, "Formula copied")
