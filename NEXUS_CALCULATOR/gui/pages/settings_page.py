"""
gui/pages/settings_page.py - Settings, keyboard shortcut reference and About (Phases 2, 10)
"""
from __future__ import annotations

import sys
from tkinter import messagebox, simpledialog

import customtkinter as ctk

from gui.buttons import Button3D
from gui.pages.tools_pages import BasePage, title_block
from gui.async_helper import run_async
from gui.themes import PRESETS, lerp_color
from gui.widgets import toast
from services import security, voice
from gui.widgets import Entry, Frame, Label, Option, Segmented, Switch, TextBox, set_text, themed

VERSION = "1.0.0"

SHORTCUTS = """\
CALCULATOR
  0-9 . + - * / ( ) ^ !   type directly (* / - are shown as × ÷ −)
  Enter or =              calculate
  Backspace               delete the character before the cursor
  Delete                  delete the character after the cursor
  Esc                     clear everything
  Ctrl+C / Ctrl+V / Ctrl+X   copy / paste / cut in the expression
  Ctrl+Shift+C            copy the current result

WINDOW AND MODES
  Ctrl+1 ... Ctrl+0       Calc, Prog, Finance, Units, Currency, Graph, Solve, Vars, Matrix, Stats
  Ctrl+L                  lock the app (needs a PIN, see Security)
  Ctrl+D                  switch dark / light theme
  Ctrl+P                  show / hide the Preview-Tape-History panel
  Ctrl+Shift+S            show / hide the scientific keypad
  F11                     full screen on / off

EXPRESSION TIPS
  2pi, 3(4+1), x y        implicit multiplication works
  10 mod 3                remainder      200 + 10%   gives 220
  sin(30)                 trig uses the DEG / RAD button      ans  = last answer
  x = 50                  defines a variable (see the Vars page)
"""


class SettingsPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        t = self.theme
        s = app.settings.data
        title_block(self, t, "Settings", "Changes apply immediately and are remembered next time.")
        self.rowconfigure(1, weight=1)

        scroll = ctk.CTkScrollableFrame(self, corner_radius=0)
        scroll.grid(row=1, column=0, sticky="nsew")
        scroll.columnconfigure((0, 1), weight=1, uniform="s")
        themed(scroll, t, lambda p: scroll.configure(
            fg_color=p["bg"], scrollbar_button_color=p["border"], scrollbar_button_hover_color=p["text_muted"]))

        # ---------------- Appearance
        ap = Frame(scroll, t, "panel", 16, border=True)
        ap.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=4)
        Label(ap, t, "Appearance", 15, "bold", "text").grid(row=0, column=0, columnspan=3, sticky="w", padx=18, pady=(14, 8))
        Label(ap, t, "Theme", 12, "normal", "text_muted").grid(row=1, column=0, sticky="w", padx=18, pady=6)
        self.theme_seg = Segmented(ap, t, ["Dark", "Light"], command=self._theme_changed)
        self.theme_seg.set("Dark" if t.is_dark else "Light")
        self.theme_seg.grid(row=1, column=1, sticky="w", pady=6)
        Label(ap, t, "Accent colour", 12, "normal", "text_muted").grid(row=2, column=0, sticky="w", padx=18, pady=6)
        row = ctk.CTkFrame(ap, fg_color="transparent")
        row.grid(row=2, column=1, sticky="w")
        Button3D(row, t, "Choose…", app.choose_accent, category="function", font_size=12, font_weight="bold",
                 width=100, height=38, radius=10).grid(row=0, column=0, padx=(0, 6))
        Button3D(row, t, "Default", app.reset_accent, category="utility", font_size=12, font_weight="bold",
                 width=90, height=38, radius=10).grid(row=0, column=1)
        Label(ap, t, "Display font size", 12, "normal", "text_muted").grid(row=3, column=0, sticky="w", padx=18, pady=6)
        self.font_opt = Option(ap, t, [str(x) for x in range(26, 57, 2)], command=self._font_changed, width=100)
        self.font_opt.set(str(s["font_size"]))
        self.font_opt.grid(row=3, column=1, sticky="w")
        self.splash_sw = Switch(ap, t, "Show start-up splash screen", self._splash_changed)
        self.splash_sw.grid(row=4, column=0, columnspan=2, sticky="w", padx=18, pady=(8, 16))
        if s["splash"]:
            self.splash_sw.select()

        # ---------------- Calculation
        ca = Frame(scroll, t, "panel", 16, border=True)
        ca.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=4)
        Label(ca, t, "Calculation", 15, "bold", "text").grid(row=0, column=0, columnspan=2, sticky="w", padx=18, pady=(14, 8))
        Label(ca, t, "Significant digits", 12, "normal", "text_muted").grid(row=1, column=0, sticky="w", padx=18, pady=6)
        self.prec_opt = Option(ca, t, [str(x) for x in range(6, 16)], command=self._prec_changed, width=100)
        self.prec_opt.set(str(s["precision"]))
        self.prec_opt.grid(row=1, column=1, sticky="w")
        Label(ca, t, "Decimal places", 12, "normal", "text_muted").grid(row=2, column=0, sticky="w", padx=18, pady=6)
        self.dec_opt = Option(ca, t, ["Auto"] + [str(x) for x in range(0, 11)], command=self._dec_changed, width=100)
        self.dec_opt.set("Auto" if s["decimals"] is None else str(s["decimals"]))
        self.dec_opt.grid(row=2, column=1, sticky="w")
        Label(ca, t, "Angle unit", 12, "normal", "text_muted").grid(row=3, column=0, sticky="w", padx=18, pady=6)
        self.angle_seg = Segmented(ca, t, ["DEG", "RAD"], command=self._angle_changed)
        self.angle_seg.set(s["angle"])
        self.angle_seg.grid(row=3, column=1, sticky="w")
        self.sci_sw = Switch(ca, t, "Scientific notation for results", self._sci_changed)
        self.sci_sw.grid(row=4, column=0, columnspan=2, sticky="w", padx=18, pady=(8, 16))
        if s["sci"]:
            self.sci_sw.select()

        # ---------------- Window
        wi = Frame(scroll, t, "panel", 16, border=True)
        wi.grid(row=1, column=0, columnspan=2, sticky="ew", pady=4)
        Label(wi, t, "Window and feedback", 15, "bold", "text").grid(row=0, column=0, columnspan=6, sticky="w", padx=18, pady=(14, 8))
        self.top_sw = Switch(wi, t, "Always on top", self._top_changed)
        self.top_sw.grid(row=1, column=0, sticky="w", padx=18, pady=6)
        self.sound_sw = Switch(wi, t, "Sound feedback (Windows)", self._sound_changed)
        self.sound_sw.grid(row=1, column=1, sticky="w", padx=18, pady=6)
        if s["topmost"]:
            self.top_sw.select()
        if s["sound"]:
            self.sound_sw.select()
        Button3D(wi, t, "Full screen (F11)", app.toggle_fullscreen, category="function", font_size=12, font_weight="bold",
                 width=150, height=38, radius=10).grid(row=1, column=2, padx=10, pady=6)
        Label(wi, t, "Window size", 12, "normal", "text_muted").grid(row=2, column=0, sticky="w", padx=18, pady=(6, 16))
        sz = ctk.CTkFrame(wi, fg_color="transparent")
        sz.grid(row=2, column=1, columnspan=3, sticky="w", pady=(6, 16))
        self.w_e = Entry(sz, t, width=80)
        self.h_e = Entry(sz, t, width=80)
        self.w_e.insert(0, str(s["width"]))
        self.h_e.insert(0, str(s["height"]))
        self.w_e.grid(row=0, column=0)
        Label(sz, t, "×", 14, "normal", "text_muted").grid(row=0, column=1, padx=6)
        self.h_e.grid(row=0, column=2)
        Button3D(sz, t, "Apply", self._apply_size, category="utility", font_size=12, font_weight="bold",
                 width=80, height=38, radius=10).grid(row=0, column=3, padx=10)
        self.size_msg = Label(sz, t, "", 12, "normal", "error")
        self.size_msg.grid(row=0, column=4)

        # ---------------- Looks and layout
        lk = Frame(scroll, t, "panel", 16, border=True)
        lk.grid(row=2, column=0, sticky="nsew", padx=(0, 6), pady=4)
        Label(lk, t, "Themes and layout", 15, "bold", "text").grid(row=0, column=0, columnspan=2, sticky="w", padx=18, pady=(14, 8))
        Label(lk, t, "Colour theme", 12, "normal", "text_muted").grid(row=1, column=0, sticky="w", padx=18, pady=6)
        self.preset_opt = Option(lk, t, list(PRESETS), command=lambda v: app.set_preset(v), width=170)
        self.preset_opt.set(s["theme_preset"] if s["theme_preset"] in PRESETS else "Default")
        self.preset_opt.grid(row=1, column=1, sticky="w")
        Label(lk, t, "Layout", 12, "normal", "text_muted").grid(row=2, column=0, sticky="w", padx=18, pady=6)
        self.layout_seg = Segmented(lk, t, ["Desktop", "Compact"], command=lambda v: app.set_layout(v))
        self.layout_seg.set(s["layout"])
        self.layout_seg.grid(row=2, column=1, sticky="w")
        Label(lk, t, "Compact is a phone-style layout: narrow window, tabs in a drop-down. Dark / Light and the "
                     "accent colour above work with every theme.", 11, "normal", "text_muted", wrap=330
              ).grid(row=3, column=0, columnspan=2, sticky="w", padx=18, pady=(6, 16))

        # ---------------- Security, voice and AI
        sv = Frame(scroll, t, "panel", 16, border=True)
        sv.grid(row=2, column=1, sticky="nsew", padx=(6, 0), pady=4)
        Label(sv, t, "Security, voice and AI", 15, "bold", "text").grid(row=0, column=0, columnspan=3, sticky="w", padx=18, pady=(14, 8))
        Label(sv, t, "PIN lock", 12, "normal", "text_muted").grid(row=1, column=0, sticky="w", padx=18, pady=6)
        pr = ctk.CTkFrame(sv, fg_color="transparent")
        pr.grid(row=1, column=1, sticky="w")
        Button3D(pr, t, "Set / change", self._set_pin, category="function", font_size=12, font_weight="bold",
                 width=110, height=36, radius=10).grid(row=0, column=0, padx=(0, 6))
        Button3D(pr, t, "Remove", self._remove_pin, category="utility", font_size=12, font_weight="bold",
                 width=80, height=36, radius=10).grid(row=0, column=1)
        self.pin_state = Label(sv, t, "", 11, "normal", "text_muted")
        self.pin_state.grid(row=1, column=2, sticky="w", padx=8)
        self._sync_pin_state()
        Label(sv, t, "Voice language", 12, "normal", "text_muted").grid(row=2, column=0, sticky="w", padx=18, pady=6)
        self.vlang = Option(sv, t, ["en-IN", "en-US", "en-GB", "hi-IN"], command=self._vlang_changed, width=110)
        self.vlang.set(s["voice_lang"])
        self.vlang.grid(row=2, column=1, sticky="w")
        self.speak_sw = Switch(sv, t, "Speak answers and alarms aloud", self._speak_changed)
        self.speak_sw.grid(row=3, column=0, columnspan=3, sticky="w", padx=18, pady=6)
        if s["speak_answers"]:
            self.speak_sw.select()
        self.off_sw = Switch(sv, t, "Offline voice (no internet)", self._offline_changed)
        self.off_sw.grid(row=4, column=0, columnspan=2, sticky="w", padx=18, pady=6)
        if s["offline_voice"]:
            self.off_sw.select()
        self.dl_btn = Button3D(sv, t, "Download voice model", self._download_model, category="utility", font_size=11,
                               font_weight="bold", width=170, height=34, radius=9)
        self.dl_btn.grid(row=5, column=0, columnspan=2, sticky="w", padx=18, pady=(0, 4))
        self.off_msg = Label(sv, t, "", 11, "normal", "text_muted", wrap=360)
        self.off_msg.grid(row=6, column=0, columnspan=3, sticky="w", padx=18)
        self._sync_offline_state()
        Label(sv, t, "AI web search", 12, "normal", "text_muted").grid(row=7, column=0, sticky="w", padx=18, pady=(10, 14))
        self.web_seg = Segmented(sv, t, ["Auto", "Always", "Never"], command=self._web_changed)
        self.web_seg.set(s["web_search"])
        self.web_seg.grid(row=7, column=1, columnspan=2, sticky="w", pady=(10, 14))

        # ---------------- Shortcuts and About
        sh = Frame(scroll, t, "panel", 16, border=True)
        sh.grid(row=3, column=0, sticky="nsew", padx=(0, 6), pady=4)
        Label(sh, t, "Keyboard shortcuts", 15, "bold", "text").grid(row=0, column=0, sticky="w", padx=18, pady=(14, 6))
        box = TextBox(sh, t, height=360, mono=True, size=12)
        box.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        set_text(box, SHORTCUTS)
        sh.columnconfigure(0, weight=1)

        ab = Frame(scroll, t, "panel", 16, border=True)
        ab.grid(row=3, column=1, sticky="nsew", padx=(6, 0), pady=4)
        ab.columnconfigure(0, weight=1)
        Label(ab, t, "About NEXUS", 15, "bold", "text").grid(row=0, column=0, sticky="w", padx=18, pady=(14, 6))
        about = TextBox(ab, t, height=200, mono=False, size=13)
        about.grid(row=1, column=0, sticky="nsew", padx=14)
        py = sys.version.split()[0]
        set_text(about, f"NEXUS Advanced Smart Calculator\nVersion {VERSION}\n\n"
                        f"Python {py}  ·  CustomTkinter {ctk.__version__}\n\n"
                        "Scientific, programmer and financial calculators, unit and currency "
                        "converters, graphing and an equation solver. All user expressions are "
                        "parsed by a safe built-in parser; nothing is ever run with eval().\n\n"
                        f"Settings folder:\n{app.settings.path.parent}")
        Button3D(ab, t, "Reset all settings", self._reset, category="danger", font_size=12, font_weight="bold",
                 width=180, height=40, radius=10).grid(row=2, column=0, sticky="w", padx=14, pady=14)

    # ---------------------------------------------------------- security / voice / AI
    def _sync_pin_state(self) -> None:
        self.pin_state.configure(text="PIN is ON (Ctrl+L locks)" if self.app.settings.data["pin_hash"] else "no PIN set")

    def _ask(self, title: str, prompt: str):
        return simpledialog.askstring(title, prompt, parent=self.winfo_toplevel(), show="*")

    def _set_pin(self) -> None:
        d = self.app.settings.data
        if d["pin_hash"]:
            cur = self._ask("Change PIN", "Enter your current PIN:")
            if cur is None:
                return
            if not security.check_pin(cur, d["pin_hash"]):
                messagebox.showerror("PIN", "That is not the current PIN.", parent=self)
                return
        new = self._ask("New PIN", "Choose a PIN of 4 to 8 digits:")
        if new is None:
            return
        if not security.valid_pin(new):
            messagebox.showerror("PIN", "A PIN must be 4 to 8 digits (numbers only).", parent=self)
            return
        if self._ask("New PIN", "Type the PIN again to confirm:") != new:
            messagebox.showerror("PIN", "The two PINs did not match. Nothing was changed.", parent=self)
            return
        d["pin_hash"] = security.make_hash(new)
        self._save()
        self._sync_pin_state()
        toast(self, self.theme, "PIN saved. Press Ctrl+L or the Lock button to lock.")

    def _remove_pin(self) -> None:
        d = self.app.settings.data
        if not d["pin_hash"]:
            return
        cur = self._ask("Remove PIN", "Enter your current PIN:")
        if cur is None:
            return
        if not security.check_pin(cur, d["pin_hash"]):
            messagebox.showerror("PIN", "That is not the current PIN.", parent=self)
            return
        d["pin_hash"] = ""
        self._save()
        self._sync_pin_state()
        toast(self, self.theme, "PIN removed")

    def _vlang_changed(self, v: str) -> None:
        self.app.settings.data["voice_lang"] = v
        self._save()

    def _speak_changed(self) -> None:
        self.app.settings.data["speak_answers"] = bool(self.speak_sw.get())
        self._save()

    def _web_changed(self, v: str) -> None:
        self.app.settings.data["web_search"] = v
        self._save()

    def _offline_changed(self) -> None:
        self.app.settings.data["offline_voice"] = bool(self.off_sw.get())
        self._save()
        self._sync_offline_state()

    def _sync_offline_state(self) -> None:
        ok, why = voice.offline_status()
        self.off_msg.configure(text="Offline voice is ready." if ok else why)

    def _download_model(self) -> None:
        ok, why = voice.offline_status()
        if "pip install" in why:
            self.off_msg.configure(text=why)
            return
        self.off_msg.configure(text="Downloading (about 40 MB), please wait ...")

        def done(res, err):
            self.off_msg.configure(text=str(err) if err else "Offline voice model installed.")
            if not err:
                self._sync_offline_state()
        run_async(self, voice.download_offline_model, done)

    # ---------------------------------------------------------- handlers
    def _save(self) -> None:
        self.app.settings.save()

    def _theme_changed(self, value: str) -> None:
        if (value == "Dark") != self.theme.is_dark:
            self.app.toggle_theme()

    def sync_theme_choice(self) -> None:
        self.theme_seg.set("Dark" if self.theme.is_dark else "Light")

    def _font_changed(self, v: str) -> None:
        self.app.settings.data["font_size"] = int(v)
        self._save()
        self.app.apply_numeric_settings()

    def _splash_changed(self) -> None:
        self.app.settings.data["splash"] = bool(self.splash_sw.get())
        self._save()

    def _prec_changed(self, v: str) -> None:
        self.app.settings.data["precision"] = int(v)
        self._save()
        self.app.apply_numeric_settings()

    def _dec_changed(self, v: str) -> None:
        self.app.settings.data["decimals"] = None if v == "Auto" else int(v)
        self._save()
        self.app.apply_numeric_settings()

    def _angle_changed(self, v: str) -> None:
        self.app.settings.data["angle"] = v
        self._save()
        self.app.apply_numeric_settings()

    def _sci_changed(self) -> None:
        self.app.settings.data["sci"] = bool(self.sci_sw.get())
        self._save()
        self.app.apply_numeric_settings()

    def _top_changed(self) -> None:
        self.app.settings.data["topmost"] = bool(self.top_sw.get())
        self._save()
        self.app.apply_window_settings()

    def _sound_changed(self) -> None:
        self.app.settings.data["sound"] = bool(self.sound_sw.get())
        self._save()
        self.app.apply_window_settings()

    def _apply_size(self) -> None:
        try:
            w, h = int(self.w_e.get()), int(self.h_e.get())
            if not (900 <= w <= 4000 and 640 <= h <= 4000):
                raise ValueError
        except ValueError:
            self.size_msg.configure(text="Width 900-4000 and height 640-4000")
            return
        self.size_msg.configure(text="")
        self.app.settings.data.update(width=w, height=h)
        self._save()
        self.app.resize_window(w, h)

    def _reset(self) -> None:
        if messagebox.askyesno("Reset settings", "Restore every setting to its default?\n"
                                                 "(Your history and variables are not touched.)", parent=self):
            self.app.reset_settings()
