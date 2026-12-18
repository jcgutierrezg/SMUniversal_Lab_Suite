"""
IV sweep - linear voltage or current sweeps, with optional long bias.

This is the three IV scripts merged into one experiment:

    IV_Meas_2611A_-_Basic.py         voltage_sweep
    IV_Meas_2611A_-_Development.py   + linear fit (resistance, R²)
    IV_Meas_2611A_-_Improved.py      byte-identical to Development
    IV_Meas_2611A_-_Long_bias.py     + current_sweep, bias modes,
                                       periodic runs

They were additive versions of one program, not three different
measurements, so they collapse into one experiment with optional panels
rather than three subclasses. Remove build_periodic_panel from PANELS
and what's left is Basic; the sequencing code doesn't change either way.

Sequence per sweep:
    1. Configure source function, compliance and range for the mode
    2. Output ON (skipped if a bias hold already has it on)
    3. Start the sweep into a buffer - stepped from the PC by the driver
       (`sweep_kind` "software"), or the instrument's own sweep on a
       driver that declares "hardware"
    4. Poll the buffer until every point has landed
    5. Read back the sourced levels and the measured values
    6. Fit a line, derive resistance and R²
    7. Output OFF (skipped if a bias hold should keep it on)

Deviations from the originals are marked `# DEVIATION` and listed in
docs/experiments/iv-sweep.md. The significant one is step 4.
"""
import datetime
import time
from tkinter import messagebox

from smuniversal_lab_suite.core.gui.equations import number
from smuniversal_lab_suite.core.gui.plot_panel import (
    LiveFeed,
    build_plot_panel,
    draw_datasets,
    end_live,
    rows_to_plot,
)
from smuniversal_lab_suite.core.gui.run_controls import build_run_controls
from smuniversal_lab_suite.core.gui.widgets import (
    apply_compliance,
    apply_high_z,
    apply_nplc,
    apply_remote_sense,
    compliance_label_text,
    compliance_values,
    measure_range_for,
    parse_nplc,
    refresh_high_z,
    refresh_nplc,
    refresh_remote_sense,
    refresh_source_modes,
    require_source_mode,
    settle_compliance,
)
from smuniversal_lab_suite.core.limits import parse_si
from smuniversal_lab_suite.core.progress import (
    RunEstimate,
    seconds_per_reading,
)
from smuniversal_lab_suite.core.ranges import RangePlan
from smuniversal_lab_suite.core.run_store import Run
from smuniversal_lab_suite.core.validation import whole_number
from smuniversal_lab_suite.experiments.base_experiment import Experiment
from smuniversal_lab_suite.experiments.settling_check import (
    SettlingCheckMixin,
    SettlingRequest,
)

from .iv_math import EQUATIONS, fit_sweep
from .panels.mode_panel import (
    FALLBACK_CURRENT_COMPLIANCE,
    FALLBACK_VOLTAGE_COMPLIANCE,
    build_mode_panel,
)
from .panels.periodic_panel import STANDBY_MODES, build_periodic_panel
from .panels.results_panel import build_results_panel
from .panels.setup_panel import build_setup_panel

# How long to wait for a sweep beyond its nominal duration before giving
# up. The nominal duration is points x delay; instruments add ranging and
# settling on top, and the original applied a flat 1.30 factor to cover
# it. That factor is kept as the *expected* time for progress reporting,
# but the hard ceiling is deliberately looser - a sweep that runs 20%
# long should finish, not be abandoned one point from the end.
SWEEP_TIMEOUT_FACTOR = 4.0
SWEEP_TIMEOUT_FLOOR_S = 30.0

# Cap on how often the buffer is polled. Fast enough to feel responsive,
# slow enough not to flood a GPIB link during a long sweep.
MIN_POLL_INTERVAL_S = 0.1
MAX_POLL_INTERVAL_S = 1.0

class IVSweepExperiment(SettlingCheckMixin, Experiment):
    NAME = "IV sweep - voltage/current sweeps and long bias"
    GUIDE_PAGE = "guide/windows/iv-sweep/"
    THEME_KEY = "iv_sweep"

    ROLES = {"source": "SMU"}

    # An SMU that measures only the quantity it is not sourcing - the
    # Keithley 236 - runs a sweep here as any other: the sweep records
    # the level it commanded on the sourced axis, which is what it does
    # wherever an instrument reports no measurement of it.
    ROLE_ACCEPTS = {"source": ("sourced_quantity_not_measured",)}

    CSV_SLUG = "iv_sweep"
    CSV_TITLE = "IV sweep"

    # The hot/cold stage is app-level: one window, one
    # serial port, one controller. `build_temp_panel` is no longer in
    # PANELS for that reason.
    USES_TEMP_STAGE = True

    EQUATIONS = EQUATIONS

    PANELS = [
        build_mode_panel,        # col_left  - what the SMU sources
        build_setup_panel,       # col_mid   - what to run
        build_periodic_panel,    # col_mid   - optional: long bias
        build_run_controls,      # col_mid   - Run / Stop
        build_results_panel,     # col_right - what came out
        build_plot_panel,        # col_right - what came out, drawn
    ]

    def __init__(self, app):
        super().__init__(app)
        # Mirrors mode_var, so a mode change refused mid-run can be put
        # back without reading the widget that was just changed.
        self._active_mode = "voltage"
        # Treeview item id -> plot dataset. Keyed the same way the run
        # store is, so deleting a row drops its curve from the plot too.
        self._datasets = {}
        self._calculated = {}
        # What `regulation_report()` said about each sweep of the run in
        # flight. Filled on the worker, shown and emptied at the commit.
        self._regulation_messages = []

    # ---- setup once the widgets exist ----
    def on_panels_built(self):
        """Apply the initial mode labelling and draw the empty axes."""
        self.on_mode_changed()
        self.on_standby_changed()

    # ---- driver-aware setup ----
    def on_connected(self, role, driver):
        """Repopulate compliance choices from the connected instrument,
        and check up front that it can sweep at all.

        Checking here rather than at Run means an instrument without a
        sweep implementation says so while you're still setting up,
        instead of failing after you've committed a sample to it.
        """
        kind = driver.sweep_kind()
        if kind == "hardware":
            self.log(f"{driver.DISPLAY_NAME}: hardware sweep "
                     f"(instrument timebase)")
        else:
            self.log(f"{driver.DISPLAY_NAME}: software sweep - levels are "
                     f"set point by point from the PC, so per-point timing "
                     f"depends on bus latency. Levels and readings are "
                     f"unaffected.")

        # Some drivers work out their sweep kind by asking the
        # instrument rather than declaring it, and have something to say
        # about how that went. Optional, so absence isn't an error.
        note = getattr(driver, "sweep_note", None)
        if callable(note):
            try:
                text = note()
            except Exception:
                text = ""
            if text:
                self.log(f"{driver.DISPLAY_NAME}: {text}")

        self._refresh_compliance_values(driver, keep_typed=True)
        self._refresh_capabilities(driver)
        self.log(f"Ranges loaded from {driver.DISPLAY_NAME}")

    def _refresh_capabilities(self, driver=None):
        """Enable or grey out the optional controls according to what
        the connected instrument actually has.

        Greying out rather than hiding: a control that vanishes leaves
        the operator wondering whether they imagined it, whereas a
        disabled one reading 'n/a' says plainly that this instrument
        has no such setting.
        """
        if driver is None:
            driver = self.app.instruments.get("source")
        if driver is None:
            return

        if refresh_source_modes(self.mode_radios, self.mode_var, driver,
                                self.log):
            self.on_mode_changed()
        # A held current between sweeps needs a current source.
        standby = [mode for mode in STANDBY_MODES
                   if mode != "Bias current"
                   or "current" in driver.source_functions()]
        self.standby_combo.config(values=standby)
        if self.standby_var.get() not in standby:
            self.standby_var.set("Remain idle")

        refresh_nplc(self.nplc_combo, self.nplc_var, driver, self.log)
        refresh_high_z(self.high_z_check, self.high_z_var, driver, self.log)
        refresh_remote_sense(self.remote_sense_check, self.remote_sense_var,
                             driver, self.log)

        if driver.supports_ovp():
            self.ovp_combo.config(state="readonly")
            self.ovp_combo["values"] = list(driver.OVP_CHOICES)
            if self.ovp_var.get() not in driver.OVP_CHOICES:
                # First entry is the safe default by convention.
                self.ovp_var.set(driver.OVP_CHOICES[0])
        else:
            self.ovp_combo.config(state="disabled")
            self.ovp_var.set("n/a")

    def _refresh_compliance_values(self, driver=None, keep_typed=False):
        """Fill the compliance dropdown with values the connected
        instrument can actually reach, in the units the current mode
        needs. `keep_typed` at Connect, where the quantity is unchanged
        and the operator's value should survive - see
        `settle_compliance()`."""
        if driver is None:
            driver = self.app.instruments.get("source")
        if driver is None or driver.LIMITS is None:
            return

        mode = self.mode_var.get()
        values, menu = compliance_values(
            driver, mode, FALLBACK_CURRENT_COMPLIANCE if mode == "voltage"
            else FALLBACK_VOLTAGE_COMPLIANCE)
        self.compliance_combo.config(values=values,
                                     state="readonly" if menu else "normal")
        # A menu is ordered safest first; a range list is not, and its
        # middle is the long-standing starting point.
        settle_compliance(self.compliance_var, values, menu,
                          keep_typed=keep_typed, log=self.log,
                          instrument=driver.DISPLAY_NAME)

    # ---- mode handling ----
    def on_mode_changed(self):
        """Relabel every field that means a different quantity in the
        other mode, and reset the plot axes.

        Refused mid-run: changing the source function while the output
        is live is exactly the transition the original's mode lock was
        trying to prevent.
        """
        if self.run_in_progress():
            messagebox.showwarning(
                "Measurement running",
                "Stop the measurement before changing sweep mode.")
            # put the radio button back where it was
            self.mode_var.set(self._active_mode)
            return

        mode = self.mode_var.get()
        self._active_mode = mode

        if mode == "voltage":
            self.start_label.config(text="Start voltage (V):")
            self.stop_label.config(text="Stop voltage (V):")
        else:
            self.start_label.config(text="Start current (A):")
            self.stop_label.config(text="Stop current (A):")

        # The field is a compliance on an instrument that has one and a
        # measurement range on one that does not, and it must say which.
        label, note = compliance_label_text(
            self.app.instruments.get("source"), mode)
        self.compliance_label.config(text=label)
        if getattr(self, "compliance_note", None) is not None:
            self.compliance_note.config(text=note)

        self._refresh_compliance_values()
        self.on_standby_changed()
        self.refresh_plot()
        self.log(f"Sweep mode: source {mode}")

    def on_standby_changed(self):
        """Relabel the bias entry for the selected standby mode."""
        if not hasattr(self, "bias_label"):
            return
        standby = self.standby_var.get()
        if standby == "Bias voltage":
            self.bias_label.config(text="Bias level (V):")
        elif standby == "Bias current":
            self.bias_label.config(text="Bias level (A):")
        else:
            self.bias_label.config(text="Bias level (unused):")

    # ---- input parsing ----
    def _sweep_params(self):
        """Read and validate the sweep form.

        Returns a dict, or raises ValueError with a message meant for a
        dialog. Validating in one place means the periodic run and the
        single run can't disagree about what counts as valid.
        """
        try:
            start = float(parse_si(self.start_var.get()))
            stop = float(parse_si(self.stop_var.get()))
        except Exception:
            raise ValueError("Start and stop must be numbers.") from None

        if start == stop:
            # The originals had a whole second code path for this: a
            # single-point 'sweep' that just measured once. It is
            # dropped. A one-point IV curve is not a sweep, the branch
            # was reachable only by accident, and Development's version
            # of it crashed on a float/string concatenation the moment
            # anyone tried.                                # DEVIATION 5
            raise ValueError(
                "Start and stop must differ.\n\n"
                "Use Van der Pauw or Hall for single-point measurements.")

        # `whole_number` refuses 10.7 rather than truncating it to 10:
        # a count the operator did not type is a sweep they did not ask
        # for (house rule 6).
        points = whole_number(
            self.points_var.get(), "Points", minimum=2,
            reason="A sweep needs at least two points.")

        try:
            delay = float(self.delay_var.get())
        except Exception:
            raise ValueError("Delay must be a number.") from None
        if delay < 0:
            raise ValueError("Delay cannot be negative.")

        start_delay = self.parse_start_delay()

        repeats = whole_number(self.runs_var.get(), "Repeats", minimum=1)

        try:
            compliance = float(parse_si(self.compliance_var.get()))
        except Exception:
            raise ValueError("Compliance must be a number.") from None
        if compliance <= 0:
            raise ValueError("Compliance must be positive.")

        # Both optional: the field reads "n/a" when the connected
        # instrument has no such control, and None here means "leave the
        # instrument alone" rather than "send a default", which would
        # overwrite whatever the operator set on the front panel.
        nplc = parse_nplc(self.nplc_var)
        high_z = bool(self.high_z_var.get())

        ovp = self.ovp_var.get().strip()
        if not ovp or ovp.lower() == "n/a":
            ovp = None

        return {
            "mode": self.mode_var.get(),
            # Captured here, on the main thread, at the Run press - not
            # read again when each sweep finishes.
            #
            # It used to be read at the end of every sweep, by
            # `_finish_sweep` calling `current_sample_name()` on the
            # worker. That breaks house rule 10 - a derived value must
            # carry the provenance of the sample it was measured on.
            # Two things were wrong with it:
            #
            #   * a Tk variable was being read from a worker thread,
            #     which usually works and then does not;
            #   * retyping the sample-name box mid-run re-filed the
            #     remaining sweeps under the new name. A periodic run
            #     could put its cycles under two different samples, with
            #     nothing logged and no error. House rule 11 exists
            #     because operators do retype that box.
            #
            # A frozen `SampleRef` says what was true when the
            # measurement happened, which is the only thing a stored run
            # can honestly claim.
            "sample": self.current_sample_ref(),
            "start": start,
            "stop": stop,
            "points": points,
            "delay": delay,
            "start_delay": start_delay,
            "repeats": repeats,
            "compliance": compliance,
            "dataset": (self.dataset_var.get() or "run").strip(),
            "remote_sense": bool(self.remote_sense_var.get()),
            "do_fit": bool(self.do_fit_var.get()),
            "nplc": nplc,
            "ovp": ovp,
            "high_z_off": high_z,
        }

    def _periodic_params(self):
        """Read and validate the periodic form. Raises ValueError."""
        cycles = whole_number(self.cycles_var.get(), "Cycles", minimum=1)

        try:
            period = float(self.period_var.get())
        except Exception:
            raise ValueError("Cycle period must be a number.") from None
        if period < 0:
            raise ValueError("Cycle period cannot be negative.")

        standby = self.standby_var.get()
        if standby == "Bias current":
            require_source_mode(self.app.instruments.get("source"),
                                "current")
        bias = 0.0
        if standby in ("Bias voltage", "Bias current"):
            try:
                bias = float(parse_si(self.bias_var.get()))
            except Exception:
                raise ValueError("Bias level must be a number.") from None

        return {"cycles": cycles, "period": period,
                "standby": standby, "bias": bias}

    # ---- the limit gate ----
    def _check_limits(self, params):
        """Run both ends of the sweep past the instrument's declared
        envelope before anything is sourced.

        Both ends, because a sweep from -1 V to +25 V is legal at the
        start and not at the end. Checking only the start value would
        pass it.
        """
        mode = params["mode"]
        require_source_mode(self.app.instruments.get("source"), mode)
        self._check_point_delay(mode, params["delay"])
        for level in (params["start"], params["stop"]):
            if mode == "voltage":
                self.app.check_source_point(
                    "source", voltage=level, current=params["compliance"],
                    sourcing="voltage")
            else:
                self.app.check_source_point(
                    "source", current=level, voltage=params["compliance"],
                    sourcing="current")

    def _check_point_delay(self, mode, delay_s):
        """Refuse a per-point delay shorter than the instrument can use.

        Asked of the driver, like every other capability: one that
        declares `minimum_point_delay()` says how long it needs between
        a new level and a reading that describes it. Stepped faster, a
        sweep records the instrument on its way to each level, in a
        file that looks like any other - the 72-13200 at 0.1 s a point
        returned a reading from between two levels.

        Refused rather than raised to the minimum: the delay is
        recorded with the run, and a file saying 0.1 s for a sweep
        taken at 0.45 s would be its own fault.
        """
        driver = self.app.instruments.get("source")
        minimum_for = getattr(driver, "minimum_point_delay", None)
        if not callable(minimum_for):
            return
        minimum = float(minimum_for(mode) or 0.0)
        if delay_s + 1e-9 < minimum:
            raise ValueError(
                f"Delay {delay_s:g} s is shorter than the {minimum:g} s "
                f"the {driver.DISPLAY_NAME} needs per point.\n\n"
                f"It takes that long to settle on a new level and to "
                f"refresh its reading, so a faster sweep records points "
                f"taken between levels. Set Delay to {minimum:g} s or "
                f"more.")

    def _note_regulation(self, smu, params, label, points, sourced,
                         measured):
        """Ask the driver whether the sweep reached its levels.

        Only an instrument that can fall short without saying so
        declares `regulation_report()`. An electronic load does: it
        completes the sweep and reports whatever is across its
        terminals, so a run it could not carry out looks like one it
        did.
        """
        report = getattr(smu, "regulation_report", None)
        if not callable(report) or not sourced:
            return
        mode = params["mode"]
        step = (params["stop"] - params["start"]) / (points - 1)
        asked = [params["start"] + step * i for i in range(len(sourced))]
        volts, amps = ((sourced, measured) if mode == "voltage"
                       else (measured, sourced))
        try:
            text = report(mode, asked, volts, amps)
        except Exception as exc:
            self.log(f"{label}: regulation check failed ({exc})")
            return
        if text:
            self.log(f"WARNING: {label}: {text}")
            self._regulation_messages.append(
                f"{params['sample'].label} {label}: {text}.")

    # ---- run: single ----
    def run_pressed(self):
        """Run button: validate, gate, then sweep on a background
        thread."""
        if not self._ready_to_run():
            return
        try:
            params = self._sweep_params()
            self._check_limits(params)
        except ValueError as e:
            messagebox.showerror("Invalid setup", str(e))
            return
        except Exception as e:
            self.log("Refused:", e)
            messagebox.showerror("Outside instrument limits", str(e))
            return

        if not self.confirm_terminal_voltage(self._terminal_voltage(params)):
            return

        self._run_estimate_s = self._estimate_single(params)
        self.app.run_in_background(
            self.app.guard_run(lambda: self._do_single(params)))

    def run_periodic_pressed(self):
        """Run periodic: the long-bias sequence."""
        if not self._ready_to_run():
            return
        try:
            params = self._sweep_params()
            periodic = self._periodic_params()
            self._check_limits(params)
            if periodic["standby"] == "Bias voltage":
                self.app.check_source_point("source",
                                            voltage=periodic["bias"],
                                            sourcing="voltage")
            elif periodic["standby"] == "Bias current":
                self.app.check_source_point("source",
                                            current=periodic["bias"],
                                            sourcing="current")
        except ValueError as e:
            messagebox.showerror("Invalid setup", str(e))
            return
        except Exception as e:
            self.log("Refused:", e)
            messagebox.showerror("Outside instrument limits", str(e))
            return

        if not self.confirm_terminal_voltage(
                self._terminal_voltage(params, periodic)):
            return

        if not self._confirm_bias_interruption(params, periodic):
            return

        total = self._estimate_total(params, periodic)
        minutes, seconds = divmod(int(total.total_s), 60)
        if not messagebox.askokcancel(
                "Start periodic run",
                f"{periodic['cycles']} cycles x {params['repeats']} sweep(s).\n"
                f"Standby: {periodic['standby']}\n\n"
                f"Estimated duration: {minutes} min {seconds} s.\n\n"
                "Start?"):
            self.log("User cancelled periodic run")
            return

        self._run_estimate_s = total
        self.app.run_in_background(
            self.app.guard_run(lambda: self._do_periodic(params, periodic)))

    def _ready_to_run(self):
        """Common pre-flight checks shared by both Run buttons."""
        if self.run_in_progress():
            messagebox.showinfo("Already running",
                                "A measurement is already in progress.")
            return False
        if self.refuse_if_sibling_busy():
            return False
        if not self.app.is_connected("source"):
            messagebox.showwarning("Not connected", "Connect the SMU first.")
            return False
        driver = self.app.instruments.get("source")
        if driver is not None and not driver.supports_sweep():
            # Reachable only for an instrument that declares it cannot
            # sweep at all. Every driver gets the software fallback, so
            # this now means "genuinely incapable", not "unimplemented".
            messagebox.showerror(
                "No sweep support",
                f"{driver.DISPLAY_NAME} reports that it cannot run a "
                f"sweep.")
            return False
        if not self._summary_collision_ok():
            return False
        # A cancelled run never reaches the commit that empties this.
        self._regulation_messages = []
        return True

    #: Set at the Run press, on the main thread, from the same form the
    #: run is built from. The periodic settings are not part of the
    #: run's parameters, so the estimate is carried beside them.
    _run_estimate_s = None

    def estimate_run_seconds(self, parameters):
        return self._run_estimate_s

    @staticmethod
    def _seconds_per_point(params):
        """A point's settle delay plus its reading.

        Replaces the original's `delay * 1.30`, which left the reading
        out: at NPLC 10 and a 0.1 s delay a point costs about 0.3 s, and
        the estimate said 0.13. Only a starting figure - the bar measures
        the real pace once a few points are in."""
        return params["delay"] + seconds_per_reading(params.get("nplc"))

    def _estimate_single(self, params):
        """A single run: each repeat holds its start level, then steps
        its points."""
        return RunEstimate(
            fixed_s=params["repeats"] * params["start_delay"],
            per_reading_s=self._seconds_per_point(params),
            readings=params["repeats"] * params["points"])

    def _estimate_total(self, params, periodic):
        """A periodic run: every cycle holds its standby for the period,
        then runs its repeats, each with its start delay. The 1 s per
        cycle is the original's allowance for crossing from standby to
        the sweep."""
        cycles = periodic["cycles"]
        return RunEstimate(
            fixed_s=cycles * (periodic["period"]
                              + params["repeats"] * params["start_delay"]
                              + 1.0),
            per_reading_s=self._seconds_per_point(params),
            readings=cycles * params["repeats"] * params["points"])

    @staticmethod
    def _terminal_voltage(params, periodic=None):
        """The highest voltage the run can put on the terminals.

        Sourcing voltage, the sweep's ends and any held bias. Sourcing
        current, the compliance - what the output rides up to with
        nothing to push into.
        """
        if params["mode"] == "voltage":
            volts = [abs(params["start"]), abs(params["stop"])]
        else:
            volts = [abs(params["compliance"])]
        if periodic and periodic["standby"] == "Bias voltage":
            volts.append(abs(periodic["bias"]))
        return max(volts)

    def _confirm_bias_interruption(self, params, periodic):
        """Warn, once, if the bias cannot be held across the boundary.

        Decision W6-3. Holding a device under bias and then sweeping it
        only means what the operator thinks it means while the source
        function stays the same. Sourcing volts for the standby and
        amps for the sweep requires a function change, and the output
        has to come down for it - so the device relaxes before every
        sweep.

        This is allowed rather than refused, because it is a legitimate
        thing to want. It is warned about because the resulting file is
        structurally identical to a continuously biased one, and three
        hours later nothing on screen would say which was which. The
        `bias_gap_s` column is the other half of that: the dialog is
        seen once, the column travels with the data.
        """
        standby = periodic["standby"]
        if standby not in ("Bias voltage", "Bias current"):
            return True
        standby_mode = "voltage" if standby == "Bias voltage" else "current"
        if standby_mode == params["mode"]:
            return True

        quantity = "voltage" if standby_mode == "voltage" else "current"
        swept = "voltage" if params["mode"] == "voltage" else "current"
        return messagebox.askokcancel(
            "Bias cannot be held continuously",
            f"Standby sources {quantity}, but the sweep sources {swept}.\n\n"
            f"Changing the source function needs the output off, so the "
            f"sample will be de-energised briefly at every cycle "
            f"boundary and will relax before each sweep.\n\n"
            f"The measured gap is recorded per sweep in the "
            f"'bias_gap_s' column.\n\n"
            f"Continue?")

    # Stop, and the handlers that enable and reset these buttons, are
    # inherited. Stop discards here as it does on every tab: decision
    # W6-1 ended IV's exception, where it let the sweep in flight finish
    # and kept it. What this tab adds is a second way to start a run and
    # an ETA to clear.
    def _idle_only_buttons(self):
        return super()._idle_only_buttons() + [self.periodic_btn]

    # ---- the settling check (see experiments/settling_check.py) ----
    def settling_request(self):
        """Step to whichever end of the sweep is further from zero,
        with the sweep's own mode, compliance and settings."""
        params = self._sweep_params()
        self._check_limits(params)
        start, stop = params["start"], params["stop"]
        return SettlingRequest(
            sample=params["sample"], sweep=params, mode=params["mode"],
            level=stop if abs(stop) >= abs(start) else start,
            compliance=params["compliance"], position="",
            label=params["dataset"])

    def settling_confirm(self, request):
        return self.confirm_terminal_voltage(
            self._terminal_voltage(request.sweep))

    def settling_prepare(self, run, smu, request):
        """The single run's own configuration, then the output on at
        zero rather than at Start."""
        params = dict(request.sweep)
        self._prepare(run, smu, params, params["mode"], params["compliance"])
        run.checkpoint("before output on")
        self._set_bias(smu, params["mode"], 0.0)
        self._energise(smu)
        run.start()

    # ---- the measurement ----
    def _do_single(self, params):
        """One batch of repeats, output down between each. Background
        thread."""
        with self.begin_run(parameters=params) as run:
            run.on_cleanup(lambda: self.app.ui(self._end_run))
            run.enter(self.app.claim_instrument("source", run.run_id))
            smu = self.instrument("source")
            self.app.ui(self._enter_run_ui)
            feed = LiveFeed(self)

            # Declared up front so the completion gate compares against
            # what was asked for rather than against whatever arrived.
            run.expect(params["repeats"] * params["points"])

            sweeps = []
            try:
                self._prepare(run, smu, params, params["mode"],
                              params["compliance"])
                for index in range(params["repeats"]):
                    label = params["dataset"]
                    if params["repeats"] > 1:
                        label = f"{label} ({index + 1})"

                    run.checkpoint(f"before output on ({label})")
                    # The output comes up at the start value rather
                    # than at whatever the last sweep left - its stop,
                    # or an instrument's reset level.
                    self._set_bias(smu, params["mode"], params["start"])
                    self._energise(smu)
                    # PREPARING -> RUNNING on the first output-on: the
                    # sample is live, so from here a cancellation has
                    # something to discard.
                    if index == 0:
                        run.start()
                    sweeps.append(
                        self._one_sweep(run, smu, params, label,
                                        feed=feed))
                    self._de_energise(smu)
            finally:
                report = run.confirm_shutdown(smu, log=self.log)
                self.app.ui(self.set_lamp, False)
                if report.uncertain:
                    self.app.report_uncertain_shutdown("source", report)

            self._commit_sweeps(run, sweeps)

    def _do_periodic(self, params, periodic):
        """Bias, sweep, repeat. Background thread.

        The output stays on across the standby-to-sweep boundary when
        the standby function matches the sweep function. That is what
        `alreadyOn` did in the original: dropping the output between
        holding a device under bias and measuring the result would
        discharge what is being measured.

        When the two functions differ the output is deliberately taken
        down for the change and brought back up (decisions W6-3 and
        W6-6). No manual in the suite states whether a source-function
        change drops the output on its own, so the sequence does it
        explicitly rather than depending on an answer nobody has.
        """
        standby = periodic["standby"]
        biased = standby in ("Bias voltage", "Bias current")
        standby_mode = ("voltage" if standby == "Bias voltage"
                        else "current" if standby == "Bias current" else None)
        # Continuous bias is only possible when nothing has to change at
        # the boundary. Recorded per run because it changes what the
        # measurement means, not just how it is sequenced.
        continuous = biased and standby_mode == params["mode"]

        cycles = periodic["cycles"]

        with self.begin_run(parameters=params) as run:
            run.on_cleanup(lambda: self.app.ui(self._end_run))
            run.enter(self.app.claim_instrument("source", run.run_id))
            smu = self.instrument("source")
            self.app.ui(self._enter_run_ui)
            feed = LiveFeed(self)

            run.expect(cycles * params["repeats"] * params["points"])
            run.set_metadata(
                bias_continuous="yes" if continuous else "no",
                standby=standby)
            # Also on params, because each sweep builds its own stored
            # Run and the header has to travel with the data rather
            # than only with the run context.
            params["bias_continuous"] = "yes" if continuous else "no"
            params["standby"] = standby

            sweeps = []
            gaps = []
            try:
                for cycle in range(cycles):
                    run.checkpoint(f"cycle {cycle + 1}")

                    if biased:
                        # On a continuously biased run the output is
                        # still on from the previous cycle, so there is
                        # nothing to configure and nothing to energise -
                        # only the level to re-assert, which every
                        # instrument in the suite applies immediately
                        # while live. Reconfiguring here instead would
                        # break house rule 12 on every cycle after the
                        # first.
                        if continuous and cycle > 0:
                            self._set_bias(smu, standby_mode,
                                           periodic["bias"])
                        else:
                            self._prepare(run, smu, params, standby_mode,
                                          params["compliance"])
                            run.checkpoint(
                                f"before bias on (cycle {cycle + 1})")
                            self._energise(smu)
                            self._set_bias(smu, standby_mode,
                                           periodic["bias"])
                    else:
                        self._de_energise(smu)
                    if cycle == 0:
                        run.start()

                    self._report(f"Cycle {cycle + 1}/{cycles}: "
                                 f"{standby.lower()} for "
                                 f"{periodic['period']:g} s")
                    run.sleep(periodic["period"], stage=f"standby {cycle + 1}")

                    if continuous:
                        # Nothing to reconfigure: the instrument is
                        # already sourcing the swept quantity with this
                        # run's compliance and ranges in place.
                        gap = 0.0
                    else:
                        gap = self._cross_to_sweep(run, smu, params)
                    gaps.append(gap)

                    for index in range(params["repeats"]):
                        if params["repeats"] > 1:
                            label = (f"{params['dataset']} "
                                     f"({cycle + 1}-{index + 1})")
                        else:
                            label = f"{params['dataset']} ({cycle + 1})"
                        sweeps.append(
                            self._one_sweep(run, smu, params, label,
                                            feed=feed,
                                            cycle=cycle + 1,
                                            bias_gap_s=gap))

                    if not continuous:
                        self._de_energise(smu)
            finally:
                report = run.confirm_shutdown(smu, log=self.log)
                self.app.ui(self.set_lamp, False)
                if report.uncertain:
                    self.app.report_uncertain_shutdown("source", report)

            if gaps and not continuous:
                worst = max(gaps)
                self.log(f"Bias interrupted at every cycle boundary; "
                         f"longest gap {worst * 1000:.0f} ms")
            self._commit_sweeps(run, sweeps)

    # ---- the standby/sweep contract ----
    def _prepare(self, run, smu, params, mode, compliance):
        """Put the instrument into the state the next output-on needs.

        House rule 12 (decision W6-7): every configuration
        command precedes the output-on transition, and nothing is
        reconfigured while the sample is energised.

        Before this, `_apply_standby` energised a biased standby with no
        compliance set at all, so the sample was protected by whatever
        the previous sweep left behind - or, on a fresh session, by the
        instrument's reset default. On a B2901A those defaults are
        100 uA and 2 V, which will not damage anything but will quietly
        clamp a bias so the device is never held where the operator
        asked. The run then records the requested bias, not the achieved
        one.
        """
        run.checkpoint("configure")

        # Source function first: on TSP the compliance attribute that
        # matters (limiti vs limitv) depends on what is being sourced,
        # so setting it before the function can land on the wrong one.
        smu.set_source_function(mode)

        # Both compliances belong to whichever function is live, and the
        # other one is not reachable from here. Setting the one that
        # matches `mode` is therefore the whole protection for this
        # output-on.
        # Ranging, all four axes, before the limit.
        #
        # Range before limit is fault 15 / deviation 21: a compliance is
        # clamped to the range active when it arrives on at least one
        # instrument here, and *RST leaves the smallest range selected.
        # A limit sent first is accepted, silently reduced, and the
        # sweep runs against a compliance far below the one on screen.
        #
        # The source axis is the new part, and it matters more here than
        # anywhere else. Until now this experiment set no source range
        # at all, so a sweep relied on source autoranging - and a sweep
        # is precisely the operation that walks across range boundaries.
        # Each crossing leaves a step in the data where the two segments
        # were sourced with different gain and offset errors, and a
        # straight line fitted across that step absorbs it as slope.
        # Slope is resistance. Fixing the source range to the largest
        # magnitude the sweep will reach removes the crossings.
        # The sourced quantity spans start..stop; the measured one is
        # bounded by the compliance. `for_sourcing` fills in the rest,
        # and in particular refuses to let this set a measurement range
        # for the quantity being sourced.
        span = max(abs(params["start"]), abs(params["stop"]))
        ranges = RangePlan.for_sourcing(
            mode, source_range=span,
            measure_range=measure_range_for(smu, compliance))
        params["ranges"] = smu.apply_ranges(ranges, log=self.log)

        params["compliance_applied"] = apply_compliance(
            smu, mode, compliance, self.log)

        params["sensing"] = apply_remote_sense(
            smu, params["remote_sense"], self.log)
        params["nplc"] = apply_nplc(smu, params.get("nplc"), self.log)
        params["high_z_off"] = apply_high_z(
            smu, params.get("high_z_off"), self.log)

        if params.get("ovp") is not None and smu.supports_ovp():
            smu.set_voltage_protection(params["ovp"])

        # Stamp which mechanism will run the sweeps. Taken from the
        # driver rather than assumed, so a run swept by the instrument's
        # own timebase and one stepped point by point from the PC are
        # told apart in the file, not just on screen.
        params["sweep_kind"] = smu.sweep_kind()

    def _energise(self, smu):
        """The output-on transition. Configuration is already done."""
        smu.output_on()
        self.app.ui(self.set_lamp, True)

    def _de_energise(self, smu):
        smu.safe_output_off()
        self.app.ui(self.set_lamp, False)

    def _set_bias(self, smu, mode, level):
        """Hold the sample at the standby level."""
        if mode == "voltage":
            smu.set_voltage_level(level)
        else:
            smu.set_current_level(level)

    def _cross_to_sweep(self, run, smu, params):
        """Move from a standby that cannot flow into the sweep.

        Returns the measured length of the interval during which the
        sample was not energised, in seconds. Measured, not estimated:
        on a slow bus the gap is dominated by command turnaround, and a
        number the operator can compare against their device's
        relaxation time is worth more than an assurance that it was
        brief.
        """
        run.checkpoint("bias interrupted for source-function change")
        opened = time.monotonic()
        self._de_energise(smu)
        self._prepare(run, smu, params, params["mode"], params["compliance"])
        run.checkpoint("before output on after function change")
        self._set_bias(smu, params["mode"], params["start"])
        self._energise(smu)
        return time.monotonic() - opened

    def _commit_sweeps(self, run, sweeps):
        """The single commit gate for the whole run.

        A run commits once or not at all, so every sweep in the sequence
        lands together or none of them does. Stop therefore discards the
        lot, which is the same rule Van der Pauw, Hall and 4PP follow.
        """
        rows = [s for s in sweeps if s is not None]
        if not rows:
            run.record_error("no sweep returned any data")
        run.commit(rows, lambda built: self.app.ui(self._record_sweeps, built))

    def _one_sweep(self, run, smu, params, label, cycle=None,
                   bias_gap_s=None, feed=None):
        """Sweep, collect, fit. Background thread.

        `feed`, the run's `LiveFeed`, draws the sweep while it is being
        taken and keeps it on the plot once it is complete.

        Configuration and the output-on transition have already
        happened - see `_prepare` and house rule 12. This method never
        reconfigures the instrument, because by the time it is called
        the sample is live.

        Returns the built (row, Run, dataset) triple, or None if the
        sweep returned nothing. Nothing is recorded here: the run
        commits once, at the end, so a cancelled sequence leaves no
        half of itself in the results table.
        """
        mode = params["mode"]
        points = params["points"]

        # The originals slept a flat 2 s here before starting the sweep,
        # meaning to let the source settle at the start level - but
        # nothing had sourced the start level, so the wait was spent at
        # wherever the output happened to be. The wait is now the
        # operator's Start delay, held at the start value; see
        # `Experiment.settle_at_start`.
        self.settle_at_start(
            run, lambda level: self._set_bias(smu, mode, level),
            params["start"], params["start_delay"],
            stage=f"start delay {label}")

        run.checkpoint(f"before sweep ({label})")
        self._report(f"{label}: sweeping {points} points")
        smu.start_linear_sweep(mode, params["start"], params["stop"],
                               points, params["delay"])

        # Re-read it, because a driver may have changed its mind by now.
        #
        # `_prepare()` stamps `sweep_kind` before the sweep, which is
        # where it belongs - it is part of the configuration. But a
        # driver that probes at arming time can discover only here that
        # the instrument will not take its staircase, and fall back to
        # the software path mid-call. The GSM-20H10 did exactly that,
        # twice over - once if the buffer setup was refused and once if
        # `INIT` was - until its staircase was retired on 2026-10-15;
        # kept for any driver that decides at arming time.
        #
        # Left unchecked, the run records `sweep_kind: hardware` for a
        # sweep that was stepped point by point from this PC. The two
        # give equally accurate levels and not equally trustworthy
        # timing, which is the entire reason the column exists - so a
        # run filed under the wrong one is worse than a run that did not
        # record it at all. Fault 41, in the one field that exists to
        # prevent it.
        actual_kind = smu.sweep_kind()
        if actual_kind != params.get("sweep_kind"):
            params["sweep_kind"] = actual_kind
            note = getattr(smu, "sweep_note", None)
            detail = ""
            if callable(note):
                try:
                    detail = note() or ""
                except Exception:
                    detail = ""
            self.log(f"{label}: {smu.DISPLAY_NAME} switched to the "
                     f"{actual_kind} sweep during arming"
                     + (f" - {detail}" if detail else "")
                     + ". Per-point timing now depends on bus latency; "
                       "levels and readings are unaffected.")
        try:
            collected = self._await_sweep(run, smu, points,
                                          params["delay"], label, feed)
            # The poll loop can exit on its own terms - a complete
            # sweep, a short one, a timeout - so a cancellation that
            # arrived during the last poll would otherwise be noticed
            # only after the buffer had been read out and fitted. A
            # checkpoint belongs after every long wait, and a sweep is
            # the longest wait this experiment has.
            run.checkpoint(f"before reading {label}")
            sourced, measured = smu.read_sweep(collected)
        finally:
            # Whatever happened - a short sweep, a cancellation, an
            # instrument fault - no worker may be left able to set a
            # source level while the caller tidies up. A False here
            # means one still can, and that is worth saying out loud.
            if not smu.abort_sweep():
                run.record_error(
                    f"{label}: the sweep worker did not stop and may "
                    f"still be driving the source")

        if not measured:
            self.log(f"{label}: no data returned")
            run.record_error(f"{label}: no data returned")
            return None

        # The instrument reports what it actually sourced. If it didn't,
        # fall back to the requested levels so the run isn't lost -
        # this is what the originals always did.        # DEVIATION 4
        if len(sourced) != len(measured):
            step = (params["stop"] - params["start"]) / (points - 1)
            sourced = [params["start"] + step * i for i in range(len(measured))]
            self.log(f"{label}: source values unavailable, "
                     f"x-axis reconstructed from start/stop/points")
        else:
            # Only when the instrument reported its own levels: against
            # a reconstructed axis there is no gap to find.
            self._note_regulation(smu, params, label, points, sourced,
                                  measured)

        if params["do_fit"]:
            slope, intercept, r_squared, resistance = fit_sweep(
                sourced, measured, mode)
        else:
            # Non-ohmic sample. The raw points are stored exactly as
            # they would be otherwise; only the fitted columns are left
            # empty, so nothing is lost and no meaningless resistance
            # is invented.
            slope = intercept = r_squared = resistance = None

        # A sweep that ran into compliance still yields a tidy straight
        # line with a convincing R-squared - but the instrument was
        # clamping, so the fit describes the limit rather than the
        # sample. Instruments that can't answer return None and say
        # nothing, so this stays silent rather than crying wolf.
        try:
            tripped = smu.compliance_tripped()
        except Exception:
            tripped = None
        if tripped:
            self.log(f"WARNING: {label} hit compliance. The instrument was "
                     f"limiting, so any fitted resistance describes the "
                     f"compliance setting, not the sample.")
        clamp = self.check_clamping(
            f"{params['sample'].label} {label}", sourced, measured,
            params.get("compliance_applied"),
            "A" if mode == "voltage" else "V", instrument_flag=tripped)
        # Only a sweep fitted as a line can be wrong for not being one:
        # with Linear fit unticked the sample is not expected to be
        # ohmic, and a diode's curve is not a warning.
        if params["do_fit"]:
            curve = self.check_curvature(
                f"{params['sample'].label} {label}", sourced, measured,
                clamped=clamp[0])
        else:
            curve = (dict.fromkeys(self.CURVATURE_COLUMNS, ""), "")

        # Readings go onto the run, not into the store. They are
        # provisional until the whole sequence commits.
        run.extend_readings(measured)
        if feed is not None:
            feed.finish(label, sourced, measured)

        return self._finish_sweep(run, params, label, sourced, measured,
                                  slope, intercept, r_squared, resistance,
                                  cycle, bias_gap_s, clamp, curve)

    def _await_sweep(self, run, smu, points, delay_s, label, feed=None):
        """Wait for the sweep by asking the instrument how many points
        it has, rather than sleeping a guessed duration.

        This is the fix for the original's timing.        # DEVIATION 3

        The originals computed `total_wait = round(points * delay * 1.30)`
        and slept that long. Two problems. `round()` puts the wait on a
        whole-second grid, so a 10-point sweep at 0.1 s delay waited 1 s
        instead of 1.3 s. And `waitcomplete()` was sent with write(),
        never read back, so it never blocked the host - that sleep was
        the *only* thing standing between firing the sweep and reading
        the buffer. Short sweeps could read a partly-filled buffer and
        silently return fewer points than requested.

        Polling the buffer count removes the guess. On a hardware sweep
        the query may not answer until the sweep has finished anyway,
        since commands are processed in order - which is fine, and is
        itself a real completion signal. On a software sweep the count
        is the driver's worker's. Either way the loop exits on the
        sweep's own count reaching the requested points.

        The timeout is a backstop against an instrument that stalls, not
        a duration estimate; it is deliberately several times the
        nominal sweep length.

        Each poll also hands the points so far to `feed`, the live plot,
        when the driver can say what they are - a software sweep can, a
        hardware sweep's points stay in the instrument until it ends.
        """
        nominal = points * max(delay_s, 0.0)
        timeout = max(nominal * SWEEP_TIMEOUT_FACTOR, SWEEP_TIMEOUT_FLOOR_S)
        deadline = time.monotonic() + timeout
        interval = min(max(delay_s / 2.0, MIN_POLL_INTERVAL_S),
                       MAX_POLL_INTERVAL_S)

        ready = 0
        while ready < points:
            # Raises RunCancelled, which unwinds to the run's finally
            # block. Breaking out instead would have carried on to read
            # a partial sweep and record it.
            run.checkpoint(f"polling {label}")
            try:
                ready = smu.sweep_points_ready()
            except Exception as e:
                self.log(f"{label}: buffer poll failed ({e})")
                break

            # For the progress bar, which otherwise sees this sweep's
            # points only when they land on the run at its end.
            run.in_flight = max(0, min(ready, points))
            self._report(f"{label}: {ready}/{points} points")
            if feed is not None and ready > 0:
                snapshot = smu.sweep_snapshot()
                if snapshot is not None:
                    feed.update(label, *snapshot)

            if ready >= points:
                break
            if time.monotonic() > deadline:
                self.log(f"{label}: timed out with {ready}/{points} points "
                         f"after {timeout:.0f} s")
                run.record_error(f"{label}: sweep timed out with "
                                 f"{ready}/{points} points")
                break
            run.sleep(interval, stage=f"polling {label}")

        return max(ready, 0)

    def _finish_sweep(self, run, params, label, sourced, measured,
                      slope, intercept, r_squared, resistance, cycle,
                      bias_gap_s=None, clamp=("no", ""), curve=None):
        """Build the run row and its plot dataset and return them.

        Returns rather than posting to the UI: what the sequence has
        built so far is provisional until the run commits, and a
        cancelled sequence must leave nothing behind.
        """
        mode = params["mode"]
        timestamp = datetime.datetime.now().isoformat()
        meas_num = self.app.take_meas_number()
        if curve is None:
            curve = (dict.fromkeys(self.CURVATURE_COLUMNS, ""), "")

        if mode == "voltage":
            source_key, measure_key = "voltage_V", "current_A"
        else:
            source_key, measure_key = "current_A", "voltage_V"

        readings = []
        for index, (source_value, measured_value) in enumerate(
                zip(sourced, measured), start=1):
            readings.append({
                "point": index,
                "timestamp": timestamp,
                source_key: source_value,
                measure_key: measured_value,
            })

        sample = params["sample"]
        record = Run(
            sample=sample.slug,
            metadata={
                "meas_number": meas_num,
                # Identity, matching what Van der Pauw, Hall and 4PP
                # also record. `run_id` is the
                # *lifecycle* run: one periodic run produces several of
                # these records and they all share it, which is what
                # lets the event log in 7d join them back together.
                # `record_id` - minted by `Run` itself - is what
                # identifies this row.
                "sample_id": sample.sample_id,
                "sample_label": sample.label,
                "run_id": run.run_id,
                **self.run_instrument_columns(run),
                **self.run_settling_columns(run),
                "dataset": label,
                "mode": f"source_{mode}",
                "start": params["start"],
                "stop": params["stop"],
                "points_requested": params["points"],
                "points_returned": len(measured),
                "delay_s": params["delay"],
                "start_delay_s": params["start_delay"],
                # What was asked for, and what the instrument actually
                # got. They differ on anything with no compliance to
                # set: an electronic load records the operator's value
                # here, because it is what picked the measurement
                # range, and says below that no ceiling was in force.
                #
                # Recording only the request would put `compliance: 30`
                # on a run that had none - a column naming a protection
                # the sample never had.
                "compliance": params["compliance"],
                "compliance_applied": params.get("compliance_applied"),
                "sensing": params.get(
                    "sensing",
                    "4-wire" if params["remote_sense"] else "2-wire"),
                # Integration time belongs with the data, not in a
                # note: two sweeps of the same sample at 0.01 and 10
                # NPLC have visibly different scatter, and without this
                # column that difference looks like the sample changed.
                "nplc": params.get("nplc") if params.get("nplc") is not None
                        else "",
                "ovp": params.get("ovp") or "",
                "output_off_mode":
                    ("high-Z" if params.get("high_z_off")
                     else ("normal" if params.get("high_z_off") is not None
                           else "")),
                "sweep_kind": params.get("sweep_kind", ""),
                "fitted": "yes" if params["do_fit"] else "no",
                "cycle": cycle if cycle is not None else "",
                "standby": params.get("standby", ""),
                "bias_continuous": params.get("bias_continuous", ""),
                # Blank on a single run and on a continuously biased
                # cycle; a number of seconds when the bias had to be
                # interrupted so the source function could change. A
                # file where this column is populated describes a device
                # that relaxed before every sweep.
                "bias_gap_s": (f"{bias_gap_s:.3f}"
                               if bias_gap_s else ""),
                "fit_slope": slope if slope is not None else "",
                "fit_intercept": intercept if intercept is not None else "",
                "fit_r_squared": r_squared if r_squared is not None else "",
                "resistance_ohm": resistance if resistance is not None else "",
                "compliance_suspected": clamp[0],
                **curve[0],
                "stage_temp_C": self._stage_temperature() or "",
            },
            readings=readings,
        )

        row = (
            sample.label,
            label,
            "V→I" if mode == "voltage" else "I→V",
            f"{params['start']:g} → {params['stop']:g}",
            str(len(measured)),
            f"{resistance:.6g}" if resistance is not None else "-",
            f"{r_squared:.5f}" if r_squared is not None else "-",
        )

        dataset = {
            "label": label,
            "x": list(sourced),
            "y": list(measured),
            "fit": (slope, intercept, r_squared)
            if slope is not None else None,
            "resistance": resistance,
        }

        self._calculated = {
            "last_dataset": label,
            "mode": f"source_{mode}",
            "resistance_ohm": f"{resistance:.9g}" if resistance is not None else "",
            "fit_slope": f"{slope:.9g}" if slope is not None else "",
            "fit_intercept": f"{intercept:.9g}" if intercept is not None else "",
            "fit_r_squared": f"{r_squared:.9g}" if r_squared is not None else "",
        }

        if resistance is not None:
            self.log(f"{label}: R = {resistance:.6g} Ω, R² = {r_squared:.5f}, "
                     f"{len(measured)} points")
        else:
            self.log(f"{label}: {len(measured)} points, fit unavailable")

        return (row, record, dataset, clamp[1], curve[1])

    def _report(self, text):
        """Update the progress line from a background thread."""
        self.app.ui(self.progress_var.set, text)

    def _stage_temperature(self):
        """Current stage temperature, or None. Recorded per run because
        an IV curve depends on it."""
        if not self.temp_ctrl.is_connected():
            return None
        status = self.temp_ctrl.status()
        if status.is_stale or status.fault or status.temp_c is None:
            return None
        return round(status.temp_c, 1)

    # ---- results table and plot ----
    def _record_sweeps(self, built):
        """Add every committed sweep to the table, the store and the
        plot - all keyed on the same Treeview item id, so they can't
        drift.

        Called once per run, from the commit gate, on the UI thread.
        """
        # The sweeps were on the plot as the run in flight; from here
        # they are drawn as the stored runs they now are.
        end_live(self, redraw=False)
        for row, record, dataset, *_ in built:
            item = self.tree.insert("", "end", text="☐", values=row)
            self.run_store.add(item, record)
            self._datasets[item] = dataset
        self.refresh_plot()
        self.warn_clamped([clamped for _, _, _, clamped, _ in built])
        self.warn_curved([curved for *_, curved in built])
        notes, self._regulation_messages = self._regulation_messages, []
        self.warn_regulation(notes)

    def toggle_row(self, event):
        """Click in the checkbox column toggles that row's ☑/☐."""
        if self.tree.identify("region", event.x, event.y) != "tree":
            return
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return
        current = self.tree.item(row_id, "text") or ""
        self.tree.item(row_id, text="☐" if current == "☑" else "☑")
        self.refresh_plot()

    def copy_over(self):
        """Draw the ticked rows. The house 'copy ticked' action, in the
        form that makes sense here."""
        if not self.ticked_items():
            messagebox.showinfo("Nothing ticked",
                                "Tick the sweeps you want on the plot.")
            return
        self.refresh_plot()

    def refresh_plot(self):
        """Redraw the axes from the ticked rows and the newest one.
        Main thread only."""
        if not hasattr(self, "plot_ax"):
            return

        # The ticked sweeps and the newest one - see `rows_to_plot`.
        if hasattr(self, "tree"):
            rows = [i for i in self.tree.get_children()
                    if i in self._datasets]
            datasets = [self._datasets[i] for i in rows_to_plot(self, rows)]
        else:
            datasets = []

        mode = self.mode_var.get()
        if mode == "voltage":
            xlabel, ylabel = "Voltage [V]", "Current [A]"
        else:
            xlabel, ylabel = "Current [A]", "Voltage [V]"

        draw_datasets(self, datasets, xlabel=xlabel, ylabel=ylabel,
                      show_fit=True)

    def delete_ticked(self):
        """Inherited behaviour, plus dropping the curves from the plot."""
        ticked = list(self.ticked_items())
        super().delete_ticked()
        # Only the rows that actually went away are gone from the tree.
        remaining = set(self.tree.get_children())
        for item in ticked:
            if item not in remaining:
                self._datasets.pop(item, None)
        self.refresh_plot()

    def clear_output(self):
        """Inherited behaviour, plus clearing the plot."""
        super().clear_output()
        if not self.tree.get_children():
            self._datasets.clear()
        self.refresh_plot()

    def equation_values(self):
        """The fit, with the most recent sweep's numbers in it.

        There is no Calculate button here and so no staleness to check:
        the fit belongs to a sweep that has already happened, and the
        numbers are that sweep's or there are none.
        """
        last = self._calculated
        if not last.get("fit_slope"):
            return {}, ("No sweep fitted yet. Run one with Fit line ticked "
                        "to see this with your numbers in it.")
        mode = "voltage" if last.get("mode") == "source_voltage" else "current"
        relation = (r"R = 1/m" if mode == "voltage" else r"R = m")
        return {
            "iv_linear_fit": (
                rf"y = {number(last['fit_slope'])}\,x + "
                rf"{number(last['fit_intercept'])},\quad "
                rf"R^2 = {number(last['fit_r_squared'], 5)},\quad "
                rf"{relation} = {number(last['resistance_ohm'])}\,\Omega"),
        }, (f"Values from the most recent sweep, "
            f"{last.get('last_dataset', '')}, which sourced "
            f"{mode}.")

    def calculated_fields(self):
        """The most recent fit, for the saved CSV header.

        Per-sweep fits also travel in each run's metadata, so the header
        is a convenience rather than the only copy - a file with twelve
        sweeps in it has twelve resistances in its table columns.
        """
        return dict(self._calculated)

    # `on_close()` is inherited. It cancelled the run in flight and
    # nothing else, which is now what `Experiment.on_close()` does for
    # every experiment - see the note there about the tab that had no
    # override at all.
