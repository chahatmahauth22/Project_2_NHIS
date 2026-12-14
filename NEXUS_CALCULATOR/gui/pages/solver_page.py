"""
gui/pages/solver_page.py - equation solver and calculus (Phase 8)

SymPy is imported lazily (first use) and every job runs in a background
thread with a time limit, so the window never freezes on a hard problem.
"""
from __future__ import annotations

import queue
import threading

import customtkinter as ctk

from core.errors import CalcError
from gui.buttons import Button3D
from gui.pages.tools_pages import BasePage, title_block
from gui.widgets import Entry, Frame, Label, Option, TextBox, set_text

OPERATIONS = ["Solve equation(s)", "Simplify", "Factorise", "Expand", "Differentiate", "Integrate", "Limit"]
HINTS = {
    "Solve equation(s)": "One equation, e.g.  x^2 - 5x + 6 = 0\nSeveral (a system): separate with ; or new lines, e.g.  x + y = 10 ; x - y = 2",
    "Simplify": "e.g.  (x^2 - 1)/(x - 1)",
    "Factorise": "e.g.  x^2 - 5x + 6",
    "Expand": "e.g.  (x + 1)^3",
    "Differentiate": "e.g.  x^3 + sin(x)",
    "Integrate": "e.g.  x^2   (add both limits for a definite integral)",
    "Limit": "e.g.  sin(x)/x   (use oo for infinity)",
}


class SolverPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        t = self.theme
        self._queue: "queue.Queue" = queue.Queue()
        self._busy = False
        title_block(self, t, "Equation solver", "Algebra and calculus with SymPy. Only linear and quadratic equations get a worked "
                                                "explanation; other answers are SymPy's result and are labelled that way.")
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)
        card = Frame(self, t, "panel", 16, border=True)
        card.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        card.columnconfigure(0, weight=1)
        card.rowconfigure(4, weight=1)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 4))
        self.op = Option(top, t, OPERATIONS, command=self._op_changed, width=190)
        self.op.grid(row=0, column=0, padx=(0, 10))
        Label(top, t, "Variable", 12, "normal", "text_muted").grid(row=0, column=1, padx=(0, 4))
        self.var = Entry(top, t, width=60)
        self.var.insert(0, "x")
        self.var.grid(row=0, column=2, padx=(0, 10))

        self.extra = ctk.CTkFrame(top, fg_color="transparent")
        self.extra.grid(row=0, column=3, sticky="w")
        self.order = Entry(self.extra, t, width=60, placeholder="order")
        self.lower = Entry(self.extra, t, width=80, placeholder="lower")
        self.upper = Entry(self.extra, t, width=80, placeholder="upper")
        self.point = Entry(self.extra, t, width=90, placeholder="x → point")
        self.direction = Option(self.extra, t, ["both sides", "from the right (+)", "from the left (-)"], width=160)

        self.hint = Label(card, t, HINTS[OPERATIONS[0]], 12, "normal", "text_muted", wrap=900)
        self.hint.grid(row=1, column=0, sticky="w", padx=18, pady=(2, 4))
        self.input = TextBox(card, t, height=90, mono=True, size=15)
        self.input.grid(row=2, column=0, sticky="ew", padx=14, pady=4)
        self.input.insert("1.0", "x^2 - 5x + 6 = 0")

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.grid(row=3, column=0, sticky="w", padx=14, pady=6)
        self.go = Button3D(row, t, "Solve", self.run, category="equals", font_size=14, font_weight="bold",
                           width=140, height=44, radius=12)
        self.go.grid(row=0, column=0)
        self.msg = Label(row, t, "", 12, "normal", "error", wrap=700)
        self.msg.grid(row=0, column=1, padx=14)

        self.out = TextBox(card, t, height=220, mono=True, size=14)
        self.out.grid(row=4, column=0, sticky="nsew", padx=14, pady=(4, 14))
        set_text(self.out, "Results appear here.")
        self._op_changed(OPERATIONS[0])

    def _op_changed(self, op: str) -> None:
        for w in (self.order, self.lower, self.upper, self.point, self.direction):
            w.grid_forget()
        if op == "Differentiate":
            self.order.grid(row=0, column=0, padx=4)
            self.order.delete(0, "end")
            self.order.insert(0, "1")
        elif op == "Integrate":
            self.lower.grid(row=0, column=0, padx=4)
            self.upper.grid(row=0, column=1, padx=4)
        elif op == "Limit":
            self.point.grid(row=0, column=0, padx=4)
            self.direction.grid(row=0, column=1, padx=4)
        self.hint.configure(text=HINTS[op])
        self.go.set_text({"Solve equation(s)": "Solve", "Differentiate": "Differentiate",
                          "Integrate": "Integrate", "Limit": "Find limit"}.get(op, op))

    def run(self) -> None:
        if self._busy:
            return
        op = self.op.get()
        text = self.input.get("1.0", "end").strip()
        var = self.var.get().strip() or "x"
        args = dict(op=op, text=text, var=var, order=self.order.get(), lower=self.lower.get(),
                    upper=self.upper.get(), point=self.point.get(), direction=self.direction.get())
        self._busy = True
        self.msg.configure(text="Working…", text_color=self.theme.palette["text_muted"])

        def worker():
            try:
                from core import equation_solver as es          # lazy: SymPy is slow to import
                self._queue.put(("ok", es.run_with_timeout(self._dispatch, es, **args)))
            except CalcError as err:
                self._queue.put(("err", err.message))
            except Exception:
                self._queue.put(("err", "Could not solve this problem"))

        threading.Thread(target=worker, daemon=True).start()
        self.after(120, self._poll)

    @staticmethod
    def _dispatch(es, op, text, var, order, lower, upper, point, direction):
        if not text:
            raise CalcError("Enter an expression or equation", "incomplete")
        if op == "Solve equation(s)":
            return es.solve_equations(text, var)
        if op == "Simplify":
            return es.simplify_expr(text)
        if op == "Factorise":
            return es.factor_expr(text)
        if op == "Expand":
            return es.expand_expr(text)
        if op == "Differentiate":
            try:
                n = int(order or "1")
            except ValueError:
                raise CalcError("Derivative order must be a whole number")
            return es.differentiate(text, var, n)
        if op == "Integrate":
            return es.integrate_expr(text, var, lower, upper)
        return es.limit_expr(text, var, point, direction)

    def _poll(self) -> None:
        try:
            kind, payload = self._queue.get_nowait()
        except queue.Empty:
            self.after(120, self._poll)
            return
        self._busy = False
        p = self.theme.palette
        if kind == "ok":
            self.msg.configure(text="")
            set_text(self.out, payload.as_text())
            self.app.history.add(f"{self.op.get()}: {self.input.get('1.0', 'end').strip()}",
                                 (payload.lines[0] if payload.lines else "")[:80], "Solver")
        else:
            self.msg.configure(text=payload, text_color=p["error"])
