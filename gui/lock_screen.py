"""
gui/lock_screen.py  -  NEXUS lock screen

A calculator-themed PIN screen that works in both light and dark mode:

* a big accent-coloured circle with a soft halo behind the card, faint
  calculator symbols (+ - x / = %) floating around it,
* a calculator "body" card: LCD-style PIN display on top, a real calculator
  keypad below (7 8 9 / 4 5 6 / 1 2 3 / 0 and a tall "=" key to unlock),
* works with the mouse AND the keyboard (digits, Backspace, Esc, Enter),
* wrong PIN -> the card shakes; 3 wrong tries in a row -> a short countdown.

The screen never sees the PIN hash: the caller passes `check_pin(pin) -> bool`.
"""
from __future__ import annotations

import tkinter as tk
from typing import Callable

import customtkinter as ctk

from gui.buttons import FONT_FAMILY, Button3D
from gui.themes import ThemeManager, lerp_color

MAX_PIN = 8
MIN_SLOTS = 4
KEY_W, KEY_H = 66, 56            # one keypad cell (Button3D includes its own margin)
SYMBOLS = (                       # (relx, rely, text, size)
    (0.10, 0.14, "+", 40), (0.90, 0.12, "÷", 44), (0.06, 0.52, "=", 36),
    (0.94, 0.50, "×", 40), (0.12, 0.88, "%", 36), (0.88, 0.90, "−", 44),
    (0.28, 0.06, "7", 26), (0.74, 0.93, "3", 26), (0.72, 0.05, "9", 26),
    (0.25, 0.94, "5", 26),
)


def _round_rect(cv: tk.Canvas, x1, y1, x2, y2, r, **kw):
    """Rounded rectangle as a smooth polygon."""
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, **kw)


class LockScreen(ctk.CTkFrame):
    def __init__(self, master, theme: ThemeManager, check_pin: Callable[[str], bool],
                 on_unlock: Callable[[], None], forgot_text: str = ""):
        p = theme.palette
        super().__init__(master, corner_radius=0, fg_color=p["bg"])
        self._theme = theme
        self._check = check_pin
        self._on_unlock = on_unlock
        self._forgot_text = forgot_text
        self._pin = ""
        self._fails = 0
        self._waiting = False
        self._wait_left = 0
        self._busy = False                      # true while the shake / success animation runs
        self._cursor_on = True
        self._jobs: list = []
        self._dark = theme.is_dark

        # ---- backdrop -------------------------------------------------
        self.bg = tk.Canvas(self, bg=p["bg"], highlightthickness=0, bd=0, takefocus=1)
        self.bg.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.bg.bind("<Configure>", lambda _e: self._draw_backdrop())
        self.bg.bind("<Button-1>", lambda _e: self._grab_focus())
        self.bind("<Button-1>", lambda _e: self._grab_focus(), add="+")
        self.bg.bind("<Key>", self._on_key)

        # ---- card -----------------------------------------------------
        edge = lerp_color(p["border"], p["accent"], 0.65) if self._dark else p["border"]
        self.card = ctk.CTkFrame(self, corner_radius=30, fg_color=p["panel"],
                                 border_width=2 if self._dark else 1, border_color=edge)
        self.card.place(relx=0.5, rely=0.5, anchor="center")
        self._build_card(p)
        self.card.bind("<Configure>", lambda _e: self._draw_backdrop())

        self.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.lift()
        self._grab_focus(force=True)
        self._after(150, lambda: self._grab_focus(force=True))
        self._after(500, lambda: self._grab_focus(force=True))
        self._watch_focus()
        self._blink()

    # ================================================================== build
    def _build_card(self, p) -> None:
        font = lambda size, weight="normal": ctk.CTkFont(family=FONT_FAMILY, size=size, weight=weight)
        card = self.card

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(pady=(22, 0))
        ctk.CTkLabel(head, text="NEXUS", text_color=p["accent"], font=font(30, "bold")).pack()
        ctk.CTkLabel(head, text="Locked  ·  enter your PIN", text_color=p["text_muted"],
                     font=font(12)).pack(pady=(0, 2))

        # LCD style display
        self.lcd_w, self.lcd_h = KEY_W * 4 - 6, 86
        self.lcd = tk.Canvas(card, width=self.lcd_w, height=self.lcd_h, bg=p["panel"],
                             highlightthickness=0, bd=0, takefocus=0)
        self.lcd.pack(padx=22, pady=(12, 0))

        self.msg = ctk.CTkLabel(card, text="", text_color=p["error"], font=font(12), height=22,
                                wraplength=KEY_W * 4 - 20)
        self.msg.pack(pady=(4, 2))

        # keypad (4 columns like a real calculator; "=" is tall, "0" is wide)
        pad = ctk.CTkFrame(card, fg_color="transparent")
        pad.pack(padx=18)

        def key(text, cmd, cat="number", w=KEY_W, h=KEY_H, size=18, weight="normal"):
            return Button3D(pad, self._theme, text, cmd, category=cat, bg_key="panel",
                            font_size=size, font_weight=weight, width=w, height=h, radius=15)

        digits = [("7", 0, 0), ("8", 0, 1), ("9", 0, 2),
                  ("4", 1, 0), ("5", 1, 1), ("6", 1, 2),
                  ("1", 2, 0), ("2", 2, 1), ("3", 2, 2)]
        self._keys = []
        for d, r, c in digits:
            b = key(d, lambda d=d: self._add(d), weight="bold")
            b.grid(row=r, column=c)
            self._keys.append(b)
        key("DEL", self._backspace, "operator", size=13, weight="bold").grid(row=0, column=3)
        key("CE", self._clear, "danger", size=13, weight="bold").grid(row=1, column=3)
        key("0", lambda: self._add("0"), weight="bold", w=KEY_W * 3).grid(row=3, column=0, columnspan=3)
        key("=", self._submit, "equals", h=KEY_H * 2, size=24, weight="bold").grid(row=2, column=3, rowspan=2)

        # footer
        foot = ctk.CTkFrame(card, fg_color="transparent")
        foot.pack(pady=(6, 16))
        ctk.CTkLabel(foot, text="Press  =  or Enter to unlock", text_color=p["text_muted"],
                     font=font(11)).pack()
        self._forgot_lbl = ctk.CTkLabel(foot, text="Forgot PIN?", text_color=p["accent"], font=font(11),
                                        cursor="hand2")
        self._forgot_lbl.pack(pady=(2, 0))
        self._forgot_lbl.bind("<Button-1>", lambda _e: self._toggle_forgot())
        self._forgot_box = ctk.CTkLabel(foot, text=self._forgot_text, text_color=p["text_muted"],
                                        font=font(10), wraplength=KEY_W * 4 - 30, justify="center")
        self._forgot_shown = False

        self._draw_lcd()

    # ================================================================ drawing
    def _disc_color(self) -> str:
        p = self._theme.palette
        return lerp_color(p["bg"], p["accent"], 0.24 if self._dark else 0.80)

    def _draw_backdrop(self) -> None:
        cv, p = self.bg, self._theme.palette
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 10 or h < 10:
            return
        cv.delete("all")
        cx, cy = w / 2, h / 2
        disc = self._disc_color()
        # the disc is always big enough to sit behind the card's rounded corners
        cw, ch = self.card.winfo_reqwidth(), self.card.winfo_reqheight()
        r = max(min(w, h) * 0.40, (cw * cw + ch * ch) ** 0.5 / 2 + 6)
        # soft halo: many thin rings fading from the disc colour into the background
        steps = 22
        for i in range(steps, 0, -1):
            rr = r + i * 5
            col = lerp_color(p["bg"], disc, (1 - i / (steps + 1)) * 0.45)
            cv.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, fill=col, outline="")
        cv.create_oval(cx - r, cy - r, cx + r, cy + r, fill=disc, outline="")
        # faint floating calculator symbols
        sym = lerp_color(p["bg"], p["accent"], 0.20 if self._dark else 0.16)
        for rx, ry, txt, size in SYMBOLS:
            cv.create_text(w * rx, h * ry, text=txt, fill=sym, font=(FONT_FAMILY, size, "bold"))
        self.card.configure(bg_color=disc)          # rounded corners blend into the disc

    def _draw_lcd(self, state: str = "idle") -> None:
        cv, p = self.lcd, self._theme.palette
        cv.configure(bg=p["panel"])
        cv.delete("all")
        w, h = self.lcd_w, self.lcd_h
        if self._dark:
            fill = lerp_color(p["panel_alt"], p["accent"], 0.10)
            outline = lerp_color(p["border"], p["accent"], 0.55)
            ink = p["accent"]
            faint = lerp_color(fill, p["accent"], 0.28)
        else:
            fill = lerp_color("#FFFFFF", p["accent"], 0.10)
            outline = lerp_color(p["border"], p["accent"], 0.30)
            ink = p["text"]
            faint = lerp_color(fill, p["accent"], 0.28)
        if state == "ok":
            ink, outline = p["success"], p["success"]
        elif state == "bad":
            ink, outline = p["error"], p["error"]
        _round_rect(cv, 2, 2, w - 2, h - 2, 18, fill=fill, outline=outline, width=2)

        # tiny caption + padlock (drawn from shapes so no emoji font is needed)
        cv.create_text(16, 16, text="PIN", anchor="w", fill=p["text_muted"], font=(FONT_FAMILY, 9, "bold"))
        lx, ly = w - 24, 12
        cv.create_arc(lx + 2, ly - 3, lx + 12, ly + 7, start=0, extent=180, style="arc",
                      outline=p["text_muted"], width=2)
        cv.create_rectangle(lx, ly + 3, lx + 14, ly + 14, fill=p["text_muted"], outline="")

        # PIN slots (filled = typed digit)
        n = len(self._pin)
        slots = max(MIN_SLOTS, n)
        gap, rad = 30, 7
        x0 = w / 2 - (slots - 1) * gap / 2
        y = h / 2 + 12
        for i in range(slots):
            x = x0 + i * gap
            if i < n:
                cv.create_oval(x - rad, y - rad, x + rad, y + rad, fill=ink, outline="")
            else:
                cv.create_oval(x - 4, y - 4, x + 4, y + 4, fill=faint, outline="")
        if n < MAX_PIN and self._cursor_on and state == "idle":
            x = x0 + n * gap
            cv.create_line(x, y - 14, x, y + 14, fill=ink, width=2)

    # ============================================================ interaction
    def _on_key(self, e) -> str:
        if e.keysym == "BackSpace":
            self._backspace()
        elif e.keysym in ("Return", "KP_Enter"):
            self._submit()
        elif e.keysym == "Escape":
            self._clear()
        elif e.char and e.char.isdigit() and e.char.isascii():
            self._add(e.char)
        return "break"                      # keep the calculator underneath from ever seeing these keys

    def _add(self, d: str) -> None:
        self._grab_focus()
        if self._busy or self._waiting or len(self._pin) >= MAX_PIN:
            return
        self._pin += d
        self.msg.configure(text="")
        self._draw_lcd()

    def _backspace(self) -> None:
        if self._busy or self._waiting:
            return
        self._pin = self._pin[:-1]
        self.msg.configure(text="")
        self._draw_lcd()

    def _clear(self) -> None:
        if self._busy or self._waiting:
            return
        self._pin = ""
        self.msg.configure(text="")
        self._draw_lcd()

    def _submit(self) -> None:
        if self._busy or self._waiting:
            return
        if not self._pin:
            self.msg.configure(text="Enter your PIN first.")
            return
        if self._check(self._pin):
            self._busy = True
            self._draw_lcd("ok")
            self._after(180, self._finish)
            return
        self._fails += 1
        self._pin = ""
        self._busy = True
        self._draw_lcd("bad")
        if self._fails % 3 == 0:
            self._wait_left = min(60, 5 * self._fails // 3 * 2)
            self._waiting = True
            self.msg.configure(text=f"Too many wrong tries. Wait {self._wait_left} seconds.")
            self._after(1000, self._tick_wait)
        else:
            self.msg.configure(text="Wrong PIN. Try again.")
        self._shake([-12, 12, -9, 9, -5, 5, 0])

    def _finish(self) -> None:
        self._on_unlock()

    def _shake(self, offsets) -> None:
        if not offsets:
            self._busy = False
            self._draw_lcd()
            return
        self.card.place_configure(x=offsets[0])
        self._after(32, lambda: self._shake(offsets[1:]))

    def _tick_wait(self) -> None:
        self._wait_left -= 1
        if self._wait_left <= 0:
            self._waiting = False
            self.msg.configure(text="")
            return
        self.msg.configure(text=f"Too many wrong tries. Wait {self._wait_left} seconds.")
        self._after(1000, self._tick_wait)

    def _toggle_forgot(self) -> None:
        self._forgot_shown = not self._forgot_shown
        if self._forgot_shown:
            self._forgot_box.pack(pady=(4, 0))
        else:
            self._forgot_box.pack_forget()

    def _grab_focus(self, force: bool = False) -> None:
        """Keep the keyboard focus on the lock screen so typed digits never reach the calculator below."""
        try:
            self.bg.focus_force() if force else self.bg.focus_set()
        except tk.TclError:
            pass

    def _watch_focus(self) -> None:
        # something else (splash screen, a page, a click) may take the focus: win it back.
        # focus_get() is None when the whole app is in the background; leave that alone.
        try:
            cur = self.focus_get()
        except (KeyError, tk.TclError):
            cur = None
        if cur is not None and cur is not self.bg:
            self._grab_focus()
        self._after(120, self._watch_focus)

    def _blink(self) -> None:
        self._cursor_on = not self._cursor_on
        if not self._busy:
            self._draw_lcd()
        self._after(530, self._blink)

    def _after(self, ms: int, fn) -> None:
        try:
            self._jobs.append(self.after(ms, fn))
        except tk.TclError:
            pass

    def destroy(self) -> None:
        for j in self._jobs:
            try:
                self.after_cancel(j)
            except Exception:
                pass
        self._jobs.clear()
        super().destroy()
