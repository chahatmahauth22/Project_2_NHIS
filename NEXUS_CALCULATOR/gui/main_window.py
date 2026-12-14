"""
gui/main_window.py  -  NEXUS main window

Owns the shared services (theme, engine, settings, database, history, tape,
currency) and the pages.  Pages are created lazily the first time they are
opened.  Pages talk to this class through a small API:

    theme, engine, settings, db, history, tape, currency
    toggle_theme, choose_accent, reset_accent, toggle_fullscreen
    apply_numeric_settings, apply_window_settings, resize_window
    reset_settings, click_sound, variables_changed
"""
from __future__ import annotations

import logging
from tkinter import colorchooser
from typing import Dict, Optional

import customtkinter as ctk

from config.settings_store import SettingsStore
from core.engine import Engine
from core.tape import Tape
from database.db_manager import Database
from database.history_manager import HistoryManager
from gui.buttons import FONT_FAMILY, Button3D
from gui.lock_screen import LockScreen
from gui.pages.calculator_page import CalculatorPage
from gui.pages.graph_page import GraphPage
from gui.pages.settings_page import SettingsPage
from gui.pages.solver_page import SolverPage
from gui.pages.ai_page import AIPage
from gui.pages.formula_page import FormulaPage
from gui.pages.more_pages import DatesPage, DigitalPage, HealthPage, MatrixPage, StatsPage
from gui.pages.timer_page import TimerPage
from gui.pages.tools_pages import (CurrencyPage, FinancialPage, ProgrammerPage,
                                   UnitsPage, VariablesPage)
from gui.themes import PRESETS, ThemeManager, is_valid_hex
from services import reminders, security
from services.currency_api import CurrencyService

log = logging.getLogger(__name__)

# (mode name, label, page class)  - Ctrl+1 ... Ctrl+0 open them in this order
MODES = [
    ("Calc", "Calc", CalculatorPage),
    ("Prog", "Prog", ProgrammerPage),
    ("Finance", "Finance", FinancialPage),
    ("Units", "Units", UnitsPage),
    ("Currency", "Currency", CurrencyPage),
    ("Graph", "Graph", GraphPage),
    ("Solve", "Solve", SolverPage),
    ("Vars", "Vars", VariablesPage),
    ("Matrix", "Matrix", MatrixPage),
    ("Stats", "Stats", StatsPage),
    ("Digital", "Digital", DigitalPage),
    ("Dates", "Dates", DatesPage),
    ("Health", "Health", HealthPage),
    ("Timer", "Timer", TimerPage),
    ("Formulas", "Formulas", FormulaPage),
    ("AI", "AI", AIPage),
    ("Settings", "Settings", SettingsPage),
]
MODE_NAMES = [m[0] for m in MODES]
PAGE_CLASSES = {m[0]: m[2] for m in MODES}
MIN_W, MIN_H = 900, 640
COMPACT_MIN = (400, 600)
COMPACT_SIZE = (480, 900)


class MainWindow(ctk.CTk):
    def __init__(self, settings_path=None, db_path=None, currency_cache=None,
                 show_splash: Optional[bool] = None):
        self.settings = SettingsStore(settings_path)
        data = self.settings.data
        ctk.set_appearance_mode(data["theme"])
        super().__init__()

        # ------------------------------------------------ shared services
        self.theme = ThemeManager(data["theme"], data["accent"], data["theme_preset"])
        self.theme.attach(self)
        self.engine = Engine()
        self.db = Database(db_path)
        self.history = HistoryManager(self.db)
        self.tape = Tape()
        self.currency = CurrencyService(currency_cache)
        self.apply_numeric_settings(refresh=False)

        self._fullscreen = False
        self._pages: Dict[str, ctk.CTkFrame] = {}
        self._mode_buttons: Dict[str, Button3D] = {}
        self._current: Optional[str] = None

        self.pomodoro = reminders.Pomodoro(reminders.PomodoroConfig(*data["pomodoro"]))
        self.quick_end = None                         # monotonic time when the quick countdown ends
        self._locked = False
        self._lock_frame = None
        self._lock_fails = 0
        self.title("NEXUS - Smart Calculator")
        compact = data["layout"] == "Compact"
        self._min_w, self._min_h = COMPACT_MIN if compact else (MIN_W, MIN_H)
        self.minsize(self._min_w, self._min_h)
        self._place_window(*(COMPACT_SIZE if compact else (data["width"], data["height"])))

        self._build_header()
        self._build_mode_bar()
        self._build_body()
        self._build_status_bar()
        self._bind_shortcuts()

        self.theme.subscribe(self._apply_theme)
        self._apply_theme()
        self._sync_theme_button()
        self.apply_window_settings()

        last = data["last_mode"] if data["last_mode"] in MODE_NAMES else "Calc"
        self.show_mode(last)

        splash = data["splash"] if show_splash is None else show_splash
        if splash:
            self._show_splash()
        self._apply_layout_widgets()
        if data["pin_hash"]:
            self.lock()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ================================================================ setup
    def _place_window(self, width: int, height: int) -> None:
        width = min(max(width, self._min_w), max(self._min_w, self.winfo_screenwidth() - 40))
        height = min(max(height, self._min_h), max(self._min_h, self.winfo_screenheight() - 80))
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height) // 2 - 20)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _build_header(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        self.header = ctk.CTkFrame(self, corner_radius=0)
        self.header.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 4))
        self.header.columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(
            self.header, text="NEXUS", anchor="w",
            font=ctk.CTkFont(family=FONT_FAMILY, size=22, weight="bold"))
        self.subtitle_label = ctk.CTkLabel(
            self.header, text="Advanced Smart Calculator", anchor="w",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11))
        self.title_label.grid(row=0, column=0, sticky="w")
        self.subtitle_label.grid(row=1, column=0, sticky="w")

        self.theme_btn = Button3D(self.header, self.theme, "", self.toggle_theme,
                                  category="utility", bg_key="bg", font_size=10,
                                  font_weight="bold", width=92, height=40, radius=10)
        self.accent_btn = Button3D(self.header, self.theme, "Accent", self.choose_accent,
                                   category="function", bg_key="bg", font_size=10,
                                   font_weight="bold", width=76, height=40, radius=10)
        # live date & time (updates every second), sits between the title and the buttons
        self.clock_label = ctk.CTkLabel(self.header, text="", anchor="e",
                                        font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"))
        self.clock_label.grid(row=0, column=1, rowspan=2, padx=(0, 18))
        self.lock_btn = Button3D(self.header, self.theme, "Lock", self.lock, category="utility", bg_key="bg",
                                 font_size=10, font_weight="bold", width=60, height=40, radius=10)
        self.theme_btn.grid(row=0, column=2, rowspan=2, padx=(0, 2))
        self.accent_btn.grid(row=0, column=3, rowspan=2, padx=2)
        self.lock_btn.grid(row=0, column=4, rowspan=2, padx=(2, 0))
        self._clock_job = None
        self._tick_clock()

    def _tick_clock(self) -> None:
        """Refresh the header clock, then schedule the next refresh for the top of the next second."""
        import time
        now = time.localtime()
        self.clock_label.configure(text=time.strftime("%I:%M:%S %p  |  %d %b %Y", now))
        try:
            self._tick_reminders()
        except Exception:
            log.exception("Reminder check failed")
        delay = 1000 - int((time.time() % 1) * 1000) + 5
        self._clock_job = self.after(delay, self._tick_clock)

    # ================================================================ alarms, timers, notifications
    def _tick_reminders(self) -> None:
        import time
        from datetime import datetime
        alarms = self.settings.data["alarms"]
        due, changed = reminders.alarms_due(alarms, datetime.now())
        for a in due:
            self.notify("Alarm  " + a["time"], a.get("label") or "Alarm")
        if changed:
            self.settings.save()
            page = self._pages.get("Timer")
            if page is not None:
                page.refresh_alarms()
        msg = self.pomodoro.tick()
        if msg:
            self.notify("Pomodoro", msg)
        if self.quick_end is not None and time.monotonic() >= self.quick_end:
            self.quick_end = None
            self.notify("Countdown finished", "Your quick countdown is over.")
        page = self._pages.get("Timer")
        if page is not None and self._current == "Timer":
            page.refresh_view()

    def notify(self, title: str, message: str) -> None:
        """Pop up a message on top of everything, beep, and (if enabled) say it aloud."""
        import threading

        def beep():
            try:
                import winsound
                for _ in range(3):
                    winsound.Beep(1000, 250)
                    winsound.Beep(1400, 250)
            except Exception:
                try:
                    self.bell()
                except Exception:
                    pass
        threading.Thread(target=beep, daemon=True).start()
        p = self.theme.palette
        try:
            win = ctk.CTkToplevel(self)
            win.title(title)
            win.attributes("-topmost", True)
            win.configure(fg_color=p["panel"])
            win.geometry(f"360x170+{max(0, self.winfo_screenwidth() - 400)}+{max(0, self.winfo_screenheight() - 260)}")
            ctk.CTkLabel(win, text=title, text_color=p["accent"], font=ctk.CTkFont(family=FONT_FAMILY, size=18, weight="bold")
                         ).pack(pady=(18, 4))
            ctk.CTkLabel(win, text=message, text_color=p["text"], wraplength=320,
                         font=ctk.CTkFont(family=FONT_FAMILY, size=14)).pack(pady=4)
            ctk.CTkButton(win, text="OK", width=90, command=win.destroy, fg_color=p["accent"],
                          text_color=p["eq_fg"]).pack(pady=12)
            win.after(60000, lambda: win.winfo_exists() and win.destroy())
            win.lift()
        except Exception:
            log.exception("Could not show notification")
        if self.settings.data["speak_answers"]:
            try:
                from gui.async_helper import run_async
                from services import voice
                if voice.output_available()[0]:
                    run_async(self, lambda: voice.speak(f"{title}. {message}"), lambda r, e: None)
            except Exception:
                pass

    def _build_mode_bar(self) -> None:
        self.mode_bar = ctk.CTkFrame(self, corner_radius=0)
        self.mode_bar.grid(row=1, column=0, sticky="ew", padx=14, pady=(2, 6))
        self.mode_bar.columnconfigure(0, weight=1)
        self.mode_buttons = ctk.CTkFrame(self.mode_bar, corner_radius=0)
        self.mode_buttons.grid(row=0, column=0, sticky="ew")
        for name, label, _cls in MODES:
            b = Button3D(self.mode_buttons, self.theme, label, lambda n=name: self.show_mode(n),
                         category="utility", bg_key="bg", font_size=12, font_weight="bold",
                         height=38, radius=10)
            self._mode_buttons[name] = b
        self._mode_cols = 0
        self.mode_buttons.bind("<Configure>", lambda e: self._reflow_modes())
        # phone-style layout: one drop-down instead of a bar of buttons
        self.mode_menu = ctk.CTkOptionMenu(self.mode_bar, values=[m[1] for m in MODES], height=40,
                                           command=lambda label: self.show_mode(
                                               next(m[0] for m in MODES if m[1] == label)),
                                           font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
                                           dropdown_font=ctk.CTkFont(family=FONT_FAMILY, size=14))

    def _reflow_modes(self) -> None:
        """Wrap the mode buttons into as many rows as the window width needs (balanced rows)."""
        w = self.mode_buttons.winfo_width()
        if w < 50:
            return
        n = len(MODES)
        rows = max(1, -(-n // max(3, w // 96)))
        cols = -(-n // rows)
        if cols == self._mode_cols:
            return
        self._mode_cols = cols
        for c in range(n + 1):
            self.mode_buttons.columnconfigure(c, weight=0, uniform="")
        for c in range(cols):
            self.mode_buttons.columnconfigure(c, weight=1, uniform="mode")
        for i, (name, _l, _c) in enumerate(MODES):
            self._mode_buttons[name].grid(row=i // cols, column=i % cols, sticky="ew", padx=2, pady=2)

    def _apply_layout_widgets(self) -> None:
        compact = self.settings.data["layout"] == "Compact"
        if compact:
            self.mode_buttons.grid_remove()
            self.mode_menu.grid(row=0, column=0, sticky="ew", pady=2)
            self.subtitle_label.grid_remove()
            self.clock_label.grid_remove()
            self.status.grid_remove()
        else:
            self.mode_menu.grid_remove()
            self.mode_buttons.grid()
            self.subtitle_label.grid()
            self.clock_label.grid()
            self.status.grid()
        page = self._pages.get("Calc")
        if page is not None:
            page.set_compact(compact)
        self._sync_mode_menu()

    def _sync_mode_menu(self) -> None:
        if self._current:
            label = next((m[1] for m in MODES if m[0] == self._current), None)
            if label:
                self.mode_menu.set(label)

    def set_layout(self, layout: str) -> None:
        """Switch between the Desktop and the Compact (phone-style) layout."""
        d = self.settings.data
        d["layout"] = layout
        compact = layout == "Compact"
        self._min_w, self._min_h = COMPACT_MIN if compact else (MIN_W, MIN_H)
        self.minsize(self._min_w, self._min_h)
        if not self._fullscreen:
            self._place_window(*(COMPACT_SIZE if compact else (d["width"], d["height"])))
        page = self._pages.get("Calc")
        if compact and page is not None and d["panel_open"]:
            page.toggle_panel()                         # the side panel does not fit a narrow window
        self._apply_layout_widgets()
        self.settings.save()

    def _build_body(self) -> None:
        self.body = ctk.CTkFrame(self, corner_radius=0)
        self.body.grid(row=2, column=0, sticky="nsew", padx=14, pady=(0, 4))
        self.body.columnconfigure(0, weight=1)
        self.body.rowconfigure(0, weight=1)

    def _build_status_bar(self) -> None:
        self.status = ctk.CTkLabel(self, text="", anchor="w", height=22,
                                   font=ctk.CTkFont(family=FONT_FAMILY, size=11))
        self.status.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 6))
        self._refresh_status()

    def _refresh_status(self) -> None:
        parts = []
        if self.db.message:
            parts.append(self.db.message)
        parts.append("Ctrl+1…0 switch mode   ·   Ctrl+L lock   ·   Ctrl+D theme   ·   Ctrl+P side panel   ·   "
                     "Ctrl+Shift+S scientific keys   ·   F11 full screen")
        self.status.configure(text="   |   ".join(parts))

    def _bind_shortcuts(self) -> None:
        for i, name in enumerate(MODE_NAMES):
            key = (i + 1) % 10                      # Ctrl+1..9, Ctrl+0 = 10th mode
            self.bind(f"<Control-Key-{key}>", lambda _e, n=name: self._shortcut(lambda: self.show_mode(n)))
        self.bind("<Control-d>", lambda _e: self._shortcut(self.toggle_theme))
        self.bind("<Control-D>", lambda _e: self._shortcut(self.toggle_theme))
        self.bind("<Control-p>", lambda _e: self._shortcut(self._toggle_panel))
        self.bind("<Control-P>", lambda _e: self._shortcut(self._toggle_panel))
        self.bind("<Control-S>", lambda _e: self._shortcut(self._toggle_sci_pad))
        self.bind("<F11>", lambda _e: self._shortcut(self.toggle_fullscreen))
        self.bind("<Control-l>", lambda _e: self._shortcut(self.lock))
        self.bind("<Control-L>", lambda _e: self._shortcut(self.lock))

    def _shortcut(self, action):
        if not self._locked:
            action()
        return "break"

    def _toggle_panel(self) -> None:
        page = self._pages.get("Calc")
        if page is not None and self._current == "Calc":
            page.toggle_panel()

    def _toggle_sci_pad(self) -> None:
        page = self._pages.get("Calc")
        if page is not None and self._current == "Calc":
            page.toggle_sci_pad()

    def _show_splash(self) -> None:
        splash = ctk.CTkFrame(self, corner_radius=0, fg_color=self.theme.palette["bg"])
        splash.place(relx=0, rely=0, relwidth=1, relheight=1)
        ctk.CTkLabel(splash, text="NEXUS", text_color=self.theme.accent,
                     font=ctk.CTkFont(family=FONT_FAMILY, size=54, weight="bold")
                     ).place(relx=0.5, rely=0.45, anchor="center")
        ctk.CTkLabel(splash, text="Advanced Smart Calculator", text_color=self.theme.palette["text_muted"],
                     font=ctk.CTkFont(family=FONT_FAMILY, size=16)
                     ).place(relx=0.5, rely=0.54, anchor="center")
        splash.lift()
        self.after(750, splash.destroy)

    # ================================================================ pages
    def show_mode(self, name: str) -> None:
        if name not in MODE_NAMES:
            return
        if self._current and self._current in self._pages:
            self._pages[self._current].grid_remove()
        page = self._pages.get(name)
        if page is None:
            try:
                page = PAGE_CLASSES[name](self.body, self)
            except Exception:                         # a broken page must not kill the app
                log.exception("Could not open page %s", name)
                page = ctk.CTkFrame(self.body, fg_color="transparent")
                ctk.CTkLabel(page, text=f"The {name} page could not be opened.\nSee the log for details.",
                             text_color=self.theme.palette["error"]).pack(expand=True)
            self._pages[name] = page
        page.grid(row=0, column=0, sticky="nsew")
        self._current = name
        self.settings.data["last_mode"] = name
        for n, b in self._mode_buttons.items():
            b.set_category("equals" if n == name else "utility")
        self._sync_mode_menu()
        hook = getattr(page, "on_show", None)
        if hook:
            try:
                hook()
            except Exception:
                log.exception("on_show failed for %s", name)
        self._refresh_status()

    def variables_changed(self) -> None:
        page = self._pages.get("Vars")
        if page is not None and hasattr(page, "on_show"):
            try:
                page.on_show()
            except Exception:
                log.exception("Could not refresh variables page")

    # =============================================================== PIN lock
    def lock(self) -> None:
        if not self.settings.data["pin_hash"]:
            self.notify("No PIN set", "Set a PIN first: Settings > Security.")
            return
        if self._locked:
            return
        self._locked = True
        hint = ("Close NEXUS, open settings.json in\n" + str(self.settings.path.parent) +
                "\nand delete the line that starts with \"pin_hash\".")
        self._lock_frame = LockScreen(
            self, self.theme,
            check_pin=lambda pin: security.check_pin(pin, self.settings.data["pin_hash"]),
            on_unlock=self._unlock, forgot_text=hint)

    def _unlock(self) -> None:
        self._locked = False
        self._lock_fails = 0
        if self._lock_frame is not None:
            self._lock_frame.destroy()
            self._lock_frame = None

    # =============================================================== theme
    def set_preset(self, name: str) -> None:
        self.theme.set_preset(name)
        self.settings.data["theme_preset"] = name
        self.settings.save()

    def toggle_theme(self) -> None:
        mode = self.theme.toggle()
        ctk.set_appearance_mode(mode)
        self.settings.data["theme"] = mode
        self._sync_theme_button()
        page = self._pages.get("Settings")
        if page is not None:
            page.sync_theme_choice()

    def _sync_theme_button(self) -> None:
        self.theme_btn.set_text("☀  Light" if self.theme.is_dark else "☾  Dark")

    def choose_accent(self) -> None:
        result = colorchooser.askcolor(color=self.theme.accent, title="Choose accent colour", parent=self)
        colour = result[1] if result else None
        if is_valid_hex(colour):
            self.theme.set_accent(colour.lower())
            self.settings.data["accent"] = colour.lower()

    def reset_accent(self) -> None:
        self.theme.set_accent(None)
        self.settings.data["accent"] = None

    def _apply_theme(self) -> None:
        p = self.theme.palette
        self.configure(fg_color=p["bg"])
        for w in (self.header, self.mode_bar, self.mode_buttons, self.body):
            w.configure(fg_color=p["bg"])
        self.mode_menu.configure(fg_color=p["panel_alt"], button_color=p["border"], button_hover_color=p["accent"],
                                 text_color=p["text"], dropdown_fg_color=p["panel_alt"],
                                 dropdown_text_color=p["text"], dropdown_hover_color=p["border"])
        self.title_label.configure(fg_color=p["bg"], text_color=p["text"])
        self.subtitle_label.configure(fg_color=p["bg"], text_color=p["text_muted"])
        self.clock_label.configure(fg_color=p["bg"], text_color=p["accent"])
        self.status.configure(fg_color=p["bg"], text_color=p["text_muted"])

    # ============================================================== settings
    def apply_numeric_settings(self, refresh: bool = True) -> None:
        d = self.settings.data
        self.engine.sig_digits = d["precision"]
        self.engine.decimals = d["decimals"]
        self.engine.angle_mode = d["angle"]
        self.engine.sci_notation = d["sci"]
        if not refresh:
            return
        page = self._pages.get("Calc")
        if page is not None:
            page.display.set_entry_max(d["font_size"])
            page.refresh_formats()
            page._refresh_mode_label()

    def apply_window_settings(self) -> None:
        d = self.settings.data
        try:
            self.attributes("-topmost", bool(d["topmost"]))
        except Exception:
            log.warning("Could not change always-on-top")
        Button3D.click_hook = self.click_sound if d["sound"] else None

    def click_sound(self) -> None:
        if not self.settings.data["sound"]:
            return
        try:
            import winsound                          # Windows only
            winsound.MessageBeep(winsound.MB_OK)
        except Exception:
            try:
                self.bell()
            except Exception:
                pass

    def resize_window(self, width: int, height: int) -> None:
        if self._fullscreen:
            return
        self._place_window(width, height)

    def reset_settings(self) -> None:
        self.settings.reset()
        d = self.settings.data
        ctk.set_appearance_mode(d["theme"])
        self.theme.set_mode(d["theme"])
        self.theme.set_accent(None)
        self.theme.set_preset("Default")
        self._sync_theme_button()
        self.set_layout("Desktop")
        self.apply_numeric_settings()
        self.apply_window_settings()
        self.resize_window(d["width"], d["height"])
        page = self._pages.pop("Settings", None)     # rebuild so every control shows the defaults
        if page is not None:
            page.destroy()
        if self._current == "Settings":
            self._current = None
            self.show_mode("Settings")
        d["last_mode"] = self._current or "Calc"
        self.settings.save()

    def toggle_fullscreen(self) -> None:
        self._fullscreen = not self._fullscreen
        self.attributes("-fullscreen", self._fullscreen)

    # ================================================================ close
    def _window_scaling(self) -> float:
        try:
            return float(self._get_window_scaling())
        except Exception:
            return 1.0

    def _on_close(self) -> None:
        try:
            d = self.settings.data
            d["theme"] = self.theme.mode
            d["accent"] = self.theme.accent_override
            if self._current:
                d["last_mode"] = self._current
            if not self._fullscreen and d["layout"] == "Desktop":
                scale = self._window_scaling()       # undo DPI scaling so the size does not grow each run
                d["width"] = max(MIN_W, int(self.winfo_width() / scale))
                d["height"] = max(MIN_H, int(self.winfo_height() / scale))
            self.settings.save()
            self.db.close()
        except Exception:
            log.exception("Error while closing")
        finally:
            Button3D.click_hook = None
            if self._clock_job is not None:
                try:
                    self.after_cancel(self._clock_job)
                except Exception:
                    pass
            self.destroy()
