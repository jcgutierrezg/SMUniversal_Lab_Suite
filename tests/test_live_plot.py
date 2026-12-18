"""The live plot's parts, without a window.

`LiveFeed` carries a run's points from the worker to the plot,
`show_live` and `draw_datasets` draw them over the stored runs, and
`end_live` takes them away when the run ends. `sweep_snapshot()` is
where an IV sweep's points come from while the software sweep is still
stepping.

What would go wrong without each check:

* **The throttle.** Every queued redraw is work the main thread must
  finish before it answers a click, Stop included. A feed that posted
  every point of a fast sweep would make Stop feel late.
* **A finished sweep is always drawn.** The throttle must not swallow
  the last points, or the plot would stop short of the end of a sweep
  for as long as the run went on.
* **Only the points move between redraws.** A full redraw four times a
  second is a tight_layout and a legend each time; moving the points of
  a line that is already there is not.
* **Overlap runs unticked.** The newest curve is the one being taken,
  so the stored runs give way to it, as they do to a newly committed
  run.
* **The snapshot is a copy, and a hardware sweep has none.** A list the
  worker is still appending to, drawn on another thread, is a race; and
  a hardware sweep's points are in the instrument, so the engine's
  storage would be an earlier sweep's points.
"""
import types

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from test_sweep_ownership import GatedSMU

from smuniversal_lab_suite.core.gui import plot_panel
from smuniversal_lab_suite.core.gui.plot_panel import (
    LIVE_SUFFIX,
    LiveFeed,
    draw_datasets,
    end_live,
    rows_to_plot,
    show_live,
)


class _Var:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class _Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def _feed_exp():
    """An experiment as far as `LiveFeed` sees one: `app.ui` records
    what it was asked to run instead of running it."""
    posted = []
    app = types.SimpleNamespace(ui=lambda fn, *args: posted.append(args))
    return types.SimpleNamespace(app=app), posted


class _PlotExp:
    """An experiment with a real figure on a non-Tk canvas, a stored
    run, and a `refresh_plot` that counts its calls."""

    STORED = {"label": "stored", "x": [0.0, 1.0], "y": [0.0, 2.0]}

    def __init__(self, overlap=True):
        self.plot_fig = Figure()
        self.plot_ax = self.plot_fig.add_subplot(111)
        self.plot_canvas = FigureCanvasAgg(self.plot_fig)
        self.plot_title_var = _Var("t")
        self.plot_overlap_var = _Var(overlap)
        self.refreshes = 0

    def refresh_plot(self):
        self.refreshes += 1
        draw_datasets(self, [self.STORED])

    def labels(self):
        return [line.get_label() for line in self.plot_ax.get_lines()]


# ---------------------------------------------------------------
# A. the feed
# ---------------------------------------------------------------

def test_updates_are_throttled_but_the_finished_sweep_is_not(check):
    exp, posted = _feed_exp()
    clock = _Clock()
    feed = LiveFeed(exp, interval_s=0.25, clock=clock)

    feed.update("A", [1], [10])
    check("the first point is drawn at once", len(posted) == 1)

    clock.now = 0.1
    feed.update("A", [1, 2], [10, 20])
    check("a point inside the interval is not", len(posted) == 1,
          f"{len(posted)} posts")

    clock.now = 0.3
    feed.update("A", [1, 2, 3], [10, 20, 30])
    check("the next one after it is", len(posted) == 2)
    _exp, curves = posted[-1]
    check("with every point so far", curves == [("A", [1, 2, 3],
                                                 [10, 20, 30])], str(curves))

    clock.now = 0.31
    feed.finish("A", [1, 2, 3, 4], [10, 20, 30, 40])
    check("a finished sweep is drawn whatever the throttle says",
          len(posted) == 3)

    clock.now = 1.0
    feed.update("B", [5], [50])
    _exp, curves = posted[-1]
    check("a finished sweep stays on the plot beside the next",
          [c[0] for c in curves] == ["A", "B"], str(curves))


def test_the_feed_posts_copies(check):
    exp, posted = _feed_exp()
    feed = LiveFeed(exp, interval_s=0.0)
    x, y = [1.0], [2.0]
    feed.update("A", x, y)
    x.append(3.0)
    _exp, curves = posted[-1]
    check("a list appended to after the post does not change what was "
          "posted", curves[0][1] == [1.0], str(curves))


def test_the_interval_is_read_when_the_feed_is_made(check, monkeypatch):
    monkeypatch.setattr(plot_panel, "LIVE_INTERVAL_S", 0.0)
    exp, posted = _feed_exp()
    feed = LiveFeed(exp, clock=_Clock())
    feed.update("A", [1], [1])
    feed.update("A", [1, 2], [1, 2])
    check("a lowered module interval reaches a new feed", len(posted) == 2,
          f"{len(posted)} posts")


# ---------------------------------------------------------------
# B. drawing
# ---------------------------------------------------------------

def test_the_running_curve_is_drawn_over_the_stored_runs(check):
    exp = _PlotExp()
    show_live(exp, [("PosA", [0.0, 1.0], [0.0, 1.0])])
    check("the first points redraw in full", exp.refreshes == 1)
    check("the stored run and the running curve are both drawn",
          exp.labels() == ["stored", f"PosA{LIVE_SUFFIX}"], str(exp.labels()))

    show_live(exp, [("PosA", [0.0, 1.0, 2.0], [0.0, 1.0, 2.0])])
    check("more points of the same curve do not redraw in full",
          exp.refreshes == 1, f"{exp.refreshes} refreshes")
    line = exp.plot_ax.get_lines()[-1]
    check("they move the points of the line already there",
          list(line.get_xdata()) == [0.0, 1.0, 2.0],
          str(list(line.get_xdata())))
    check("and the axes take them in",
          exp.plot_ax.get_xlim()[1] >= 2.0, str(exp.plot_ax.get_xlim()))

    show_live(exp, [("PosA", [0.0], [0.0]), ("PosB", [1.0], [1.0])])
    check("a new curve in the run redraws in full", exp.refreshes == 2)


def test_a_redraw_during_the_run_keeps_the_running_curve(check):
    exp = _PlotExp()
    show_live(exp, [("PosA", [0.0, 1.0], [0.0, 1.0])])
    # Ticking a row, or Redraw, mid-run.
    exp.refresh_plot()
    check("the running curve is drawn again",
          f"PosA{LIVE_SUFFIX}" in exp.labels(), str(exp.labels()))
    refreshes = exp.refreshes
    show_live(exp, [("PosA", [0.0, 1.0, 2.0], [0.0, 1.0, 2.0])])
    check("and the next points find it", exp.refreshes == refreshes,
          f"{exp.refreshes - refreshes} extra refresh(es)")


def test_overlap_unticked_shows_only_the_running_curve(check):
    exp = _PlotExp(overlap=False)
    show_live(exp, [("one", [0.0], [0.0]), ("two", [1.0], [1.0])])
    check("only the newest curve, the one being taken",
          exp.labels() == [f"two{LIVE_SUFFIX}"], str(exp.labels()))


def test_the_running_curve_goes_when_the_run_ends(check):
    exp = _PlotExp()
    show_live(exp, [("PosA", [0.0, 1.0], [0.0, 1.0])])
    end_live(exp)
    check("nothing is live", exp.live_curves == [])
    check("the plot is back to the stored runs",
          exp.labels() == ["stored"], str(exp.labels()))

    refreshes = exp.refreshes
    end_live(exp)
    check("ending again with nothing live does not redraw",
          exp.refreshes == refreshes)


def test_a_committing_run_hands_over_without_a_redraw(check):
    exp = _PlotExp()
    show_live(exp, [("PosA", [0.0, 1.0], [0.0, 1.0])])
    refreshes = exp.refreshes
    end_live(exp, redraw=False)
    check("the curve is no longer live", exp.live_curves == [])
    check("and the caller's own redraw is the only one",
          exp.refreshes == refreshes)


def test_an_empty_plot_still_says_no_runs_yet(check):
    exp = _PlotExp()
    draw_datasets(exp, [])
    texts = [t.get_text() for t in exp.plot_ax.texts]
    check("no runs and nothing live", texts == ["No runs yet"], str(texts))

    exp.live_curves = [("PosA", [0.0], [0.0])]
    draw_datasets(exp, [])
    texts = [t.get_text() for t in exp.plot_ax.texts]
    check("but not over a run being taken", texts == [], str(texts))


# ---------------------------------------------------------------
# C. which stored runs are drawn
# ---------------------------------------------------------------

def _ticking(ticked, overlap=True):
    return types.SimpleNamespace(ticked_items=lambda: list(ticked),
                                 plot_overlap_var=_Var(overlap))


def test_the_newest_run_is_drawn_beside_the_ticked_ones(check):
    rows = ["a", "b", "c"]
    check("nothing ticked: the newest",
          rows_to_plot(_ticking([]), rows) == ["c"])
    check("older runs ticked: they and the newest, in table order",
          rows_to_plot(_ticking(["a"]), rows) == ["a", "c"])
    check("the newest ticked too is drawn once",
          rows_to_plot(_ticking(["c", "a"]), rows) == ["a", "c"])
    check("overlap off: the newest alone, whatever is ticked",
          rows_to_plot(_ticking(["a", "b"], overlap=False), rows) == ["c"])
    check("no rows: nothing", rows_to_plot(_ticking(["a"]), []) == [])
    check("a ticked row with nothing to draw is not invented",
          rows_to_plot(_ticking(["gone"]), rows) == ["c"])


# ---------------------------------------------------------------
# D. where an IV sweep's points come from
# ---------------------------------------------------------------

def test_a_software_sweep_can_be_read_while_it_runs(check):
    smu = GatedSMU()
    check("nothing before any sweep", smu.sweep_snapshot() == ([], []))
    smu.start_linear_sweep("voltage", 0.0, 4.0, 5, 0.0)
    smu.read_sweep(5)      # waits for the worker to finish

    sourced, measured = smu.sweep_snapshot()
    check("the points so far, sourced and measured",
          sourced == [0.0, 1.0, 2.0, 3.0, 4.0]
          and measured == [s / 100.0 for s in sourced],
          f"{sourced} {measured}")
    sourced.append(99.0)
    check("as copies the sweep does not share",
          smu.sweep_snapshot()[0] == [0.0, 1.0, 2.0, 3.0, 4.0])


def test_a_held_sweep_reports_only_what_it_has(check):
    smu = GatedSMU()
    smu.release.clear()
    smu.start_linear_sweep("voltage", 0.0, 4.0, 5, 0.0)
    try:
        assert smu.entered.wait(5.0), "the worker never reached measure()"
        sourced, measured = smu.sweep_snapshot()
        check("a sweep parked in its first reading has no points yet",
              (sourced, measured) == ([], []), f"{sourced} {measured}")
    finally:
        smu.release.set()
        assert smu.abort_sweep() is True


def test_a_hardware_sweep_has_no_snapshot(check):
    class Hardware(GatedSMU):
        SWEEP_KIND = "hardware"

    smu = Hardware()
    check("None rather than the engine's storage",
          smu.sweep_snapshot() is None)
