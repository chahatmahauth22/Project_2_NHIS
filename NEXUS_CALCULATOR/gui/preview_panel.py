"""
gui/preview_panel.py - live calculation PREVIEW tab (Phase 5)

Separate from the tape and the history. Shows, while the user types:
the formatted expression, the expected result, errors, and intermediate
sub-expressions. The panel can be expanded (larger text) and its contents
can be copied.
"""
from __future__ import annotations

import customtkinter as ctk

from core.engine import Preview
from gui.buttons import Button3D
from gui.widgets import Frame, Label, TextBox, set_text, toast


class PreviewPanel(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        t = app.theme
        self._expanded = False
        self._expr_text = ""
        self._result_text = ""

        self.columnconfigure(0, weight=1)
        self.rowconfigure(4, weight=1)

        Label(self, t, "EXPRESSION", 10, "bold", "text_muted").grid(row=0, column=0, sticky="w", padx=6, pady=(6, 0))
        self.expr_label = Label(self, t, "—", 18, "normal", "text", anchor="w", wrap=330)
        self.expr_label.grid(row=1, column=0, sticky="ew", padx=6)

        Label(self, t, "EXPECTED RESULT", 10, "bold", "text_muted").grid(row=2, column=0, sticky="w", padx=6, pady=(10, 0))
        self.result_label = Label(self, t, "—", 30, "bold", "accent", anchor="w", wrap=330)
        self.result_label.grid(row=3, column=0, sticky="ew", padx=6)

        self.sub_box = TextBox(self, t, height=120, mono=True, size=13)
        self.sub_box.grid(row=4, column=0, sticky="nsew", padx=6, pady=(10, 6))
        set_text(self.sub_box, "Intermediate steps appear here.")

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.grid(row=5, column=0, sticky="ew", padx=2, pady=(0, 6))
        for c in range(3):
            row.columnconfigure(c, weight=1, uniform="pv")
        self._btns = []
        for c, (text, cmd) in enumerate([("Copy expr", self.copy_expression),
                                         ("Copy result", self.copy_result),
                                         ("Expand", self.toggle_expand)]):
            b = Button3D(row, t, text, cmd, category="utility", font_size=11, font_weight="bold",
                         height=42, radius=10)
            b.grid(row=0, column=c, sticky="ew", padx=3)
            self._btns.append(b)
        self.expand_btn = self._btns[2]

    # ---- updates ----
    def update_preview(self, pv: Preview, raw: str) -> None:
        if not raw.strip():
            self.expr_label.configure(text="—")
            self.result_label.configure(text="—")
            self._expr_text = self._result_text = ""
            set_text(self.sub_box, "Intermediate steps appear here.")
            return
        self._expr_text = pv.pretty_expr or raw
        self.expr_label.configure(text=self._expr_text)
        if pv.ok:
            self._result_text = pv.text
            self.result_label.configure(text="= " + pv.text, text_color=self.app.theme.palette["accent"])
            if pv.subexpressions:
                set_text(self.sub_box, "\n".join(f"{e}  =  {v}" for e, v in pv.subexpressions))
            else:
                set_text(self.sub_box, "No intermediate sub-expressions.")
        else:
            self._result_text = ""
            colour = self.app.theme.palette["text_muted" if pv.incomplete else "error"]
            self.result_label.configure(text="…" if pv.incomplete else pv.error, text_color=colour)
            set_text(self.sub_box, "Waiting for a complete expression." if pv.incomplete else pv.error)

    def toggle_expand(self) -> None:
        self._expanded = not self._expanded
        self.expr_label.configure(font=ctk.CTkFont(size=26 if self._expanded else 18))
        self.result_label.configure(font=ctk.CTkFont(size=44 if self._expanded else 30, weight="bold"))
        self.expand_btn.set_text("Shrink" if self._expanded else "Expand")

    def _copy(self, text: str, what: str) -> None:
        if not text:
            toast(self, self.app.theme, f"Nothing to copy yet", error=True)
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        toast(self, self.app.theme, f"{what} copied")

    def copy_expression(self) -> None:
        self._copy(self._expr_text, "Expression")

    def copy_result(self) -> None:
        self._copy(self._result_text.replace(",", ""), "Result")
