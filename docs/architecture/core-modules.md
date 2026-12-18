---
type: reference
title: "The core modules"
---

# The core modules

One row per module, answering the question a file list cannot: **what
breaks without it.** Paths are relative to the `smuniversal_lab_suite/`
package.

That third column is the one this note was asked for. `core/` has grown
to the point where several files look like dead code from outside, and
one of them genuinely does nothing unless asked — deliberately. Reading it does
not say so.

| Module | Holds | Called by | Without it |
|---|---|---|---|
| `core/base_app.py` | `LabApp` - the window, the tabs, the UI queue, connections, ownership, saving | everything | there is no application. See [The application shell](app-shell.md) |
| `core/run_control.py` | `RunController`: states, cancellation tokens, provisional readings, the commit gate | every experiment via `begin_run()` | a cancelled run can still commit its data. See [The run lifecycle](run-lifecycle.md) |
| `core/ownership.py` | Exclusive instrument ownership, application-wide | `LabApp.claim_instrument` | two tabs drive one instrument at once. See [Instrument ownership](ownership.md) |
| `core/calculation.py` | `CalculationInput`, `validate`, `derive`, `DerivedResult`, `UpstreamResult`, `METHODS` | 4PP, Van der Pauw, Hall | a derived number has no lineage and no staleness gate. See [Calculation and provenance](calculation-provenance.md) |
| `core/identity.py` | `SampleRef`, `SampleRegistry`, `SESSION_ID` - stable ids for samples, runs, readings, results | calculation, run store, the session strip | provenance cites names, and names are not unique. The random tail is 64 bits, not 32: at a few hundred a day 32 bits collide about once in 260 years, not the "ten thousand" the module used to claim. A run id carries this process's `SESSION_ID` because the sequence number restarts with the app and the timestamp resolves to one second, so two launches — or two benches — produced the same first run id |
| `core/ranges.py` | `RangePlan` and its four axes; `for_sourcing()` | every experiment, every driver | source and measure ranges share one ambiguous call. See [The ranging contract](ranging.md) |
| `core/limits.py` | `SMULimits`, the envelope check, `LimitError` | every driver's `LIMITS`, the safety gate | an operating point the instrument cannot reach is accepted |
| `core/parameters.py` | Immutable per-run parameter snapshots, SI-suffixed | every experiment | a widget edited mid-run changes what the run claims it did. See [Units: SI inside, convert only at the edges](../rules/05-si-inside.md) |
| `core/validation.py` | Shared validators for operator-typed fields | every setup panel | `2.5` in an integer box silently becomes 2. See [Operator input goes through `core.validation`](../rules/06-validate-operator-input.md) |
| `core/units.py` | The unit convention and `UNIT_SUFFIXES` | parameters, the unit test | suffixes get invented per experiment |
| `core/run_store.py` | `Run`, `RunStore`, the CSV writer (`unique_filename` is `LabApp`'s) | every experiment | runs are written as they complete. See [Results and saving — no auto-save, ever](../rules/03-no-auto-save.md) |
| `core/checkup/` | `Checkup` - the tiered commissioning probe, one module per tier plus `base` and `report`; `probe_levels_for()` - the levels it sources, reconciled against each driver's envelope; `LoadCheckup`, `SupplyCheckup` and `MeterCheckup` - the same three tiers for the fleets whose premise differs, chosen by `checkup_for()` | `tools/smu_checkup.py` | a driver is trusted because its tests pass, which is not the same claim. And one probe level for every instrument is a level some instrument cannot express - see [A test level the instrument cannot express](../faults/34-a-probe-the-instrument-cannot-express.md) |
| `core/readback.py` | The five states an instrument's answer about its own state can be in, and which of them is a pass | `BaseSMU.verify_compliance/verify_range/verify_power_limit`, `core/checkup/` | a setting is a request until something reads it back, and a readback nobody has verified is not evidence. See [A setting reported from the command that was sent](../faults/33-a-setting-never-read-back.md) |
| `core/provenance.py` | `head_commit()`, `firmware_from_idn()`, `describe()` - which code and which firmware a bench report describes | `tools/smu_checkup.py`, via `core/checkup/`'s report header | a finding is a claim about a version of the code *and* a version of the instrument, and reports recorded neither. Comparing a clean 2026-08-06 GSM-20H10 checkup against a six-failure 2026-08-18 one cost five rounds of hypotheses that a commit sha answers in one line |
| `core/quick_connect.py` | `choices()`, `routes()`, `connect()` - an instrument chosen by name, reached without a transport or an address being asked for | `core/gui/connection_panel.py`'s Quick Connect row | a PC without NI-VISA reaches GPIB only through the direct GPIB-USB-HS transport, which cannot list the bus, so every address had to be remembered. VISA when a VISA backend owns a GPIB board, the adapter directly otherwise; `LabApp.connect_role(expect=...)` refuses whatever else answers before its `reset()` runs |
| `core/addresses.py` | `BENCH` - every instrument and how it is attached, which `GPIB_MAP` and `USB_IDS` are read off; `SERIAL_IDS`, `keep()`, `label()`, `filtered()` | `core/gui/connection_panel.py`, `core/quick_connect.py` | the dropdown listed whatever a scan returned - TCPIP entries invented by a network scan, phantom motherboard COM ports, `::RAW` duplicates - and spelled the real ones `USB0::8580::125::gew852313::0::INSTR`. Bench wiring, not a fact about the instruments: a wrong entry mislabels a row and nothing more, because identity still comes from `*IDN?` at connect |
| `core/gui/tooltips.py` | `Tooltips`, and the `tip()` helper panels call | every panel that explains itself | a panel that is obvious to whoever wrote it. On by default and switched off by the "Show tooltips" box, shown at the pointer once it rests, one manager per window so two tooltips cannot share the screen, and the words live beside the widget rather than in a catalogue that would drift from it |
| `core/gui/help_link.py` | the [?] button, `SITE_URL`, `open_guide()` | the header strip of every window, and the plotter's toolbar | the user guide being one search away rather than one click. Each window opens its own page - an experiment's `GUIDE_PAGE`, the tab in front's in a window with two - and `tests/test_help_link.py` fails if one names a page the site does not have |
| `core/gui/equations.py` | `EquationsWindow`, `render()`, `number()` | `Experiment.show_equations()` | the arithmetic behind a result was only in the code and the docs. Typeset with matplotlib's mathtext, which needs no TeX installation; a formula too wide for the window is re-rendered smaller rather than cut off |
| `core/progress.py` | `remaining_seconds()`, `format_remaining()`, `seconds_per_reading()` - the time-left arithmetic behind every tab's progress bar | `experiments/base_experiment.py` (the one-second timer), each experiment's `estimate_run_seconds()` | nothing tells the operator how long a run will take. Pure numbers: the pace of the readings so far once a few are in, the experiment's estimate from its settings until then, shown to the second |
| `core/settling.py` | `analyse()` and `Settling` - a step response fitted to one exponential with its settled value free; tau, the time to settle within `TARGET` (0.1 %), and the did-not-settle, noise-limited and too-fast flags; `round_up()`, `describe()` | `experiments/settling_check.py` | the Delay a high-resistance sample needs is guessed, and a parabolic V-I curve is read as the sample. Pure numbers, so every flag is tested against a step response made to order |
| `core/curvature.py` | `measure()` and `Curvature` - a parabola fitted beside a sweep's straight line; the bow and its t-value, `BOW_LIMIT` (2 %) and `T_LIMIT` (5) | `Experiment.check_curvature()`, called by IV sweep (fit ticked), Van der Pauw and Hall before they commit | a sweep that bows - a Delay too short for a high-resistance sample, contacts that are not ohmic, heating - still gives a slope and an R-squared close to 1, and the slope is read as the resistance. Even bends only: an S-shaped sweep is not caught |
| `core/clamping.py` | `detect_clamping()` and its four tuning constants | `Experiment.check_clamping()`, called by every experiment before it commits | a run that ran into its compliance fits and averages as neatly as one that did not. Reads the data rather than asking the instrument, so it works where there is no compliance flag. The thresholds live here and nowhere else |
| `core/event_log.py` | JSON Lines record of how every run ended | `experiments/base_experiment.py`, via a sink injected into `RunController` | a cancelled or failed run would leave no trace once the window closed. Records *that* a run happened, never what it measured |
| `core/launcher.py` | `WINDOWS`, the picker, `main()`, `needs_instrument_lock()` | `main.py`, and the `smu-lab-suite` console script | the application would have no importable entry point. A console script must name `module:function`, and pointing one at `main.py` would install a top-level `main` into site-packages |
| `core/single_instance.py` | machine-wide lock, taken by `core/launcher.py`'s `main()` before any window, and given back when the CSV plotter is chosen - it opens no instrument | `core/launcher.py` | two copies could each open the same instruments, each believing it controlled the output state. The lock is held by the OS, not written down, so a crash cannot leave it stuck |
| `core/version.py` | `__version__`, `app_version()`, `build_id()` | `core/run_store.py`, `core/event_log.py` | stored files could not say which code wrote them. Not read from packaging metadata: `importlib.metadata` needs an installed distribution, and neither a checkout nor a frozen `.exe` is one. The version alone was not enough either — `0.1.0` did not move across every behaviour-changing wave, so `build_id()` welds the commit on (`0.1.0+g5e7308eff34a`, `.dirty` on a modified tree, `+unknown` where it cannot be determined), reusing `core/provenance.py`'s `head_commit()` rather than asking git a second way |
| `core/thread_guard.py` | Tk-access-from-a-worker diagnostic | `core/launcher.py`'s `launch()` via `install_from_environment()`, which does nothing unless `SMULAB_TK_THREAD_GUARD` is set - opt-in and off | nothing at runtime. It is instrumentation, which is why it looks like dead code |
| `core/gui/connection_panel.py` | One row per role the experiment declares | every experiment | each experiment writes its own connection UI |
| `core/gui/console_panel.py` | The shared scrolling log | `LabApp`, for every tab | see [The console stays](../rules/02-console-stays.md) |
| `core/gui/temp_panel.py` | The stage panel | experiments that list it in `PANELS` | see [The temperature stage is one line](../rules/04-temperature-stage.md) |
| `core/gui/session_strip.py` | What is true of the whole window, not one tab: sample name, folder | `LabApp` | sample identity becomes per-tab and the two can disagree |
| `core/gui/plot_panel.py` | Embedded matplotlib; `LiveFeed`, `show_live`, `end_live` for the run in flight; `rows_to_plot` for which stored runs are drawn | any experiment producing curves | four copies of the same canvas plumbing, and of the rule for which runs are on the axes. A run's readings are provisional until it commits, so the run in flight is drawn from copies the worker hands over - throttled to four redraws a second so Stop stays responsive - and is cleared when the run ends, committed or not |
| `core/gui/settling_window.py` | `SettlingWindow`, `show()` - the settling check's readings drawn as they arrive, the fit and its band, the suggested Delay and the Use button | `experiments/settling_check.py` | a check that ran for a minute with nothing to watch, and a number with no curve to judge it by. Closing it stops a check that is still running |
| `core/gui/corner_diagram.py` | The square with four labelled contacts | Van der Pauw, Hall | the operator guesses which contact is which |
| `core/gui/widgets.py` | Small shared widgets | panels | layout drifts between experiments |
| `core/transports/base.py` | The `Transport` contract | every transport | see [Sweeps and transports](sweeps-and-transports.md) |
| `core/transports/visa_transport.py` | pyvisa, multi-backend merge and fallthrough | most instruments | an instrument visible to one VISA backend is invisible to the app. Deviation 35 |
| `core/transports/ni_gpib_usb_hs_transport.py` | opt-in direct PyUSB/libusb path for a genuine NI GPIB-USB-HS | connection panel and `smu_checkup.py`, only when explicitly selected | a Windows bench with no VISA stack cannot reach its occasional GPIB instrument. Commissioned on Windows against a B2901A, all three tiers; see [Direct NI GPIB-USB-HS transport](direct-gpib-usb-hs.md) |
| `core/transports/serial_transport.py` | Raw pyserial | instruments on a plain serial line | - |
| `core/transports/minismu_transport.py` | Adapter around the vendor library | the miniSMU | see [Undalogic miniSMU MS01](../instruments/undalogic-minismu.md) |
| `core/transports/null_transport.py` | The wire that isn't there | demo mode | demo bypasses the real connect path and stops testing it. See [Dummy SMU (demo mode)](../instruments/dummy-smu.md) |
| `devices/temperature_control.py` | Seeeduino Xiao hot/cold stage over a serial side channel | `temp_panel` | see [Devices — why the stage is not a driver](devices.md) |

## The layering rule

```
experiments/  ->  drivers/  ->  core/transports/
                     ^
                  core/  (shared services: run control, ownership,
                          calculation, identity, ranging, units)
```

Nothing in `core/` imports from `experiments/`, and no driver imports an
experiment. If breaking that ever feels necessary, something is in the
wrong layer.

The concrete reason, rather than the principle: Hall consumes a sheet
resistance from Van der Pauw, and if it did that by naming
`VanDerPauwExperiment`, **no Hall tab could open without dragging Van
der Pauw in** and the two would stop being separable. It asks
`app.provider_of("sheet_resistance")` instead — a capability, not a
class reference. The 4PP computes a sheet resistance too; the day it
shares a window with Hall it declares the same string and nothing else
changes.

## The pattern that keeps recurring

**Declare a capability; never key on a name.** It appears four times:

| Declaration | Consumed by | Instead of |
|---|---|---|
| `PROVIDES` / `provide()` | `app.provider_of(name)` | importing the other experiment |
| `SUMMARY_QUANTITIES` | `write_sample_summary` | a per-experiment summary writer |
| `REMOTE_SENSE_CONTROL`, `HIGH_Z_OFF`, `SWEEP_KIND` | GUI enablement, file columns | `if model == "U2722A"` |
| `MODEL_IDS` in the registry | auto-detection | a hardcoded dropdown |

Each replaced something keyed on a model string or a class name. The
failure that motivates all of them is the same: **a name written in two
places is a name that will disagree with itself**, and the copy that
drifts is the one nobody is watching.

## A module that looks deletable and is not

`core/thread_guard.py`'s only runtime caller, `launch()`, installs it
just when `SMULAB_TK_THREAD_GUARD` is set: it is opt-in
instrumentation, off by default. It answers "is anything still reading
Tk from a worker?" and exists because that question was once answered
wrongly — see [`app.ui()` is a queue, not a direct callback](../rules/08-ui-is-a-queue.md).
