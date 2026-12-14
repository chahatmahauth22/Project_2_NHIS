"""gui/pages/timer_page.py - Pomodoro study timer, quick countdown and alarms.

The timers live in the main window, so they keep running (and ring) while you use other tabs.
This page only shows and controls them.
"""
from __future__ import annotations

import time

import customtkinter as ctk

from gui.buttons import Button3D
from gui.pages.tools_pages import BasePage, title_block
from gui.widgets import Entry, Frame, Label, Option, Tree, clear_tree, themed, toast
from services import reminders


def mmss(seconds: float) -> str:
    s = max(0, int(seconds + 0.999))
    return f"{s // 60:02d}:{s % 60:02d}"


class TimerPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        t = self.theme
        title_block(self, t, "Timer & Alarms", "Pomodoro study timer, quick countdown and alarms. They keep "
                                              "running and ring even when you are on another tab.")
        self.columnconfigure((0, 1), weight=1, uniform="tm")
        self.rowconfigure(1, weight=1)

        # ------------------------------------------------ Pomodoro (left)
        left = Frame(self, t, "panel", 16, border=True)
        left.grid(row=1, column=0, sticky="nsew", padx=(4, 6), pady=4)
        left.columnconfigure(0, weight=1)
        Label(left, t, "Pomodoro study timer", 15, "bold", "text").grid(row=0, column=0, sticky="w", padx=18, pady=(14, 0))
        self.phase = Label(left, t, "", 14, "bold", "accent", anchor="center")
        self.phase.grid(row=1, column=0, pady=(10, 0))
        self.time = Label(left, t, "25:00", 60, "bold", "text", anchor="center")
        self.time.grid(row=2, column=0)
        self.bar = ctk.CTkProgressBar(left, height=10)
        self.bar.grid(row=3, column=0, sticky="ew", padx=40, pady=(2, 8))
        self.bar.set(0)
        themed(self.bar, t, lambda p: self.bar.configure(fg_color=p["border"], progress_color=p["accent"]))
        self.sessions = Label(left, t, "", 12, "normal", "text_muted", anchor="center")
        self.sessions.grid(row=4, column=0)
        row = ctk.CTkFrame(left, fg_color="transparent")
        row.grid(row=5, column=0, pady=10)
        self.go = Button3D(row, t, "Start", self._toggle, category="equals", font_size=14, font_weight="bold",
                           width=120, height=46, radius=12)
        self.go.grid(row=0, column=0, padx=4)
        Button3D(row, t, "Reset", self._reset, category="utility", font_size=13, font_weight="bold",
                 width=90, height=46, radius=12).grid(row=0, column=1, padx=4)
        Button3D(row, t, "Skip", self._skip, category="utility", font_size=13, font_weight="bold",
                 width=90, height=46, radius=12).grid(row=0, column=2, padx=4)

        cfg = ctk.CTkFrame(left, fg_color="transparent")
        cfg.grid(row=6, column=0, pady=(6, 4))
        self.cfg_entries = []
        for i, (name, val) in enumerate(zip(("Focus", "Short break", "Long break", "Rounds"), app.settings.data["pomodoro"])):
            Label(cfg, t, name, 11, "normal", "text_muted", anchor="center").grid(row=0, column=i, padx=4)
            e = Entry(cfg, t, width=70, justify="center")
            e.insert(0, str(val))
            e.grid(row=1, column=i, padx=4)
            self.cfg_entries.append(e)
        Button3D(cfg, t, "Apply", self._apply_cfg, category="function", font_size=12, font_weight="bold",
                 width=70, height=34, radius=9).grid(row=1, column=4, padx=(8, 0))
        Label(left, t, "Minutes for focus, short break and long break; a long break comes after the last round.",
              11, "normal", "text_muted", wrap=420).grid(row=7, column=0, padx=18, pady=(0, 6))

        Label(left, t, "Quick countdown (minutes)", 12, "bold", "text_muted").grid(row=8, column=0, sticky="w", padx=18, pady=(8, 2))
        q = ctk.CTkFrame(left, fg_color="transparent")
        q.grid(row=9, column=0, sticky="w", padx=18, pady=(0, 14))
        self.quick = Entry(q, t, width=80, justify="center")
        self.quick.insert(0, "10")
        self.quick.grid(row=0, column=0, padx=(0, 8))
        Button3D(q, t, "Start", self._quick_start, category="function", font_size=12, font_weight="bold",
                 width=80, height=36, radius=9).grid(row=0, column=1, padx=3)
        Button3D(q, t, "Stop", self._quick_stop, category="utility", font_size=12, font_weight="bold",
                 width=80, height=36, radius=9).grid(row=0, column=2, padx=3)
        self.quick_lbl = Label(q, t, "", 18, "bold", "accent")
        self.quick_lbl.grid(row=0, column=3, padx=12)

        # ------------------------------------------------ Alarms (right)
        right = Frame(self, t, "panel", 16, border=True)
        right.grid(row=1, column=1, sticky="nsew", padx=(6, 4), pady=4)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(3, weight=1)
        Label(right, t, "Alarms", 15, "bold", "text").grid(row=0, column=0, sticky="w", padx=18, pady=(14, 6))
        add = ctk.CTkFrame(right, fg_color="transparent")
        add.grid(row=1, column=0, sticky="ew", padx=14)
        add.columnconfigure(1, weight=1)
        self.a_time = Entry(add, t, width=90, placeholder="07:30 pm", justify="center")
        self.a_time.grid(row=0, column=0, padx=(4, 6))
        self.a_label = Entry(add, t, width=10, placeholder="Label, e.g. Maths revision")
        self.a_label.grid(row=0, column=1, sticky="ew", padx=(0, 6))
        self.a_rep = Option(add, t, reminders.REPEATS, width=110)
        self.a_rep.grid(row=0, column=2, padx=(0, 6))
        Button3D(add, t, "Add", self._add_alarm, category="equals", font_size=12, font_weight="bold",
                 width=64, height=36, radius=9).grid(row=0, column=3)
        self.msg = Label(right, t, "", 12, "normal", "error")
        self.msg.grid(row=2, column=0, sticky="w", padx=18, pady=(4, 0))
        holder, self.tree = Tree(right, t, ("Time", "Label", "Repeat", "On"), (80, 200, 90, 50), height=8, selectmode="browse")
        holder.grid(row=3, column=0, sticky="nsew", padx=14, pady=6)
        btns = ctk.CTkFrame(right, fg_color="transparent")
        btns.grid(row=4, column=0, sticky="w", padx=14, pady=(0, 6))
        Button3D(btns, t, "On / Off", self._toggle_alarm, category="function", font_size=12, font_weight="bold",
                 width=90, height=36, radius=9).grid(row=0, column=0, padx=(0, 6))
        Button3D(btns, t, "Delete", self._del_alarm, category="danger", font_size=12, font_weight="bold",
                 width=90, height=36, radius=9).grid(row=0, column=1, padx=(0, 6))
        Button3D(btns, t, "Test sound", lambda: app.notify("Test", "This is how an alarm will look and sound."),
                 category="utility", font_size=12, font_weight="bold", width=110, height=36, radius=9).grid(row=0, column=2)
        Label(right, t, "Time can be 7:30 am, 19:30 or 1930. 'Once' alarms switch off after ringing. "
                        "Alarms ring only while NEXUS is open.", 11, "normal", "text_muted", wrap=440
              ).grid(row=5, column=0, sticky="w", padx=18, pady=(0, 14))
        self.refresh_alarms()
        self.refresh_view()

    # ------------------------------------------------------------ live view (called every second)
    def refresh_view(self) -> None:
        pomo = self.app.pomodoro
        total = pomo._length(pomo.phase)
        rem = pomo.remaining()
        self.time.configure(text=mmss(rem))
        self.phase.configure(text=pomo.label())
        self.bar.set(0 if total <= 0 else min(1.0, max(0.0, 1 - rem / total)))
        self.go.set_text("Pause" if pomo.running else "Start")
        self.sessions.configure(text=f"Focus sessions finished this run: {pomo.completed_focus}")
        end = self.app.quick_end
        if end:
            self.quick_lbl.configure(text=mmss(end - time.monotonic()))
        else:
            self.quick_lbl.configure(text="")

    def on_show(self) -> None:
        self.refresh_view()
        self.refresh_alarms()

    # ------------------------------------------------------------ pomodoro actions
    def _toggle(self) -> None:
        p = self.app.pomodoro
        p.pause() if p.running else p.start()
        self.refresh_view()

    def _reset(self) -> None:
        self.app.pomodoro.reset()
        self.refresh_view()

    def _skip(self) -> None:
        self.app.pomodoro.skip()
        self.refresh_view()

    def _apply_cfg(self) -> None:
        try:
            vals = [int(e.get()) for e in self.cfg_entries]
            if not all(1 <= v <= 180 for v in vals):
                raise ValueError
        except ValueError:
            toast(self, self.theme, "Use whole numbers from 1 to 180", error=True)
            return
        self.app.settings.data["pomodoro"] = vals
        self.app.settings.save()
        self.app.pomodoro.configure(reminders.PomodoroConfig(*vals))
        self.refresh_view()
        toast(self, self.theme, "Timer settings saved")

    def _quick_start(self) -> None:
        try:
            m = float(self.quick.get())
            if not 0 < m <= 600:
                raise ValueError
        except ValueError:
            toast(self, self.theme, "Enter minutes between 1 and 600", error=True)
            return
        self.app.quick_end = time.monotonic() + m * 60
        self.refresh_view()

    def _quick_stop(self) -> None:
        self.app.quick_end = None
        self.refresh_view()

    # ------------------------------------------------------------ alarm actions
    def refresh_alarms(self) -> None:
        clear_tree(self.tree)
        for i, a in enumerate(self.app.settings.data["alarms"]):
            self.tree.insert("", "end", iid=str(i), values=(a["time"], a.get("label", ""), a.get("repeat", "Once"),
                                                             "yes" if a.get("enabled", True) else "no"))

    def _add_alarm(self) -> None:
        hhmm = reminders.parse_hhmm(self.a_time.get())
        if hhmm is None:
            self.msg.configure(text="I could not read that time. Try 7:30 am or 19:30.")
            return
        alarms = self.app.settings.data["alarms"]
        if len(alarms) >= 50:
            self.msg.configure(text="You can keep up to 50 alarms.")
            return
        self.msg.configure(text="")
        alarms.append({"time": hhmm, "label": self.a_label.get().strip()[:60] or "Alarm",
                       "repeat": self.a_rep.get(), "enabled": True})
        alarms.sort(key=lambda a: a["time"])
        self.app.settings.save()
        self.refresh_alarms()
        self.a_label.delete(0, "end")

    def _selected(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def _toggle_alarm(self) -> None:
        i = self._selected()
        if i is None:
            return
        a = self.app.settings.data["alarms"][i]
        a["enabled"] = not a.get("enabled", True)
        a.pop("last", None)
        self.app.settings.save()
        self.refresh_alarms()

    def _del_alarm(self) -> None:
        i = self._selected()
        if i is None:
            return
        del self.app.settings.data["alarms"][i]
        self.app.settings.save()
        self.refresh_alarms()
