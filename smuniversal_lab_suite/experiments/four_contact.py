"""What Van der Pauw and Hall share: a current-sourced, four-contact run.

Both experiments put a current through two corners of a film and read
the voltage across the other two, from the same setup panel, on the
same stage, with the same thickness box. Review A-08 found the parts of
that which do not depend on what happens to the readings copied into
both, identical but for their comments. They are here once.

Both take a run as a current sweep through zero, from Start to Stop,
like the IV sweep: `_sweep()` here. Its two halves - the readings at
negative current and at positive current - stand where the two polarity
blocks used to, so everything after the run is unchanged.

What stays in each experiment is what differs between them: what is
done with the two halves, and the calculation. Van der Pauw averages the
polarities into one resistance; Hall keeps them apart, because reversing
the current is one of the two reversals its eight-term average depends
on.
"""
import datetime
import math
from tkinter import messagebox

from matplotlib.ticker import EngFormatter, MaxNLocator

from smuniversal_lab_suite.core.calculation import InputValue
from smuniversal_lab_suite.core.clamping import LIMIT_FRACTION
from smuniversal_lab_suite.core.gui.plot_panel import (
    LiveFeed,
    draw_datasets,
    rows_to_plot,
)
from smuniversal_lab_suite.core.gui.widgets import (
    apply_compliance,
    apply_high_z,
    apply_nplc,
)
from smuniversal_lab_suite.core.limits import parse_si
from smuniversal_lab_suite.core.ranges import AUTO, RangePlan
from smuniversal_lab_suite.core.run_control import ContactCheckFailed
from smuniversal_lab_suite.core.units import m_to_nm, nm_to_m
from smuniversal_lab_suite.core.validation import (
    ValidationError,
    positive_length,
    positive_number,
    si_level,
    whole_number,
)
from smuniversal_lab_suite.experiments.base_experiment import Experiment
from smuniversal_lab_suite.experiments.iv_sweep.iv_math import fit_sweep
from smuniversal_lab_suite.experiments.settling_check import (
    SettlingCheckMixin,
    SettlingRequest,
)


class FourContactExperiment(SettlingCheckMixin, Experiment):
    """Shared behaviour of the Van der Pauw and Hall tabs.

    Expects the widgets their setup and results panels build:
    `start_var`, `stop_var`, `points_var`, `delay_var`, `start_delay_var`,
    `volt_range_var`, `vlim_var` and `tree`, and the session strip's
    `thickness_entry_var`.
    """

    #: The sweep a new window offers: -1 uA to +1 uA in 80 points, 0.1 s
    #: at each. Small enough not to heat a film, and 80 points put 40 in
    #: each half - which is what the averaging of the old blocks did.
    DEFAULT_START = "-1 µA"
    DEFAULT_STOP = "1 µA"
    DEFAULT_POINTS = "80"
    DEFAULT_DELAY_S = "0.1"

    # This measurement is defined by sourcing into the sample: Van der
    # Pauw and Hall both push a known current through a passive film and
    # measure the voltage it develops. An instrument that cannot push is
    # refused at connect, by capability rather than by type - see
    # `Experiment.ROLE_REQUIRES`. Pushing is not enough on its own: it
    # has to be a *current* that is pushed, which the Keithley 487
    # cannot do although it sources a voltage.
    ROLE_REQUIRES = {"source": ("setting_a_level", "sourcing",
                               "current_sourcing")}

    #: Which corner plays which role at each switch-box position. Each
    #: experiment sets its own; the contact check names corners from it.
    CORNER_ROLES: dict = {}

    #: A run whose resistance at the contact check is this many times
    #: the largest the sample has given so far is refused. Ten, because
    #: on one film the four-contact readings sit within a few times of
    #: each other - Van der Pauw's A and B differ by the sample's
    #: anisotropy, Hall's offsets are below Van der Pauw's - and the
    #: fault this exists for read four thousand times its siblings.
    CONTACT_CHECK_RATIO = 10.0

    #: Settle before each contact-check reading, in seconds. At least
    #: this, or the run's own per-point delay when that is longer.
    CONTACT_SETTLE_S = 0.2

    @staticmethod
    def _volt_label(volts):
        """Label a voltage range for the dropdown."""
        return f"{volts*1000:g} mV" if volts < 1 else f"{volts:g} V"

    # ---- input parsing ----
    def get_voltage_range(self):
        """Voltage range from the dropdown, in volts, or None for AUTO."""
        text = self.volt_range_var.get()
        return None if text.upper() == "AUTO" else parse_si(text)

    def get_vlim_volts(self):
        """Voltage compliance from its entry box, in volts. AUTO keeps
        the original's 0.3 V fallback."""
        text = (self.vlim_var.get() or "").strip()
        if text.upper() == "AUTO":
            return 0.3
        return parse_si(text)

    def get_sweep_amps(self):
        """Start and stop currents from their boxes, in amps.

        Typed like any other level in the suite - '-1u', '-1 µA',
        '-1e-6' - and refused when either cannot be read, or when the
        sweep does not cross zero. A sweep that stays on one side has
        one polarity, and both calculations are built on having two:
        the reversal is what cancels the contacts' thermoelectric
        offsets.
        """
        start = si_level(self.start_var.get(), "Start current", unit="A")
        stop = si_level(self.stop_var.get(), "Stop current", unit="A")
        if not min(start, stop) < 0 < max(start, stop):
            raise ValidationError(
                "Start current",
                "The sweep has to cross zero - one end below it and one "
                "above - so that both current polarities are measured. "
                f"Got {start:g} A to {stop:g} A.")
        return start, stop

    def parse_delay(self):
        """Settle delay at each point, in seconds, from its box.

        Seconds, as on the IV sweep and 4PP: one unit for every delay in
        the suite, so a value is never typed into one tab in the unit
        another tab uses. The original notebook mixed seconds and
        milliseconds here.                               # DEVIATION 1

        The box used to be milliseconds, and replaced anything it could
        not read - zero included - with a default; now it is refused,
        like every other box on the form.
        """
        return positive_number(self.delay_var.get(), "Delay",
                               allow_zero=True)

    def get_points(self):
        """Points in the sweep. At least two: one at each end, which is
        the original's single reading at -I and at +I. That is the form
        an instrument that cannot source near zero - the U2722A on its
        widest range - can still take."""
        return whole_number(self.points_var.get(), "Points", minimum=2)

    # ---- thickness ----
    # Typed with a suffix on the session strip, read in nanometres when
    # there is none. Everything below goes through `thickness_nm()`, so
    # the run, the calculation and the staleness trace cannot disagree
    # about what '180' means.
    def thickness_nm(self):
        """The session strip's thickness, in nanometres. Raises
        `ValidationError` when it cannot be read."""
        return positive_length(self.thickness_entry_var.get(), "Thickness",
                               unit="nm")

    def thickness_m(self):
        """The same thickness in metres, for the parameters and maths."""
        return nm_to_m(self.thickness_nm())

    def _thickness_input(self):
        """The thickness as a calculation input.

        The text is the value in nanometres rather than what was typed,
        so '0.18 µm' and '180' are one input and the header reads
        `180 nm (1.8e-07 m)` either way.
        """
        nm = self.thickness_nm()
        return InputValue(nm_to_m(nm), "m", f"{nm:.12g}", "nm")

    def _thickness_signature(self):
        """The thickness as the staleness trace samples it.

        The same text `_thickness_input()` puts in the result, so an
        unedited box is never stale. Raw text while the box does not
        parse yet - a trace fires on every keystroke.
        """
        try:
            return f"{self.thickness_nm():.12g}"
        except ValidationError:
            return self.thickness_entry_var.get().strip()

    @staticmethod
    def _thickness_nm_column(params):
        """A run's thickness for its `thickness_nm` column, without the
        residue a metres-to-nanometres round trip leaves behind."""
        return float(f"{m_to_nm(params.thickness_m):.12g}")

    # ---- the run ----
    def _ready_to_run(self):
        """Refuse a second run while the first is still unwinding.

        `run_in_progress()` stays true until instrument ownership has
        been released, which is later than "the worker thread finished".
        An instrument that has not been handed back is not free,
        whatever the thread is doing.
        """
        if self.run_in_progress():
            return False
        # The other tab may hold the SMU. Asked here rather than at the
        # claim, so the refusal lands before the operator is sent to the
        # switch box (and, for Hall, the magnet).
        if self.refuse_if_sibling_busy():
            return False
        if not self.app.is_connected("source"):
            messagebox.showwarning("Not connected", "Connect the SMU first.")
            return False
        if not self._summary_collision_ok():
            return False
        return True

    def _configure(self, run, smu, params):
        """Put the instrument into the state this run needs.

        Applied every run rather than once at connect, for the same
        reason as remote sense: otherwise the instrument keeps whatever
        the last experiment left it in, and the same sample reads
        differently depending on history.
        """
        run.checkpoint("configure")
        smu.set_source_function("current")
        # Ranging, all four axes, stated once before the output goes on.
        # Both experiments source current and measure voltage, so:
        #
        #   source current   the level being driven, +/- level_a
        #   source voltage   AUTO - nothing sources voltage here
        #   measure current  the same current, read back per point
        #   measure voltage  the operator's chosen voltage range
        #
        # The source range is sized to the largest magnitude this run
        # will source and set once, never re-sent while the sample is
        # live - house rule 12, where the electrical reason is: a range
        # change mid-run leaves a step in the data that a fit reads as
        # resistance.
        #
        # Every driver in the suite rounds *up* - the U2722A and miniSMU
        # pick the smallest range that still fits, and the SCPI and TSP
        # range commands select a range that accommodates the value - so
        # sizing to the level itself cannot clamp it.
        #
        # The form uses None for "let it autorange"; the plan spells
        # that AUTO. Converted here, at the boundary, which is where
        # RangePlan insists such conversions happen - a plan accepting
        # None would be treating the shape of an unset variable as a
        # deliberate choice.
        #
        # Note what is NOT here: a measurement range for current. The
        # measured current is read back from the source, so it has no
        # separate measure range - `for_sourcing` is what keeps that
        # axis out of reach.
        ranges = RangePlan.for_sourcing(
            "current",
            source_range=abs(params.level_a),
            measure_range=(AUTO if params.voltage_range_v is None
                           else params.voltage_range_v))
        run.set_metadata(ranges=smu.apply_ranges(ranges, log=self.log))
        smu.set_remote_sense(True)
        run.set_metadata(compliance_applied=apply_compliance(
            smu, "current", params.compliance_v, self.log))
        # The wait at each point is the host's, in `_sweep()`: a run.sleep
        # that Stop cuts short. An instrument-side delay as well would
        # double every one of eighty waits.
        smu.set_source_delay(0.0)

        applied_nplc = apply_nplc(smu, params.nplc, self.log)
        applied_high_z = apply_high_z(smu, params.high_z, self.log)
        # Recorded on the run rather than on `self`: what the instrument
        # actually accepted can differ from what was asked for, and it
        # belongs to this run, not to the experiment.
        run.set_metadata(
            nplc=applied_nplc if applied_nplc is not None else "",
            output_off_mode=("high-Z" if applied_high_z
                             else ("normal" if applied_high_z is not None
                                   else "")))

        # The last gate before the output goes live. The race it
        # prevents is Stop pressed during configuration, followed by
        # the worker energising anyway.
        run.checkpoint("before output on")
        smu.output_on()
        self.log("Output ON")
        self.app.ui(self.set_lamp, True)
        # PREPARING -> RUNNING. Setup succeeded and the sample is live;
        # from here a cancellation has something to discard.
        run.start()

    def run_curvature(self, run, label, clamped):
        """`check_curvature` on a run's own readings - measured voltage
        against measured current, the points its line is fitted to.
        Background thread. Every four-contact run is fitted as a line,
        so every one is checked."""
        currents, voltages = vi_points(run.readings)
        return self.check_curvature(label, currents, voltages,
                                    clamped=clamped)

    # ---- the settling check (see experiments/settling_check.py) ----
    def settling_request(self):
        """Step to whichever end of the sweep is further from zero,
        through the selected position, configured as its run would be.
        Each tab's `_run_params()` reads the form."""
        params = self._run_params()
        level = (params.stop_a if abs(params.stop_a) >= abs(params.start_a)
                 else params.start_a)
        return SettlingRequest(
            sample=params.sample, sweep=params, mode="current", level=level,
            compliance=params.compliance_v, position=params.position,
            label=f"Pos{params.position}")

    def settling_confirm(self, request):
        """The run's own gates, less the magnet: settling is timed on
        the current path, which the field does not change."""
        params = request.sweep
        if not messagebox.askokcancel(
                "Confirm position",
                f"Set the switch box to position {params.position}.\n\n"
                f"Click OK to measure settling."):
            return False
        try:
            self.app.check_source_point("source", current=params.level_a,
                                        voltage=params.compliance_v,
                                        sourcing="current")
        except Exception as e:
            self.log("Refused:", e)
            messagebox.showerror("Outside instrument limits", str(e))
            return False
        return self.confirm_terminal_voltage(params.compliance_v)

    def settling_prepare(self, run, smu, request):
        """The run's configuration - which brings the output on - then
        zero, as a run's start delay would set its first level."""
        self._configure(run, smu, request.sweep)
        run.checkpoint("settling: zero")
        smu.set_current_level(0.0)

    # ---- the contact check ----
    def contact_reference(self, sample_id):
        """The largest |resistance| this sample has given so far, and
        which run gave it, as `(ohms, "Van der Pauw PosA #3")`.
        `(None, "")` when there is nothing to compare with. Main thread.

        Looked for across every four-contact tab in the window, not just
        this one. The usual order is Van der Pauw first, so the first
        Hall run of a sample already has a reference - and on one film,
        no Hall reading should sit far above Van der Pauw's.

        A run flagged as clamped is left out: its slope describes the
        limit, not the sample, and an open contact would otherwise raise
        the bar for every run after it.
        """
        best, where = None, ""
        for exp in self.app.experiments:
            if not isinstance(exp, FourContactExperiment):
                continue
            for record in exp.run_store.all_runs():
                meta = record.metadata
                if meta.get("sample_id") != sample_id:
                    continue
                if meta.get("compliance_suspected") == "yes":
                    continue
                currents, voltages = vi_points(record.readings)
                slope, _, _, _ = fit_sweep(currents, voltages, "current")
                if slope is None or not math.isfinite(slope):
                    continue
                if best is None or abs(slope) > best:
                    best = abs(slope)
                    where = (f"{exp.TAB_NAME} {meta.get('dataset', '')} "
                             f"#{meta.get('meas_number', '')}").strip()
        return best, where

    def contact_check_fields(self, sample):
        """The contact-check fields of a run's parameters, read from the
        form and the run store now, on the main thread."""
        enabled = (bool(self.contact_check_var.get())
                   if hasattr(self, "contact_check_var") else True)
        reference = None
        if enabled:
            reference, _ = self.contact_reference(sample.sample_id)
        return {"contact_check": enabled,
                "contact_reference_ohm": reference}

    def _corner_note(self, position):
        """'current through corners 2 and 4, voltage across 1 and 3'."""
        roles = self.CORNER_ROLES.get(position, {})

        def corners(kind):
            return " and ".join(str(c) for c, role in sorted(roles.items())
                                if role.startswith(kind))

        current, voltage = corners("I"), corners("V")
        if not current:
            return ""
        return f"current through corners {current}, voltage across {voltage}"

    def _check_contacts(self, run, smu, params):
        """One reading at each end of the sweep's current, before the
        sweep. Background thread, output on. Raises `ContactCheckFailed`
        to refuse the run.

        Two faults, both met at the bench on 2026-11-09:

        * **Open.** A reading at the compliance limit, or none: the
          current path is broken. Eighty points of it would have
          measured the limit.
        * **Far too high.** A resistance `CONTACT_CHECK_RATIO` or more
          times the largest the sample has given on earlier runs
          (`params.contact_reference_ohm`). A clean straight line at
          2 kOhm on a film whose other runs read 0.5 Ohm is a contact,
          not the sample - and it fits as convincingly as a good run.

        At the sweep's own peak current, not a gentler one: a sweep that
        will clamp is caught at the current that clamps it, and a
        four-contact reading on a low-resistance film needs the current
        to rise above the noise. Same sense and ranges as the sweep -
        nothing is reconfigured on a live output. The readings are not
        kept; the resistance they give is recorded on the run.

        What it cannot see: a fault that appears during the sweep, and
        on a sample's first run, anything but an open circuit - there is
        nothing yet to compare with.
        """
        if not params.contact_check:
            run.set_metadata(contact_check_ohm="")
            return
        run.checkpoint("contact check")
        compliance = run.metadata.get("compliance_applied")
        if not isinstance(compliance, (int, float)) or compliance <= 0:
            compliance = params.compliance_v
        settle = max(params.delay_s, self.CONTACT_SETTLE_S)
        where = f"Pos{params.position}"
        corners = self._corner_note(params.position)
        corners = f" ({corners})" if corners else ""

        readings = {}
        for level in (-params.level_a, params.level_a):
            run.checkpoint("contact check")
            smu.set_current_level(level)
            run.sleep(settle, stage="contact check")
            v, current = smu.measure()
            readings[level] = (v, current)
            if v is None or current is None \
                    or abs(v) >= LIMIT_FRACTION * compliance:
                shown = "no reading" if v is None else f"{v:.4g} V"
                raise ContactCheckFailed(
                    f"{where}{corners}: at {level:+.3g} A the voltage read "
                    f"{shown}, at the {compliance:g} V compliance limit. "
                    f"The current path is open, a contact on it is very "
                    f"poor, or VLIM is too low for this current.\n\n"
                    f"Check the contacts and the switch box - or raise VLIM "
                    f"or lower the current - then run again. Nothing was "
                    f"recorded.")

        v_neg, i_neg = readings[-params.level_a]
        v_pos, i_pos = readings[params.level_a]
        if i_pos == i_neg:
            run.set_metadata(contact_check_ohm="")
            return
        ohms = (v_pos - v_neg) / (i_pos - i_neg)
        run.set_metadata(contact_check_ohm=ohms)
        self.log(f"Contact check {where}: {_ohms_text(ohms)}")

        reference = params.contact_reference_ohm
        if reference is None or reference <= 0:
            self.log("Contact check: no earlier run of this sample to "
                     "compare with; open-circuit check only.")
            return
        if abs(ohms) >= self.CONTACT_CHECK_RATIO * reference:
            raise ContactCheckFailed(
                f"{where}{corners} reads {_ohms_text(ohms)} at "
                f"\u00b1{params.level_a:.3g} A, {abs(ohms) / reference:.0f} "
                f"times the largest this sample has given so far "
                f"({_ohms_text(reference)}).\n\nOn one film the "
                f"four-contact readings sit within a few times of each "
                f"other, so this is most likely a contact or the switch "
                f"box, not the sample. Check them and run again. Nothing "
                f"was recorded.\n\nIf the reading is right, untick "
                f"'Check contacts first' and run again.")

    def _sweep(self, run, smu, params, polarity_key, extra=None):
        """Step the current from start to stop, reading at each level.
        Background thread, with the output already on.

        Returns `{"pos": [(v, i), ...], "neg": [...]}` - the readings in
        each half of the sweep, which each experiment then treats exactly
        as it treated the two polarity blocks. A level at zero, when the
        points put one there, is read and kept in the file but belongs
        to neither half.

        `polarity_key` is the column each experiment has always named
        the polarity with, and `extra(v, i)` adds the columns of its
        own. Every reading goes onto the run context, so a cancelled
        run's readings are discarded with it.

        Each reading is drawn on the plot as it lands, measured voltage
        against measured current, as the run's curve will be drawn once
        it commits.
        """
        levels = params.levels_a
        tiny = params.level_a * 1e-9
        halves = {"pos": [], "neg": []}
        feed = LiveFeed(self)
        label = (getattr(params, "combination", None)
                 or getattr(params, "position_label", None)
                 or params.dataset)
        drawn_i, drawn_v = [], []
        if self.app.is_connected("source"):
            self.settle_at_start(run, smu.set_current_level, levels[0],
                                 params.start_delay_s, stage="start delay")
        for n, level in enumerate(levels, start=1):
            half = ("pos" if level > tiny else
                    "neg" if level < -tiny else "zero")
            run.checkpoint(f"point {n}")
            if not self.app.is_connected("source"):
                break
            smu.set_current_level(level)
            # `run.sleep` rather than `time.sleep`: it wakes early when
            # cancelled, so Stop during a settle is felt at once.
            if params.delay_s > 0:
                run.sleep(params.delay_s, stage=f"settle point {n}")
            reading = {"point": n, polarity_key: half, "level_A": level,
                       "timestamp": datetime.datetime.now().isoformat()}
            try:
                v, current = smu.measure()
            except Exception as e:
                self.log(f"Point {n}/{len(levels)} error: {e}")
                reading.update({"voltage_V": "", "current_A": "",
                                "error": str(e)})
                if extra is not None:
                    reading.update({k: "" for k in extra(None, None)})
                run.add_reading(reading)
                run.record_error(str(e))
                continue
            self.log(f"Point {n}/{len(levels)} I={current} V={v}")
            reading.update({"voltage_V": v, "current_A": current,
                            "error": ""})
            if extra is not None:
                reading.update(extra(v, current))
            run.add_reading(reading)
            if half in halves and v is not None and current is not None:
                halves[half].append((v, current))
            if v is not None and current is not None:
                drawn_i.append(current)
                drawn_v.append(v)
                feed.update(label, drawn_i, drawn_v)
            self.app.ui(self.progress_var.set,
                        f"point {n}/{len(levels)}")
        feed.finish(label, drawn_i, drawn_v)
        return halves

    def _stage_temperature(self):
        """Current stage temperature, or None when there's no usable
        reading. Recorded per run because both sheet resistance and the
        Hall quantities depend on it - carrier density and mobility
        strongly."""
        if not self.temp_ctrl.is_connected():
            return None
        status = self.temp_ctrl.status()
        if status.is_stale or status.fault or status.temp_c is None:
            return None
        return round(status.temp_c, 1)

    # ---- results table ----
    def toggle_row(self, event):
        """Click in the checkbox column toggles that row's ☑/☐, and
        redraws: ticked rows are drawn beside the newest run."""
        if self.tree.identify("region", event.x, event.y) != "tree":
            return
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return
        current = self.tree.item(row_id, "text") or ""
        self.tree.item(row_id, text="☐" if current == "☑" else "☑")
        self.refresh_plot()

    def delete_ticked(self):
        """Inherited behaviour, plus dropping the curves from the plot."""
        super().delete_ticked()
        self.refresh_plot()

    def clear_output(self):
        """Inherited behaviour, plus clearing the plot."""
        super().clear_output()
        self.refresh_plot()

    # ---- the V-I plot ----
    #: What labels a run in the plot legend, after its measurement
    #: number: the results-table column holding its position.
    PLOT_LABEL_COLUMNS = (1,)

    def refresh_plot(self):
        """Redraw the V-I plot from the stored runs. Main thread only.

        The ticked runs and the newest one (`rows_to_plot`), the same
        rule as the IV sweep. Each run is its sweep, with the
        straight line through it: the slope is the run's resistance and
        the intercept the offset the two polarities cancel, so a run
        whose points leave the line is visible before its numbers are
        copied. Drawn from the run store rather than from a second copy
        of the data, so a deleted run cannot linger on the axes.
        """
        if not hasattr(self, "plot_ax") or not hasattr(self, "tree"):
            return
        items = [i for i in self.tree.get_children()
                 if self.run_store.get(i) is not None]
        shown = rows_to_plot(self, items)

        datasets = []
        for item in shown:
            record = self.run_store.get(item)
            meta = record.metadata
            currents, voltages = vi_points(record.readings)
            slope, intercept, r_squared, resistance = fit_sweep(
                currents, voltages, "current")
            fit = None
            if None not in (slope, intercept, r_squared):
                fit = (slope, intercept, r_squared)
            values = self.tree.item(item, "values")
            label = " ".join(str(values[c]) for c in self.PLOT_LABEL_COLUMNS)
            datasets.append({
                "label": f"#{meta.get('meas_number', '')} {label}",
                "x": currents,
                "y": voltages,
                "fit": fit,
                "resistance": resistance,
            })

        draw_datasets(self, datasets, xlabel="Current",
                      ylabel="Voltage", show_fit=True, fit_each=True)
        # Engineering prefixes on the ticks: a microamp sweep otherwise
        # labels its axis -0.000001 ... and the labels collide.
        self.plot_ax.xaxis.set_major_formatter(EngFormatter(unit="A"))
        self.plot_ax.yaxis.set_major_formatter(EngFormatter(unit="V"))
        # Hall's plot sits in the narrow middle column, where nine
        # engineering labels along the current axis run into each other.
        self.plot_ax.xaxis.set_major_locator(MaxNLocator(5))
        self.plot_canvas.draw_idle()


def _ohms_text(ohms):
    """'2.05 kOhm' - a resistance with an engineering prefix."""
    return EngFormatter(unit="\u03a9", places=3)(ohms)


def vi_points(readings):
    """(currents, voltages) from the readings that have both.

    A reading that errored carries blanks, and is left out of the fit
    and the plot rather than drawn at zero.
    """
    currents, voltages = [], []
    for reading in readings:
        v, i = reading.get("voltage_V"), reading.get("current_A")
        if isinstance(v, (int, float)) and isinstance(i, (int, float)):
            currents.append(i)
            voltages.append(v)
    return currents, voltages


def half_means(half):
    """One half of a sweep as its mean voltage and mean current, or
    (None, None) when it has no readings."""
    if not half:
        return None, None
    return (math.fsum(v for v, _i in half) / len(half),
            math.fsum(i for _v, i in half) / len(half))
