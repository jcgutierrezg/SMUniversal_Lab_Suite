"""The live plot, fed by real runs in demo mode.

`test_live_plot.py` proves the parts. This proves each experiment feeds
them: IV sweep from the sweep poll, Van der Pauw and Hall from the
shared four-contact loop, and 4PP from its current list. For each:

* the plot was handed the run's points while it ran, more of them each
  time, ending with all of them - a feed that only fired at the end
  would pass a check on the final plot and show nothing live;
* when the run is over nothing is left marked as running, and the run
  is on the plot as the stored run it now is.

The runs are driven on the main thread, as the demo tests drive them,
so `app.ui` queues every draw and the drain at the end runs them in
order. The order is what is checked, not the timing.

Tk roots are built here, so the file carries the `gui` marker and
`run_tests.py` gives it its own process.
"""
import pytest

pytestmark = [pytest.mark.gui]

import tkinter as tk

from hall_harness import run_hall
from vdp_harness import run_vdp

import smuniversal_lab_suite.core.base_app as base_app
import smuniversal_lab_suite.experiments.base_experiment as base_experiment
import smuniversal_lab_suite.experiments.four_contact as four_contact
import smuniversal_lab_suite.experiments.hall.experiment as hall_experiment
import smuniversal_lab_suite.experiments.iv_sweep.experiment as iv_experiment
import smuniversal_lab_suite.experiments.ossila_4pp.experiment as fourpp_experiment
import smuniversal_lab_suite.experiments.vanderpauw.experiment as vdp_experiment
from smuniversal_lab_suite.core.base_app import LabApp
from smuniversal_lab_suite.core.gui import plot_panel
from smuniversal_lab_suite.core.transports.null_transport import NullTransport
from smuniversal_lab_suite.experiments.hall.experiment import HallExperiment
from smuniversal_lab_suite.experiments.iv_sweep.experiment import (
    IVSweepExperiment,
)
from smuniversal_lab_suite.experiments.ossila_4pp.experiment import (
    Ossila4PPExperiment,
)
from smuniversal_lab_suite.experiments.vanderpauw.experiment import (
    VanDerPauwExperiment,
)


class DialogRecorder:
    """Every dialog answered yes, so a headless run never blocks."""

    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def call(title, message=None, **kw):
            self.calls.append((name, title, message))
            return True
        return call


@pytest.fixture(autouse=True)
def _quiet_dialogs(monkeypatch):
    dialogs = DialogRecorder()
    for module in (base_app, base_experiment, four_contact, hall_experiment,
                   iv_experiment, fourpp_experiment, vdp_experiment):
        monkeypatch.setattr(module, "messagebox", dialogs)


@pytest.fixture
def drawn(monkeypatch):
    """Every `show_live` call, as `[(label, points), ...]` per call.
    The throttle is off so each point the feed is given is posted."""
    monkeypatch.setattr(plot_panel, "LIVE_INTERVAL_S", 0.0)
    calls = []
    real = plot_panel.show_live

    def recording(exp, curves):
        calls.append([(label, len(x)) for label, x, _y in curves])
        real(exp, curves)

    monkeypatch.setattr(plot_panel, "show_live", recording)
    return calls


def _app(experiment_cls):
    root = tk.Tk()
    app = LabApp(root, experiment_cls)
    app.connect_role("source", NullTransport(), "demo")
    root.update()
    return root, app, app.experiment


def _close(root, app):
    for _ in range(20):
        root.update()
    try:
        app.on_close()
    finally:
        try:
            root.destroy()
        except tk.TclError:
            pass


def _drain(root, app):
    app.drain_ui_now()
    for _ in range(60):
        root.update()
    app.drain_ui_now()


def _running_labels(exp):
    return [line.get_label() for line in exp.plot_ax.get_lines()
            if line.get_label().endswith(plot_panel.LIVE_SUFFIX)]


def _check_fed(check, drawn, label, points):
    """The one curve `label` was drawn growing, and finally whole."""
    counts = [dict(call).get(label) for call in drawn]
    counts = [c for c in counts if c is not None]
    check(f"{label} was drawn while it ran", len(counts) >= 2,
          f"{len(counts)} draw(s): {counts}")
    check(f"{label} grew and never shrank",
          counts == sorted(counts), str(counts))
    check(f"{label} ended with all {points} points",
          bool(counts) and counts[-1] == points, str(counts))


def _check_handed_over(check, exp):
    check("nothing is live once the run is over",
          not getattr(exp, "live_curves", None), str(exp.live_curves))
    check("nothing on the plot is marked as running",
          _running_labels(exp) == [], str(_running_labels(exp)))
    check("the run is on the plot as a stored run",
          len(exp.plot_ax.get_lines()) >= 1)


def test_iv_sweep_is_drawn_as_it_runs(check, drawn):
    root, app, exp = _app(IVSweepExperiment)
    try:
        exp.mode_var.set("voltage")
        exp.on_mode_changed()
        exp.start_var.set("-0.5")
        exp.stop_var.set("0.5")
        exp.points_var.set("11")
        # Long enough for the sweep poll, every 0.1 s, to see the demo
        # sweep part-way through several times.
        exp.delay_var.set("0.05")
        exp.compliance_var.set("0.01")
        exp.dataset_var.set("live")
        exp.runs_var.set("2")
        exp.sample_name_var.set("live_sample")

        params = exp._sweep_params()
        exp._check_limits(params)
        exp._do_single(params)
        _drain(root, app)

        check("both repeats committed", len(exp.tree.get_children()) == 2)
        _check_fed(check, drawn, "live (1)", 11)
        _check_fed(check, drawn, "live (2)", 11)
        check("the first repeat stayed on the plot while the second ran",
              any([label for label, _n in call] == ["live (1)", "live (2)"]
                  for call in drawn), str(drawn[-3:]))
        _check_handed_over(check, exp)
    finally:
        _close(root, app)


def test_van_der_pauw_is_drawn_as_it_runs(check, drawn):
    root, app, exp = _app(VanDerPauwExperiment)
    try:
        exp.sample_name_var.set("vdp_live")
        exp.thickness_entry_var.set("180 um")
        exp.contact_check_var.set(False)
        run_vdp(exp, root, "A", points=4)
        check("the run committed", len(exp.tree.get_children()) == 1)
        _check_fed(check, drawn, "PosA", 8)
        _check_handed_over(check, exp)
    finally:
        _close(root, app)


def test_a_ticked_older_run_does_not_hide_the_new_one(check, drawn):
    """The case reported at the bench: with earlier runs ticked, a run
    that had just finished stayed off the plot until they were
    unticked."""
    root, app, exp = _app(VanDerPauwExperiment)
    try:
        exp.sample_name_var.set("vdp_ticked")
        exp.thickness_entry_var.set("180 um")
        exp.contact_check_var.set(False)
        run_vdp(exp, root, "A", points=3)
        first = exp.tree.get_children()[0]
        exp.tree.item(first, text="☑")
        exp.refresh_plot()

        run_vdp(exp, root, "B", points=3)
        _check_fed(check, drawn, "PosB", 6)
        labels = [line.get_label() for line in exp.plot_ax.get_lines()
                  if not line.get_label().startswith("_")]
        check("the ticked run is still drawn",
              any("PosA" in label for label in labels), str(labels))
        check("and the new run beside it",
              any("PosB" in label for label in labels), str(labels))
    finally:
        _close(root, app)


def test_hall_is_drawn_as_it_runs(check, drawn):
    root, app, exp = _app(HallExperiment)
    try:
        exp.sample_name_var.set("hall_live")
        exp.thickness_entry_var.set("180 um")
        exp.contact_check_var.set(False)
        run_hall(exp, root, "C", "+", points=3)
        check("the run committed", len(exp.tree.get_children()) == 1)
        _check_fed(check, drawn, "PosC+", 6)
        _check_handed_over(check, exp)
    finally:
        _close(root, app)


def test_4pp_is_drawn_as_it_runs(check, drawn):
    root, app, exp = _app(Ossila4PPExperiment)
    try:
        exp.sample_name_var.set("film_live")
        exp.delay_var.set("0")
        exp.width_var.set("10")
        exp.length_var.set("27")
        exp.thickness_var.set("180")
        exp.sweep_mode_var.set("list")
        exp.on_sweep_mode_changed()
        exp.dataset_var.set("list_live")

        params = exp._sweep_params()
        exp._check_limits(params)
        exp._do_run(params)
        _drain(root, app)

        check("the run committed", len(exp.tree.get_children()) == 1)
        _check_fed(check, drawn, "list_live", params.points_n)
        _check_handed_over(check, exp)
    finally:
        _close(root, app)
