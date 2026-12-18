"""
Embedded matplotlib plot, shared by any experiment that produces curves.

Why this is smaller than the original
-------------------------------------
The IV scripts gave the plot a 600x600 canvas and put it on the left,
where it was the biggest thing in the window. That worked because those
windows had nothing else in them - no results table, no temperature
stage, no console.

Here the plot shares the window with a results table and the other
panels, and the window has a height budget (see tests/test_layout.py).
A 600 px figure plus an eight-row table does not fit inside it.
So the figure is about half the original height, and the difference is
made up two ways: the navigation toolbar's zoom still works, and the
figure is redrawn on resize, so dragging the window bigger genuinely
gives the plot more room rather than stretching a fixed bitmap.

Threading
---------
Everything here touches Tk widgets, so it must run on the main thread.
Measurement code calls it through app.ui(), never directly.

Note the deliberate absence of pyplot. pyplot owns a global figure
registry and its own event loop integration; inside an existing Tk
application that is a second thing trying to be in charge. Constructing
Figure directly and handing it to FigureCanvasTkAgg leaves Tk in charge,
which is what you want. The original scripts got this right too.

The sweep in progress
---------------------
A run's readings are provisional until it commits, so the stored runs
cannot show a sweep while it is being taken. `LiveFeed` carries the
points so far from the worker to the plot, and `draw_datasets` draws
them over the stored runs as `exp.live_curves`. They are a view of the
run in flight and nothing else: they go when the run ends, committed or
not, and the stored runs are drawn as before.

Why it matters: a sweep that bends because the Delay is too short for
the sample, or that runs into compliance, shows it within a few points,
and the operator can press Stop instead of waiting for the end.
"""
import threading
import time
import tkinter as tk
from tkinter import ttk

import matplotlib

from smuniversal_lab_suite.core.gui.tooltips import HELP, tip

matplotlib.use("Agg")            # no separate GUI backend; Tk hosts the canvas

from matplotlib.backends.backend_tkagg import (
    FigureCanvasTkAgg,
    NavigationToolbar2Tk,
)
from matplotlib.figure import Figure

from smuniversal_lab_suite.core.gui import theme as theme_module
from smuniversal_lab_suite.core.gui.theme import theme_for

# Roughly half the original 6x6 inches. Tuned against the layout budget:
# raising this is the fastest way to fail tests/test_layout.py.
DEFAULT_FIGSIZE = (4.5, 2.8)
DEFAULT_DPI = 100

#: The shortest gap between two redraws of a sweep in progress. Points
#: can arrive faster than a figure can be drawn - a short Delay at a
#: low NPLC lands several a second - and every redraw queued on the
#: main thread is one the window must finish before it answers a
#: click, Stop included. Four a second reads as continuous.
LIVE_INTERVAL_S = 0.25

#: Appended to a curve's legend entry while it is still being taken.
LIVE_SUFFIX = " (running)"


def build_plot_panel(exp, parent, figsize=DEFAULT_FIGSIZE, dpi=DEFAULT_DPI,
                     container=None, title="IV Measurement"):
    """Build the plot into exp.col_right, or into `container` when an
    experiment lays it out beside another panel.

    Sets exp.plot_fig, exp.plot_ax, exp.plot_canvas, exp.plot_toolbar,
    exp.plot_title_var and exp.plot_overlap_var.
    """
    frame = ttk.LabelFrame(container or exp.col_right, padding=6)
    frame.pack(side="left" if container else "top", fill="both",
               expand=True, pady=(8, 0))

    # --- the panel's heading carries the title and overlap controls,
    # rather than a row of their own above the figure. That row was
    # height the window's budget does not have - see
    # tests/test_layout.py - and the heading line had room to spare.
    # A heading widget must be a child of its labelframe.
    controls = ttk.Frame(frame)
    ttk.Label(controls, text="Plot", style="PanelTitle.TLabel").pack(
        side="left", padx=(0, 12))
    frame.configure(labelwidget=controls)

    ttk.Label(controls, text="Title:").pack(side="left", padx=(0, 4))
    exp.plot_title_var = tk.StringVar(value=title)
    title_entry = ttk.Entry(controls, textvariable=exp.plot_title_var,
                            width=16)
    title_entry.pack(side="left", padx=(0, 10))
    tip(exp, title_entry,
        "The heading drawn over the plot, and on the image when the "
        "figure is saved from the toolbar. Press Redraw to apply it.",
        name="Plot title")

    # The originals had two buttons, "New Graph" and "Overlap Graph",
    # which differed only in whether previous runs stayed on the axes.
    # That is one boolean, so it is one checkbox here - and unlike the
    # buttons it shows the current state instead of only setting it.
    exp.plot_overlap_var = tk.BooleanVar(value=True)
    overlap = ttk.Checkbutton(controls, text="Overlap runs",
                              variable=exp.plot_overlap_var,
                              command=exp.refresh_plot)
    overlap.pack(side="left")
    tip(exp, overlap,
        "Ticked: the runs you have ticked in the table share the axes "
        "with the newest run. Unticked: only the newest run is drawn - "
        "during a run, the one being taken.")
    redraw_btn = ttk.Button(controls, text="Redraw", width=8,
                            command=exp.refresh_plot)
    redraw_btn.pack(side="left", padx=(10, 0))
    tip(exp, redraw_btn,
        "Draw the plot again from the table - after changing the title, "
        "or to reset a zoom.")

    # --- the figure itself ---
    exp.plot_fig = Figure(figsize=figsize, dpi=dpi)
    exp.plot_ax = exp.plot_fig.add_subplot(111)

    exp.plot_canvas = FigureCanvasTkAgg(exp.plot_fig, master=frame)
    widget = exp.plot_canvas.get_tk_widget()
    widget.pack(fill="both", expand=True)

    # NavigationToolbar2Tk insists on packing itself into its master
    # unless told otherwise, which would fight the layout above. Giving
    # it a frame of its own and pack_toolbar=False keeps that contained.
    toolbar_frame = ttk.Frame(frame)
    toolbar_frame.pack(fill="x")
    exp.plot_toolbar = NavigationToolbar2Tk(exp.plot_canvas, toolbar_frame,
                                            pack_toolbar=False)
    exp.plot_toolbar.update()
    exp.plot_toolbar.pack(side="left", fill="x")
    tip(exp, frame,
        "The newest run and any runs ticked in the table above, with "
        "a run in progress drawn as it goes. The toolbar zooms and "
        "pans, and saves the "
        "figure as an image - the data itself is saved from the table.")

    # The figure itself is on paper in both modes, so a switch leaves
    # it alone; only the toolbar under it, which is window chrome,
    # follows the theme.
    widget.configure(background=theme_module.FIGURE_BG)
    tip(exp, widget, HELP["plot_canvas"], name="Plot")
    theme_for(frame).on_change(
        lambda theme: theme_module.style_toolbar(exp.plot_toolbar,
                                                 theme.palette),
        widget=widget)

    # Drawn once now, so a new window shows titled, labelled axes saying
    # "No runs yet" rather than a bare unit square until the first run.
    draw_datasets(exp, [])
    return frame


def draw_datasets(exp, datasets, xlabel="Voltage [V]", ylabel="Current [A]",
                  show_fit=False, fit_each=False):
    """Redraw the axes from scratch.

    `datasets` is a list of dicts with keys:
        label       legend entry
        x, y        sequences of equal length
        fit         optional (slope, intercept, r_squared)
        resistance  optional float, in ohms

    `resistance` is carried separately from `fit` rather than derived
    from the slope here, because which one it is depends on the sweep
    mode: sourcing volts and measuring amps makes it 1/slope, sourcing
    amps and measuring volts makes it the slope. The experiment knows
    which; this function shouldn't have to.

    The fit line is drawn only when one curve is on the axes, unless
    `fit_each` asks for one per curve, in that curve's colour. Van der
    Pauw and Hall ask: each of their curves is a sweep through zero
    current, and the line through it is what reads as the resistance.

    Redrawing everything rather than appending is deliberate. An IV run
    is a handful of curves at a few hundred points each, so a full redraw
    is imperceptible, and it means the plot is a pure function of the
    stored data - there is no way for the axes and the results table to
    drift out of step.
    """
    ax = exp.plot_ax
    ax.clear()
    theme_module.style_figure(exp.plot_fig)
    theme_module.style_axes(ax)

    # The run in flight, if there is one. With Overlap runs unticked
    # only the newest curve is drawn, and the newest is the one being
    # taken, so the stored runs step aside until it ends.
    live = _visible_live(exp)
    if live and not _overlapping(exp):
        datasets = []
    exp._live_lines = []

    if not datasets and not live:
        ax.set(title=exp.plot_title_var.get(), xlabel=xlabel, ylabel=ylabel)
        ax.text(0.5, 0.5, "No runs yet", transform=ax.transAxes,
                ha="center", va="center", color=theme_module.FIGURE_NOTE,
                fontsize=9)
    else:
        for data in datasets:
            label = data["label"]
            fit = data.get("fit")
            if show_fit and fit:
                _, _, r_squared = fit
                label = (f"{label}  R={_ohms(data.get('resistance'))}, "
                         f"R²={r_squared:.4f}")
            points = ax.plot(data["x"], data["y"], "o", markersize=3,
                             label=label)

            if show_fit and fit and fit_each and data["x"]:
                slope, intercept, _ = fit
                ends = [min(data["x"]), max(data["x"])]
                ax.plot(ends, [slope * x + intercept for x in ends], "-",
                        color=points[0].get_color(), linewidth=1)
            elif show_fit and fit and len(datasets) == 1:
                slope, intercept, _ = fit
                fit_y = [slope * x + intercept for x in data["x"]]
                ax.plot(data["x"], fit_y, "-",
                        color=theme_module.FIGURE_FIT, linewidth=1,
                        label="Fit line")

        # No fit through a curve still being taken: the line would move
        # with every point, and the run's own fit arrives when it ends.
        for label, x, y in live:
            line, = ax.plot(x, y, "o", markersize=3,
                            label=f"{label}{LIVE_SUFFIX}")
            exp._live_lines.append(line)

        ax.set(title=exp.plot_title_var.get(), xlabel=xlabel, ylabel=ylabel)
        # A line per curve crosses the whole axes, so a fixed corner is
        # usually on top of one of them.
        theme_module.style_legend(
            ax.legend(loc="best" if fit_each else "upper left", fontsize=7))

    # tight_layout on every redraw, because the axis labels change when
    # the sweep mode flips between V-source and I-source and the old
    # margins no longer fit.
    try:
        exp.plot_fig.tight_layout()
    except Exception:
        pass
    exp.plot_canvas.draw_idle()


def rows_to_plot(exp, rows):
    """Which of `rows` the plot draws, in table order.

    `rows` is every results-table row with something to draw, in the
    order the table shows them. The plot takes the ticked ones **and
    the newest**, whether or not it is ticked. With Overlap runs
    unticked it takes only the newest.

    The newest is never left off. Ticking narrowed the plot to the
    ticked rows alone until 1.2.13, so with older rows ticked a run
    that had just finished did not appear until they were unticked -
    and a run that finishes and draws nothing reads as a run that
    failed. Ticking now adds runs to compare with the newest; it does
    not hide it.
    """
    rows = list(rows)
    if not rows:
        return []
    if not _overlapping(exp):
        return rows[-1:]
    ticked = set(exp.ticked_items())
    newest = rows[-1]
    return [row for row in rows if row in ticked or row == newest]


def _overlapping(exp):
    """Whether the Overlap runs box is ticked; True before it exists."""
    var = getattr(exp, "plot_overlap_var", None)
    return True if var is None else bool(var.get())


def _visible_live(exp):
    """The curves of the run in flight that the plot shows: all of
    them with Overlap runs ticked, the newest otherwise."""
    live = list(getattr(exp, "live_curves", None) or [])
    return live if _overlapping(exp) else live[-1:]


def show_live(exp, curves):
    """Draw the run in flight. Main thread - `LiveFeed` queues it.

    `curves` is a list of `(label, x, y)`, copies the worker no longer
    touches. When the same curves are already on the axes only their
    points move, which is cheap enough to do four times a second;
    otherwise - the first points, a new sweep in the run, or anything
    that redrew the axes since - the experiment redraws in full, and
    `draw_datasets` puts the curves back on top of the stored runs.
    """
    if not hasattr(exp, "plot_ax"):
        return
    exp.live_curves = [(label, list(x), list(y)) for label, x, y in curves]
    visible = _visible_live(exp)
    lines = getattr(exp, "_live_lines", None) or []
    same = (len(lines) == len(visible) and all(
        line.axes is exp.plot_ax
        and line.get_label() == f"{label}{LIVE_SUFFIX}"
        for line, (label, _x, _y) in zip(lines, visible)))
    if not same:
        exp.refresh_plot()
        return
    for line, (_label, x, y) in zip(lines, visible):
        line.set_data(x, y)
    exp.plot_ax.relim()
    exp.plot_ax.autoscale_view()
    exp.plot_canvas.draw_idle()


def end_live(exp, redraw=True):
    """Drop the run in flight from the plot. Main thread, safe to call
    when nothing is live.

    A run that commits calls this with `redraw=False` just before it
    redraws from the stored runs, so its curve is not drawn twice; every
    run calls it again on its way back to idle, which is what clears the
    curve of a run that was stopped or failed.
    """
    had = bool(getattr(exp, "live_curves", None))
    exp.live_curves = []
    if redraw and had and hasattr(exp, "plot_ax"):
        exp.refresh_plot()


class LiveFeed:
    """Hands a run's points to the plot as they are taken.

    Made and used on the run's worker thread; everything it draws goes
    through `app.ui`, as copies. One per run:

        feed = LiveFeed(self)
        feed.update("PosA", currents, voltages)   # after each point
        feed.finish("PosA", currents, voltages)   # sweep complete

    `update` is throttled to `LIVE_INTERVAL_S`, so it can be called
    after every point without flooding the main thread. A finished
    sweep stays on the plot while the rest of the run is taken - an IV
    run with repeats shows each sweep beside the next - and every curve
    goes when the run ends (`end_live`).
    """

    def __init__(self, exp, interval_s=None, clock=time.monotonic):
        self._exp = exp
        # Read when the feed is made rather than bound as a default, so
        # a test can lower the module's interval and see every point.
        self._interval_s = (LIVE_INTERVAL_S if interval_s is None
                            else interval_s)
        self._clock = clock
        self._last = None
        self._done = []
        self._lock = threading.Lock()

    def update(self, label, x, y):
        """The sweep `label` so far. Drawn unless the last draw was
        under `interval_s` ago."""
        now = self._clock()
        with self._lock:
            if self._last is not None and now - self._last < self._interval_s:
                return
            self._last = now
            curves = self._done + [(label, list(x), list(y))]
        self._exp.app.ui(show_live, self._exp, curves)

    def finish(self, label, x, y):
        """The sweep `label` is complete: draw all of it now, whatever
        the throttle says, and keep it for the rest of the run."""
        with self._lock:
            self._done.append((label, list(x), list(y)))
            self._last = self._clock()
            curves = list(self._done)
        self._exp.app.ui(show_live, self._exp, curves)


def _ohms(resistance):
    """Format a resistance for a legend entry, with an SI prefix."""
    try:
        value = float(resistance)
    except (TypeError, ValueError):
        return "-"
    if value == 0:
        return "-"
    magnitude = abs(value)
    if magnitude >= 1e9:
        return f"{value/1e9:.4g} GΩ"
    if magnitude >= 1e6:
        return f"{value/1e6:.4g} MΩ"
    if magnitude >= 1e3:
        return f"{value/1e3:.4g} kΩ"
    return f"{value:.4g} Ω"
