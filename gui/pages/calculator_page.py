"""
gui/pages/calculator_page.py - Standard + Scientific calculator (Phases 3-5)

Left : display, option strip (scientific pad, DEG/RAD, notation, fraction,
       memory) and the keypads.
Right: collapsible panel with the PREVIEW, TAPE and HISTORY tabs.
"""
from __future__ import annotations

import customtkinter as ctk

from core import scientific as sci
from core.errors import CalcError
from core.parser import prettify
from gui.buttons import Button3D
from gui.calculator_display import CalculatorDisplay
from gui.history_panel import HistoryPanel
from gui.preview_panel import PreviewPanel
from gui.tape_panel import TapePanel
from gui.async_helper import run_async
from gui.widgets import Tooltip, themed, toast
from services import voice
from services.natural_language import NaturalLanguage
from gui.themes import lerp_color

# standard keypad: (label, category, action, payload)
STD_KEYS = [
    [("C", "danger", "clear", None), ("⌫", "utility", "backspace", None),
     ("(", "function", "insert", "("), (")", "function", "insert", ")")],
    [("7", "number", "insert", "7"), ("8", "number", "insert", "8"),
     ("9", "number", "insert", "9"), ("÷", "operator", "insert", "÷")],
    [("4", "number", "insert", "4"), ("5", "number", "insert", "5"),
     ("6", "number", "insert", "6"), ("×", "operator", "insert", "×")],
    [("1", "number", "insert", "1"), ("2", "number", "insert", "2"),
     ("3", "number", "insert", "3"), ("−", "operator", "insert", "−")],
    [("%", "operator", "insert", "%"), ("0", "number", "insert", "0"),
     (".", "number", "insert", "."), ("+", "operator", "insert", "+")],
]

# scientific keypad: (label, text inserted)
SCI_KEYS = [
    [("sin", "sin("), ("cos", "cos("), ("tan", "tan("), ("asin", "asin("), ("acos", "acos(")],
    [("atan", "atan("), ("sinh", "sinh("), ("cosh", "cosh("), ("tanh", "tanh("), ("ln", "ln(")],
    [("log", "log("), ("eˣ", "exp("), ("√", "sqrt("), ("∛", "cbrt("), ("|x|", "abs(")],
    [("x²", "^2"), ("x³", "^3"), ("xʸ", "^"), ("n!", "!"), ("1/x", "recip(")],
    [("π", "pi"), ("e", "e"), ("φ", "phi"), ("nPr", "npr("), ("nCr", "ncr(")],
    [("gcd", "gcd("), ("lcm", "lcm("), ("mod", " mod "), ("rand", "rand()"), ("ⁿ√", "root(")],
    [(",", ","), ("Ans", "ans"), ("sigfig", "sigfig("), ("round", "round("), ("floor", "floor(")],
]

TYPED_SYMBOLS = {"*": "×", "/": "÷", "-": "−"}


class CalculatorPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.theme = app.theme
        self.engine = app.engine
        t = self.theme
        self._fresh = False          # True right after "=": next digit starts a new calculation
        self._suppress = False       # ignore the change event we cause ourselves
        self._frac_mode = False
        self._key_buttons = {}
        self._special = {}

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        # ------------------------------------------------ left column
        self.left = ctk.CTkFrame(self, fg_color="transparent")
        self.left.grid(row=0, column=0, sticky="nsew")
        self.left.columnconfigure(0, weight=1)
        self.left.rowconfigure(2, weight=1)

        self.display = CalculatorDisplay(self.left, t)
        self.display.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.display.set_entry_max(app.settings.data["font_size"])

        self._build_strip()
        self._build_keypads()

        # ------------------------------------------------ right panel
        self.side = ctk.CTkFrame(self, fg_color="transparent", width=450)
        self.side.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        self.side.grid_propagate(False)
        self.side.columnconfigure(0, weight=1)
        self.side.rowconfigure(0, weight=1)
        self.tabs = ctk.CTkTabview(self.side, corner_radius=14, border_width=1,
                                   command=self._on_tab)
        self.tabs.grid(row=0, column=0, sticky="nsew")
        for name in ("Preview", "Tape", "History"):
            self.tabs.add(name)
            self.tabs.tab(name).columnconfigure(0, weight=1)
            self.tabs.tab(name).rowconfigure(0, weight=1)
        themed(self.tabs, t, lambda p: self.tabs.configure(
            fg_color=p["panel"], border_color=p["border"], segmented_button_fg_color=p["panel_alt"],
            segmented_button_selected_color=lerp_color(p["panel_alt"], p["accent"], 0.5),
            segmented_button_selected_hover_color=lerp_color(p["panel_alt"], p["accent"], 0.6),
            segmented_button_unselected_color=p["panel_alt"],
            segmented_button_unselected_hover_color=p["border"], text_color=p["text"]))

        self.preview_panel = PreviewPanel(self.tabs.tab("Preview"), app)
        self.preview_panel.grid(row=0, column=0, sticky="nsew")
        self.tape_panel = TapePanel(self.tabs.tab("Tape"), app, self.load_expression)
        self.tape_panel.grid(row=0, column=0, sticky="nsew")
        self.history_panel = HistoryPanel(self.tabs.tab("History"), app, self.load_expression)
        self.history_panel.grid(row=0, column=0, sticky="nsew")

        if not app.settings.data["panel_open"]:
            self.side.grid_remove()

        self._bind_keys()
        self.display.on_change(self._on_expr_change)
        self._refresh_mode_label()
        self._sync_strip()

    # ====================================================== building
    def _build_strip(self) -> None:
        t = self.theme
        strip = ctk.CTkFrame(self.left, fg_color="transparent")
        strip.grid(row=1, column=0, sticky="ew", pady=(0, 6))
        for c in range(11):
            strip.columnconfigure(c, weight=1, uniform="strip")

        def mk(col, text, cmd, cat="utility", span=1):
            b = Button3D(strip, t, text, cmd, category=cat, font_size=11, font_weight="bold",
                         height=38, radius=9, bg_key="bg")
            b.grid(row=0, column=col, columnspan=span, sticky="ew", padx=2)
            return b

        tips = {}
        self.sci_btn = mk(0, "f(x)", self.toggle_sci_pad, "function", 1)
        tips[self.sci_btn] = "Scientific keys: show / hide sin, cos, log, sqrt, powers, factorial and more (Ctrl+Shift+S)."
        self.angle_btn = mk(1, "DEG", self.toggle_angle)
        tips[self.angle_btn] = "Angle unit for sin, cos, tan: DEG = degrees, RAD = radians. Click to switch."
        self.notation_btn = mk(2, "SCI", self.toggle_notation)
        tips[self.notation_btn] = "Scientific notation: shows big/small results like 1.2E+9. Highlighted = on."
        self.frac_btn = mk(3, "a/b", self.toggle_fraction)
        tips[self.frac_btn] = "Show the current result as a fraction (0.5 -> 1/2). Click again for the decimal."
        tips[mk(4, "MC", self.memory_clear)] = "Memory Clear: empty the memory."
        tips[mk(5, "MR", self.memory_recall)] = "Memory Recall: put the stored number into the expression."
        tips[mk(6, "M+", self.memory_add)] = "Memory Add: add the current value to the memory."
        tips[mk(7, "M\u2212", self.memory_subtract)] = "Memory Subtract: subtract the current value from the memory."
        tips[mk(8, "MS", self.memory_store)] = "Memory Store: save the current value in the memory."
        self.panel_btn = mk(9, "Panel", self.toggle_panel, "function")
        tips[self.panel_btn] = "Show / hide the Preview, Tape and History panel on the right (Ctrl+P)."
        self.voice_btn = mk(10, "Voice", self.voice_input, "function")
        tips[self.voice_btn] = "Speak a calculation, e.g. \"twelve plus five times three\". Needs a microphone and internet."
        for btn, text in tips.items():
            Tooltip(btn, text, t)
        self._nl = NaturalLanguage(self.engine)
        self._listening = False
        if self.app.settings.data["layout"] == "Compact":
            self.set_compact(True)

    def set_compact(self, compact: bool) -> None:
        """Phone-style layout: the side panel is hidden, so its toggle button is not needed."""
        if compact:
            self.panel_btn.grid_remove()
        else:
            self.panel_btn.grid()

    # ====================================================== voice mode
    def voice_input(self) -> None:
        if self._listening:
            return
        ok, why = voice.input_available()
        if not ok:
            toast(self, self.theme, why.splitlines()[0], ms=3500, error=True)
            self.display.set_result(why.replace("\n", " "), "error")
            return
        self._listening = True
        self.voice_btn.set_text("Listening")
        self.voice_btn.set_category("danger")
        self.display.set_result("Listening... speak now", "info")
        lang = self.app.settings.data["voice_lang"]
        mic, off = self.app.settings.data["mic_device"], self.app.settings.data["offline_voice"]
        run_async(self, lambda: voice.listen(lang, device=mic, offline=off), self._voice_heard)

    def _voice_heard(self, text, err) -> None:
        self._listening = False
        self.voice_btn.set_text("Voice")
        self.voice_btn.set_category("function")
        if err is not None:
            self.display.set_result(str(err), "error")
            return
        res = self._nl.interpret(voice.normalize_spoken(text))
        if not res.ok:
            self.display.set_result(f'Heard: "{text}" - {res.answer}', "error")
            return
        plain = any(d.startswith("Interpreted as:") for d in res.details)
        if plain:                                   # ordinary maths: drop it into the display and calculate
            self._fresh = False
            self.display.set_previous(f'Heard: "{text}"')
            self.display.set_expression(res.expression)
            self.equals()
            self.display.set_previous(f'Heard: "{text}"  ->  {res.expression} =')
            answer = self.display.get_expression()
        else:                                       # GST, EMI, conversions ...: show the answer text
            self.display.set_previous(f'Heard: "{text}"')
            self.display.set_expression(res.answer.split(" = ")[-1] if " = " in res.answer else res.answer)
            self.display.set_result(res.title, "info")
            self.app.history.add(res.expression or text, res.answer, "Voice")
            self.history_panel.refresh()
            answer = res.answer
        if self.app.settings.data["speak_answers"]:
            ok, _ = voice.output_available()
            if ok:
                spoken = f"The answer is {voice.spoken_form(answer)}"
                run_async(self, lambda: voice.speak(spoken), lambda r, e: None)

    def _build_keypads(self) -> None:
        t = self.theme
        self.pads = ctk.CTkFrame(self.left, corner_radius=18, border_width=1)
        self.pads.grid(row=2, column=0, sticky="nsew")
        themed(self.pads, t, lambda p: self.pads.configure(fg_color=p["panel"], border_color=p["border"]))
        self.pads.rowconfigure(0, weight=1)
        self.pads.columnconfigure(0, weight=5, uniform="padcols")
        self.pads.columnconfigure(1, weight=4, uniform="padcols")

        # scientific pad (hidden until toggled)
        self.sci_pad = ctk.CTkFrame(self.pads, corner_radius=0)
        themed(self.sci_pad, t, lambda p: self.sci_pad.configure(fg_color=p["panel"]))
        for c in range(5):
            self.sci_pad.columnconfigure(c, weight=1, uniform="sc")
        for r, row in enumerate(SCI_KEYS):
            self.sci_pad.rowconfigure(r, weight=1, uniform="sr")
            for c, (label, text) in enumerate(row):
                cat = "number" if label in ("π", "e", "φ", ",", "Ans") else "function"
                b = Button3D(self.sci_pad, t, label, self._handler("insert", text), category=cat,
                             font_size=13, font_weight="bold", radius=10)
                b.grid(row=r, column=c, sticky="nsew", padx=2, pady=2)

        # standard pad
        self.std_pad = ctk.CTkFrame(self.pads, corner_radius=0)
        themed(self.std_pad, t, lambda p: self.std_pad.configure(fg_color=p["panel"]))
        for c in range(4):
            self.std_pad.columnconfigure(c, weight=1, uniform="k")
        rows = len(STD_KEYS) + 1
        for r in range(rows):
            self.std_pad.rowconfigure(r, weight=1, uniform="r")
        for r, row in enumerate(STD_KEYS):
            for c, (label, cat, action, payload) in enumerate(row):
                b = Button3D(self.std_pad, t, label, self._handler(action, payload), category=cat,
                             font_size=22 if cat == "number" else 19,
                             font_weight="normal" if cat == "number" else "bold")
                b.grid(row=r, column=c, sticky="nsew", padx=3, pady=3)
                if action == "insert":
                    self._key_buttons[payload] = b
                elif action == "backspace":
                    self._special["BackSpace"] = b
                elif action == "clear":
                    self._special["Escape"] = b
        eq = Button3D(self.std_pad, t, "=", self._handler("equals", None), category="equals",
                      font_size=28, font_weight="bold")
        eq.grid(row=len(STD_KEYS), column=0, columnspan=4, sticky="nsew", padx=3, pady=3)
        self._special["Return"] = eq

        self.std_pad.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        self.sci_pad.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=10)
        if not self.app.settings.data["sci_pad"]:
            self.sci_pad.grid_remove()
            self.std_pad.grid_configure(column=0, columnspan=2)

    def _bind_keys(self) -> None:
        e = self.display.entry
        e.bind("<KeyPress>", self._on_key)
        e.bind("<Return>", lambda ev: self._key_equals())
        e.bind("<KP_Enter>", lambda ev: self._key_equals())
        e.bind("<Escape>", lambda ev: self._key_clear())
        e.bind("<BackSpace>", self._on_backspace_key)

    # ====================================================== show / helpers
    def on_show(self) -> None:
        self.display.entry.icursor("end")
        self.display.focus_entry()

    def _handler(self, action: str, payload):
        def run():
            if action == "insert":
                self._insert(payload)
            elif action == "backspace":
                self._frac_mode = False
                self.display.backspace()
            elif action == "clear":
                self._clear()
            elif action == "equals":
                self.equals()
            self.display.focus_entry()
        return run

    def _insert(self, text: str) -> None:
        if self._fresh:
            self._fresh = False
            if text[0].isalnum() or text[0] in "(.":
                self._suppress = False
                self.display.set_expression("")      # a new calculation starts
                self.display.set_previous("")
        self._frac_mode = False
        self.display.insert_text(text)

    def _clear(self) -> None:
        self._fresh = False
        self._frac_mode = False
        self.display.clear()
        self.preview_panel.update_preview(self.engine.preview(""), "")

    def load_expression(self, text: str) -> None:
        """Used by the tape and history 'reuse' actions."""
        self._fresh = False
        self.display.set_previous("")
        self.display.set_expression(text)
        self.display.focus_entry()

    # ====================================================== live preview
    def _on_expr_change(self) -> None:
        if self._suppress:
            self._suppress = False
            return
        raw = self.display.get_expression()
        if self._fresh:
            self._fresh = False
        self._frac_mode = False
        if not raw.strip():
            self.display.set_result("0", "info")
            self.display.set_invalid(False)
            self.preview_panel.update_preview(self.engine.preview(""), "")
            return
        pv = self.engine.preview(raw)
        self.preview_panel.update_preview(pv, raw)
        if pv.ok:
            self.display.set_result(pv.text, "info")
            self.display.set_invalid(False)
        elif pv.incomplete:
            self.display.set_result("…", "info")
            self.display.set_invalid(False)
        else:
            self.display.set_result(pv.error, "error")
            self.display.set_invalid(True)

    # ====================================================== equals
    def equals(self) -> None:
        raw = self.display.get_expression().strip()
        if not raw:
            return
        try:
            res = self.engine.evaluate(raw)
        except CalcError as err:
            if err.incomplete:
                self.display.set_result("Expression is incomplete", "info")
            else:
                self.display.set_result(err.message, "error")
                self.display.set_invalid(True)
            return
        label = prettify(raw)
        if res.assigned:
            label = f"{res.assigned} = " + prettify(raw.split("=", 1)[1].strip())
        mode = "Scientific" if self.app.settings.data["sci_pad"] else "Standard"
        self.app.tape.add(label, res.text, None if res.assigned else res.value, raw=raw)
        self.app.history.add(raw, res.text, mode)
        self._fresh = True
        self._suppress = True
        self.display.set_previous(label + " =")
        self.display.set_expression(res.text)
        self._suppress = False
        self.display.set_result("", "normal")           # the answer is already in the big line
        self.display.set_invalid(False)
        self.tape_panel.refresh()
        self.history_panel.refresh()
        self.preview_panel.update_preview(self.engine.preview(res.text), res.text)
        self.app.variables_changed()

    # ====================================================== option strip
    def toggle_sci_pad(self) -> None:
        show = not self.app.settings.data["sci_pad"]
        if show:
            self.std_pad.grid_configure(column=1, columnspan=1)
            self.sci_pad.grid()
        else:
            self.sci_pad.grid_remove()
            self.std_pad.grid_configure(column=0, columnspan=2)
        self.app.settings.data["sci_pad"] = show
        self.app.settings.save()
        self._refresh_mode_label()
        self._sync_strip()
        self.display.focus_entry()

    def toggle_angle(self) -> None:
        self.engine.angle_mode = "RAD" if self.engine.angle_mode == "DEG" else "DEG"
        self.app.settings.data["angle"] = self.engine.angle_mode
        self.app.settings.save()
        self._refresh_mode_label()
        self._sync_strip()
        self._reevaluate_preview()
        self.display.focus_entry()

    def toggle_notation(self) -> None:
        self.engine.sci_notation = not self.engine.sci_notation
        self.app.settings.data["sci"] = self.engine.sci_notation
        self.app.settings.save()
        self._sync_strip()
        self._reevaluate_preview()
        self.display.focus_entry()

    def toggle_panel(self) -> None:
        show = not self.app.settings.data["panel_open"]
        if show:
            self.side.grid()
        else:
            self.side.grid_remove()
        self.app.settings.data["panel_open"] = show
        self.app.settings.save()

    def _on_tab(self) -> None:
        if self.tabs.get() == "History":
            self.history_panel.refresh()

    def _sync_strip(self) -> None:
        self.angle_btn.set_text(self.engine.angle_mode)
        self.angle_btn.set_category("equals" if self.engine.angle_mode == "RAD" else "utility")
        self.notation_btn.set_category("equals" if self.engine.sci_notation else "utility")
        self.sci_btn.set_category("equals" if self.app.settings.data["sci_pad"] else "function")

    def _refresh_mode_label(self) -> None:
        name = "Scientific" if self.app.settings.data["sci_pad"] else "Standard"
        text = f"{name} · {self.engine.angle_mode}"
        if self.engine.memory_used:
            text += f"   ·   M = {self.engine.format_value(self.engine.memory, True)}"
        self.display.set_mode(text)

    def refresh_formats(self) -> None:
        """Called when Settings change the number format."""
        self._sync_strip()
        self._reevaluate_preview()

    def _reevaluate_preview(self) -> None:
        if self._fresh:
            return
        self._on_expr_change()

    # ====================================================== fraction / decimal
    def toggle_fraction(self) -> None:
        value = self._current_value()
        if value is None:
            return
        if self._frac_mode:
            self.display.set_result(self.engine.format_value(value, True), "normal")
            self._frac_mode = False
            return
        text = sci.fraction_text(float(value))
        if text is None:
            self.display.set_result("Not a simple fraction", "info")
        else:
            self.display.set_result(text, "normal")
            self._frac_mode = True
        self.display.focus_entry()

    # ====================================================== memory
    def _current_value(self):
        raw = self.display.get_expression().strip()
        if not raw:
            return 0
        if self._fresh:
            return self.engine.last_answer
        try:
            return self.engine.value_of(raw)
        except CalcError as err:
            if not err.incomplete:
                self.display.set_result(err.message, "error")
            else:
                self.display.set_result("Finish the expression first", "info")
            return None

    def memory_clear(self) -> None:
        self.engine.memory_clear()
        self._refresh_mode_label()
        self.display.focus_entry()

    def memory_recall(self) -> None:
        if not self.engine.memory_used:
            toast(self, self.theme, "Memory is empty", error=True)
            return
        self._insert(self.engine.format_value(self.engine.memory_recall()))
        self.display.focus_entry()

    def _memory_op(self, op) -> None:
        v = self._current_value()
        if v is None:
            return
        try:
            op(v)
        except CalcError as err:
            self.display.set_result(err.message, "error")
            return
        self._refresh_mode_label()
        toast(self, self.theme, "Memory: " + self.engine.format_value(self.engine.memory, True))
        self.display.focus_entry()

    def memory_store(self) -> None:
        self._memory_op(self.engine.memory_store)

    def memory_add(self) -> None:
        self._memory_op(self.engine.memory_add)

    def memory_subtract(self) -> None:
        self._memory_op(self.engine.memory_subtract)

    # ====================================================== keyboard
    def _on_key(self, event):
        if event.state & 0x4:                     # Ctrl: leave copy/paste/select-all to the Entry
            return None
        ch = event.char
        if not ch or ch < " ":
            return None
        self.app.click_sound()
        if ch in TYPED_SYMBOLS:
            sym = TYPED_SYMBOLS[ch]
            self._insert(sym)
            self._flash(self._key_buttons.get(sym))
            return "break"
        if ch == "=":
            self._key_equals()
            return "break"
        if self._fresh and (ch.isalnum() or ch in "(."):
            self._fresh = False
            self.display.set_expression("")
            self.display.set_previous("")
        self._flash(self._key_buttons.get(ch))
        return None

    def _on_backspace_key(self, _e):
        self._flash(self._special.get("BackSpace"))
        return None

    def _key_equals(self):
        self._flash(self._special.get("Return"))
        self.equals()
        return "break"

    def _key_clear(self):
        self._flash(self._special.get("Escape"))
        self._clear()
        return "break"

    @staticmethod
    def _flash(button) -> None:
        if button is not None:
            button.flash()

    # ====================================================== misc API for the app
    def copy_result(self) -> None:
        pv = self.engine.preview(self.display.get_expression())
        text = pv.text.replace(",", "") if pv.ok else self.display.get_expression()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            toast(self, self.theme, "Result copied")
