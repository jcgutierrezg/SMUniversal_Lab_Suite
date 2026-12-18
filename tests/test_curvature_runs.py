"""The curvature warning, on real runs in demo mode.

`test_curvature.py` proves the measure. This proves each tab that fits
a line checks it and says so, on the dummy SMU - with its readings
lagging the source (`settling_tau_s`) to bend a sweep the way a Delay
too short for a high-resistance sample does:

* a curved Van der Pauw run is kept, recorded with
  `curvature_suspected = yes` and its bow, and warned about once;
* a straight run records `no` and raises no warning;
* an IV sweep with Linear fit ticked is checked the same way, and one
  with it unticked is not - its sample is not expected to be ohmic, so
  the columns are left empty.

Tk roots are built here, so the file carries the `gui` marker and
`run_tests.py` gives it its own process.
"""
import pytest

pytestmark = [pytest.mark.gui]

import tkinter as tk

from vdp_harness import run_vdp

import smuniversal_lab_suite.core.base_app as base_app
import smuniversal_lab_suite.experiments.base_experiment as base_experiment
import smuniversal_lab_suite.experiments.four_contact as four_contact
import smuniversal_lab_suite.experiments.iv_sweep.experiment as iv_experiment
import smuniversal_lab_suite.experiments.vanderpauw.experiment as vdp_experiment
from smuniversal_lab_suite.core.base_app import LabApp
from smuniversal_lab_suite.core.curvature import BOW_LIMIT
from smuniversal_lab_suite.core.transports.null_transport import NullTransport
from smuniversal_lab_suite.drivers.base_smu import BaseSMU
from smuniversal_lab_suite.drivers.dummy_smu import DummySMU
from smuniversal_lab_suite.experiments.iv_sweep.experiment import (
    IVSweepExperiment,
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

    def titled(self, title):
        return [c for c in self.calls if c[1] == title]


@pytest.fixture(autouse=True)
def dialogs(monkeypatch):
    recorder = DialogRecorder()
    for module in (base_app, base_experiment, four_contact, iv_experiment,
                   vdp_experiment):
        monkeypatch.setattr(module, "messagebox", recorder)
    return recorder


def _app(experiment_cls, tau=0.0):
    root = tk.Tk()
    app = LabApp(root, experiment_cls)
    app.connect_role("source", NullTransport(), "demo")
    smu = app.instruments["source"]
    smu.settling_tau_s = tau
    smu.noise_fraction = 1e-5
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


def _vdp(exp, root):
    exp.sample_name_var.set("film")
    exp.thickness_entry_var.set("180 um")
    exp.contact_check_var.set(False)
    exp.start_delay_var.set("0")
    run_vdp(exp, root, "A", points=10)
    return exp.run_store.all_runs()[-1].metadata


def test_a_curved_van_der_pauw_run_is_flagged(check, dialogs):
    # Readings 20 ms apart behind a 0.2 s lag, from a standing start:
    # the first points are still rising when they are read.
    root, app, exp = _app(VanDerPauwExperiment, tau=0.2)
    try:
        meta = _vdp(exp, root)
        check("the run is kept", len(exp.tree.get_children()) == 1)
        check("flagged as curved", meta.get("curvature_suspected") == "yes",
              str(meta.get("fit_curvature")))
        check("with its bow", isinstance(meta.get("fit_curvature"), float)
              and meta["fit_curvature"] >= BOW_LIMIT)
        warned = dialogs.titled("Curved sweep")
        check("warned once", len(warned) == 1, str(dialogs.calls))
        check("naming Settling...", "Settling..." in warned[0][2])
    finally:
        _close(root, app)


def test_a_straight_run_is_not(check, dialogs):
    root, app, exp = _app(VanDerPauwExperiment)
    try:
        meta = _vdp(exp, root)
        check("recorded as straight",
              meta.get("curvature_suspected") == "no",
              str(meta.get("fit_curvature")))
        check("no warning", not dialogs.titled("Curved sweep"))
    finally:
        _close(root, app)


def _software_sweep(monkeypatch):
    """The demo's own sweep is computed up front, with no lag in it;
    the suite's software sweep reads the lagging sample point by point,
    as it reads every instrument but the miniSMU."""
    monkeypatch.setattr(DummySMU, "SWEEP_KIND", "software")
    for name in ("start_linear_sweep", "sweep_points_ready",
                 "sweep_snapshot", "read_sweep", "abort_sweep"):
        monkeypatch.setattr(DummySMU, name, getattr(BaseSMU, name))


def _iv(exp, root, app, fit):
    exp.mode_var.set("current")
    exp.on_mode_changed()
    exp.start_var.set("0")
    exp.stop_var.set("1e-3")
    exp.points_var.set("10")
    exp.delay_var.set("0")
    exp.start_delay_var.set("0")
    exp.compliance_var.set("10")
    exp.do_fit_var.set(fit)
    exp.sample_name_var.set("iv_film")
    params = exp._sweep_params()
    exp._check_limits(params)
    exp._do_single(params)
    app.drain_ui_now()
    for _ in range(40):
        root.update()
    return exp.run_store.all_runs()[-1].metadata


def test_iv_checks_a_fitted_sweep(check, dialogs, monkeypatch):
    _software_sweep(monkeypatch)
    root, app, exp = _app(IVSweepExperiment, tau=0.2)
    try:
        meta = _iv(exp, root, app, fit=True)
        check("flagged as curved", meta.get("curvature_suspected") == "yes",
              str(meta.get("fit_curvature")))
        check("warned", len(dialogs.titled("Curved sweep")) == 1,
              str(dialogs.calls))
    finally:
        _close(root, app)


def test_iv_leaves_an_unfitted_sweep_alone(check, dialogs, monkeypatch):
    _software_sweep(monkeypatch)
    root, app, exp = _app(IVSweepExperiment, tau=0.2)
    try:
        meta = _iv(exp, root, app, fit=False)
        check("columns left empty",
              meta.get("curvature_suspected") == ""
              and meta.get("fit_curvature") == "",
              str({k: meta.get(k) for k in ("fit_curvature",
                                            "curvature_suspected")}))
        check("no warning", not dialogs.titled("Curved sweep"))
    finally:
        _close(root, app)
