"""
gui/calculator_display.py  -  main display panel (Phase 2)

Shows, top to bottom:
  mode label  |  previous expression  |  editable expression  |  result line

* The expression is a real tk.Entry: cursor editing, selection, Ctrl+C / Ctrl+V.
* Text is right-aligned and the font shrinks automatically for long input.
* set_invalid(True) turns the panel border red (used by the live preview later).
"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont

import customtkinter as ctk

from gui.themes import ThemeManager, contrast_text

FONT_FAMILY = "Segoe UI"


class CalculatorDisplay(ctk.CTkFrame):
    ENTRY_MAX, ENTRY_MIN = 38, 16
    RESULT_MAX, RESULT_MIN = 26, 11

    def __init__(self, master, theme: ThemeManager):
        super().__init__(
            master,
            corner_radius=18,
            border_width=1,
            fg_color=theme.color("panel_alt"),
            border_color=theme.color("border"),
        )
        self._theme = theme
        self._invalid = False
        self._result_state = "info"   # "info" (muted) | "normal" | "error"
        self._last_widths = (0, 0)
        self._entry_max = self.ENTRY_MAX

        root = self.winfo_toplevel()
        self._entry_font = tkfont.Font(root=root, family=FONT_FAMILY, size=self.ENTRY_MAX)
        self._result_font = tkfont.Font(root=root, family=FONT_FAMILY, size=self.RESULT_MAX, weight="bold")
        self._probe = tkfont.Font(root=root, family=FONT_FAMILY, size=self.RESULT_MAX)   # measuring only

        self.columnconfigure(0, weight=1)

        self._mode_label = tk.Label(self, text="STANDARD", font=(FONT_FAMILY, 9, "bold"), anchor="w")
        self._prev_label = tk.Label(self, text="", font=(FONT_FAMILY, 12), anchor="e")
        self._expr_var = tk.StringVar()
        self._entry = tk.Entry(
            self,
            textvariable=self._expr_var,
            justify="right",
            relief="flat",
            bd=0,
            highlightthickness=0,
            font=self._entry_font,
            insertwidth=2,
        )
        self._result_label = tk.Label(self, text="0", font=self._result_font, anchor="e")

        self._mode_label.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 0))
        self._prev_label.grid(row=1, column=0, sticky="ew", padx=20, pady=(2, 0))
        self._entry.grid(row=2, column=0, sticky="ew", padx=20, pady=(4, 0), ipady=4)
        self._result_label.grid(row=3, column=0, sticky="ew", padx=20, pady=(2, 16))

        self._expr_var.trace_add("write", lambda *_: self._refit())
        self._entry.bind("<Configure>", lambda e: self._on_resize())
        self._result_label.bind("<Configure>", lambda e: self._on_resize())

        theme.subscribe(self.apply_theme)
        self.bind("<Destroy>", self._on_destroy, add="+")
        self.apply_theme()

    # ---- public API ------------------------------------------------------
    @property
    def entry(self) -> tk.Entry:
        return self._entry

    def on_change(self, callback) -> None:
        """Call `callback()` whenever the expression text changes."""
        self._expr_var.trace_add("write", lambda *_: callback())

    def get_expression(self) -> str:
        return self._expr_var.get()

    def set_expression(self, text: str) -> None:
        self._expr_var.set(text)
        self._entry.icursor("end")

    def insert_text(self, text: str) -> None:
        """Insert at the cursor, replacing any selected text."""
        e = self._entry
        try:
            if e.selection_present():
                e.delete("sel.first", "sel.last")
        except tk.TclError:
            pass
        e.insert(e.index(tk.INSERT), text)

    def backspace(self) -> None:
        e = self._entry
        try:
            if e.selection_present():
                e.delete("sel.first", "sel.last")
                return
        except tk.TclError:
            pass
        idx = e.index(tk.INSERT)
        if idx > 0:
            e.delete(idx - 1)

    def clear(self) -> None:
        self._expr_var.set("")
        self.set_previous("")
        self.set_result("0", "info")
        self.set_invalid(False)

    def set_previous(self, text: str) -> None:
        self._prev_label.configure(text=text)

    def set_mode(self, text: str) -> None:
        self._mode_label.configure(text=text.upper())

    @staticmethod
    def _norm(text: str) -> str:
        return text.replace(",", "").replace(" ", "").replace("\u2212", "-").strip()

    def set_result(self, text: str, state: str = "normal") -> None:
        """Show the line under the expression.  If it would only repeat what the big
        expression line already says (e.g. the answer "14" after "="), show nothing,
        so a value is never displayed twice."""
        if state != "error" and text and self._norm(text) == self._norm(self._expr_var.get()):
            text = ""
        self._result_state = state
        self._result_label.configure(text=text, fg=self._result_color())
        self._refit()

    def set_invalid(self, invalid: bool) -> None:
        self._invalid = invalid
        self.configure(border_color=self._theme.color("error" if invalid else "border"))

    def set_entry_max(self, size: int) -> None:
        """Largest font size for the expression (adjustable in Settings)."""
        self._entry_max = max(self.ENTRY_MIN + 2, int(size))
        self._refit()

    def focus_entry(self) -> None:
        self._entry.focus_set()

    # ---- theme -----------------------------------------------------------
    def _result_color(self) -> str:
        p = self._theme.palette
        return {"normal": p["text"], "error": p["error"]}.get(self._result_state, p["text_muted"])

    def apply_theme(self) -> None:
        p = self._theme.palette
        bg = p["panel_alt"]
        self.configure(fg_color=bg, border_color=p["error" if self._invalid else "border"])
        self._mode_label.configure(bg=bg, fg=p["accent2"])
        self._prev_label.configure(bg=bg, fg=p["text_muted"])
        self._entry.configure(
            bg=bg,
            fg=p["text"],
            insertbackground=p["accent"],
            selectbackground=p["accent"],
            selectforeground=contrast_text(p["accent"]),
        )
        self._result_label.configure(bg=bg, fg=self._result_color())

    def _on_destroy(self, e) -> None:
        if e.widget is self:
            self._theme.unsubscribe(self.apply_theme)

    # ---- auto-fit fonts --------------------------------------------------
    def _on_resize(self) -> None:
        widths = (self._entry.winfo_width(), self._result_label.winfo_width())
        if widths != self._last_widths:
            self._last_widths = widths
            self._refit()

    def _refit(self) -> None:
        self._fit(self._entry_font, self._expr_var.get() or "0",
                  self._entry.winfo_width() - 12, self._entry_max, self.ENTRY_MIN)
        self._fit(self._result_font, self._result_label.cget("text"),
                  self._result_label.winfo_width() - 12, self.RESULT_MAX, self.RESULT_MIN)

    def _fit(self, font: tkfont.Font, text: str, available: int, biggest: int, smallest: int) -> None:
        """Pick the largest size (steps of 2) at which `text` fits, measuring with a hidden
        copy of the font. The real font is changed ONLY when the size really differs, so
        ordinary typing causes no re-layout (this is what stopped the flicker)."""
        available = max(available, 60)
        probe = self._probe
        probe.configure(family=font.cget("family"), weight=font.cget("weight"))
        size = biggest
        while size > smallest:
            probe.configure(size=size)
            if probe.measure(text) <= available:
                break
            size -= 2
        else:
            size = smallest
        if int(font.cget("size")) != size:
            font.configure(size=size)
