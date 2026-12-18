"""The settling check, run in demo mode against a sample that lags.

`test_settling.py` proves the arithmetic. This proves the check around
it, on the dummy SMU with a time constant set:

* **It finds the sample's tau** through the tab's own configuration, on
  IV (sourcing current) and Van der Pauw (through the switch-box
  dialog), and offers the Delay that follows from it.
* **Use** fills the Delay box and raises - never lowers - the Start
  delay.
* **Later runs carry it**: a run of the same sample and position gets
  the `settling_*` columns; another position gets them empty, because
  its tau is another contact pair's.
* **Stop keeps what was read.** On a slow sample the check is stopped
  part-way, the output still goes off, and the readings so far are
  analysed and flagged "stopped early".
* **The compliance limit ends it** with a message in the window and no
  result, rather than timing a clamped reading.
* **Nothing reaches the results table**, and the output is off at the
  end of every check.

Tk roots are built here, so the file carries the `gui` marker and
`run_tests.py` gives it its own process.
"""
import pytest

pytestmark = [pytest.mark.gui]

import threading
import time
import tkinter as tk

from vdp_harness import run_vdp

import smuniversal_lab_suite.core.base_app as base_app
import smuniversal_lab_suite.experiments.base_experiment as base_experiment
import smuniversal_lab_suite.experiments.four_contact as four_contact
import smuniversal_lab_suite.experiments.iv_sweep.experiment as iv_experiment
import smuniversal_lab_suite.experiments.settling_check as settling_check
import smuniversal_lab_suite.experiments.vanderpauw.experiment as vdp_experiment
from smuniversal_lab_suite.core.base_app import LabApp
from smuniversal_lab_suite.core.gui import settling_window
from smuniversal_lab_suite.core.run_control import Outcome
from smuniversal_lab_suite.core.transports.null_transport import NullTransport
from smuniversal_lab_suite.experiments.iv_sweep.experiment import (
    IVSweepExperiment,
)
from smuniversal_lab_suite.experiments.settling_check import SETTLING_COLUMNS
from smuniversal_lab_suite.experiments.vanderpauw.experiment import (
    VanDerPauwExperiment,
)

TAU_S = 0.05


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
def dialogs(monkeypatch):
    recorder = DialogRecorder()
    for module in (base_app, base_experiment, four_contact, iv_experiment,
                   settling_check, vdp_experiment):
        monkeypatch.setattr(module, "messagebox", recorder)
    return recorder


@pytest.fixture(autouse=True)
def _quick(monkeypatch):
    """A short hold at zero and a short minimum record, so a check of a
    50 ms sample takes about a second rather than four."""
    monkeypatch.setattr(settling_check.SettlingCheckMixin,
                        "SETTLING_ZERO_HOLD_S", 0.1)
    monkeypatch.setattr(settling_check.SettlingCheckMixin,
                        "SETTLING_MIN_S", 0.5)


def _app(experiment_cls, tau=TAU_S):
    root = tk.Tk()
    app = LabApp(root, experiment_cls)
    app.connect_role("source", NullTransport(), "demo")
    smu = app.instruments["source"]
    smu.settling_tau_s = tau
    smu.noise_fraction = 1e-5
    root.update()
    return root, app, app.experiment, smu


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


def _check_now(exp, root, app):
    """Press the button and run the check on this thread."""
    app.run_in_background = lambda fn, on_error=None: fn()
    exp.settling_pressed()
    _drain(root, app)
    return exp._settling_window


def _iv_form(exp):
    exp.mode_var.set("current")
    exp.on_mode_changed()
    exp.start_var.set("-1e-3")
    exp.stop_var.set("1e-3")
    exp.points_var.set("5")
    exp.delay_var.set("0.01")
    exp.compliance_var.set("10")
    exp.dataset_var.set("slow")
    exp.sample_name_var.set("slow_film")


def test_iv_finds_tau_and_use_fills_the_delay(check):
    root, app, exp, smu = _app(IVSweepExperiment)
    try:
        _iv_form(exp)
        window = _check_now(exp, root, app)
        record = exp.settling_record
        check("a result was kept", record is not None)
        check("tau is the sample's",
              record.tau_s == pytest.approx(TAU_S, rel=0.3),
              str(record.tau_s))
        check("the Delay is about 7 tau",
              record.delay_s == pytest.approx(TAU_S * 6.9, rel=0.35),
              str(record.delay_s))
        check("nothing went in the table", not exp.tree.get_children())
        check("the output is off", not smu._output_on)
        check("Use is offered",
              str(window.use_btn.cget("state")) == "normal")

        exp.start_delay_var.set("0")
        window.use_btn.invoke()
        check("Delay filled", float(exp.delay_var.get()) == record.delay_s,
              exp.delay_var.get())
        check("a shorter Start delay raised to it",
              float(exp.start_delay_var.get()) == record.delay_s)
        exp.start_delay_var.set("5")
        window.use_btn.invoke()
        check("a longer Start delay is never lowered",
              exp.start_delay_var.get() == "5")

        params = exp._sweep_params()
        exp._check_limits(params)
        exp._do_single(params)
        _drain(root, app)
        meta = exp.run_store.all_runs()[-1].metadata
        check("the run carries the check's tau",
              meta.get("settling_tau_s") == record.tau_s,
              str({k: meta.get(k) for k in SETTLING_COLUMNS}))
        check("and its Delay",
              meta.get("settling_delay_s") == record.delay_s)
        check("and the target", meta.get("settling_target") == 1e-3)
    finally:
        _close(root, app)


def test_van_der_pauw_records_per_position(check, dialogs):
    root, app, exp, smu = _app(VanDerPauwExperiment)
    try:
        exp.sample_name_var.set("vdp_slow")
        exp.thickness_entry_var.set("180 um")
        exp.contact_check_var.set(False)
        exp.pos_var.set("A")
        exp.start_var.set("-100u")
        exp.stop_var.set("100u")
        exp.vlim_var.set("10")
        window = _check_now(exp, root, app)
        check("the switch box was asked for",
              any("switch box" in (message or "")
                  for _kind, _title, message in dialogs.calls))
        record = exp.settling_record
        check("a result for PosA", record is not None
              and record.position == "A", repr(record))
        check("tau is the sample's",
              record.tau_s == pytest.approx(TAU_S, rel=0.3),
              str(record.tau_s))
        check("the window says what it found",
              "tau" in window.status_var.get(), window.status_var.get())
        check("the output is off", not smu._output_on)

        smu.settling_tau_s = 0.0      # the runs themselves need not lag
        run_vdp(exp, root, "A", points=3)
        run_vdp(exp, root, "B", points=3)
        runs = exp.run_store.all_runs()
        a, b = runs[-2].metadata, runs[-1].metadata
        check("PosA carries the check",
              a.get("settling_tau_s") == record.tau_s, str(a))
        check("PosB carries it empty",
              all(b.get(k) == "" for k in SETTLING_COLUMNS),
              str({k: b.get(k) for k in SETTLING_COLUMNS}))
    finally:
        _close(root, app)


def test_stop_keeps_what_was_read(check):
    root, app, exp, smu = _app(IVSweepExperiment, tau=2.0)
    try:
        _iv_form(exp)
        request = exp.settling_request()
        window = settling_window.show(exp, request)
        worker = threading.Thread(
            target=lambda: exp._do_settling(request, window), daemon=True)
        worker.start()
        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline:
            root.update()
            time.sleep(0.01)
        exp.stop_pressed()
        while worker.is_alive():
            root.update()
            time.sleep(0.01)
        _drain(root, app)

        record = exp.settling_record
        check("a result was kept", record is not None)
        check("flagged as stopped early",
              record is not None and "stopped early" in record.note,
              repr(record))
        check("and as not settled",
              record is not None and "did not settle" in record.note)
        check("the output is off", not smu._output_on)
        check("the event log has it as cancelled",
              exp.run_controller.last_status.outcome is Outcome.CANCELLED,
              str(exp.run_controller.last_status))
        check("the window says it was stopped",
              "Stopped early" in window.status_var.get())
    finally:
        _close(root, app)


def test_the_compliance_limit_ends_the_check(check):
    root, app, exp, smu = _app(IVSweepExperiment)
    try:
        _iv_form(exp)
        exp.compliance_var.set("0.5")      # 1 mA into 1 kOhm needs 1 V
        window = _check_now(exp, root, app)
        check("no result", exp.settling_record is None)
        check("the window names the limit",
              "compliance" in window.status_var.get(),
              window.status_var.get())
        check("Use is not offered",
              str(window.use_btn.cget("state")) == "disabled")
        check("the output is off", not smu._output_on)
    finally:
        _close(root, app)


def test_a_fast_sample_does_not_limit_the_delay(check):
    root, app, exp, smu = _app(IVSweepExperiment, tau=1e-6)
    try:
        _iv_form(exp)
        _check_now(exp, root, app)
        record = exp.settling_record
        check("a result was kept", record is not None)
        check("settled before the first reading",
              "settled before the first reading" in record.note,
              record.note)
        check("the suggestion is the first reading's time - small",
              record.delay_s is not None and record.delay_s < 0.1,
              str(record.delay_s))
    finally:
        _close(root, app)
