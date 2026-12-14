"""
gui/pages/graph_page.py - 2D graph plotting (Phase 8)

Matplotlib is embedded with FigureCanvasTkAgg. It is imported lazily when this
page is first opened, so it does not slow down application start-up.
Equations are parsed by the safe NEXUS parser (never eval).
"""
from __future__ import annotations

from tkinter import filedialog, messagebox

import customtkinter as ctk
import numpy as np

from core import graphing
from core.errors import CalcError
from gui.buttons import Button3D
from gui.pages.tools_pages import BasePage, title_block
from gui.widgets import Entry, Frame, Label, themed, toast


class GraphPage(BasePage):
    DEFAULTS = ["y = x² + 2x + 1", "y = sin(x)", "", "", "", ""]

    def __init__(self, master, app):
        super().__init__(master, app)
        t = self.theme
        # lazy heavy imports
        import matplotlib
        matplotlib.use("TkAgg")
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
        from matplotlib.figure import Figure

        title_block(self, t, "Graph plotter", "Plot up to 6 equations. Trigonometry on graphs uses radians. "
                                              "Scroll to zoom, use Pan / Zoom below, hover for coordinates.")
        self.rowconfigure(1, weight=1)
        self.columnconfigure(1, weight=1)

        # ---------------- controls
        ctl = Frame(self, t, "panel", 16, border=True)
        ctl.grid(row=1, column=0, sticky="ns", padx=(4, 8), pady=4)
        Label(ctl, t, "Equations", 12, "bold", "text_muted").grid(row=0, column=0, columnspan=2, sticky="w", padx=14, pady=(14, 4))
        self.entries = []
        for i in range(graphing.MAX_EQUATIONS):
            dot = ctk.CTkLabel(ctl, text="●", width=18, text_color=graphing.GRAPH_COLORS[i],
                               font=ctk.CTkFont(size=18))
            themed(dot, t, lambda p, d=dot: d.configure(fg_color=p["panel"]))
            dot.grid(row=i + 1, column=0, padx=(14, 2), pady=2)
            e = Entry(ctl, t, width=250, placeholder="y = …")
            e.grid(row=i + 1, column=1, padx=(0, 14), pady=2)
            e.bind("<Return>", lambda ev: self.plot())
            if self.DEFAULTS[i]:
                e.insert(0, self.DEFAULTS[i])
            self.entries.append(e)

        rng = ctk.CTkFrame(ctl, fg_color="transparent")
        rng.grid(row=8, column=0, columnspan=2, sticky="w", padx=14, pady=(10, 2))
        Label(rng, t, "x from", 12, "normal", "text_muted").grid(row=0, column=0)
        self.xmin = Entry(rng, t, width=70)
        self.xmin.insert(0, "-10")
        self.xmin.grid(row=0, column=1, padx=6)
        Label(rng, t, "to", 12, "normal", "text_muted").grid(row=0, column=2)
        self.xmax = Entry(rng, t, width=70)
        self.xmax.insert(0, "10")
        self.xmax.grid(row=0, column=3, padx=6)

        Button3D(ctl, t, "Plot", self.plot, category="equals", font_size=14, font_weight="bold",
                 width=272, height=46, radius=12).grid(row=9, column=0, columnspan=2, pady=(8, 4))
        tools = ctk.CTkFrame(ctl, fg_color="transparent")
        tools.grid(row=10, column=0, columnspan=2, pady=2)
        self._tool_buttons = {}
        for c, (text, cmd) in enumerate([("Pan", self.tool_pan), ("Zoom", self.tool_zoom),
                                         ("Reset", self.reset), ("Save", self.export_image)]):
            b = Button3D(tools, t, text, cmd, category="utility", font_size=11, font_weight="bold",
                         width=64, height=38, radius=9)
            b.grid(row=0, column=c, padx=2)
            self._tool_buttons[text] = b
        self.msg = Label(ctl, t, "", 12, "normal", "error", wrap=270)
        self.msg.grid(row=11, column=0, columnspan=2, sticky="w", padx=14, pady=(6, 2))
        self.coords = Label(ctl, t, "Hover over the graph", 12, "normal", "text_muted", wrap=270, mono=True)
        self.coords.grid(row=12, column=0, columnspan=2, sticky="w", padx=14, pady=(2, 14))

        # ---------------- plot area
        area = Frame(self, t, "panel", 16, border=True)
        area.grid(row=1, column=1, sticky="nsew", padx=(0, 4), pady=4)
        area.rowconfigure(0, weight=1)
        area.columnconfigure(0, weight=1)
        self.fig = Figure(figsize=(6, 4.5), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=area)
        self.canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        # the toolbar object provides pan / zoom / home logic; we use our own buttons instead of its UI
        self.toolbar = NavigationToolbar2Tk(self.canvas, area, pack_toolbar=False)
        self.curves = []                       # (label, xs, ys)
        self.canvas.mpl_connect("motion_notify_event", self._on_motion)
        self.canvas.mpl_connect("scroll_event", self._on_scroll)
        themed(area, t, lambda p: self._restyle(p))
        self.plot()

    # ------------------------------------------------------------ styling
    def _restyle(self, p) -> None:
        self.fig.set_facecolor(p["panel"])
        ax = self.ax
        ax.set_facecolor(p["panel_alt"])
        for spine in ax.spines.values():
            spine.set_color(p["border"])
        ax.tick_params(colors=p["text_muted"])
        ax.xaxis.label.set_color(p["text_muted"])
        ax.yaxis.label.set_color(p["text_muted"])
        ax.grid(True, color=p["border"], linewidth=0.8, alpha=0.9)
        leg = ax.get_legend()
        if leg is not None:
            leg.get_frame().set_facecolor(p["panel"])
            leg.get_frame().set_edgecolor(p["border"])
            for txt in leg.get_texts():
                txt.set_color(p["text"])
        self.canvas.get_tk_widget().configure(bg=p["panel"])
        self.canvas.draw_idle()

    # ------------------------------------------------------------ plotting
    def plot(self) -> None:
        try:
            xmin = float(self.app.engine.value_of(self.xmin.get()))
            xmax = float(self.app.engine.value_of(self.xmax.get()))
        except CalcError as err:
            self.msg.configure(text="x-range: " + err.message)
            return
        variables = {k: float(v) for k, v in self.app.engine.variables.items() if k != "x"}
        ax = self.ax
        ax.clear()
        self.curves = []
        errors = []
        for i, e in enumerate(self.entries):
            text = e.get().strip()
            if not text:
                continue
            try:
                label, node = graphing.parse_equation(text)
                graphing.uses_only_x(node, variables)
                xs, ys = graphing.sample(node, xmin, xmax, 900, variables)
            except CalcError as err:
                errors.append(f"Line {i + 1}: {err.message}")
                continue
            if np.all(np.isnan(ys)):
                errors.append(f"Line {i + 1}: no real values in this range")
                continue
            ax.plot(xs, ys, color=graphing.GRAPH_COLORS[i], linewidth=2.0, label=label)
            self.curves.append((label, xs, ys))
        ax.axhline(0, color=self.theme.palette["text_muted"], linewidth=0.8)
        ax.axvline(0, color=self.theme.palette["text_muted"], linewidth=0.8)
        ax.set_xlabel("x")
        ax.set_ylabel("y")
        ax.set_xlim(xmin, xmax)
        if self.curves:
            ax.legend(loc="upper left", fontsize=9)
        self.toolbar.update()                  # reset the pan/zoom history
        self._restyle(self.theme.palette)
        self.msg.configure(text="\n".join(errors) if errors else "")
        self._home = (ax.get_xlim(), ax.get_ylim())

    def reset(self) -> None:
        self.plot()

    def tool_pan(self) -> None:
        self.toolbar.pan()
        self._sync_tools()

    def tool_zoom(self) -> None:
        self.toolbar.zoom()
        self._sync_tools()

    def _sync_tools(self) -> None:
        mode = str(getattr(self.toolbar, "mode", "")).lower()
        self._tool_buttons["Pan"].set_category("equals" if "pan" in mode else "utility")
        self._tool_buttons["Zoom"].set_category("equals" if "zoom" in mode else "utility")

    def export_image(self) -> None:
        path = filedialog.asksaveasfilename(parent=self, title="Export graph", defaultextension=".png",
                                            initialfile="nexus_graph.png",
                                            filetypes=[("PNG image", "*.png"), ("JPEG image", "*.jpg"),
                                                       ("SVG vector", "*.svg"), ("PDF", "*.pdf")])
        if not path:
            return
        try:
            self.fig.savefig(path, dpi=160, facecolor=self.fig.get_facecolor())
        except (OSError, ValueError) as exc:
            messagebox.showerror("Export failed", str(exc), parent=self)
            return
        toast(self, self.theme, "Graph saved")

    # ------------------------------------------------------------ interaction
    def _on_motion(self, event) -> None:
        if event.inaxes is not self.ax or event.xdata is None:
            return
        lines = [f"x = {event.xdata:.4g}   y = {event.ydata:.4g}"]
        for i, (label, xs, ys) in enumerate(self.curves[:4]):
            if xs[0] <= event.xdata <= xs[-1]:
                y = np.interp(event.xdata, xs, np.nan_to_num(ys, nan=np.nan))
                if np.isfinite(y):
                    lines.append(f"curve {i + 1}: y = {y:.4g}")
        self.coords.configure(text="\n".join(lines))

    def _on_scroll(self, event) -> None:
        if event.inaxes is not self.ax or event.xdata is None:
            return
        factor = 0.8 if event.button == "up" else 1.25
        x0, x1 = self.ax.get_xlim()
        y0, y1 = self.ax.get_ylim()
        self.ax.set_xlim(event.xdata - (event.xdata - x0) * factor, event.xdata + (x1 - event.xdata) * factor)
        self.ax.set_ylim(event.ydata - (event.ydata - y0) * factor, event.ydata + (y1 - event.ydata) * factor)
        self.canvas.draw_idle()
