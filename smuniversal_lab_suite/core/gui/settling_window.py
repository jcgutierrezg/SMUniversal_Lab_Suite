"""
The settling window: a step response drawn as it is read, then what it
says about the Delay.

One per tab, reused if already open. Opened by the Settling... button
beside the Delay box (`experiments/settling_check.py`), and fed from
the check's worker through `app.ui`, so everything here runs on the main
thread.

What is drawn: each reading against its time from the step; once there
are enough to fit, the fitted exponential and the band a settled
reading lies within - the 0.1 % target, or the noise when that is
wider; and, at the end, the suggested Delay as a dashed line. The
figure is on paper in both modes, as the tab's own plot is.

Closing the window while the check is running stops it, as Stop does;
the readings so far are still analysed and logged.
"""
import tkinter as tk
from tkinter import ttk

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from smuniversal_lab_suite.core.gui import theme as theme_module
from smuniversal_lab_suite.core.gui.theme import (
    set_dark_title_bar,
    theme_for,
)
from smuniversal_lab_suite.core.gui.tooltips import tip
from smuniversal_lab_suite.core.settling import describe

FIGSIZE = (5.6, 3.2)
DPI = 100


class SettlingWindow:
    """See the module docstring."""

    def __init__(self, exp, request):
        self.exp = exp
        self.request = request
        self.result = None
        self.running = True
        root = exp.app.root
        self.window = tk.Toplevel(root)
        self.window.title(f"{exp.NAME} - settling, {request.label}")
        self.window.transient(root)
        self.window.protocol("WM_DELETE_WINDOW", self.close)

        self.figure = Figure(figsize=FIGSIZE, dpi=DPI)
        self.ax = self.figure.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.figure, master=self.window)
        widget = self.canvas.get_tk_widget()
        widget.configure(background=theme_module.FIGURE_BG)
        widget.pack(fill="both", expand=True, padx=8, pady=(8, 0))

        self.status_var = tk.StringVar(
            value=f"Holding zero, then stepping to {request.level:g} "
                  f"{request.sourced_unit}...")
        ttk.Label(self.window, textvariable=self.status_var,
                  wraplength=540, justify="left",
                  padding=(10, 6)).pack(fill="x")

        buttons = ttk.Frame(self.window, padding=(10, 0, 10, 10))
        buttons.pack(fill="x")
        self.use_btn = ttk.Button(buttons, text="Use as Delay",
                                  state="disabled", command=self._use)
        self.use_btn.pack(side="left")
        tip(exp, self.use_btn,
            "Put the suggested wait in the Delay box, and in the Start "
            "delay box if that is shorter. The Start delay is never "
            "lowered: it also covers the instrument's output-on, which "
            "this check does not time.", name="Use as Delay")
        ttk.Button(buttons, text="Close",
                   command=self.close).pack(side="right")

        theme_for(self.window).on_change(self._repaint, widget=self.window)
        self._draw([], [], None)

    # ---- fed by the check ------------------------------------------------
    def update(self, times, values, result):
        """Readings so far, and the analysis of them if there are
        enough. Main thread."""
        if not self._alive():
            return
        self._draw(times, values, result)

    def finished(self, times, values, result, stopped):
        """The check is over. Main thread."""
        self.running = False
        self.result = result
        if not self._alive():
            return
        self._draw(times, values, result, final=True)
        lines = [line.split(": ", 1)[-1]
                 for line in describe(result, self.request.label,
                                      self.request.measured_unit)]
        if stopped:
            lines.insert(0, "Stopped early - analysed what was read.")
        self.status_var.set("\n".join(lines))
        usable = result is not None and result.suggested_delay_s is not None
        self.use_btn.configure(state="normal" if usable else "disabled")
        if usable:
            self.use_btn.configure(
                text=f"Use {result.suggested_delay_s:g} s as Delay")

    def failed(self, message):
        """The check could not finish. Main thread."""
        self.running = False
        if not self._alive():
            return
        self.status_var.set(message)
        self.use_btn.configure(state="disabled")

    # ---- the window --------------------------------------------------------
    def _alive(self):
        try:
            return bool(self.window.winfo_exists())
        except tk.TclError:
            return False

    def _use(self):
        if self.result is not None:
            self.exp.apply_settling(self.result)

    def close(self):
        """Close; a check still running stops, as Stop would stop it."""
        if self.running:
            self.exp.stop_pressed()
        try:
            self.window.destroy()
        except tk.TclError:
            pass                  # already gone with its parent

    def lift(self):
        self.window.deiconify()
        self.window.lift()

    def _repaint(self, theme):
        try:
            set_dark_title_bar(self.window, theme.is_dark)
        except tk.TclError:
            pass

    def _draw(self, times, values, result, final=False):
        ax = self.ax
        ax.clear()
        theme_module.style_axes(ax)
        unit = self.request.measured_unit
        ax.set_xlabel("Time from the step [s]")
        ax.set_ylabel(f"Measured [{unit}]")
        if times:
            ax.plot(times, values, "o", markersize=3, label="readings")
        if result is not None and result.final is not None \
                and not result.no_signal:
            band = result.band
            label = (f"within {result.target * 100:g} %" if not
                     result.noise_limited else "within the noise")
            ax.axhspan(result.final - band, result.final + band,
                       alpha=0.15, label=label)
            if result.tau_s is not None and times:
                t = np.linspace(0.0, max(times), 200)
                ax.plot(t, result.curve(t), "-",
                        label=f"fit, tau = {result.tau_s:.3g} s")
            delay = result.suggested_delay_s
            if final and delay is not None:
                ax.axvline(delay, linestyle="--",
                           label=f"Delay {delay:g} s")
        if ax.has_data():
            theme_module.style_legend(ax.legend(loc="best", fontsize=8))
        else:
            ax.text(0.5, 0.5, "Waiting for the first readings",
                    ha="center", va="center", transform=ax.transAxes)
        self.figure.tight_layout()
        self.canvas.draw_idle()


def show(exp, request):
    """Open the settling window for a new check, or reuse the open one."""
    existing = getattr(exp, "_settling_window", None)
    if existing is not None and existing._alive():
        existing.request = request
        existing.result = None
        existing.running = True
        existing.window.title(f"{exp.NAME} - settling, {request.label}")
        existing.use_btn.configure(state="disabled", text="Use as Delay")
        existing.status_var.set(
            f"Holding zero, then stepping to {request.level:g} "
            f"{request.sourced_unit}...")
        existing._draw([], [], None)
        existing.lift()
        return existing
    window = SettlingWindow(exp, request)
    exp._settling_window = window
    return window
