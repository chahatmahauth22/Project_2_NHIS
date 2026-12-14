"""
gui/pages/tools_pages.py - the smaller workspaces (Phases 6, 7, 9)

ProgrammerPage, FinancialPage, UnitsPage, CurrencyPage, VariablesPage.
Every page is a plain CTkFrame with an optional on_show() hook.
"""
from __future__ import annotations

import queue
import threading
from tkinter import messagebox

import customtkinter as ctk

from core import financial, programmer, unit_converter
from core.errors import CalcError
from gui.buttons import Button3D
from gui.export_helper import popup_export_menu
from gui.widgets import (Entry, Frame, Label, Option, Segmented, TextBox, Tree, clear_tree,
                         set_text, toast)
from services.currency_api import COMMON_CURRENCIES, CurrencyService


def title_block(parent, theme, title: str, subtitle: str, row: int = 0):
    box = ctk.CTkFrame(parent, fg_color="transparent")
    box.grid(row=row, column=0, columnspan=3, sticky="ew", padx=4, pady=(0, 10))
    Label(box, theme, title, 22, "bold", "text", bg="bg").grid(row=0, column=0, sticky="w")
    Label(box, theme, subtitle, 12, "normal", "text_muted", bg="bg", wrap=900).grid(row=1, column=0, sticky="w")
    return box


class BasePage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.theme = app.theme
        self.columnconfigure(0, weight=1)

    def on_show(self) -> None:
        pass


# ====================================================================== Programmer
class ProgrammerPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        t = self.theme
        title_block(self, t, "Programmer", "Number bases and bitwise operations on signed integers of a chosen word size.")
        card = Frame(self, t, "panel", 16, border=True)
        card.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        self.rowconfigure(1, weight=1)
        card.columnconfigure(1, weight=1)

        self.base_name = "DEC"
        Label(card, t, "Number system of the inputs", 12, "bold", "text_muted").grid(row=0, column=0, sticky="w", padx=18, pady=(16, 4))
        self.base_seg = Segmented(card, t, list(programmer.BASES), command=self._base_changed)
        self.base_seg.set("DEC")
        self.base_seg.grid(row=0, column=1, sticky="w", padx=8, pady=(16, 4))

        Label(card, t, "Word size", 12, "bold", "text_muted").grid(row=1, column=0, sticky="w", padx=18, pady=4)
        self.bits = Option(card, t, [f"{b}-bit" for b in programmer.WORD_SIZES], command=lambda v: self._update(), width=120)
        self.bits.set("32-bit")
        self.bits.grid(row=1, column=1, sticky="w", padx=8, pady=4)

        Label(card, t, "Value A", 12, "bold", "text_muted").grid(row=2, column=0, sticky="w", padx=18, pady=4)
        self.a_var = ctk.StringVar(value="255")
        self.a_entry = Entry(card, t, textvariable=self.a_var, width=300)
        self.a_entry.grid(row=2, column=1, sticky="w", padx=8, pady=4)

        Label(card, t, "Operation", 12, "bold", "text_muted").grid(row=3, column=0, sticky="w", padx=18, pady=4)
        self.op = Option(card, t, list(programmer.OPERATIONS), command=lambda v: self._op_changed(), width=160)
        self.op.grid(row=3, column=1, sticky="w", padx=8, pady=4)

        self.b_label = Label(card, t, "Value B", 12, "bold", "text_muted")
        self.b_label.grid(row=4, column=0, sticky="w", padx=18, pady=4)
        self.b_var = ctk.StringVar(value="15")
        self.b_entry = Entry(card, t, textvariable=self.b_var, width=300)
        self.b_entry.grid(row=4, column=1, sticky="w", padx=8, pady=4)

        Button3D(card, t, "Calculate", self.calculate, category="equals", font_size=14, font_weight="bold",
                 width=160, height=48, radius=12).grid(row=5, column=1, sticky="w", padx=8, pady=(10, 6))

        self.msg = Label(card, t, "", 12, "normal", "error")
        self.msg.grid(row=6, column=0, columnspan=2, sticky="w", padx=18)

        Label(card, t, "VALUE A IN EVERY BASE", 10, "bold", "text_muted").grid(row=7, column=0, columnspan=2, sticky="w", padx=18, pady=(14, 2))
        self.a_out = Label(card, t, "", 15, "normal", "text", mono=True, bg="panel")
        self.a_out.grid(row=8, column=0, columnspan=2, sticky="w", padx=18)
        Label(card, t, "RESULT IN EVERY BASE", 10, "bold", "text_muted").grid(row=9, column=0, columnspan=2, sticky="w", padx=18, pady=(14, 2))
        self.r_out = Label(card, t, "—", 15, "bold", "accent", mono=True, bg="panel")
        self.r_out.grid(row=10, column=0, columnspan=2, sticky="w", padx=18, pady=(0, 18))

        self.a_var.trace_add("write", lambda *_: self._update())
        self._update()
        self._op_changed()

    def _bits(self) -> int:
        return int(self.bits.get().split("-")[0])

    def _base_changed(self, new_name: str) -> None:
        old = programmer.BASES[self.base_name]
        new = programmer.BASES[new_name]
        bits = self._bits()
        for var in (self.a_var, self.b_var):
            try:
                n = programmer.parse_int(var.get(), old)
                var.set(programmer.to_base(n, new, bits) if n >= 0 else ("-" + programmer.to_base(-n, new, bits)))
            except CalcError:
                pass
        self.base_name = new_name
        self._update()

    def _op_changed(self) -> None:
        op = self.op.get()
        single = op == "NOT"
        self.b_label.configure(text="Shift count (decimal)" if "shift" in op else "Value B")
        state = "disabled" if single else "normal"
        self.b_entry.configure(state=state)

    def _update(self) -> None:
        bits = self._bits()
        try:
            n = programmer.parse_int(self.a_var.get(), programmer.BASES[self.base_name])
            if not programmer.fits(n, bits):
                raise CalcError(f"Does not fit in {bits} bits")
            bases = programmer.all_bases(n, bits)
            self.a_out.configure(text="\n".join(f"{k}  {v}" for k, v in bases.items()))
            self.msg.configure(text="")
        except CalcError as err:
            self.a_out.configure(text="")
            self.msg.configure(text="" if err.incomplete else err.message)

    def calculate(self) -> None:
        bits, base = self._bits(), programmer.BASES[self.base_name]
        op = self.op.get()
        try:
            a = programmer.parse_int(self.a_var.get(), base)
            if op == "NOT":
                b = 0
            elif "shift" in op:
                b = programmer.parse_int(self.b_var.get(), 10)
            else:
                b = programmer.parse_int(self.b_var.get(), base)
            r = programmer.apply(op, a, b, bits)
        except CalcError as err:
            self.msg.configure(text=err.message)
            self.r_out.configure(text="—")
            return
        self.msg.configure(text="")
        bases = programmer.all_bases(r, bits)
        self.r_out.configure(text="\n".join(f"{k}  {v}" for k, v in bases.items()))
        expr = f"NOT {self.a_var.get()}" if op == "NOT" else f"{self.a_var.get()} {op} {self.b_var.get()}"
        self.app.history.add(f"{expr} ({self.base_name}, {bits}-bit)", str(r), "Programmer")


# ====================================================================== Financial
class FinancialPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        t = self.theme
        title_block(self, t, "Financial", "Every result shows the formula used and a working breakdown. Money maths uses exact decimals.")
        self.rowconfigure(1, weight=1)
        self.columnconfigure(1, weight=1)

        left = Frame(self, t, "panel", 16, border=True)
        left.grid(row=1, column=0, sticky="ns", padx=(4, 8), pady=4)
        right = Frame(self, t, "panel", 16, border=True)
        right.grid(row=1, column=1, sticky="nsew", padx=(0, 4), pady=4)
        right.rowconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)

        Label(left, t, "Calculator", 12, "bold", "text_muted").grid(row=0, column=0, sticky="w", padx=18, pady=(16, 4))
        self.calc_menu = Option(left, t, [c.name for c in financial.CALCULATORS], command=self._build_fields, width=240)
        self.calc_menu.grid(row=1, column=0, sticky="w", padx=18)
        self.fields_frame = ctk.CTkFrame(left, fg_color="transparent")
        self.fields_frame.grid(row=2, column=0, sticky="ew", padx=18, pady=8)
        Button3D(left, t, "Calculate", self.calculate, category="equals", font_size=14, font_weight="bold",
                 width=240, height=48, radius=12).grid(row=3, column=0, padx=18, pady=(4, 6))
        self.export_btn = Button3D(left, t, "Export schedule", None, category="utility", font_size=12, font_weight="bold",
                                   width=240, height=40, radius=10)
        self.export_btn.grid(row=4, column=0, padx=18, pady=(0, 6))
        self.export_btn.set_command(self._export)
        self.msg = Label(left, t, "", 12, "normal", "error", wrap=240)
        self.msg.grid(row=5, column=0, sticky="w", padx=18, pady=(0, 14))

        self.out = TextBox(right, t, height=300, mono=True, size=13)
        self.out.grid(row=0, column=0, sticky="nsew", padx=14, pady=14)
        set_text(self.out, "Choose a calculator, fill in the values and press Calculate.")
        self._widgets = {}
        self._result = None
        self._build_fields(self.calc_menu.get())

    def _build_fields(self, name: str) -> None:
        for w in self.fields_frame.winfo_children():
            w.destroy()
        self._widgets = {}
        calc = financial.CALC_BY_NAME[name]
        t = self.theme
        for i, f in enumerate(calc.fields):
            Label(self.fields_frame, t, f.label, 12, "normal", "text_muted").grid(row=i * 2, column=0, sticky="w", pady=(8, 0))
            if f.choices:
                w = Option(self.fields_frame, t, f.choices, width=240)
                w.set(f.default)
            else:
                w = Entry(self.fields_frame, t, width=240)
                w.insert(0, f.default)
                w.bind("<Return>", lambda e: self.calculate())
            w.grid(row=i * 2 + 1, column=0, sticky="w")
            self._widgets[f.key] = w
        self.msg.configure(text="")

    def calculate(self) -> None:
        calc = financial.CALC_BY_NAME[self.calc_menu.get()]
        values = {k: w.get() for k, w in self._widgets.items()}
        try:
            res = calc.run(**values)
        except CalcError as err:
            self.msg.configure(text=err.message)
            return
        self.msg.configure(text="")
        self._result = res
        set_text(self.out, res.as_text())
        headline = "; ".join(f"{k}: {v}" for k, v in res.outputs[:2])
        self.app.history.add(f"{res.title}: " + ", ".join(f"{v}" for v in values.values()), headline, "Financial")

    def _export(self) -> None:
        r = self._result
        if r is None or not r.table:
            toast(self, self.theme, "Run EMI or Loan repayment first (they have a schedule)", error=True)
            return
        popup_export_menu(self.export_btn, self.app, r.title + " schedule", r.table_header,
                          lambda: [tuple(row) for row in r.table], "nexus_schedule")


# ====================================================================== Units
class UnitsPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        t = self.theme
        title_block(self, t, "Unit converter", "Ten categories. Results update as you type.")
        card = Frame(self, t, "panel", 16, border=True)
        card.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        self.rowconfigure(1, weight=1)
        card.columnconfigure((0, 2), weight=1, uniform="u")

        Label(card, t, "Category", 12, "bold", "text_muted").grid(row=0, column=0, sticky="w", padx=18, pady=(16, 2))
        self.cat = Option(card, t, unit_converter.CATEGORIES, command=self._category_changed, width=220)
        self.cat.grid(row=1, column=0, sticky="w", padx=18)

        Label(card, t, "From", 12, "bold", "text_muted").grid(row=2, column=0, sticky="w", padx=18, pady=(16, 2))
        Label(card, t, "To", 12, "bold", "text_muted").grid(row=2, column=2, sticky="w", padx=18, pady=(16, 2))
        self.value_var = ctk.StringVar(value="1")
        self.value = Entry(card, t, textvariable=self.value_var, width=220)
        self.value.grid(row=3, column=0, sticky="w", padx=18)
        self.from_u = Option(card, t, [""], command=lambda v: self._convert(), width=220)
        self.from_u.grid(row=4, column=0, sticky="w", padx=18, pady=6)
        self.to_u = Option(card, t, [""], command=lambda v: self._convert(), width=220)
        self.to_u.grid(row=4, column=2, sticky="w", padx=18, pady=6)
        Button3D(card, t, "⇄  Swap", self.swap, category="function", font_size=13, font_weight="bold",
                 width=110, height=42, radius=10).grid(row=4, column=1, padx=6)

        self.result = Label(card, t, "", 34, "bold", "accent", anchor="w", wrap=800)
        self.result.grid(row=5, column=0, columnspan=3, sticky="w", padx=18, pady=(22, 2))
        self.detail = Label(card, t, "", 13, "normal", "text_muted", anchor="w", wrap=800)
        self.detail.grid(row=6, column=0, columnspan=3, sticky="w", padx=18, pady=(0, 18))

        self.value_var.trace_add("write", lambda *_: self._convert())
        self._category_changed(self.cat.get())

    def _category_changed(self, category: str) -> None:
        units = unit_converter.units_for(category)
        self.from_u.configure(values=units)
        self.to_u.configure(values=units)
        self.from_u.set(units[0])
        self.to_u.set(units[1] if len(units) > 1 else units[0])
        self._convert()

    def swap(self) -> None:
        a, b = self.from_u.get(), self.to_u.get()
        self.from_u.set(b)
        self.to_u.set(a)
        self._convert()

    def _convert(self) -> None:
        try:
            v = self.app.engine.value_of(self.value_var.get())
            out = unit_converter.convert(self.cat.get(), float(v), self.from_u.get(), self.to_u.get())
        except CalcError as err:
            self.result.configure(text="…" if err.incomplete else "—")
            self.detail.configure(text="" if err.incomplete else err.message)
            return
        e = self.app.engine
        self.result.configure(text=f"{e.format_value(out, True)} {self.to_u.get()}")
        self.detail.configure(text=f"{e.format_value(v, True)} {self.from_u.get()} = {e.format_value(out, True)} {self.to_u.get()}")


# ====================================================================== Currency
class CurrencyPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        t = self.theme
        self.service: CurrencyService = app.currency
        self._queue: "queue.Queue" = queue.Queue()
        self._busy = False
        self._started = False
        title_block(self, t, "Currency converter", "Live exchange rates when online. Offline, saved rates are clearly marked and never shown as live.")
        card = Frame(self, t, "panel", 16, border=True)
        card.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        self.rowconfigure(1, weight=1)
        card.columnconfigure((0, 2), weight=1, uniform="c")

        codes = [c for c, _ in COMMON_CURRENCIES]
        Label(card, t, "Amount", 12, "bold", "text_muted").grid(row=0, column=0, sticky="w", padx=18, pady=(16, 2))
        self.amount_var = ctk.StringVar(value="100")
        Entry(card, t, textvariable=self.amount_var, width=220).grid(row=1, column=0, sticky="w", padx=18)
        Label(card, t, "From", 12, "bold", "text_muted").grid(row=2, column=0, sticky="w", padx=18, pady=(14, 2))
        Label(card, t, "To", 12, "bold", "text_muted").grid(row=2, column=2, sticky="w", padx=18, pady=(14, 2))
        self.from_c = Option(card, t, codes, command=lambda v: self._convert(), width=220)
        self.to_c = Option(card, t, codes, command=lambda v: self._convert(), width=220)
        self.from_c.set("USD")
        self.to_c.set("INR")
        self.from_c.grid(row=3, column=0, sticky="w", padx=18)
        self.to_c.grid(row=3, column=2, sticky="w", padx=18)
        Button3D(card, t, "⇄  Swap", self.swap, category="function", font_size=13, font_weight="bold",
                 width=110, height=42, radius=10).grid(row=3, column=1, padx=6)

        self.result = Label(card, t, "", 34, "bold", "accent", anchor="w", wrap=800)
        self.result.grid(row=4, column=0, columnspan=3, sticky="w", padx=18, pady=(22, 2))
        self.rate_label = Label(card, t, "", 14, "normal", "text", anchor="w", wrap=800)
        self.rate_label.grid(row=5, column=0, columnspan=3, sticky="w", padx=18)
        self.status = Label(card, t, "", 13, "bold", "text_muted", anchor="w", wrap=800)
        self.status.grid(row=6, column=0, columnspan=3, sticky="w", padx=18, pady=(6, 4))
        self.refresh_btn = Button3D(card, t, "Refresh rates", self.refresh, category="equals", font_size=13,
                                    font_weight="bold", width=170, height=44, radius=12)
        self.refresh_btn.grid(row=7, column=0, sticky="w", padx=18, pady=(8, 18))
        self.amount_var.trace_add("write", lambda *_: self._convert())
        self._convert()

    def on_show(self) -> None:
        if not self._started:
            self._started = True
            self.refresh()

    def swap(self) -> None:
        a, b = self.from_c.get(), self.to_c.get()
        self.from_c.set(b)
        self.to_c.set(a)
        self._convert()

    def refresh(self) -> None:
        if self._busy:
            return
        self._busy = True
        self.status.configure(text="Contacting the rate provider…", text_color=self.theme.palette["text_muted"])
        self.refresh_btn.set_text("Refreshing…")

        def worker():
            try:
                self._queue.put(("ok", self.service.refresh()))
            except CalcError as err:
                self._queue.put(("err", err.message))
            except Exception:
                self._queue.put(("err", "Unexpected error while fetching rates"))

        threading.Thread(target=worker, daemon=True).start()
        self.after(150, self._poll)

    def _poll(self) -> None:
        try:
            kind, payload = self._queue.get_nowait()
        except queue.Empty:
            self.after(150, self._poll)
            return
        self._busy = False
        self.refresh_btn.set_text("Refresh rates")
        self._convert()

    def _convert(self) -> None:
        p = self.theme.palette
        rs = self.service.current
        if rs is None:
            self.result.configure(text="—")
            self.rate_label.configure(text="")
            msg = self.service.last_error and "No internet connection and no saved rates are available." or "Exchange rates not loaded yet."
            self.status.configure(text=msg, text_color=p["error"])
            return
        try:
            amount = float(self.app.engine.value_of(self.amount_var.get()))
            out, rate = self.service.convert(amount, self.from_c.get(), self.to_c.get())
        except CalcError as err:
            self.result.configure(text="…" if err.incomplete else "—")
            self.status.configure(text=err.message if not err.incomplete else rs.label,
                                  text_color=p["text_muted"] if err.incomplete else p["error"])
            return
        e = self.app.engine
        self.result.configure(text=f"{e.format_value(out, True)} {self.to_c.get()}")
        self.rate_label.configure(text=f"1 {self.from_c.get()} = {e.format_value(rate)} {self.to_c.get()}")
        warn = "" if rs.live else "   ⚠ These are NOT live rates."
        self.status.configure(text=rs.label + warn, text_color=p["success"] if rs.live else p["error"])


# ====================================================================== Variables
class VariablesPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        t = self.theme
        title_block(self, t, "Variable workspace", "Define variables and use them in the calculator, graphs and solver. Variables last for this session only.")
        card = Frame(self, t, "panel", 16, border=True)
        card.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        self.rowconfigure(1, weight=1)
        card.columnconfigure(0, weight=1)
        card.rowconfigure(2, weight=1)

        form = ctk.CTkFrame(card, fg_color="transparent")
        form.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 4))
        self.name_e = Entry(form, t, placeholder="name (e.g. x)", width=150)
        self.value_e = Entry(form, t, placeholder="value or expression (e.g. 50 or 2*pi)", width=300)
        self.name_e.grid(row=0, column=0, padx=(0, 6))
        self.value_e.grid(row=0, column=1, padx=6)
        self.value_e.bind("<Return>", lambda e: self.save())
        Button3D(form, t, "Set / update", self.save, category="equals", font_size=12, font_weight="bold",
                 width=130, height=40, radius=10).grid(row=0, column=2, padx=6)
        Button3D(form, t, "Delete", self.delete, category="danger", font_size=12, font_weight="bold",
                 width=90, height=40, radius=10).grid(row=0, column=3, padx=6)
        Button3D(form, t, "Clear all", self.clear_all, category="danger", font_size=12, font_weight="bold",
                 width=100, height=40, radius=10).grid(row=0, column=4, padx=6)
        self.msg = Label(card, t, "", 12, "normal", "error")
        self.msg.grid(row=1, column=0, sticky="w", padx=18)

        holder, self.tree = Tree(card, t, ("Name", "Value"), (180, 320), height=10, selectmode="browse")
        holder.grid(row=2, column=0, sticky="nsew", padx=14, pady=(4, 14))
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.refresh()

    def on_show(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        clear_tree(self.tree)
        for k, v in sorted(self.app.engine.variables.items()):
            self.tree.insert("", "end", iid=k, values=(k, self.app.engine.format_value(v, True)))

    def _on_select(self, _e) -> None:
        sel = self.tree.selection()
        if sel:
            self.name_e.delete(0, "end")
            self.name_e.insert(0, sel[0])
            self.value_e.delete(0, "end")
            self.value_e.insert(0, self.app.engine.format_value(self.app.engine.variables[sel[0]]))

    def save(self) -> None:
        try:
            self.app.engine.set_variable(self.name_e.get(), self.value_e.get())
        except CalcError as err:
            self.msg.configure(text=err.message)
            return
        self.msg.configure(text="")
        self.refresh()
        self.app.variables_changed()

    def delete(self) -> None:
        sel = self.tree.selection()
        name = sel[0] if sel else self.name_e.get().strip()
        try:
            self.app.engine.delete_variable(name)
        except CalcError as err:
            self.msg.configure(text=err.message)
            return
        self.msg.configure(text="")
        self.refresh()
        self.app.variables_changed()

    def clear_all(self) -> None:
        if self.app.engine.variables and messagebox.askyesno("Clear variables", "Delete every variable?", parent=self):
            self.app.engine.variables.clear()
            self.refresh()
            self.app.variables_changed()
