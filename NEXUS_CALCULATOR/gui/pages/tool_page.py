"""
gui/pages/tool_page.py - a reusable "pick a tool, fill the fields, press Calculate" page.

A page is just a list of ToolDef objects.  Each tool names its input fields and a function that
returns text (or (text, table_header, table_rows) when there is a table that can be exported).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from tkinter import messagebox
from typing import Callable, Dict, List, Sequence

import customtkinter as ctk

from core.errors import CalcError
from gui.buttons import Button3D
from gui.export_helper import popup_export_menu
from gui.pages.tools_pages import BasePage, title_block
from gui.widgets import (Entry, Frame, Label, Option, Segmented, TextBox, Tree, clear_tree, set_text, themed, toast)
from services.tool_history import ToolHistory

log = logging.getLogger(__name__)


@dataclass
class FieldDef:
    key: str
    label: str
    default: object = ""            # a value, or a function that returns one (e.g. today's date)
    kind: str = "entry"             # "entry" | "text" (several lines) | "choice"
    choices: Sequence[str] = ()
    height: int = 80
    hint: str = ""


@dataclass
class ToolDef:
    name: str
    fields: List[FieldDef]
    run: Callable[..., object]
    help: str = ""


class ToolPage(BasePage):
    TITLE = ""
    SUBTITLE = ""
    TOOLS: List[ToolDef] = []

    def __init__(self, master, app):
        super().__init__(master, app)
        t = self.theme
        title_block(self, t, self.TITLE, self.SUBTITLE)
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=0)
        self.columnconfigure(1, weight=1)
        self._by_name: Dict[str, ToolDef] = {x.name: x for x in self.TOOLS}
        self._widgets: Dict[str, object] = {}
        self._table = None

        left = ctk.CTkScrollableFrame(self, width=300, corner_radius=16, border_width=1)
        left.grid(row=1, column=0, sticky="ns", padx=(4, 8), pady=4)
        themed(left, t, lambda p: left.configure(fg_color=p["panel"], border_color=p["border"],
                                                  scrollbar_button_color=p["border"],
                                                  scrollbar_button_hover_color=p["text_muted"]))
        right = Frame(self, t, "panel", 16, border=True)
        right.grid(row=1, column=1, sticky="nsew", padx=(0, 4), pady=4)
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)
        self.history = ToolHistory(app.settings.path.parent / "tool_history.json")
        self.view = Segmented(right, t, ["Result", "History"], command=self._switch_view)
        self.view.set("Result")
        self.view.grid(row=0, column=0, sticky="w", padx=14, pady=(12, 0))

        Label(left, t, "Tool", 12, "bold", "text_muted").grid(row=0, column=0, sticky="w", padx=6, pady=(8, 2))
        self.tool_menu = Option(left, t, [x.name for x in self.TOOLS], command=self._build_fields, width=270)
        self.tool_menu.grid(row=1, column=0, sticky="w", padx=6)
        self.help = Label(left, t, "", 11, "normal", "text_muted", wrap=265)
        self.help.grid(row=2, column=0, sticky="w", padx=6, pady=(4, 0))
        self.fields_frame = ctk.CTkFrame(left, fg_color="transparent")
        self.fields_frame.grid(row=3, column=0, sticky="ew", padx=6, pady=6)
        Button3D(left, t, "Calculate", self.calculate, category="equals", font_size=14, font_weight="bold",
                 width=270, height=46, radius=12).grid(row=4, column=0, padx=6, pady=(6, 6))
        row = ctk.CTkFrame(left, fg_color="transparent")
        row.grid(row=5, column=0, padx=6)
        self.export_btn = Button3D(row, t, "Export", None, category="utility", font_size=12, font_weight="bold",
                                   width=130, height=38, radius=10)
        self.export_btn.grid(row=0, column=0, padx=(0, 6))
        self.export_btn.set_command(self._export)
        Button3D(row, t, "Copy result", self._copy, category="utility", font_size=12, font_weight="bold",
                 width=130, height=38, radius=10).grid(row=0, column=1)
        self.msg = Label(left, t, "", 12, "normal", "error", wrap=265)
        self.msg.grid(row=6, column=0, sticky="w", padx=6, pady=(6, 10))

        self.out = TextBox(right, t, height=300, mono=True, size=13, wrap="none")
        self.out.grid(row=1, column=0, sticky="nsew", padx=14, pady=14)

        # ---- History view (same cell as the result; shown with the History switch)
        self.hist_frame = ctk.CTkFrame(right, fg_color="transparent")
        self.hist_frame.rowconfigure(0, weight=1)
        self.hist_frame.columnconfigure(0, weight=1)
        holder, self.hist_tree = Tree(self.hist_frame, t, ("When", "Tool and input", "Result"), (110, 230, 230),
                                      height=10, selectmode="browse")
        holder.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        self.hist_tree.bind("<Double-1>", lambda e: self._reuse())
        hb = ctk.CTkFrame(self.hist_frame, fg_color="transparent")
        hb.grid(row=1, column=0, sticky="w")
        for col, (txt, cmd, cat, w) in enumerate((("Reuse", self._reuse, "function", 80), ("Delete", self._hist_delete, "danger", 80),
                                                   ("Clear all", self._hist_clear, "danger", 90), ("Export", self._hist_export, "utility", 80))):
            b = Button3D(hb, t, txt, cmd, category=cat, font_size=12, font_weight="bold", width=w, height=36, radius=9)
            b.grid(row=0, column=col, padx=(0, 6))
            if txt == "Export":
                self.hist_export_btn = b
        self.hist_count = Label(self.hist_frame, t, "", 11, "normal", "text_muted")
        self.hist_count.grid(row=2, column=0, sticky="w", pady=(6, 0))
        self._hist_rows: List[Dict] = []
        set_text(self.out, "Choose a tool, fill in the values and press Calculate.")
        self._build_fields(self.tool_menu.get())

    # ------------------------------------------------------------ fields
    def _build_fields(self, name: str) -> None:
        for w in self.fields_frame.winfo_children():
            w.destroy()
        self._widgets = {}
        tool = self._by_name[name]
        t = self.theme
        self.help.configure(text=tool.help)
        r = 0
        for f in tool.fields:
            Label(self.fields_frame, t, f.label, 12, "normal", "text_muted").grid(row=r, column=0, sticky="w", pady=(8, 0))
            default = f.default() if callable(f.default) else f.default
            if f.kind == "choice":
                w = Option(self.fields_frame, t, f.choices, width=262)
                w.set(str(default) if default else f.choices[0])
            elif f.kind == "text":
                w = TextBox(self.fields_frame, t, height=f.height, mono=True, size=13, wrap="none")
                w.insert("1.0", str(default))
                w.configure(width=262)
            else:
                w = Entry(self.fields_frame, t, width=262)
                w.insert(0, str(default))
                w.bind("<Return>", lambda e: self.calculate())
            w.grid(row=r + 1, column=0, sticky="w")
            r += 2
            if f.hint:
                Label(self.fields_frame, t, f.hint, 10, "normal", "text_muted", wrap=262).grid(row=r, column=0, sticky="w")
                r += 1
            self._widgets[f.key] = w
        self.msg.configure(text="")
        self._table = None

    def _read(self, key: str) -> str:
        w = self._widgets[key]
        return w.get("1.0", "end").strip() if isinstance(w, ctk.CTkTextbox) else str(w.get()).strip()

    # ------------------------------------------------------------ actions
    def calculate(self) -> None:
        tool = self._by_name[self.tool_menu.get()]
        values = {f.key: self._read(f.key) for f in tool.fields}
        try:
            res = tool.run(*[values[f.key] for f in tool.fields])      # by position: names don't have to match
        except CalcError as err:
            self.msg.configure(text=err.message)
            return
        except Exception as exc:                      # a bug in one tool must never close the app
            log.exception("Tool %s failed", tool.name)
            self.msg.configure(text=f"Something went wrong: {exc}")
            return
        self.msg.configure(text="")
        text, header, rows = res if isinstance(res, tuple) else (res, None, None)
        self._text, self._table = text, (header, rows) if header and rows else None
        set_text(self.out, text)
        self.history.add(self.TITLE, tool.name, values, text)
        if self.view.get() == "History":
            self._refresh_history()

    # ------------------------------------------------------------ history
    def _switch_view(self, which: str) -> None:
        if which == "History":
            self.out.grid_remove()
            self.hist_frame.grid(row=1, column=0, sticky="nsew", padx=14, pady=14)
            self._refresh_history()
        else:
            self.hist_frame.grid_remove()
            self.out.grid()

    def _refresh_history(self) -> None:
        self._hist_rows = self.history.entries(self.TITLE)
        clear_tree(self.hist_tree)
        for i, e in enumerate(self._hist_rows):
            first = next((v for v in e["inputs"].values() if v), "")
            first = " ".join(first.split())
            label = e["tool"].split("(")[0].strip() + (f":  {first[:28]}" if first else "")
            self.hist_tree.insert("", "end", iid=str(i), values=(e["when"], label, e["result"]))
        n = len(self._hist_rows)
        self.hist_count.configure(text=f"{n} saved calculation{'s' if n != 1 else ''}. Double-click one to reuse it."
                                  if n else "Nothing saved yet. Calculations you run here appear in this list.")

    def _selected_entry(self):
        sel = self.hist_tree.selection()
        return self._hist_rows[int(sel[0])] if sel else None

    def _reuse(self) -> None:
        e = self._selected_entry()
        if e is None or e["tool"] not in self._by_name:
            return
        self.tool_menu.set(e["tool"])
        self._build_fields(e["tool"])
        for key, val in e["inputs"].items():
            w = self._widgets.get(key)
            if w is None:
                continue
            if isinstance(w, ctk.CTkTextbox):
                w.delete("1.0", "end")
                w.insert("1.0", val)
            elif isinstance(w, ctk.CTkEntry):
                w.delete(0, "end")
                w.insert(0, val)
            else:
                w.set(val)
        self.view.set("Result")
        self._switch_view("Result")
        self.calculate()

    def _hist_delete(self) -> None:
        e = self._selected_entry()
        if e is not None:
            self.history.delete(e)
            self._refresh_history()

    def _hist_clear(self) -> None:
        if not self.history.entries(self.TITLE):
            return
        if messagebox.askyesno("Clear history", f"Delete all saved {self.TITLE} calculations?", parent=self.winfo_toplevel()):
            self.history.clear(self.TITLE)
            self._refresh_history()
            toast(self, self.theme, "History cleared")

    def _hist_export(self) -> None:
        rows = [(e["when"], e["tool"], " | ".join(" ".join(v.split()) for v in e["inputs"].values() if v), e["result"])
                for e in self.history.entries(self.TITLE)]
        if not rows:
            toast(self, self.theme, "No history to export", error=True)
            return
        popup_export_menu(self.hist_export_btn, self.app, f"{self.TITLE} history", ("When", "Tool", "Input", "Result"),
                          lambda: rows, "nexus_" + self.TITLE.lower() + "_history")

    def _export(self) -> None:
        if not getattr(self, "_text", ""):
            toast(self, self.theme, "Press Calculate first", error=True)
            return
        if self._table:
            header, rows = self._table
        else:
            header, rows = ("Result",), [(ln,) for ln in self._text.splitlines()]
        popup_export_menu(self.export_btn, self.app, f"{self.TITLE}: {self.tool_menu.get()}", header,
                          lambda: [tuple(r) for r in rows], "nexus_" + self.TITLE.lower().split()[0])

    def _copy(self) -> None:
        text = getattr(self, "_text", "")
        if not text:
            toast(self, self.theme, "Nothing to copy yet", error=True)
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        toast(self, self.theme, "Result copied")
