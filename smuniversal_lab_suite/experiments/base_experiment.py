"""
The experiment contract.

An experiment owns three things:
  ROLES   - which instruments it needs, and what it calls them
  PANELS  - which GUI panels it wants, in order
  run()   - the measurement sequence itself

Everything else (connecting, logging, saving, threading, limit checks)
belongs to the app shell in core/base_app.py and is inherited free.

Adding a panel later is a two-step job: write the builder function, add
it to PANELS. Adding a whole experiment is a folder in experiments/ plus
its entries in `WINDOWS` and `DESCRIPTIONS` in core/launcher.py.

On variants: for measurements that grew over time (the IV scripts being
the case in point), prefer one experiment whose optional features are
extra entries in PANELS over separate subclasses. Subclass only when the
*sequence* genuinely forks - and then override a single named step, not
run() as a whole.
"""
import os
import time
from tkinter import TclError, messagebox, ttk

from smuniversal_lab_suite.core.clamping import detect_clamping
from smuniversal_lab_suite.core.curvature import measure as measure_curvature
from smuniversal_lab_suite.core.event_log import build_event, sample_identity
from smuniversal_lab_suite.core.gui import equations as equations_window
from smuniversal_lab_suite.core.gui import high_voltage
from smuniversal_lab_suite.core.gui.plot_panel import end_live
from smuniversal_lab_suite.core.gui.run_controls import LAMP_OFF, LAMP_ON
from smuniversal_lab_suite.core.identity import new_save_id
from smuniversal_lab_suite.core.progress import (
    Pace,
    RunEstimate,
    format_remaining,
    fraction_done,
    remaining_seconds,
)
from smuniversal_lab_suite.core.run_control import (
    DEFAULT_POLICY,
    RunController,
)
from smuniversal_lab_suite.core.run_store import RunStore, build_sample_csv
from smuniversal_lab_suite.core.validation import positive_number


class Experiment:
    # ---- declared by each subclass ----
    NAME = "Unnamed experiment"

    #: This window's page in the user guide, relative to the site - what
    #: the [?] button in the header opens. Empty opens the front page.
    #: `tests/test_help_link.py` checks each names a real page.
    GUIDE_PAGE = ""

    # Short label for the notebook tab. Falls back to NAME, which is
    # right for a one-tab window and too long once there are two.
    TAB_NAME = None

    # Which accent colour identifies this experiment - a key of
    # `core.gui.theme.ACCENTS`. It colours the header strip, the panel
    # titles and Run, so the operator can tell windows apart at a glance.
    THEME_KEY = "neutral"

    # role key -> human description, shown in the connection panel.
    # A single-SMU experiment declares one; the dual-SMU IV setup will
    # declare two and get a two-row connection panel with no extra work.
    ROLES = {}

    # role key -> capabilities an instrument must have to fill it.
    #
    # Each entry names a `supports_*()` classmethod without the prefix,
    # so `("sourcing",)` means `driver.supports_sourcing()` has to be
    # true. Checked at CONNECT, not at Run: an instrument that cannot
    # do the experiment at all should be refused while the operator is
    # still plugging things in, not after they have committed a sample
    # to it.
    #
    # By default the `source` role asks only that the instrument can be
    # told to hold a level of something - source it, sink it or
    # regulate at it - which is every experiment that works on anything
    # carrying a measurement, and refuses a meter. The ones that ask for
    # more are the ones whose measurement is defined by pushing into a
    # passive sample; they repeat this entry first, so a meter is
    # refused for what it lacks everywhere rather than for the narrower
    # thing.
    #
    # Deliberately a capability rather than a type. Nothing here knows
    # what an electronic load is, and an instrument that gains the
    # ability - or a second fleet nobody has thought of - is accepted
    # or refused on what it declares.
    ROLE_REQUIRES = {"source": ("setting_a_level",)}

    # role key -> caveats this role has accepted.
    #
    # The other direction from `ROLE_REQUIRES`. That one is what a role
    # needs an instrument to *have*; this is what a role has agreed to
    # put up with. An instrument may declare `ROLE_CAVEATS` - named
    # limitations, each with the reason it matters - and it fills a role
    # only where every one of them is listed here.
    #
    # Empty by default, so an instrument with a caveat is refused by
    # every experiment that has not thought about it. That is the right
    # way round: a bench supply meets `("sourcing",)` and would be
    # accepted by a four-contact tab on its declarations alone, then
    # asked for a current a hundred times below its smallest step.
    #
    # Still a declaration rather than a type. An experiment accepts a
    # named limitation; it never learns which instruments carry it.
    ROLE_ACCEPTS = {}

    @classmethod
    def unaccepted_caveats(cls, role, driver):
        """`{name: why}` for each caveat `driver` declares and `role`
        has not accepted. Empty means nothing stands in the way.

        One place, used by the connection check and by the generated
        instrument table, so a **no** in the guide and a refusal at
        Connect cannot disagree.

        Read straight off the instrument: `BaseInstrument` declares it,
        empty, so every driver answers.
        """
        declared = driver.ROLE_CAVEATS or {}
        accepted = (cls.ROLE_ACCEPTS or {}).get(role, ())
        return {name: why for name, why in declared.items()
                if name not in accepted}

    # ordered list of build_*_panel(experiment, parent) callables.
    PANELS = []

    # ---- what the app shell provides on this experiment's behalf ----
    # Two things live on the window rather than in the experiments,
    # and both are declarations rather than code so that adding
    # or removing one is a single visible line.

    # Does this experiment sit on the hot/cold stage? The app builds one
    # stage panel per window if any hosted experiment says yes, and owns
    # the single `TemperatureController` behind it - two tabs each
    # holding their own would be two objects opening one COM port.
    USES_TEMP_STAGE = False

    # Which session-strip fields this experiment reads. Recognised:
    # "sample" and "thickness". An experiment listing a field must not
    # build its own widget for it; one quantity, one box, one variable.
    # The Ossila 4PP lists neither, because its thickness is part of a
    # geometry panel that means something slightly different by it.
    SESSION_FIELDS = ()

    # Quantities this experiment can hand to another tab in the same
    # window. Van der Pauw declares "sheet_resistance"; Hall
    # asks the window for whoever provides it.
    #
    # A capability rather than a class reference, and the difference is
    # the point. `experiment_of(VanDerPauwExperiment)` would make Hall
    # import Van der Pauw - you could not open a Hall tab without
    # dragging the other module in, and the two would stop being two
    # experiments that share a window and become one fused unit. Asking
    # for a *quantity* keeps the dependency pointing at the calculation
    # layer, which both already depend on. The 4PP also computes a sheet
    # resistance; the day it shares a window with Hall, it declares the
    # same string and nothing else changes.
    PROVIDES = ()

    # What counts as a completed run. Overridden per experiment where
    # its own definition genuinely differs - a measurement that holds
    # the output on between runs needs
    # `CompletionPolicy(require_shutdown_confirmed=False)`, and it should
    # say why where it sets it. Everything else uses the shared one, so
    # no experiment quietly invents its own idea of success.
    COMPLETION_POLICY = DEFAULT_POLICY

    def __init__(self, app):
        """`app` is the LabApp shell. The experiment reaches back through
        it for instruments, logging, and file paths."""
        self.app = app

        # Completed runs waiting to be saved. Nothing reaches disk until
        # the operator presses Save, so bad runs can be deleted first -
        # see core/run_store.py for why, and for what that costs.
        self.run_store = RunStore()

        # The run lifecycle: one state machine, one run ID and one
        # cancellation token per run, and the atomic commit gate that
        # decides whether a run's readings are allowed into run_store at
        # all. See core/run_control.py. Every experiment runs on it; the
        # per-experiment `measuring` flags it replaced are gone.
        self.run_controller = RunController(name=self.CSV_SLUG,
                                            policy=self.COMPLETION_POLICY,
                                            log=app.log,
                                            event_sink=self._log_run_event)

    def _log_run_event(self, status, context=None):
        """Send one finished run to the operational log.

        Called for **every** run - completed, cancelled, failed - which
        is the point. A cancelled run's readings are discarded by
        design, and before this the only trace it left was a console
        line that vanished with the window. "Nothing was saved" and
        "somebody stopped it after two minutes because the probe
        slipped" are very different facts about a missing dataset.

        The sample identity comes from the parameter snapshot rather
        than from the name box, for the reason once fixed in
        the IV sweep: the box may have been retyped since the run
        started, and the log has to say which sample was measured, not
        which name is on screen now.
        """
        log = getattr(self.app, "event_log", None)
        if log is None:
            return
        parameters = getattr(context, "parameters", None)
        log.record(build_event(
            status,
            experiment=self.CSV_SLUG,
            sample_id=sample_identity(parameters),
            instruments=self.app.instrument_identities(),
            parameters=parameters,
            metadata=getattr(context, "metadata", None)))

    # ---- convenience passthroughs, so measurement code reads cleanly ----
    @property
    def log(self):
        """Write a timestamped line to the console."""
        return self.app.log

    def confirm_terminal_voltage(self, volts, role="source"):
        """Ask before a run that reaches a dangerous voltage.

        `volts` is the highest voltage the run can put on the terminals.
        True when the run may go ahead: the instrument declares no
        hazard, the run stays at or below it, or the operator acknowledged
        the warning. Called after Run, once the form has been validated.
        """
        driver = self.app.instruments.get(role)
        threshold = driver.hazardous_above_v() if driver else None
        volts = abs(float(volts))
        if threshold is None or volts <= threshold:
            return True
        accepted = high_voltage.confirm_high_voltage(
            self.app.root, driver.DISPLAY_NAME, volts, threshold)
        self.log(f"High-voltage warning for {volts:g} V on "
                 f"{driver.DISPLAY_NAME}: "
                 f"{'acknowledged, run started' if accepted else 'cancelled'}")
        if accepted:
            self.log(f"!!! HIGH VOLTAGE - up to {volts:g} V on the "
                     f"terminals. {high_voltage.STAY_CLEAR} !!!")
        return accepted

    @property
    def tab_label(self):
        """What the notebook tab says. `TAB_NAME` when a subclass set
        one, otherwise the full name - which is right for a one-tab
        window and only too long once there are two."""
        return self.TAB_NAME or self.NAME

    @property
    def temp_ctrl(self):
        """The window's temperature stage controller.

        One per window, not one per experiment. Kept as an attribute
        here so that `self.temp_ctrl.status()` in a measurement reads
        the same as it did before the move.
        """
        return self.app.temp_ctrl

    @property
    def sample_name_var(self):
        """The session strip's sample-name variable.

        Read-only on purpose. A panel that tries to assign its own
        variable over this gets an `AttributeError` at build time, which
        is exactly the failure worth having loudly: the alternative is a
        second box holding a second copy of the sample name, agreeing
        with the first until one day it doesn't.
        """
        return self.app.sample_name_var

    @property
    def thickness_entry_var(self):
        """The session strip's thickness variable: text with an optional
        unit suffix, read as nanometres when it has none.

        Read-only for the same reason as `sample_name_var`. One mounted
        film has one thickness; a Hall carrier density computed from a
        Van der Pauw thickness that has since been retyped is wrong in a
        way that looks entirely reasonable on screen.
        """
        return self.app.thickness_entry_var

    def instrument(self, role="source"):
        """Get the driver connected in `role`. Raises if nothing is
        connected there, which is the common cause of a run failing
        early - better a clear message than an AttributeError."""
        return self.app.require_instrument(role)

    # ---- hooks ----
    def build_panels(self, parent):
        """Create the three layout columns, then let the panels fill them.

        Monitors are wide and short; stacking every panel in one tall
        column fought that. The panels are therefore spread across three
        columns which read left to right in the order the work actually
        happens:

            col_left    what the sample is doing   diagram, position,
                                                   temperature stage
            col_mid     what to run                setup, Run/OFF
            col_right   what came out              results, calculation

        A panel chooses its column by packing into the matching
        attribute - there is no registry to keep in step, and the choice
        is visible on the first line of each panel file. Within a column,
        PANELS order is top-to-bottom order.

        The containers are made here rather than by the first panel so
        the PANELS list stays order-independent: reordering or removing a
        panel cannot break the ones after it.
        """
        columns = ttk.Frame(parent)
        columns.grid(row=0, column=0, sticky="nsew")
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)

        self.col_left = ttk.Frame(columns)
        self.col_mid = ttk.Frame(columns)
        self.col_right = ttk.Frame(columns)

        for index, column in enumerate((self.col_left, self.col_mid, self.col_right)):
            column.grid(row=0, column=index, sticky="nsew",
                        padx=(0 if index == 0 else 12, 0))

        # Spare width goes to the results column - the table and the
        # calculation grid are the only things that benefit from it. The
        # other two are fixed-content forms that would only gain
        # whitespace.
        columns.grid_columnconfigure(2, weight=1)
        columns.grid_rowconfigure(0, weight=1)

        for builder in self.PANELS:
            builder(self, columns)

        self.on_panels_built()

    def on_panels_built(self):
        """Called once every panel exists. Override this for anything an
        experiment needs to do after its widgets are up - painting the
        corner diagram for the starting position, say.

        It exists so no experiment has to override build_panels() itself.
        An override that forgot to call super() would silently get no
        layout columns at all, and every panel would fail looking for
        them; a hook can't go wrong that way.
        """

    def on_connected(self, role, driver):
        """Called after an instrument connects. The default does nothing;
        override to push initial setup, or to refresh dropdowns from the
        driver's declared limits."""

    def run(self):
        """The measurement itself. Called on a background thread by the
        app, so it must not touch Tk widgets directly - use self.log()
        and self.app.ui() to get back to the main thread."""
        raise NotImplementedError

    # ---- run lifecycle ----
    def begin_run(self, parameters=None, metadata=None):
        """Start a run, or refuse with a message aimed at the operator.

        The shape a migrated experiment uses::

            with self.begin_run(parameters=snapshot) as run:
                run.enter(self.app.claim_instrument("source", run.run_id))
                run.start()
                ...
                run.confirm_shutdown(smu, log=self.log)
                run.commit(built_run, lambda r: self.app.ui(
                    self._record_run, row_values, r))

        Everything after the block - discarding provisional readings,
        releasing the instrument, recording a terminal status, returning
        to idle - happens whether the run succeeded, was cancelled, or
        threw.
        """
        self._log_interlock_note()
        stamped = {**self.instrument_columns(),
                   **self.settling_columns(parameters),
                   **(metadata or {})}
        return self.run_controller.begin(parameters=parameters,
                                         metadata=stamped)

    def instrument_columns(self):
        """`{"instrument_<role>": "<model> @ <address>"}` for this tab's
        roles that have something connected.

        Stamped on every run at its start, so each row of a saved file
        says which box measured it. The same wording as the operational
        log (`LabApp.instrument_identities`): the model and the port
        answer "which SMU was this?", and a sample measured on two
        instruments in one session reads as two in the file.
        """
        identities = getattr(self.app, "instrument_identities", None)
        if identities is None:
            return {}
        connected = identities()
        return {f"instrument_{role}": connected[role]
                for role in self.ROLES if role in connected}

    def settling_columns(self, parameters):
        """The `settling_*` columns a run starting with `parameters`
        carries. None on a tab without the settling check; see
        `experiments/settling_check.py` for the tabs that have one."""
        return {}

    @staticmethod
    def run_instrument_columns(run):
        """The `instrument_*` entries `begin_run` stamped on `run`, for
        an experiment that builds its record's metadata by hand rather
        than merging `run.metadata`."""
        return {k: v for k, v in run.metadata.items()
                if k.startswith("instrument_")}

    #: Set once a run has told the operator about the interlock, so a
    #: session of twenty runs produces one line rather than twenty. A
    #: warning repeated every run is a warning people learn to skip.
    _interlock_told = False

    def _log_interlock_note(self):
        """Say once per session that this instrument has an interlock.

        Printed at run start rather than at connect because that is when
        it could matter: the operator is about to source, and if the
        line is not held high a high-voltage run will simply refuse
        rather than fail in a way that names a cause.

        Wrapped in a try/except on purpose. This is a console
        convenience, and a convenience must never be able to stop a
        measurement starting.
        """
        if self._interlock_told:
            return
        try:
            driver = getattr(self.app, "instruments", {}).get("source")
            if driver is None:
                return
            note = driver.interlock_note()
            if not note:
                return
            self.log(f"{driver.DISPLAY_NAME}: {note}")
            self._interlock_told = True
        except Exception:
            # Cleanup-only in the sense that matters here: nothing in
            # this block decides anything. The interlock itself is
            # enforced by the instrument, which refuses the run; this
            # only prints a sentence explaining in advance why it might.
            # `_interlock_told` is left False, so a later run tries
            # again rather than staying silent forever.
            pass

    def cancel_run(self, reason="operator pressed OFF"):
        """Mark the run in flight as cancelled. True if there was one.

        Cancellation and the output-off command are separate steps on
        purpose. This one is instant and cannot fail; sending the
        output-off talks to an instrument and can. Doing the flag first
        is what stops the race where the worker turns the output back on
        between the operator's press and the command arriving.
        """
        return self.run_controller.request_cancel(reason)

    def run_in_progress(self):
        """True while a run exists, including during its cleanup.

        This, not "is the worker thread alive", is what a Run button
        should be greyed out by: an instrument whose ownership has not
        been released is not free yet.
        """
        return self.run_controller.is_busy

    # ---- the run controls' state -------------------------------------
    #
    # The widgets are built by `core/gui/run_controls.py`; these drive
    # them. Five tabs each carried their own copies of all four methods,
    # identical but for which extra buttons they toggled - review A-08.
    # A tab with more buttons says so through the two lists below rather
    # than by overriding the handlers.

    #: What Stop records as the reason, in the event log.
    STOP_REASON = "operator pressed Stop"

    def _idle_only_buttons(self):
        """Buttons that start something: disabled while a run is live.
        The settling check's Settling... button is one, on a tab that has
        it."""
        settle = getattr(self, "settle_btn", None)
        return [self.run_btn] + ([settle] if settle is not None else [])

    def _run_only_buttons(self):
        """Buttons that end a run: disabled while idle."""
        return [self.stop_btn]

    def _on_idle(self):
        """Anything else this tab resets when a run ends. Main thread."""

    def set_lamp(self, on):
        """Colour the output indicator."""
        self.lamp_canvas.itemconfig(self.lamp_id,
                                    fill=LAMP_ON if on else LAMP_OFF)

    def _enter_run_ui(self):
        """Buttons for a run that has just started. Main thread."""
        for button in self._idle_only_buttons():
            button.config(state="disabled")
        for button in self._run_only_buttons():
            button.config(state="normal")
        self._start_progress()

    def _end_run(self):
        """Back to idle. Main thread, and safe to call twice.

        Queued from a run's cleanup, which can land after the window has
        started tearing down. A widget destroyed by then raises
        `TclError`, and there is nothing left to put back. Anything else
        is a real fault and is not caught here - each of the five copies
        this replaces swallowed every exception.
        """
        try:
            for button in self._idle_only_buttons():
                button.config(state="normal")
            for button in self._run_only_buttons():
                button.config(state="disabled")
            self.set_lamp(False)
            self.progress_var.set("Idle")
            self._stop_progress()
            # The run's points so far leave the plot with it. A run
            # that committed has already put its curve back, as a
            # stored run; one that was stopped or failed has none.
            end_live(self)
            self._on_idle()
        except TclError:
            pass    # the window is being torn down: nothing left to reset

    # ---- the equations this tab computes -------------------------------
    #
    # The formulas live in the experiment's math module, next to the
    # functions that evaluate them; a tab lists the ones it uses here and
    # gets the window for free. `tests/test_equations.py` checks the
    # tuple against `core.calculation.METHODS`.

    EQUATIONS = ()

    def equation_values(self):
        """`(method -> mathtext with this tab's numbers, note)`.

        The default has no numbers, which is right for a tab with no
        calculation of its own. A tab that overrides it must return
        nothing at all while its result is stale: a formula filled in
        with numbers that no longer follow from the panel is the same
        failure as a stale result reaching a file, and harder to spot
        because the arithmetic in front of you is self-consistent.
        """
        return {}, ("The formulas are shown as symbols. This tab does not "
                    "fill them in.")

    def show_equations(self):
        """Open the Equations window for this tab. Main thread."""
        if not self.EQUATIONS:
            return None
        return equations_window.show(self, self.EQUATIONS,
                                     self.equation_values)

    # ---- progress bar and time left -----------------------------------
    #
    # Driven from the UI thread by a one-second `after()` timer, started
    # when a run's buttons go live and stopped when they go back. The
    # timer only reads the run's reading count, so it never touches the
    # instrument and a slow bus cannot stall it.

    #: How often the bar and the time left are redrawn. The display is
    #: to the second, so there is nothing to gain from redrawing faster.
    PROGRESS_TICK_MS = 1000

    _progress_run = None
    _progress_job = None
    _progress_started = 0.0
    _progress_estimate = None
    _progress_pace = None

    def estimate_run_seconds(self, parameters):
        """Rough duration of the run `parameters` describe.

        A `core.progress.RunEstimate` - the fixed part and the cost per
        reading, kept apart so the measured pace can replace the second
        - or a plain number of seconds for a run that counts no readings.
        None means "no idea", and the bar then waits for the pace of the
        first few readings. Overridden per experiment from its own
        settings; it does not need to be accurate, only in the right
        neighbourhood, because the pace takes over once readings arrive.
        """
        return None

    # ---- the start delay ----
    #: What the Start delay box of every sweep offers in a new window.
    #: Two seconds is what the IV sweep always waited before its first
    #: point; every sweep now waits it, at the level it starts from.
    DEFAULT_START_DELAY_S = 2.0

    def parse_start_delay(self):
        """The Start delay box, in seconds. Main thread. Raises
        `ValidationError` on anything but a number of zero or more."""
        return positive_number(self.start_delay_var.get(), "Start delay",
                               allow_zero=True)

    def settle_at_start(self, run, set_level, level, seconds, stage):
        """Source a sweep's first level and hold it for the start delay.

        Background thread, output on. A step from zero - or from a bias,
        or from the last sweep's stop - to the start value is the
        largest step in the sweep, and a sample or its leads take longer
        to follow it than to follow one point's increment. Without this
        the first reading or two lag the source, and the fit reads the
        lag as curvature or resistance.

        The sweep sets this level again as its first point and waits its
        usual per-point delay on top, so the start delay adds to that
        point's delay rather than replacing it.

        `run.sleep` rather than `time.sleep`: Stop cuts the wait short.
        """
        run.checkpoint(stage)
        set_level(level)
        if seconds > 0:
            self.app.ui(self.progress_var.set,
                        f"{stage}: holding {level:g} for {seconds:g} s")
            run.sleep(seconds, stage=stage)

    def _start_progress(self):
        """Begin timing the run that has just started. Main thread."""
        self._stop_progress()
        run = self.run_controller.active_run
        if run is None or not hasattr(self, "progress_bar"):
            return
        self._progress_run = run
        self._progress_started = time.monotonic()
        # A settling check reads until the sample has settled, which is
        # what it is there to find out: there is nothing to estimate
        # from, and a tab's estimate would read a run's parameters.
        self._progress_estimate = (
            None if getattr(run.parameters, "settling_check", False)
            else self.estimate_run_seconds(run.parameters))
        self._progress_pace = Pace()
        self._tick_progress()

    def _tick_progress(self):
        """Redraw the bar and the time left, then schedule the next."""
        self._progress_job = None
        run = self._progress_run
        if run is None or self.run_controller.active_run is not run:
            return
        now = time.monotonic()
        elapsed = now - self._progress_started
        done = run.progress_count
        self._progress_pace.observe(now, done)
        left = remaining_seconds(elapsed, self._progress_estimate, done,
                                 run.expected_readings,
                                 self._progress_pace.seconds_per_reading())
        fraction = fraction_done(elapsed, left)
        self.progress_bar.configure(value=fraction or 0.0)
        self.eta_var.set(format_remaining(left))
        self._progress_job = self.app.root.after(self.PROGRESS_TICK_MS,
                                                 self._tick_progress)

    def _stop_progress(self):
        """Stop the timer and clear the bar. Main thread, safe twice."""
        if self._progress_job is not None:
            self.app.root.after_cancel(self._progress_job)
            self._progress_job = None
        if self._progress_run is not None:
            self._log_run_time()
        self._progress_run = None
        if hasattr(self, "progress_bar"):
            self.progress_bar.configure(value=0.0)
            self.eta_var.set("")

    def _log_run_time(self):
        """Say on the console how long the run took against what it was
        first expected to take - the record that shows whether the
        estimate needs work, for the instrument and settings it ran on."""
        took = time.monotonic() - self._progress_started
        estimate = self._progress_estimate
        if isinstance(estimate, RunEstimate):
            estimate = estimate.total_s
        line = f"Run time {took:.1f} s"
        if estimate is not None:
            line += f" (estimated {float(estimate):.1f} s from the settings)"
        pace = self._progress_pace.seconds_per_reading()             if self._progress_pace is not None else None
        if pace is not None:
            line += f"; {pace * 1000:.0f} ms per point measured"
        self.log(line)

    # ---- compliance clamping -------------------------------------------
    #
    # Post-processing on the data, so it works on instruments that cannot
    # report a compliance flag. The rules and their thresholds live in
    # `core/clamping.py`. A run is checked before it commits, the result
    # is recorded on the run as `compliance_suspected`, and the operator
    # is told once the run is in the table - never for a run that was
    # discarded, which has nothing left to warn about.

    def check_clamping(self, label, setpoints, measured, limit, unit,
                       instrument_flag=False, plateau=True):
        """Check one run's readings. Background thread.

        Returns `(flag, message)`: `flag` is the `compliance_suspected`
        value for the run's metadata, `message` the line for the warning
        dialog, empty when nothing was found. Logs what it found.
        """
        report = detect_clamping(setpoints, measured, limit,
                                 instrument_flag=instrument_flag,
                                 plateau=plateau)
        if not report.suspected:
            return "no", ""
        message = f"{label}: {report.describe(unit)}"
        self.app.ui(self.log, f"WARNING: compliance suspected - {message}")
        return "yes", message

    def warn_clamped(self, messages):
        """Tell the operator which kept runs were clamping. Main thread.

        One dialog however many runs it covers: a periodic IV run
        commits every sweep at once, and a dialog per sweep would be
        dismissed unread.
        """
        messages = [m for m in messages if m]
        if not messages:
            return
        messagebox.showwarning(
            "Compliance limit reached",
            "The instrument appears to have been limiting during:\n\n"
            + "\n".join(f"- {m}" for m in messages)
            + "\n\nValues from those readings describe the limit, not "
              "the sample. The run is kept and saved with "
              "compliance_suspected = yes.")

    # ---- curvature ----------------------------------------------------
    #
    # Beside the straight-line fit, on the tabs that fit one: IV sweep
    # with its fit ticked, Van der Pauw and Hall. The rule and its two
    # thresholds live in `core/curvature.py`. Like clamping, it is
    # checked before the run commits, recorded on the run, and told to
    # the operator once the run is in the table.

    #: The columns a checked run carries; empty when it could not be
    #: judged, or was not fitted.
    CURVATURE_COLUMNS = ("fit_curvature", "curvature_suspected")

    def check_curvature(self, label, swept, measured, clamped="no"):
        """Check one fitted sweep's shape. Background thread.

        Returns `(columns, message)`: the two `CURVATURE_COLUMNS` for the
        run's metadata, and the line for the warning dialog, empty when
        nothing was found. A run already flagged as clamped is recorded
        but not warned about: the limit explains its bend, and the
        compliance warning has said so.
        """
        result = measure_curvature(swept, measured)
        if result is None:
            return dict.fromkeys(self.CURVATURE_COLUMNS, ""), ""
        columns = {"fit_curvature": result.bow,
                   "curvature_suspected": "yes" if result.suspected
                   else "no"}
        if not result.suspected or clamped == "yes":
            return columns, ""
        message = f"{label}: {result.describe()}"
        self.app.ui(self.log, f"WARNING: curved sweep - {message}")
        return columns, message

    def warn_curved(self, messages):
        """Tell the operator which kept sweeps were curved. Main
        thread. One dialog however many runs it covers."""
        messages = [m for m in messages if m]
        if not messages:
            return
        messagebox.showwarning(
            "Curved sweep",
            "These sweeps bow away from the straight line they were "
            "fitted with:\n\n"
            + "\n".join(f"- {m}" for m in messages)
            + "\n\nA Delay too short for the sample bends a sweep - "
              "Settling... beside the Delay box measures the wait it "
              "needs. Contacts that are not ohmic, or heating, bend one "
              "too. The run is kept and saved with curvature_suspected "
              "= yes; its resistance is the slope of a curve.")

    def warn_regulation(self, messages):
        """Tell the operator which kept sweeps did not reach what they
        asked for. Main thread.

        A separate dialog from `warn_clamped`, because it is a different
        statement: nothing was limiting at a ceiling somebody set. The
        instrument could not hold the levels, and says so only through
        the gap between what was asked and what was read.
        """
        messages = [m for m in messages if m]
        if not messages:
            return
        messagebox.showwarning(
            "Setpoints not reached",
            "The instrument did not reach every level it was asked "
            "for:\n\n"
            + "\n\n".join(f"- {m}" for m in messages)
            + "\n\nThe run is kept. The saved file holds the readings "
              "as measured, so the gap is in the data, but nothing in "
              "the file flags it.")

    def stop_pressed(self):
        """Cancel the run in flight: discard its data and de-energise.

        Nothing here talks to the instrument. Cancellation sets a token
        belonging to *this* run, so a worker that outlives its run cannot
        mistake a later run's fresh token for permission to carry on,
        and the output goes off in the worker's own cleanup on the thread
        that owns the session - which is what removed the OFF button.

        The cost is latency: the worker notices at its next checkpoint,
        after the reading in progress returns. The lifecycle tests
        measure that bound rather than assert it.
        """
        if self.cancel_run(self.STOP_REASON):
            self.progress_var.set("Stopping - discarding this run...")
            self.log("Stop pressed: cancelling, output off, data discarded")

    def refuse_if_sibling_busy(self):
        """True (and says so) if another tab is measuring.

        The per-experiment interlock above answers "am *I* busy". This
        answers "is anybody in this window busy", which is the question
        that appeared the moment two measurements shared one SMU.

        It is a courtesy, not the guarantee. The guarantee is ownership:
        both tabs claim the same instrument key, and the second claim is
        refused with `InstrumentBusy` whatever the buttons look like.
        What this adds is *when* the refusal arrives - before the
        operator has been asked to go and set a switch box for a run
        that was never going to start.
        """
        other = self.app.busy_experiment(exclude=self)
        if other is None:
            return False
        messagebox.showwarning(
            "Measurement in progress",
            f"'{other.NAME}' is running on the same instrument.\n\n"
            f"Wait for it to finish, or press Stop on that tab.")
        return True

    def on_close(self):
        """Cancel any run in flight, before the window tears anything down.

        Cancel, not finish. A window being closed is not an operator
        deciding they have enough data, and committing a run into a
        results table that is about to be destroyed would write nothing
        anywhere useful. The worker de-energises on its own thread
        either way, which is the part that matters for the sample.

        **This is a default that does the work, not an empty hook.** It
        used to be empty, and four of the five experiments overrode it
        with the same one line. The fifth - 4PP - did not, so closing
        the window on a 4PP run left its worker measuring into an
        application that was disconnecting underneath it. An opt-in
        safety step is one a new experiment will forget in exactly the
        same way, so the safe behaviour is the inherited one and an
        experiment that needs more calls `super().on_close()` first.

        `LabApp.on_close()` also cancels every controller directly, so
        the guarantee does not rest on this being reached. Both, because
        the two failures differ: a subclass that overrides without
        calling up is covered by the app, and an app-level change that
        reordered the close path is covered by this.
        """
        self.cancel_run("window closing")

    # Used to name saved files and title their header block. Override.
    CSV_SLUG = "run"
    CSV_TITLE = "Lab measurement suite"

    def _summary_collision_ok(self):
        """The save-collision pre-flight, shared by every tab's
        `_ready_to_run`.

        Called as the *last* gate, after connection and sibling-busy
        checks have passed and before the run proceeds: no point warning
        about an existing file if the run was going to be refused
        anyway, and it must land before the switch-box confirm so the
        operator is not sent to the fixture and then interrupted.

        Only prevents a run; never touches output state, compliance or
        the instrument. A False here simply means the run does not
        start.
        """
        return self.app.summary_collision_decision(self.current_sample_name())

    def current_sample_name(self):
        """Sample name as it gets used in filenames - trimmed, spaces
        replaced. One definition so the table, the store and the saved
        file can never disagree about which sample a run belongs to.

        Superseded by `current_sample_ref()` for anything that needs to
        say *which* sample rather than what it is called. Still used
        here, by the save path and the summary-collision check, where a
        file name is what is wanted.
        """
        return (self.sample_name_var.get() or "sample").strip().replace(" ", "_")

    def current_sample_ref(self):
        """The `SampleRef` for whatever is named in the sample box.

        **Main thread only.** It reads a Tk variable, which is exactly
        the thing a worker must not do - call it while building the
        parameter snapshot, at the Run press, and let the worker use the
        ref that comes back.

        Minting is lazy: a label that has been used before returns the
        same sample, so measuring one film repeatedly needs no ceremony.
        Two physically different samples that happen to share a label
        need `self.app.samples.new(label)` instead, which is what a
        "New sample" control will call once one exists.
        """
        from smuniversal_lab_suite.core.validation import label as clean_label
        text = clean_label(self.sample_name_var.get(), "Sample name",
                           default="sample")
        return self.app.samples.ref(text)

    def provide(self, name):
        """Hand `name` to another tab as a `ProvidedValue`.

        Raises `CalculationRefused` when the quantity exists in
        principle but is not usable right now - not calculated yet, or
        stale. That is not an error path bolted on afterwards: a stale
        result cannot reach this experiment's own CSV, and it must not
        reach another experiment's arithmetic through a side door
        either.

        The message is written for a dialog, because that is where it
        ends up.
        """
        raise NotImplementedError(
            f"{type(self).__name__} does not provide {name!r}")

    def calculated_fields(self):
        """Derived results to embed in the saved CSV header. Override.

        Returns an ordered mapping; empty by default so an experiment
        that computes nothing still saves its raw data.
        """
        return {}

    def calculated_sample_id(self):
        """Sample identifier the calculated results belong to, or None.

        None means "this experiment cannot say", and `save_runs()` falls
        back to matching on the sample name. An experiment with a
        calculation overrides it with the identifier off its
        `DerivedResult`, so its results follow the sample rather than
        the text box, which is what house rule 10 asks for.
        """
        return None

    # Headline quantities this experiment contributes to a sample
    # summary. Each entry is (result-output key, label,
    # unit). Empty by default, so an experiment that has nothing to
    # headline simply does not appear in a summary - the IV sweep and
    # the 4PP contribute nothing here today and are untouched.
    #
    # A declaration rather than the app reaching in, for the same reason
    # `provide()` is: the app must not know the shape of each
    # experiment's result. It asks each one "what would you put in a
    # summary?" and lays out whatever comes back.
    SUMMARY_QUANTITIES = ()

    def summary_contribution(self, sample_id):
        """This experiment's part of a sample summary, or None.

        Returns a list of (label, value, unit, result_id) rows for the
        sample named by `sample_id`, or None when this experiment has
        nothing calculated for that sample - which the app renders as an
        explicit "not calculated" line rather than an absent section, so
        a summary missing half its measurements cannot be mistaken for a
        sample that was only half measured.

        Reads from memory (`calculated_fields()`), which already returns
        nothing for a stale result - so a stale half is "not calculated"
        here too, never a number that the experiment's own CSV would
        have refused.
        """
        if not self.SUMMARY_QUANTITIES:
            return None
        if self.calculated_sample_id() != sample_id:
            return None
        fields = self.calculated_fields()
        if not fields:                 # nothing calculated, or stale
            return None

        result_id = ""
        result = getattr(self, "_calc_result", None)
        if result is not None:
            result_id = result.result_id

        rows = []
        for key, label, unit in self.SUMMARY_QUANTITIES:
            value = fields.get(key)
            if value in (None, "", "-"):
                continue
            rows.append((label, str(value), unit, result_id))
        return rows or None

    def ticked_items(self):
        """Treeview item ids currently ticked."""
        return [i for i in self.tree.get_children()
                if (self.tree.item(i, "text") or "") == "☑"]

    def experiments_to_save(self):
        """The tabs a Save press on this tab writes, in window order.

        This tab alone, by default. Hall adds Van der Pauw: its sheet
        resistance is an input to every Hall result, so a Hall save that
        left the Van der Pauw runs unsaved would file a result whose
        source was never written down.
        """
        return [self]

    def save_runs(self):
        """Write every run in the table to CSV, one file per sample -
        and the same for every other tab `experiments_to_save()` names,
        under one save id - then refresh each sample's summary.

        Grouping by sample name is what makes the file useful later: a
        sample's runs belong together, and splitting them across files
        keyed by measurement number only makes them harder to plot.

        One tab failing does not stop the others. What was written is
        listed either way, and a tab is only marked saved when all of
        its files were.
        """
        tabs = [exp for exp in self.experiments_to_save()
                if len(exp.run_store)]
        if not tabs:
            messagebox.showinfo("Nothing to save",
                                "There are no runs in the results table.")
            return

        # One identifier for this press, shared by every file it writes.
        # Minted here rather than inside `build_sample_csv` so that a
        # save spanning three samples - or two tabs - produces files
        # that can be recognised as one action - which is the
        # difference between "these overlap because they are one
        # snapshot" and "these overlap and nobody knows why".
        save_id = new_save_id()
        written, failures, saved = [], [], []
        for exp in tabs:
            try:
                written.extend(exp.write_run_files(save_id))
            except Exception as e:
                exp.log("Save failed:", e)
                failures.append(f"{exp.TAB_NAME or exp.NAME}: {e}")
                continue
            exp.run_store.mark_saved()
            saved.append(exp)

        # Deliberately after `mark_saved()` and outside the loop above:
        # a summary that could not be refreshed is a stale convenience
        # file, and must never turn a successful data save into a
        # reported failure.
        summaries = self.write_summaries(saved)

        listing = "\n".join(os.path.basename(p) for p in written + summaries)
        if failures:
            messagebox.showerror(
                "Save failed",
                "Not saved:\n\n" + "\n".join(failures)
                + (f"\n\nWritten:\n\n{listing}" if written else ""))
            return

        runs = sum(len(exp.run_store) for exp in saved)
        messagebox.showinfo(
            "Snapshot saved",
            f"{runs} run(s) written to {len(written)} file(s):\n\n"
            + listing
            + "\n\nThis is a snapshot of everything in the results table"
            + ("s" if len(saved) > 1 else "")
            + ". The runs stay in the table, so saving again writes them "
              "all again - de-duplicate on the record_id column if you "
              "combine two files.")

    def write_run_files(self, save_id):
        """Write this tab's runs, one CSV per sample. Returns the paths.
        Raises on the first file that cannot be written.

        The calculated results are attached only to the sample they
        were calculated for. The calculation panel holds one set of
        numbers, and they describe that sample - copying them onto every
        sample in the table would be inventing results for samples that
        were never calculated.
        """
        current = self.current_sample_name()
        calc_sample_id = self.calculated_sample_id()
        written = []
        for sample in self.run_store.samples():
            runs = self.run_store.runs_for(sample)
            # Bind the derived result to the sample that produced
            # it rather than to whatever is in the name box.
            # The old rule compared the box against the group name,
            # so renaming the box between calculating and saving
            # filed the result under the wrong sample - or dropped it
            # entirely - and nothing said so.
            #
            # Only runs that actually carry a `sample_id` can be
            # held to this, and the test is made per group rather
            # than per experiment. A store can hold both kinds at
            # once - runs recorded before an experiment was wired
            # up, or rows put into the table directly - and matching
            # on identity against a group that has none would drop
            # the calculation from the file with nothing said, which
            # is the very failure this rule exists to prevent.
            #
            # Every experiment in the tree records a `sample_id`
            # today, so the name path is the fallback rather than
            # the normal case - but it is not dead code, and it is
            # not a transitional state either: rows put into the
            # table directly, and any future experiment wired up
            # before its identity is, both arrive without one.
            identified = [r for r in runs if r.metadata.get("sample_id")]
            if calc_sample_id is not None and identified:
                belongs = any(r.metadata["sample_id"] == calc_sample_id
                              for r in identified)
            else:
                belongs = (sample == current)
            calculated = self.calculated_fields() if belongs else None
            if calculated is None and len(self.run_store.samples()) > 1:
                self.log(f"'{sample}': raw data only - the calculation "
                         f"panel currently refers to '{current}'")
            text = build_sample_csv(sample, runs, self.CSV_TITLE,
                                    calculated, save_id=save_id)
            path = self.app.unique_filename(f"{sample}_{self.CSV_SLUG}.csv")
            self.app.write_atomic(path, text)
            written.append(path)
            self.log(f"Saved {len(runs)} run(s) for '{sample}' to {path}")
        return written

    def write_summaries(self, tabs):
        """Refresh the summary of every sample the saved tabs hold.
        Returns the paths written.

        Every sample, not only the one in the name box: a save of a table
        holding three samples used to refresh one summary and leave two
        without. The app skips a sample with nothing calculated on any
        tab, so a sample that was only measured gets no empty page.

        A tab's calculated sample is included even when none of its runs
        are in the table - voltages typed by hand still give a result,
        and that result still belongs in a summary.
        """
        samples = {}
        for exp in tabs:
            for sample in exp.run_store.samples():
                for run in exp.run_store.runs_for(sample):
                    sample_id = run.metadata.get("sample_id")
                    if sample_id:
                        samples.setdefault(sample_id, sample)
            calculated = exp.calculated_sample_id()
            if calculated is not None:
                samples.setdefault(calculated, exp.current_sample_name())
        paths = []
        for sample_id, name in samples.items():
            path = self.app.write_sample_summary(name, sample_id)
            if path:
                paths.append(path)
        return paths

    def delete_ticked(self):
        """Remove the ticked rows and their raw data.

        This is the point of not auto-saving: a run spoiled by a
        misaligned sample or a poor contact is deleted here and never
        reaches the disk at all.
        """
        ticked = self.ticked_items()
        if not ticked:
            messagebox.showinfo(
                "Nothing ticked",
                "Tick the runs you want to discard, then press Delete.")
            return

        if not messagebox.askyesno(
                "Delete runs",
                f"Discard {len(ticked)} run(s) and their raw readings?"):
            return

        self.run_store.remove(ticked)
        for item in ticked:
            self.tree.delete(item)
        self.log(f"Deleted {len(ticked)} run(s)")

    def clear_output(self):
        """Empty the results table completely."""
        if len(self.run_store) and self.run_store.has_unsaved:
            if not messagebox.askyesno(
                    "Clear results",
                    f"{len(self.run_store)} run(s) have not been saved.\n\n"
                    "Clear the table and discard them?"):
                return
        for item in list(self.tree.get_children()):
            self.tree.delete(item)
        self.run_store.clear()
        self.log("Results table cleared")

    def has_unsaved_runs(self):
        """True when the results table holds runs that aren't on disk.

        The same answer as `run_store.has_unsaved`, which is what the
        app's close prompt reads directly (`LabApp.unsaved_state()`
        says why it does not call this). Together they are the safety
        net for not auto-saving: without the prompt, closing the window
        after a long measurement would discard it silently.
        """
        return self.run_store.has_unsaved

    def shutdown_devices(self):
        """Put this experiment's *own* side-channel devices away.

        Empty by default, and the hot/cold stage is no longer here.

        Every experiment used to close its own
        `TemperatureController` from this hook. With one controller per
        window that becomes wrong in a way worth naming: the first tab
        torn down would close the port out from under the second, and
        the second would then close it again. The stage is shut down
        once, by `LabApp.shutdown_devices()`.

        The hook stays because the reason it exists still holds - the
        app calls it separately from `on_close()`, so a subclass that
        overrides `on_close()` and forgets `super()` cannot leave
        hardware driving. An experiment that acquires a device of its
        own puts the shutdown here.
        """
