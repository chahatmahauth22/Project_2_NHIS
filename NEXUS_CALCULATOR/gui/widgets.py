"""
gui/widgets.py - small themed widget helpers shared by every page.

Each factory creates a normal CustomTkinter / Tk widget and registers it with
the ThemeManager so its colours follow the light/dark mode and accent colour
(including during the animated transition) with no extra code in the pages.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Dict, List, Optional, Sequence

import customtkinter as ctk

from gui.themes import ThemeManager, contrast_text, lerp_color

FONT = "Segoe UI"
MONO = "Consolas"


def themed(widget, theme: ThemeManager, apply: Callable[[Dict[str, str]], None]) -> None:
    """Run apply(palette) now and again on every theme change; auto-unsubscribe on destroy."""
    def cb():
        try:
            apply(theme.palette)
        except tk.TclError:
            pass

    theme.subscribe(cb)
    def on_destroy(e):
        if e.widget is widget:
            theme.unsubscribe(cb)

    try:
        widget.bind("<Destroy>", on_destroy, add="+")
    except NotImplementedError:          # some CustomTkinter widgets (e.g. segmented button) refuse bind()
        tk.Misc.bind(widget, "<Destroy>", on_destroy, add="+")
    cb()


# ---------------------------------------------------------------- containers
def Frame(master, theme: ThemeManager, bg: str = "panel", radius: int = 14,
          border: bool = False, **kw) -> ctk.CTkFrame:
    f = ctk.CTkFrame(master, corner_radius=radius, border_width=1 if border else 0, **kw)
    themed(f, theme, lambda p: f.configure(fg_color=p[bg], **({"border_color": p["border"]} if border else {})))
    return f


# ---------------------------------------------------------------- text
def Label(master, theme: ThemeManager, text: str = "", size: int = 13, weight: str = "normal",
          role: str = "text", bg: str = "panel", anchor: str = "w", wrap: int = 0,
          mono: bool = False, **kw) -> ctk.CTkLabel:
    lab = ctk.CTkLabel(master, text=text, anchor=anchor, wraplength=wrap,
                       font=ctk.CTkFont(family=MONO if mono else FONT, size=size, weight=weight), **kw)
    themed(lab, theme, lambda p: lab.configure(text_color=p[role], fg_color=p[bg]))
    return lab


def Entry(master, theme: ThemeManager, width: int = 160, placeholder: str = "",
          textvariable=None, bg: str = "panel_alt", justify: str = "left", **kw) -> ctk.CTkEntry:
    e = ctk.CTkEntry(master, width=width, height=34, corner_radius=8, border_width=1,
                     placeholder_text=placeholder, textvariable=textvariable, justify=justify,
                     font=ctk.CTkFont(family=FONT, size=13), **kw)
    themed(e, theme, lambda p: e.configure(fg_color=p[bg], border_color=p["border"], text_color=p["text"],
                                           placeholder_text_color=p["text_muted"]))
    return e


def Option(master, theme: ThemeManager, values: Sequence[str], command: Optional[Callable] = None,
           width: int = 160, variable=None) -> ctk.CTkOptionMenu:
    o = ctk.CTkOptionMenu(master, values=list(values), command=command, width=width, height=34,
                          corner_radius=8, variable=variable, dynamic_resizing=False,
                          font=ctk.CTkFont(family=FONT, size=13),
                          dropdown_font=ctk.CTkFont(family=FONT, size=13))
    themed(o, theme, lambda p: o.configure(
        fg_color=p["panel_alt"], button_color=p["border"], button_hover_color=p["accent"],
        text_color=p["text"], dropdown_fg_color=p["panel_alt"], dropdown_text_color=p["text"],
        dropdown_hover_color=p["border"]))
    return o


def Segmented(master, theme: ThemeManager, values: Sequence[str], command: Optional[Callable] = None,
              width: int = 0) -> ctk.CTkSegmentedButton:
    s = ctk.CTkSegmentedButton(master, values=list(values), command=command,
                               font=ctk.CTkFont(family=FONT, size=12, weight="bold"))
    themed(s, theme, lambda p: s.configure(
        fg_color=p["panel_alt"], selected_color=lerp_color(p["panel_alt"], p["accent"], 0.5),
        selected_hover_color=lerp_color(p["panel_alt"], p["accent"], 0.6),
        unselected_color=p["panel_alt"], unselected_hover_color=p["border"],
        text_color=p["text"]))
    return s


def Switch(master, theme: ThemeManager, text: str, command: Optional[Callable] = None) -> ctk.CTkSwitch:
    s = ctk.CTkSwitch(master, text=text, command=command, font=ctk.CTkFont(family=FONT, size=13))
    themed(s, theme, lambda p: s.configure(progress_color=p["accent"], button_color=p["text"],
                                           button_hover_color=p["text"], fg_color=p["border"],
                                           text_color=p["text"]))
    return s


def TextBox(master, theme: ThemeManager, height: int = 200, mono: bool = True,
            bg: str = "panel_alt", size: int = 13, wrap: str = "word") -> ctk.CTkTextbox:
    t = ctk.CTkTextbox(master, height=height, corner_radius=10, border_width=1, wrap=wrap,
                       font=ctk.CTkFont(family=MONO if mono else FONT, size=size))
    themed(t, theme, lambda p: t.configure(fg_color=p[bg], text_color=p["text"], border_color=p["border"],
                                           scrollbar_button_color=p["border"],
                                           scrollbar_button_hover_color=p["text_muted"]))
    return t


def set_text(box: ctk.CTkTextbox, text: str) -> None:
    box.configure(state="normal")
    box.delete("1.0", "end")
    box.insert("1.0", text)
    box.configure(state="disabled")


# ---------------------------------------------------------------- tree (table)
_tree_style_ready = False


def _ensure_tree_style() -> ttk.Style:
    global _tree_style_ready
    style = ttk.Style()
    if not _tree_style_ready:
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        _tree_style_ready = True
    return style


def Tree(master, theme: ThemeManager, columns: Sequence[str], widths: Sequence[int],
         height: int = 8, selectmode: str = "extended"):
    """A ttk.Treeview with a scrollbar, coloured by the current theme. Returns (frame, tree)."""
    style = _ensure_tree_style()
    holder = tk.Frame(master, bd=0, highlightthickness=0)
    name = f"Nexus{id(holder)}.Treeview"
    tree = ttk.Treeview(holder, columns=list(columns), show="headings", height=height,
                        selectmode=selectmode, style=name)
    for col, w in zip(columns, widths):
        tree.heading(col, text=col)
        tree.column(col, width=w, minwidth=36, anchor="w", stretch=True)
    sb = ttk.Scrollbar(holder, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    tree.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    tree.configure(takefocus=0)

    def apply(p):
        holder.configure(bg=p["panel"])
        style.configure(name, background=p["panel_alt"], fieldbackground=p["panel_alt"],
                        foreground=p["text"], rowheight=28, borderwidth=0, font=(FONT, 11),
                        bordercolor=p["panel_alt"], lightcolor=p["panel_alt"], darkcolor=p["panel_alt"])
        style.configure(f"{name}.Heading", background=p["panel"], foreground=p["text_muted"],
                        font=(FONT, 10, "bold"), relief="flat", borderwidth=0)
        style.map(name, background=[("selected", p["accent"])],
                  foreground=[("selected", contrast_text(p["accent"]))])
        style.map(f"{name}.Heading", background=[("active", p["panel"])])
        style.configure("Vertical.TScrollbar", background=p["border"], troughcolor=p["panel_alt"],
                        bordercolor=p["panel_alt"], arrowcolor=p["text_muted"],
                        lightcolor=p["border"], darkcolor=p["border"], gripcount=0)
        style.map("Vertical.TScrollbar", background=[("active", p["text_muted"])])

    themed(holder, theme, apply)
    return holder, tree


def clear_tree(tree: ttk.Treeview) -> None:
    tree.delete(*tree.get_children())


def toast(master, theme: ThemeManager, message: str, ms: int = 1800, error: bool = False) -> None:
    """Small transient message in the corner of the window."""
    top = master.winfo_toplevel()
    lab = tk.Label(top, text=message, font=(FONT, 11, "bold"), padx=14, pady=8, bd=0)
    p = theme.palette
    lab.configure(bg=p["error"] if error else p["accent"],
                  fg=contrast_text(p["error"] if error else p["accent"]))
    lab.place(relx=0.5, rely=0.96, anchor="s")
    lab.after(ms, lab.destroy)


class Tooltip:
    """Small hover hint for any widget (used to explain the option-strip buttons)."""

    def __init__(self, widget, text: str, theme: ThemeManager, delay: int = 450):
        self.widget, self.text, self.theme, self.delay = widget, text, theme, delay
        self._tip = None
        self._job = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress-1>", self._hide, add="+")

    def _schedule(self, _e=None) -> None:
        self._cancel()
        self._job = self.widget.after(self.delay, self._show)

    def _cancel(self) -> None:
        if self._job is not None:
            try:
                self.widget.after_cancel(self._job)
            except Exception:
                pass
            self._job = None

    def _show(self) -> None:
        self._job = None
        if self._tip is not None:
            return
        p = self.theme.palette
        x = self.widget.winfo_rootx() + 4
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        tip = tk.Toplevel(self.widget)
        tip.wm_overrideredirect(True)
        tip.wm_geometry(f"+{x}+{y}")
        tk.Label(tip, text=self.text, justify="left", bg=p["panel_alt"], fg=p["text"], bd=1,
                 relief="solid", font=(FONT, 10), padx=8, pady=5, wraplength=260).pack()
        self._tip = tip

    def _hide(self, _e=None) -> None:
        self._cancel()
        if self._tip is not None:
            try:
                self._tip.destroy()
            except Exception:
                pass
            self._tip = None
