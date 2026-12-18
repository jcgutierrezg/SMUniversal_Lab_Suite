"""
The settling check, behind the Settling... button: how long this
sample takes to follow a step, and the Delay that follows from it.

On demand, from a button beside the Delay box - not a gate before every
run, as the contact check is. Settling belongs to the sample and its
wiring, not to one run, so it is measured once when a sample goes on and
again when something changes.

What a check does
-----------------
Configured exactly as the tab's run would be - the same function,
ranges, compliance, sense and integration time, through the experiment's
own configure step - the output comes on at zero and holds there for
`SETTLING_ZERO_HOLD_S`. The source then steps to the sweep's largest
level and the measured quantity is read as fast as the instrument
allows, each reading timed from the step to its start. The readings are
drawn as they arrive in the settling window, and analysed every redraw
(`core/settling.py`) until they have settled with a tail half as long
again behind them, or `SETTLING_MAX_S` passes. Then the output goes off.

The step goes to the sweep's peak because that is the step a run's
Start delay has to settle - from zero to the far end - and the largest
signal above the noise. Nothing is reconfigured on a live output.

Stop ends a check early and analyses what was read: on a sample whose
tau is tens of seconds, half a record is worth having. The run is still
recorded as cancelled in the event log, because it was.

What a check leaves behind
--------------------------
Nothing in the results table: a check is not a measurement of the
sample's resistance. The result is shown, logged to the console, and
kept on the tab as `settling_record`. Every later run of the same sample
- and, on Van der Pauw and Hall, the same switch-box position - carries
its tau, its suggested Delay, the target and any flags in four
`settling_*` columns, so a file says what its Delay was chosen from. A
run of another sample or position carries them empty.

"Use" fills the Delay box with the suggested wait, and raises the
Start delay to it if the Start delay is shorter. The Start delay is
never lowered: it also covers the instrument's own output-on transient,
which this check does not measure.
"""
import math
import time
from dataclasses import dataclass
from tkinter import messagebox

from smuniversal_lab_suite.core.clamping import LIMIT_FRACTION
from smuniversal_lab_suite.core.event_log import sample_identity
from smuniversal_lab_suite.core.gui import plot_panel, settling_window
from smuniversal_lab_suite.core.run_control import RunCancelled
from smuniversal_lab_suite.core.settling import (
    MIN_POINTS,
    TARGET,
    analyse,
    describe,
    enough,
)
from smuniversal_lab_suite.core.validation import ValidationError

#: The columns every run of a tab with the check carries, in this order.
SETTLING_COLUMNS = ("settling_tau_s", "settling_delay_s",
                    "settling_target", "settling_note")


class SettlingAtLimit(RuntimeError):
    """The step drove the reading to the compliance limit. Its own class
    so the window can say so plainly, without a second dialog."""


@dataclass(frozen=True)
class SettlingRequest:
    """One check, frozen at the button press like a run's parameters.

    `sweep` is the tab's own run parameters, read from the same form,
    so the check is configured exactly as a run would be. `compliance`
    is in the measured unit: volts when sourcing current, amps when
    sourcing voltage.
    """
    sample: object
    sweep: object
    mode: str
    level: float
    compliance: float
    position: str
    label: str
    target: float = TARGET
    #: Marks the run as a check, for the progress bar and Stop.
    settling_check: bool = True

    @property
    def measured_unit(self):
        return "A" if self.mode == "voltage" else "V"

    @property
    def sourced_unit(self):
        return "V" if self.mode == "voltage" else "A"


@dataclass(frozen=True)
class SettlingRecord:
    """A finished check, as later runs carry it."""
    sample_id: str
    position: str
    label: str
    tau_s: float | None
    delay_s: float | None
    target: float
    note: str

    def columns(self):
        return {
            "settling_tau_s": "" if self.tau_s is None else self.tau_s,
            "settling_delay_s": ("" if self.delay_s is None
                                 else self.delay_s),
            "settling_target": self.target,
            "settling_note": self.note,
        }


def _position_of(parameters):
    """A run's switch-box position, from either parameter shape: the
    four-contact dataclasses carry one, the IV sweep's dict does not."""
    if isinstance(parameters, dict):
        return str(parameters.get("position", "") or "")
    return str(getattr(parameters, "position", "") or "")


class SettlingCheckMixin:
    """The check, for a tab that sweeps one source. See the module
    docstring. The tab provides three hooks: `settling_request`,
    `settling_confirm` and `settling_prepare`."""

    #: Longest a check reads for, in seconds. Stop ends it sooner.
    SETTLING_MAX_S = 300.0
    #: Shortest record, so a sample that settles before the first
    #: reading is still watched long enough to see it stay there.
    SETTLING_MIN_S = 3.0
    #: Time at zero before the step, for the output-on transient.
    SETTLING_ZERO_HOLD_S = 1.0
    #: Readings in a row with no number before a check gives up.
    SETTLING_MAX_MISSES = 5

    #: The last finished check on this tab; see `settling_columns`.
    settling_record = None
    _settling_window = None

    # ---- the hooks -----------------------------------------------------
    def settling_request(self):
        """A `SettlingRequest` from the form. Main thread. Raises
        `ValidationError` or `ValueError` on a form a run would refuse,
        and any limit error the run's own gate raises."""
        raise NotImplementedError

    def settling_confirm(self, request):
        """The operator's go-ahead - switch box, terminal voltage.
        Main thread. False cancels."""
        return True

    def settling_prepare(self, run, smu, request):
        """Configure as a run would, bring the output on at zero and
        call `run.start()`. Background thread."""
        raise NotImplementedError

    # ---- the button ----------------------------------------------------
    def settling_pressed(self):
        """The Settling... button. Main thread."""
        if self.run_in_progress():
            messagebox.showinfo("Already running",
                                "A measurement is already in progress.")
            return
        if self.refuse_if_sibling_busy():
            return
        if not self.app.is_connected("source"):
            messagebox.showwarning("Not connected", "Connect the SMU first.")
            return
        try:
            request = self.settling_request()
        except (ValidationError, ValueError) as e:
            messagebox.showerror("Invalid setup", str(e))
            return
        except Exception as e:
            self.log("Refused:", e)
            messagebox.showerror("Outside instrument limits", str(e))
            return
        if not self.settling_confirm(request):
            self.log("User cancelled settling check")
            return
        window = settling_window.show(self, request)
        self.log(f"Settling check {request.label}: stepping 0 -> "
                 f"{request.level:g} {request.sourced_unit}")
        self.app.run_in_background(
            self.app.guard_run(lambda: self._do_settling(request, window)))

    def stop_pressed(self):
        """Stop ends a check early and keeps what it read; a run's Stop
        is unchanged."""
        run = self.run_controller.active_run
        if run is not None and getattr(run.parameters, "settling_check",
                                       False):
            if self.cancel_run("operator stopped the settling check"):
                self.progress_var.set(
                    "Stopping - analysing the readings so far...")
                self.log("Stop pressed: settling check ends, output off")
            return
        super().stop_pressed()

    # ---- the worker ------------------------------------------------------
    def _do_settling(self, request, window):
        """One check. Background thread."""
        times, values = [], []
        try:
            with self.begin_run(parameters=request,
                                metadata={"check": "settling"}) as run:
                run.on_cleanup(lambda: self.app.ui(self._end_run))
                run.enter(self.app.claim_instrument("source", run.run_id))
                smu = self.instrument("source")
                self.app.ui(self._enter_run_ui)
                stopped = False
                try:
                    try:
                        self.settling_prepare(run, smu, request)
                        self._settling_read(run, smu, request, window,
                                            times, values)
                    except RunCancelled:
                        if not run.token.is_cancelled:
                            raise          # an obsolete worker: not ours
                        stopped = True
                finally:
                    report = run.confirm_shutdown(smu, log=self.log)
                    self.app.ui(self.set_lamp, False)
                    if report.uncertain:
                        self.app.report_uncertain_shutdown("source", report)

                result = (analyse(times, values, request.target)
                          if len(times) >= MIN_POINTS else None)
                if stopped:
                    # Recorded as cancelled on the way out of the block;
                    # the readings are still worth showing.
                    self.app.ui(self._settling_done, request, result,
                                window, times, values, True)
                    return
                try:
                    run.commit(result, lambda committed: self.app.ui(
                        self._settling_done, request, committed, window,
                        times, values, False))
                except RunCancelled:
                    # Stop pressed between the last reading and the
                    # commit: the readings are all there, so they are
                    # shown as a stopped check's would be.
                    self.app.ui(self._settling_done, request, result,
                                window, times, values, True)
                    raise
        except SettlingAtLimit as e:
            self.log("Settling check:", e)
            self.app.ui(window.failed, str(e))
        except Exception as e:
            self.app.ui(window.failed, f"The check failed: {e}")
            raise

    def _settling_set(self, smu, mode, level):
        if mode == "voltage":
            smu.set_voltage_level(level)
        else:
            smu.set_current_level(level)

    def _settling_read(self, run, smu, request, window, times, values):
        """Hold zero, step, and read until settled or out of time.
        Background thread, output on."""
        run.sleep(self.SETTLING_ZERO_HOLD_S, stage="settling: at zero")
        run.checkpoint("settling: step")
        self._settling_set(smu, request.mode, request.level)
        stepped = time.monotonic()
        posted = None
        result = None
        misses = 0
        while True:
            run.checkpoint("settling")
            began = time.monotonic() - stepped
            voltage, current = smu.measure()
            value = current if request.mode == "voltage" else voltage
            if value is None or not math.isfinite(value):
                misses += 1
                if misses >= self.SETTLING_MAX_MISSES:
                    raise RuntimeError(
                        f"{misses} readings in a row came back empty")
                continue
            misses = 0
            if abs(value) >= LIMIT_FRACTION * abs(request.compliance):
                raise SettlingAtLimit(
                    f"at {request.level:g} {request.sourced_unit} the "
                    f"reading reached the {abs(request.compliance):g} "
                    f"{request.measured_unit} compliance limit, so there "
                    f"is no settling to time. Check the contacts, or "
                    f"raise the limit or lower the level, and measure "
                    f"again.")
            times.append(began)
            values.append(value)
            run.add_reading({"t_s": began, request.measured_unit: value})

            now = time.monotonic()
            done = began >= self.SETTLING_MAX_S
            if posted is None or now - posted >= plot_panel.LIVE_INTERVAL_S \
                    or done:
                posted = now
                if len(times) >= MIN_POINTS:
                    result = analyse(times, values, request.target)
                self.app.ui(window.update, list(times), list(values), result)
                self.app.ui(self.progress_var.set,
                            self._settling_progress(began, len(times),
                                                    result))
                done = done or enough(result, self.SETTLING_MIN_S)
            if done:
                return

    @staticmethod
    def _settling_progress(seconds, count, result):
        text = f"Settling: {seconds:.1f} s, {count} readings"
        if result is not None and result.tau_s is not None:
            text += f", tau about {result.tau_s:.3g} s"
        return text

    # ---- the result ------------------------------------------------------
    def _settling_done(self, request, result, window, times, values,
                       stopped):
        """Show, log and keep a finished check. Main thread."""
        for line in describe(result, request.label,
                             request.measured_unit):
            self.log(line)
        if result is not None:
            self.settling_record = SettlingRecord(
                sample_id=getattr(request.sample, "sample_id", "") or "",
                position=request.position,
                label=request.label,
                tau_s=result.tau_s,
                delay_s=result.suggested_delay_s,
                target=result.target,
                note="; ".join((["stopped early"] if stopped else [])
                               + result.notes()))
        window.finished(times, values, result, stopped)

    def apply_settling(self, result):
        """The window's Use button: fill Delay, raise Start delay. Main
        thread."""
        delay = result.suggested_delay_s
        if delay is None:
            return
        self.delay_var.set(f"{delay:g}")
        try:
            start = self.parse_start_delay()
        except (ValidationError, ValueError):
            start = None
        if start is None or start < delay:
            self.start_delay_var.set(f"{delay:g}")
            self.log(f"Delay and Start delay set to {delay:g} s from the "
                     f"settling check")
        else:
            self.log(f"Delay set to {delay:g} s from the settling check; "
                     f"Start delay kept at {start:g} s")

    # ---- what later runs carry ---------------------------------------------
    def settling_columns(self, parameters):
        """The `settling_*` columns for a run starting with
        `parameters`: the last check's, when it was of the same sample
        and position, otherwise empty."""
        if getattr(parameters, "settling_check", False):
            return {}
        blank = dict.fromkeys(SETTLING_COLUMNS, "")
        record = self.settling_record
        if record is None:
            return blank
        if record.sample_id != sample_identity(parameters) \
                or record.position != _position_of(parameters):
            return blank
        return record.columns()

    @staticmethod
    def run_settling_columns(run):
        """The `settling_*` entries `begin_run` stamped on `run`, for an
        experiment that builds its record's metadata by hand."""
        return {k: v for k, v in run.metadata.items()
                if k.startswith("settling_")}
