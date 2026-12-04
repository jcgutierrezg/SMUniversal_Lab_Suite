"""Ranges are set before compliances. Every experiment.

Fault 15 / deviation 21. On the U2722A a compliance is clamped to the
range active when it arrives, and `*RST` leaves the smallest range
selected. A limit sent before the range that has to hold it is accepted,
silently reduced, and the run proceeds against a compliance far below
the one the operator typed - no error, plausible numbers, wrong by the
clamp ratio.

Every experiment now ranges through one call, `apply_ranges()`, and sets
its compliance through `apply_compliance()`, which reaches the driver as
`set_current_limit()` or `set_voltage_limit()`. This file pins that the
first comes before the second, in all five experiments, so they cannot
drift apart again.

Why the experiments are actually run
------------------------------------
Ordering is not a property of any single driver method. Every call can
be individually correct and the sequence still wrong. So each experiment
is driven through a recording proxy and the resulting command order is
inspected - the orchestra playing the piece, rather than each musician
checked alone. That is slower than a unit test and it needs a window,
which is why it is marked `gui`.

What makes a check here fail
----------------------------
A missing `apply_ranges()` and a missing limit both fail, rather than
passing as "nothing to order". The demo driver has a compliance, so
every experiment run on it sets one; a run that sets none has lost its
compliance, and an ordering check that passes on an empty sequence is
the check this file used to be.
"""
import tkinter as tk

import pytest

pytestmark = [pytest.mark.slow, pytest.mark.gui]

from smuniversal_lab_suite.core.base_app import LabApp
from smuniversal_lab_suite.core.transports.null_transport import NullTransport
from smuniversal_lab_suite.experiments.fixed_source.experiment import (
    FixedSourceExperiment,
)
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

#: The one call that sets every range.
RANGE_CALL = "apply_ranges"

#: The calls a compliance reaches the driver through; which one depends
#: on the quantity being sourced.
LIMIT_CALLS = ("set_current_limit", "set_voltage_limit")


class Recorder:
    """Passes everything through to the real driver, writing down the
    order of calls."""

    def __init__(self, inner):
        object.__setattr__(self, "_inner", inner)
        object.__setattr__(self, "calls", [])

    def __getattr__(self, name):
        attr = getattr(self._inner, name)
        if not callable(attr):
            return attr

        def recorded(*a, **kw):
            self.calls.append(name)
            return attr(*a, **kw)
        return recorded


def first_index(calls, name):
    return calls.index(name) if name in calls else None


def check_ordering(check, label, calls):
    r = first_index(calls, RANGE_CALL)
    check(f"{label}: {RANGE_CALL}() was called", r is not None,
          f"calls were {calls}")
    limits = [(name, first_index(calls, name)) for name in LIMIT_CALLS
              if name in calls]
    check(f"{label}: a compliance was set", bool(limits),
          f"calls were {calls}")
    if r is None:
        return
    for name, at in limits:
        check(f"{label}: {RANGE_CALL} precedes {name}", r < at,
              f"range at {r}, limit at {at}")


def drain(app, root):
    app.drain_ui_now()
    for _ in range(60):
        root.update()
    app.drain_ui_now()


def build(root, experiment_cls):
    app = LabApp(root, experiment_cls)
    app.connect_role("source", NullTransport(), "demo")
    root.update_idletasks()
    rec = Recorder(app.instruments["source"])
    app.instruments["source"] = rec
    return app, app.experiment, rec


def test_iv_sweep_sets_the_range_first(check):
    root = tk.Tk()
    try:
        app, exp, rec = build(root, IVSweepExperiment)
        exp.start_var.set("0")
        exp.stop_var.set("1")
        exp.points_var.set("4")
        exp.delay_var.set("0")
        exp.runs_var.set("1")
        exp.mode_var.set("voltage")
        exp.on_mode_changed()
        exp.compliance_var.set("0.01")
        exp.cycles_var.set("1")
        exp.period_var.set("0")
        exp.standby_var.set("Remain idle")
        exp.on_standby_changed()

        params = exp._sweep_params()
        exp._do_periodic(params, exp._periodic_params())
        drain(app, root)
        check_ordering(check, "IV sweep", rec.calls)
    finally:
        root.destroy()


def test_4pp_sets_the_range_first(check):
    """Driven through `_do_run`, not `run_pressed`.

    `run_pressed` goes through the UI gate, which can raise a modal
    dialog - and a modal dialog under a virtual display is a hung test
    rather than a failing one. The sequencing method is what this file
    is about anyway. The same holds for every test below.
    """
    root = tk.Tk()
    try:
        app, exp, rec = build(root, Ossila4PPExperiment)
        params = exp._sweep_params()
        exp._check_limits(params)
        exp._do_run(params)
        drain(app, root)
        check_ordering(check, "Ossila 4PP", rec.calls)
    finally:
        root.destroy()


def _four_contact_run(root, experiment_cls, position):
    app, exp, rec = build(root, experiment_cls)
    exp.pos_var.set(position)
    exp.points_var.set("4")
    exp.start_var.set("-100 µA")
    exp.stop_var.set("100 µA")
    exp.delay_var.set("0")
    params = exp._run_params()
    app.guard_run(lambda: exp._do_run(params))()
    drain(app, root)
    return rec


def test_van_der_pauw_sets_the_range_first(check):
    root = tk.Tk()
    try:
        rec = _four_contact_run(root, VanDerPauwExperiment, "A")
        check_ordering(check, "Van der Pauw", rec.calls)
    finally:
        root.destroy()


def test_hall_sets_the_range_first(check):
    root = tk.Tk()
    try:
        rec = _four_contact_run(root, HallExperiment, "C")
        check_ordering(check, "Hall", rec.calls)
    finally:
        root.destroy()


def test_fixed_source_sets_the_range_first(check):
    root = tk.Tk()
    try:
        app, exp, rec = build(root, FixedSourceExperiment)
        exp.mode_var.set("voltage")
        exp.on_mode_changed()
        exp.level_var.set("0.1")
        exp.compliance_var.set("0.01")
        exp.duration_var.set("0.2")
        exp.interval_var.set("0.1")
        exp.dataset_var.set("trace")
        exp._watch_compliance = False
        params = exp._params()
        app.guard_run(lambda: exp._do_run(params))()
        drain(app, root)
        check_ordering(check, "Fixed source", rec.calls)
    finally:
        root.destroy()
