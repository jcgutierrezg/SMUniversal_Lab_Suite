# Changelog

Newest first. **Append-only**: a new entry goes on top and existing
entries are not edited.

**What an entry says is what changed and why it matters** — the
conclusion, and what was added or removed. Not how the conclusion was
reached, and not the incident that led to it.

The reasoning is not thrown away; it is put where it will be found
again. A measured fact about an instrument goes in
`docs/instruments/<name>.md`. A mistake worth not repeating goes in
`docs/faults/`. A design constraint goes in `docs/architecture/` or
`docs/rules/`. Anything that survives none of those tests was working
material, and carrying it here costs more than it pays.

**A retracted hypothesis never appears.** Read back cold, an account of
a wrong mechanism is indistinguishable from a finding, and this file has
misled its own authors that way. See
[A probe asked where the answer is already known](docs/faults/19-non-discriminating-probe.md).

> **Two exceptions have been made to append-only.** On 2026-08-27 every
> entry above Wave 6e was condensed under the rules above, and on
> 2026-09-03 every entry above Wave 7g was. Nothing was deleted without
> first checking that it lived in the file that owns it, or moving it
> there — the second pass moved incident narrative into the fault notes,
> which is where it belongs and where it is now in a comparable shape.
> Both were deliberate, single breaks of the rule; the rule holds either
> side of them.

**Each entry is headed with the version it shipped in**, the number in
`smuniversal_lab_suite/core/version.py` that the same push set, and the date
of that push. One push can carry more than one entry; each is headed with the
same number. Entries before 0.9.1 predate the number, and 0.9.1 to 0.9.3 say
it in their first line. The entries for 0.9.4 to 0.9.13 were first written
as "Unreleased" and never renamed. On 2026-09-25 each was given the version
and date of the push that carried it, read from git. Only the headings
changed.

The work up to Wave 7 was organised as numbered waves adopting one code
review. That adoption ended with Wave 7; the numbering continues from
Wave 8 as a plain sequence number for a unit of work.

## 1.3.1 - A curved sweep is flagged

*2026-12-18*

- **IV sweep (with Linear fit ticked), Van der Pauw and Hall check each
  run's shape** beside its straight-line fit. A parabola is fitted
  alongside the line, and a run whose bow - the largest gap between the
  two, as a fraction of the line's span - is 2 % or more, and real
  rather than noise (the square term five standard errors from zero), is
  warned about once it is in the table. A Delay too short for the sample
  bends a sweep, and the warning points to Settling...; contacts that are
  not ohmic, or heating, bend one too. The run is kept. A run already
  flagged as clamped is not warned about twice.
- Runs record `fit_curvature` and `curvature_suspected`. File schema 6.

## 1.3.0 - Measure how long a sample takes to settle

*2026-12-18*

- **A Settling... button beside the Delay box** on IV sweep, Van der Pauw
  and Hall measures how long the sample takes to follow a step, for
  high-resistance samples whose V-I curves bend at a short Delay. It
  configures the instrument as the run would, steps the source from zero
  to the sweep's far end, and reads until the reading stops moving,
  drawing it live in its own window. A single exponential is fitted to
  the readings, and the window gives the time constant, the Delay that
  reads each point within 0.1 % (about 7 tau, rounded up) and any flags:
  did not settle (a reading that keeps drifting is heating, ions or
  traps, which a longer Delay does not fix), noise-limited, or settled
  before the first reading. *Use* fills Delay and raises a shorter Start
  delay to match. Stop ends the check early and keeps what was read.
  Nothing goes in the results table.
- **Runs record the check.** Every IV sweep, Van der Pauw and Hall run
  has `settling_tau_s`, `settling_delay_s`, `settling_target` and
  `settling_note` columns, filled from the last check of the same sample
  (and position) and empty otherwise. File schema 5.
- The demo SMU can lag like a slow sample (`settling_tau_s`, off by
  default), so the check is tested without hardware.

## 1.2.13 - The plot follows a run as it is taken

*2026-12-18*

- **IV sweep, Van der Pauw, Hall and 4PP draw each run while it is being
  taken**, marked *(running)* in the legend, up to four redraws a second.
  A sweep that bends because the Delay is too short for a high-resistance
  sample, or that runs into compliance, shows it within a few points and
  can be stopped. The fit is drawn when the run commits; a run that is
  stopped or fails leaves nothing on the plot. With IV repeats or periodic
  cycles, finished sweeps stay on the plot while the next is taken. A
  hardware sweep (the miniSMU sourcing voltage) is still drawn at its end.
- **The newest run is always plotted**, beside any ticked rows, in every
  tab including Fixed source. Before, with earlier rows ticked, a run that
  had just finished stayed off the plot until they were unticked. With
  Overlap runs unticked the plot shows the newest run alone - during a
  run, the one being taken.
- `BaseInstrument.sweep_snapshot()` returns a software sweep's points so
  far, as copies, for the live plot; None for a hardware sweep. It changes
  nothing a sweep does, but it is code in `base_instrument.py`, so **every
  instrument now owes a checkup** (`docs/open/checkup-owed.md`).

## 1.2.12 - The 4PP Delay is waited on the PC

*2026-12-17*

- **Fixed: a 4PP run with a Delay of about 3 s or more stopped at the
  first point** with "The instrument stopped answering". The Delay was
  handed to the instrument, where it ran inside the reading, and every
  driver waits 3 s for a reply. Seen on the Keithley 2611A at 5 s, on
  every attempt; it applied to every SMU. The Delay is now waited on the
  PC between setting a level and reading it, as Van der Pauw and Hall
  already did, and the instrument is given no delay. Stop during the
  wait is immediate. See
  [fault 50](docs/faults/50-a-wait-inside-a-timed-read.md).
- No driver changed; nothing is owed a checkup.

## 1.2.11 - Guide screenshots show the Quick Connect row

*2026-12-07*

- Every window's pictures, in both looks, recaptured: the Instruments
  panel now shows the Quick Connect row with Demo chosen and the Manual
  box in its title.
- `tools/capture_screens.py` chooses Demo in the instrument box rather
  than in the Manual row's hidden connection box.

## 1.2.10 - Fault 49 in the site navigation; the crash fix retested

*2026-12-07*

- `mkdocs.yml` lists fault 49. It was rebuilt before the note was added
  to git, and the builder lists only tracked files, so 1.2.9 went out
  without it and failed `tests/test_docs.py`.
- Fault 49 records the bench retest on 1.2.9: the same press on the
  same PC, no adapter plugged in, gave the "not plugged in" dialog and
  no crash.

## 1.2.9 - The chooser no longer crashes a later Connect; plainer GPIB failures

*2026-12-07*

- **Fixed: the app could close with no message on a Connect.** The window
  chooser's `Tk` outlived it until the garbage collector ran, and when
  that happened on a worker thread Tcl aborted the process. Seen at the
  bench on the first Quick Connect press. `pick_window()` now frees it on
  the main thread. Any worker could have triggered it, a run included,
  and a crash mid-run leaves the outputs on. See
  [fault 49](docs/faults/49-a-window-freed-on-the-wrong-thread.md).
- **Quick Connect says when a GPIB instrument did not answer**: "did not
  answer at GPIB address 25 - check it is switched on and its cable is
  connected", for VISA's bus error, no-listener and timeout codes. The
  full error goes to the console. Other failures keep their full text.
- **A GPIB-USB-HS that is not plugged in says so** before any advice
  about the WinUSB binding, in Quick Connect and Manual alike.
- Checked at the bench: Quick Connect reached GPIB instruments on a PC
  with NI-VISA and on one without, and on the NI-VISA PC chose VISA with
  nothing on the bus switched on.

## 1.2.8 - Quick Connect: choose the instrument, not the address

*2026-12-07*

- **The connection panel opens on Quick Connect.** Pick the instrument
  by name and press Connect; the suite finds the transport and the
  address. Only instruments the window can use are listed, with Demo at
  the end. The old row - transport, address, Refresh, All addresses - is
  behind a **Manual** tick box in the panel title, for borrowed
  instruments and debugging, and is no longer scanned when a window
  opens.
- **GPIB goes through VISA when a VISA backend reports a GPIB board,
  and through the GPIB-USB-HS directly otherwise**, so a PC without
  NI-VISA no longer needs its addresses remembered. Manual keeps the old
  rule: it starts on VISA and never chooses the direct transport.
  Whether NI-VISA lists the adapter as a board with nothing on the bus
  switched on is not yet checked at the bench.
- **One bench table**, `addresses.BENCH`, now says where every
  instrument is; the Manual dropdown's labels are read off it. Added from
  the 2026-12-04 checkup reports: 236 at 16, 6485 at 14, 34401A at 22,
  the second 2611A at 26, TSX3510P at 11, TSX1820P at 12.
- **An instrument answering as something else is refused** before its
  reset runs, naming what answered. The two Multicomp loads, which share
  USB ids, are told apart this way. The 487 and 236 are opened with
  their own driver, so they no longer meet the "unrecognised" dialog.
- The guide describes connecting by name; the GPIB section is now
  "Connecting a GPIB instrument without NI's software". The screenshots
  still show the old row.

## 1.2.7 - Snapshot merge recipe, leaner test notes, graphify-out untracked

*2026-12-07*

- **Combining snapshots keeps every reading.** `record_id` repeats on
  every reading of a run, so the documented
  `drop_duplicates(subset="record_id")` kept one reading per run. House
  rule 3 now keeps each run's rows from one file, and the snapshot test
  checks that every reading survives once.
- **The instrument chooser** says current reversal is optional and off
  by default in the four-point probe; Van der Pauw and Hall reverse.
- **One pass per instrument** links the generated checkup-owed register
  instead of saying the whole fleet is owed a checkup.
- **`tests/README.md` and `pyproject.toml` trimmed.** Repeated
  explanations are merged; the Windows TclError record and the lint and
  mypy reasoning are in `docs/workflow/delivering-work.md`, and the
  pytest conversion's findings in the test suite audit.
- **`graphify-out/` is no longer tracked** and is ignored: 14.7 MB of
  generated graph. Build it locally when exploring the code. The docs
  builder's special case for it is gone.

## 1.2.6 - Readbacks and floors from the 2026-12-04 bench round

*2026-12-04*

The evidence is in `checkups/20261204/` and each instrument's note.

- **Readbacks now trusted**, each checked against a value set at the
  front panel: the GSM-20H10's measure-voltage range (its current range
  too, again), the Keithley 2400's ranges and compliances, the B2987A's
  current and source ranges, both TSX-Ps' over-voltage trip, and the
  Z36-24's setpoints and trip. Those checkup rows are passes now, not
  warnings.
- **The 2400 and the 236 refuse sub-count levels on both axes**, from
  their own walks: the 2400 at 16384 counts of current and 32768 of
  voltage, the 236 at 8192 and 2253, read through the load. The 2400's
  current floor is one halving above the 2401's.
- **Not changed:** the 2635B's power-limit readback stays untrusted (it
  took 3000 W, and stored a write of −1 W as 1 W), and the B2987A's
  voltage floor is not declared - its walk read an offset that is more
  likely the ammeter's on its 20 mA range than the source's.
- **The TSX-P trip's grid is coarser than the output's on both units**:
  13.37 V lands at 13.20, as 20.5 landed at 20.40 on the 3510.
- **The whole fleet was checked on this code the same day**: every
  instrument passed with no failure, and nothing is owed. The warnings
  left are the 2635B's power limit, the B2987A's and miniSMU's voltage
  floors, the loads' missing error queue and the MP710772's headroom,
  and two burst checks that did not need their declared pause.

## 1.2.5 - The readback tool verifies a two-range ladder

*2026-12-04*

`tools/bench_readback.py` only; no driver changed.

- **A model with two ranges on an axis can now be verified.** The
  B2987A's source reads back two ranges, the 20 V range and the
  1000 V pair, so after the one set by hand there was a single range
  left for two bus legs and the verdict was always inconclusive. The
  second bus leg now goes back to the range set by hand: a constant
  fails leg 1 or 2, an echo fails leg 1, and a query that latches the
  first bus write fails leg 3.

## 1.2.4 - The envelope tool reaches the 236 and the B2987A

*2026-12-04*

`tools/bench_envelope.py` only; no driver changed, so no checkup moved.

- **`--driver "Keithley 236"`** names the driver for an instrument that
  does not answer `*IDN?`, as `tools/smu_checkup.py` already did.
- **A sourced quantity the instrument does not measure is read through
  the load.** The current through the fixture's resistor has the sign
  of the voltage across it, so the 236, and the B2987A and 487 on their
  voltage axes, can be walked for a floor: `V = I x R` (or `I = V / R`)
  gives the reading back in the sourced quantity's units, and the log
  says so.
- **An axis the instrument cannot source is skipped**, and so is the
  envelope, which sources current.
- **A compliance that is a menu is tried entry by entry** until the
  driver takes one: the B2987A's 20 V range holds 20 mA and refuses
  1 mA.

## 1.2.3 - Sub-count source voltages are refused where they were measured

*2026-12-04*

- **Every driver with a measured voltage floor refuses a voltage below
  ten counts of the active source range**, as they already did a
  current: the GSM-20H10, 2401, 2611A,
  2635B and B2901A from the 2026-09-11 walks on the 2 V range, and the
  487 from 2026-10-15. On the 2 V range that is 76 µV (B2901A) to
  1.2 mV (2611A); on the 487's 50 V range, 20 mV. Below it the output
  is the zero offset, with a sign nobody commanded - and on the 487,
  which measures no voltage, that sign is what a run records. Zero is
  never refused, and real sweeps step hundreds of times above these
  floors; a sweep through zero in microvolt steps is refused with the
  range named.
- **The checkup's sub-count voltage warning is gone on those.** The
  2400 and 236 (both axes), and the voltage axes of the B2987A and the
  miniSMU, are still unmeasured; the miniSMU's AUTO-only range would
  need an absolute floor and stays open in the plan.
- **`tools/bench_487.py`** reports the small levels under the floor as
  refused, with 50 mV as the control.

## 1.2.2 - The readback tool reads the error queue and tries both ends

*2026-12-04*

`tools/bench_readback.py` only; no driver changed, so no checkup moved.

- **A range the instrument refuses is named, not misread.** The error
  queue is read after every bus range write. A refused range - the
  GSM-20H10 refuses a measurement range its compliance cannot hold,
  with `+824` or `+826` - is logged with its error and stepped past; a
  refused range the query reports anyway fails as a query repeating the
  write; too many refusals for two bus legs is inconclusive.
- **The bus legs take the narrowest ranges first**, the ones a
  compliance can hold.
- **A write above the maximum that is taken is followed by one below
  the minimum**: a tenth of the narrowest range for a compliance, a
  negative power for a power limit. The 2635B took 3000 W on
  2026-09-11, which left its power-limit readback unprovable. The power
  limit still goes back to disabled however the check ends.

## 1.2.1 - The technical-debt list emptied: fixed, or decided and removed

*2026-12-04*

- **IV sweep counts are refused, not truncated.** Points, repeats and
  cycles of `10.7` used to become 10; they are refused now, naming the
  box, as the 4PP's already were.
- **A dropped miniSMU reply latches the link.** `minismu_py` returns an
  empty string when a reply times out, and the late reply was then read
  as the answer to the next command. The transport now treats an empty
  reply as a desynchronised link and reads nothing more until a
  reconnect; an output-off is still sent. The driver's broad handlers
  let the latch through, and the desync lint covers library calls.
- **The stage's shutdown is confirmed only by `IDLE`.** A state the
  software does not recognise now reads as uncertain, where it used to
  read as switched off.
- **Meters are refused by capability.** Every experiment's source role
  requires `supports_setting_a_level()`, derived from what an
  instrument can be told to hold; a meter has nothing, so every window
  refuses it and the refusal no longer suggests another window. The
  `measures_only` caveat is gone.
- **`MEASURES_SOURCED_QUANTITY` is declared on the shared base**, read
  through `supports_measuring_the_sourced_quantity()`. The 236 keeps its
  caveat: the four-contact windows still refuse it.
- **The code fingerprint hashes one spelling of each path**, relative
  and with forward slashes, so an absolute or backslashed path no longer
  changes the digest. No recorded fingerprint moved.
- **Removed from the technical-debt list as resolved:** the GSM-20H10's
  intermittent timeout (dropped commands, fixed by pacing), the
  `:TRACe:FEED?` probe (gone with the staircase sweep), the U2722A's
  stale failure record, the generated-page test that left the tree
  dirty, and the per-process sample registry (the single-instance lock
  settles it).
- **Removed as accepted, with nothing planned:** the TSX3510P's output
  error and a TSX-P trip reading as a lost link (both now in the
  TSX3510P note), the miniSMU's range flags, the 236/487 shared-code
  question, the 4.01 s timeout, the event log's verbatim metadata, the
  file:line citations in generated indices, the direct GPIB-USB-HS
  stress cases (now in its architecture page), Stop waiting out a
  reading already in progress, the GUI test seams (guarded), the
  stateful-fake, order-dependence, test-style, main-thread and coverage
  notes, and the table of lint rules left off.
- **What remains** is two bench items: sub-count source levels, and the
  readbacks still to confirm (range on the GSM-20H10, 2400 and B2987A;
  compliance on the 2400; the 2635B's power limit; the U2722A's source
  current range).

## 1.2.0 - Code, tests and docs brought in line with each other

*2026-12-03*

- **Every driver owes a checkup.** Removing an orphaned string from
  `base_instrument.py` changed the code every driver's fingerprint
  covers. The measurements are unaffected; nobody has confirmed it.
- **A desynchronised U2722A is no longer read as "no reading".**
  `measure()` re-raises `TransportDesynchronised` instead of returning
  `None`, and the desync lint now also catches `self._query(`.
- **The GSM-20H10's `+826` at the end of a run is expected.** It is the
  voltage-axis twin of `+824`, a measure range refused before the
  compliance that holds it arrives, and is now listed with it as an
  error that output-off cannot raise.
- **`SMULAB_TK_THREAD_GUARD` works.** `launch()` installs the guard, and
  a Tk call from a worker thread is reported in the window's console.
- **The SCPI console covers every driver**, and says so where an
  instrument has no error queue it can check after each line.
- **Identifiers in the shapes retired on 2026-09-02 are refused.** They
  predate every supported CSV.
- **Dead code removed:** `combo_row`, `readout_row`, Van der Pauw's
  `_parse_si`, `read_temperature` and the `.txt` save branch.
- **Tests that checked nothing now check.** Range-before-limit covers
  every experiment and fails when either call is missing; the sweep
  trace test runs on the miniSMU; the parameter, layout and SCPI-console
  tests find what they cover rather than keeping a list; the provenance
  test uses real `*IDN?` replies; the 2400 is checked by the range-plan
  test again. The layout test now measures Fixed Source.
- **CI checks out a shallow clone.** Nothing needs the full history.
- **The documentation describes the code that exists**: stale names,
  counts, bench status and pointers corrected across the notes, rules,
  workflow pages and user guide; faults 41-43 indexed; fault 34 closed.

## 1.1.17 - A first session for somebody new to the suite

*2026-12-02*

- **Connect keeps the compliance you typed.** The IV sweep compared the
  box with the instrument's list by spelling, so `1e-3` did not match
  `0.001` and became `0.0001` at every Connect, without a word. A value
  is now kept wherever it still means something, matched by value on a
  menu, and a value that has to be replaced is named in the console.
  Fixed sourcing matches a menu by value the same way. Changing the
  source mode still resets the box.
- **The connection status shows the whole name.** It was fixed at 13
  characters, which cut "DEMO - simulated" and every longer model name.
- **Files save to `~/Documents`** until Save path... is used, or to the
  home folder where there is no Documents folder.
- **The Keithley 2450 is removed** - driver, registry entry and notes. It
  was never in this lab and could never be checked.
- **The plotter is "Plot saved data"** on its card and title bar, as the
  guide calls it.
- **`visa_doctor` speaks to a newcomer:** it says when no vendor VISA is
  installed and that GPIB needs one, hides pyvisa-py's `pip install`
  hints, and answers a missing library with `uv sync`.
- **User guide:** a glossary, *Words used in this guide*; *Which
  instrument for which measurement* for every instrument, per window;
  *Running a checkup* rewritten for a user, with recording it moved to
  the commissioning round; the first-measurement recipe says what changes
  in Demo; and the instrument table keeps its row names in view while it
  scrolls sideways.

## 1.1.16 - The stage's port list leaves out COM1 and COM3

*2026-12-02*

- **COM1 and COM3 are no longer offered for the temperature stage.** The
  stage is on neither, so the port dropdown in the Stage window skips
  them, in either case, and picks the first port that is left. The
  "serial port(s) available" log line counts only the ports offered.

## 1.1.15 - The Keithley 6485 at the bench

*2026-11-30 to 2026-12-01*

- **The 6485 passed its checkup** on the bench: 71 pass, 0 warn, 0 fail,
  with its integration-time and range readbacks trusted on bench
  evidence. Its range readback answers 105% of the range's name, and is
  now read back as the name. The note records the bench answers.
- **The 34401A passed its re-run** after the meter base changed, so no
  checkup is owed.

## 1.1.15 - The Keithley 6485 picoammeter, driver only

*2026-11-19*

- **New: the Keithley 6485**, a picoammeter: current only, 2 nA to
  20 mA, no source. It joins the meter fleet beside the 34401A, and
  every window refuses it at Connect, as it does the 34401A. The
  software can talk to it and check it. It has not been checked at the
  bench yet.
- **Zero check is handled at both ends.** `*RST` leaves it on, where
  every reading is the meter's own offset and looks like data. Connecting
  turns it off and the checkup confirms it; disconnecting, and the end
  of a checkup, turn it back on, as the manual says to leave it while
  the input is rewired. Rel, zero correct, maths and filters are
  switched off at every connect.
- **Meters can read current.** `BaseMeter` gained a current range
  beside its voltage range, and the meter checkup grades either with
  the same rows. A meter with one input connector no longer fails the
  terminal-switch row, and a continuous integration time is checked at
  its ends instead of warned about.
- **The 34401A goes stale** because the meter base changed; its checkup
  needs to be run again.

## 1.1.14 - The 2400's first checkup: one reset command its firmware refuses

*2026-11-19*

- **Fixed: the Keithley 2400's reset raised an error** on firmware C22,
  which does not know `:OUTP:ENAB 0`. `*RST` already leaves the
  output-enable line off, so the command did nothing on either model;
  it is gone from the shared 2400-series reset. Every live check on the
  2400 passed. Both the 2400 and the 2401 go stale and owe a checkup.
- **The 2400 is named in the address list**, on GPIB0::23.

## 1.1.13 - The Keithley 2400, on a base shared with the 2401

*2026-11-18*

- **New: the Keithley 2400**, the 200 V member of the 2400 series. It
  runs every experiment, has the 200 V range, and is held to its
  envelope: 21 V at 1.05 A, or 210 V at 105 mA, never both. A run above
  50 V asks first. It has not been checked at the bench yet.
- **The 2401's code now lives in a shared 2400-series base**, unchanged,
  and both models build on it. Each model's own file keeps only its
  identity, its envelope and what was measured on that unit, so the
  2400 starts with no readback trust and no sub-count floor of its own.
- **The 2401 goes stale** because its code moved; its checkup needs to
  be run again.

## 1.1.12 - The B2987A's ammeter input, off at the end and on at every run

*2026-11-18*

- **Fixed: the Keysight B2987A's ammeter input was left on** after a
  checkup or a disconnect, with its front-panel light still green.
  Nothing switched it off. It now goes off at disconnect and at the end
  of a checkup, which ties the input to circuit common - the state to
  rewire in.
- **Every run switches the input back on first**, and confirms it,
  before the output. The front panel's Ammeter switch turns the input
  off even under remote control, and with it off a reading is a
  plausible current rather than the sample's. If it will not come on,
  nothing is energised.
- **The checkup now ends the way a disconnect from the app does**,
  through the driver's optional release step: besides the B2987A, the
  Z36-24's front panel is handed back after its checkup. No instrument
  goes stale.

## 1.1.11 - The checkup reads back the ranges it set

*2026-11-18*

- **Fixed: the checkup's source range readback could read the wrong
  plan.** It relied on an earlier step to put the probe ranges back
  after its all-AUTO check, and that step stops early on a driver with
  no compliance readback, so the all-AUTO ranges were read instead.
  Harmless where AUTO lands on a range that holds the probe level; on
  the Keysight B2987A with its interlock closed AUTO is the 1000 V range,
  and the checkup reported a SAFETY failure that was its own. The
  readback now sets the probe ranges and limit itself. No instrument
  goes stale.
- **Fixed: the B2987A's compliance flag before a first reading.** The
  status word comes with a reading, so `compliance_tripped()` answered
  "cannot say" until there was one, and the checkup reported the flag as
  not implemented. It now takes a reading when it has none.
- The B2987A's first two checkups are recorded in its note; it owes one
  on this code.

## 1.1.10 - The Keysight B2987A electrometer

*2026-11-18*

- **New: the Keysight B2987A** (`drivers/keysight_b2987a.py`), a
  femtoammeter with a +/-1000 V source on separate terminals. Like the
  Keithley 487 it sources voltage and measures current only: IV sweeps
  in voltage mode and Fixed sourcing, and the four-contact experiments
  refuse it at Connect. It answers `*IDN?`, so it is found on its own,
  and the address list names it from its USB ids.
  - **Ranges:** the 20 V range for a run inside 21 V, the 1000 V ranges
    beyond it. Above 21 V the interlock must be closed: open, the run is
    refused before anything is energised, and opened mid-run it stops
    the run. A sweep through zero beyond 21 V switches between the
    one-sided +1000 V and -1000 V ranges at 0 V, opening the output for
    the change, since the range cannot change with it on.
  - **Compliance:** the source's own fixed limit, offered as a menu of
    20 mA (the 20 V range) and 1 mA (the 1000 V ranges). Each is refused
    on the other's range, so the run records the protection the sample
    had. A reading at the limit is flagged.
  - **Reset** switches the ammeter input on and reads it back: with it
    off, the instrument returns a plausible current rather than nothing.
    It also sets the reply to the current and its status word, which
    `*RST` does not reset, and integration to 1 PLC instead of the 1.4 s
    automatic aperture.

  Written from the reference and the 1.1.9 probe sitting; the first
  checkup is still owed.

## 1.1.9 - A probe for the B2987A's open questions, before its driver

*2026-11-18*

- **New: `tools/bench_b2987a.py`**, the first bench sitting with the
  Keysight B2987A electrometer (a +/-1000 V source beside a femtoamp
  ammeter), over any VISA address or the GPIB-USB-HS. Its SCPI reference
  is complete, so the probe is about what it leaves open or contradicts:
  - where a level beyond its range goes - refused, clipped, or the range
    moved - including on the one-sided +1000 V and -1000 V ranges, and
    whether the range can change with the output on
  - whether an open interlock refuses a level above 21 V when it is set
  - what `*RST` leaves, including the low terminal, whose reset value
    the reference gives as both COMMon and FLOat
  - whether a reading switches the ammeter input on, the reading's shape
    with its status word, and how long one takes
  - optionally, through a resistor from the source to the ammeter: the
    current with the low terminal floating and common, against V/R at
    both signs, and its settling
  - optionally, through a 100-330 ohm load across the source alone:
    whether the source holds its fixed 20 mA or trips

  Nothing connected for the first two parts, and the source never above
  10 V. `*RST` is sent, so front-panel settings are not kept. No driver
  and no registry entry yet.

## 1.1.8 - The TDK-Lambda Z36-24 power supply

*2026-11-17*

- **New: the TDK-Lambda Z36-24** (36 V, 24 A, 864 W), a third power
  supply beside the two Aim-TTi units and on the same terms: only Fixed
  sourcing vs time accepts it. It connects over USB with the Serial
  transport and is named in the address list. Written from the Z+
  manual and the two probe sittings. **It owes its first checkup.**
- **Connect selects it before asking who it is.** The supply hears
  nothing, `*IDN?` included, until `INST:NSEL` selects it, and forgets
  that at power-off. The registry now sends a driver's greeting before
  `*IDN?`, but only to a serial port whose USB ids that driver declares.
  The Z36-24 must stay at bus address 1 on its front panel.
- **Its errors are switched on at every connect.** Until `SYST:ERR:ENAB`
  the supply ignores a refused setting without reporting it. The driver
  also refuses a voltage above 95% of the over-voltage trip, or a trip
  below 105% of the voltage, before sending it.
- **Disconnecting hands its front panel back** (`SYST:REM LOC`), after
  the output is off. Other instruments disconnect as before.
- **The supply checkup reads a current floor of 0 A as declared**, not
  as missing.

## 1.1.7 - A probe for the Z36-24's connection, before its driver

*2026-11-17*

- **New: `tools/bench_z36.py`**, the first bench sitting with the
  TDK-Lambda Z36-24 power supply (36 V, 24 A), over USB. Its manual
  documents a full SCPI command set, so the probe is about the
  connection, which decides how the suite can connect to it:
  - whether `*IDN?` is answered before `INST:NSEL` selects the supply.
    If not, the driver is chosen by hand at Connect, as the 487's is.
  - whether the baud matters over USB (the Z+ tops out at 57600, the
    Serial transport is fixed at 115200)
  - the USB ids, every query's reply, the error codes for refused
    settings, and how the voltage setting and the trip limit each other
  - what `*RST` does, and whether `SYST:REM LOC` hands the front panel
    back
  - with the output on and nothing attached, never above 5 V or 50 mA:
    settling, the mode and status queries, and the current meter's
    open-circuit offset

  The voltage, current and trip settings are put back as found at the
  end. No driver and no registry entry yet.
- **The probe's second sitting.** The first found that `*IDN?` waits
  for `INST:NSEL`, the baud does not matter over USB, and every refused
  setting is ignored in silence: no error in `SYST:ERR?` or `*ESR?`.
  Two parts are added:
  - the refusals again after `SYST:ERR:ENAB`, which the manual lists
    and nothing had sent, and whether it outlasts `*RST`
  - a power cycle, with the port closed, if the operator agrees: is the
    selection forgotten, and is `SYST:ERR:ENAB`

## 1.1.6 - The MP710772 paced, and a checkup that finishes

*2026-11-17*

- **The MP710772 now waits 150 ms after every write and selects the
  mode with `:FUNC`.** Its first checkup lost two writes sent with
  nothing between them: a mode change and a setpoint. Both are now sent
  the way the bench probe sent them, and every one of those landed. It
  costs 0.15 s per sweep point on top of the 0.5 s settle. The 72-13200
  is unchanged. **The MP710772 owes a checkup re-run.**
- **A load checkup now finishes when the driver refuses before the live
  checks.** That refusal is recorded as a tier 3 failure. Before, it
  ended the checkup with a traceback and wrote no report.

## 1.1.5 - The Multicomp Pro MP710772, on a shared Korad base

*2026-11-17*

- **New: a driver for the Multicomp Pro MP710772**, a 500 W electronic
  load (150 V, 40 A). It is registered as the second load and takes the
  same windows as the 72-13200: IV sweep and Fixed sourcing. It is
  written from its bench probe, because no command manual exists. Its
  headroom floor is not measured yet: the probe bounds it at 25 mOhm or
  less, and nothing is refused on headroom grounds until it is found.
  The minimum delay is 0.5 s a point. No checkup has been run against
  it yet.
- **The two Korad loads share one driver base**, `drivers/korad_load.py`.
  The probe showed the MP710772 speaks the 72-13200's dialect, so that
  dialect moved out of the 72-13200's driver unchanged. **The 72-13200
  owes a checkup**: its behaviour is the same, but the code under it
  moved.
- **A staleness fingerprint now covers a driver's own base classes**, not
  only its fleet's. An edit to the shared Korad base marks both loads
  stale. No other driver's fingerprint changed.
- **The address list names USB ids 0416:5011 "Multicomp Pro 72-13200 or
  MP710772"** until a connect asks `*IDN?`, since both loads report
  those ids.

## 1.1.4 - A probe for the MP710772's dialect, before its driver

*2026-11-17*

- **New: `tools/bench_mp710772.py`**, the first bench sitting with the
  Multicomp Pro MP710772 electronic load. No command manual exists for
  it, so the probe runs before any driver is written, and the driver
  will be written from what it records. It asks:
  - the mode spelling (`:FUNC` or `:MODE`) and the input spelling
  - whether a level needs its unit
  - the CV floor, and whether the ceilings can be written
  - what `*RST` does
  - with a supply attached: the refresh rate, how long a step takes to
    settle, and the headroom floor at two currents

  An unanswered query is recorded and recovered from, never read late
  as the next reply. No driver and no registry entry yet.

## 1.1.3 - The 236's second bench sitting: off is zero, triggered in

*2026-11-17*

- **Fixed: switching the Keithley 236 off left its last level in
  force.** The sitting showed a new level takes effect only at a
  trigger, so the 0 V sent before standby was never applied, and the
  manual says the level in force comes back for 10 ms at the next
  operate - up to 110 V into the next sample. Off now triggers the 0 V
  in, then goes to standby; on a dead link it still reaches standby.
- **The 236's compliance and range readbacks are trusted**: both
  reported compliances keyed in at the front panel. The checkup's
  readback warnings go.
- **Over a connection that cannot poll the 236, it waits 150 ms between
  readings**, up from 50 ms: it was once 65 ms before ready.
- **The extra trigger after each level change is confirmed needed**, so
  it stays. The 236 owes a checkup re-run on this code.

## 1.1.2 - The 236 waits until it is ready for a trigger

*2026-11-17*

- **Fixed: the Keithley 236 could lose a reading mid-sweep.** Its first
  bench sitting lost a trigger sent 0.4 ms after the previous reading,
  and the run stopped on a timed-out read. The driver now waits for the
  instrument's own "ready for trigger" status bit before every trigger,
  read by a serial poll. Over a connection that cannot serial poll (the
  direct GPIB-USB-HS adapter) it waits 50 ms after each reading instead.
  The 236 owes a checkup re-run on the fix.
- **Connections can read an instrument's status byte**: VISA through a
  serial poll; the others say they cannot.
- **Bench facts recorded** in the 236's note: `*IDN?` waits in its
  command buffer and spoils the next command until a device clear; a
  device clear empties its error word; 50 Hz mains; a compliance keyed
  in at the front panel only takes effect at the next trigger.
- **`tools/bench_236.py`** now gives the manual's front-panel steps,
  ending with the trigger, and times how soon the 236 is ready after a
  reading. `*IDN?` and the line frequency, answered, are no longer
  asked.

## 1.1.1 - The Keithley 236 joins, for IV sweeps and fixed traces

*2026-11-16*

**The suite can now run IV sweeps and fixed-level traces on a Keithley
236**: ±110 V or ±100 mA, with a 1 nA current range read to 10 fA. Like
the 487 it answers no `*IDN?`, so it is chosen from the manual driver
list at Connect, and the checkup takes `--driver "Keithley 236"`. It has
not yet been on a bench, so it reads **never** in the instruments table
until its first checkup.

**It measures only the quantity it is not sourcing**, so a reading gives
no value for the sourced one, and the IV sweep records the commanded
level there, as it does for the 487's voltage. **Van der Pauw, Hall and
the 4-point probe refuse it at Connect** with that reason, since they
divide by a measured current. IV sweep and Fixed Source accept it.

What the driver guards against, from the manual:

- **A level beyond the fixed range is refused.** The instrument would
  put the range's full scale on the sample instead.
- **A compliance beyond the range, or below 100 counts of it, is
  refused.** The instrument would quietly hold another value.
- **Each reading is triggered by the driver and read straight away**,
  and a status query never triggers, so no reading can be lost or taken
  from an earlier cycle.
- **In operate, a level or compliance change is triggered into effect
  before the setter returns**, so the settle happens at the new level.
- **Both sources are configured at reset**, because each remembers its
  own settings, and **off is 0 V, then standby**.

**Also changed:**

- The checkup accepts a missing reading of the sourced quantity on an
  instrument that declares it does not measure it.
- The Connect refusal for a caveat now says "connect an instrument
  without that limitation" instead of "connect a source-measure unit",
  which was wrong for an SMU.
- Nothing changes for any other instrument, and none is owed a checkup.

## 1.1.0 - The 34401A's first bench session

*2026-11-16*

- **The 34401A's integration-time and range readbacks are trusted.**
  The first bench session checked each against the instrument rather
  than against the command it followed, which clears the ten warnings
  that session's checkup gave. That makes the 2026-11-16 checkup stale,
  so the meter owes one re-run.
- **Bench facts recorded** in `docs/instruments/keysight-34401a.md`:
  - `*IDN?` reply and firmware 11-5-3.
  - Reading times and the 50 Hz mains.
  - The `*RST` state.
  - The open-input behaviour on each input mode.
  - A signed over-range sentinel.
  - Answers to the nine open questions, which replace the list.
- **No change to what the driver sends.** Every command decision written
  from the manual held, including never sending `CONF`.
- **Test:** the fake meter returns −9.9E+37 for a negative over-range,
  as the unit does.

## 1.1.0 - The Keysight 34401A multimeter joins, driver only

*2026-11-16*

**1.1 is the version the remaining instruments arrive under.** The
34401A is the first of them.

**The suite can now talk to and check a Keysight (Agilent, HP) 34401A
multimeter.** It joins as a fourth kind of instrument, a meter, beside
the SMUs, the electronic load and the power supplies. It reads DC volts
and sets nothing. It is identified automatically over GPIB, and
`tools/smu_checkup.py` runs a meter checkup on it: settings sent and
read back, one reading of the open input, reading times, and the error
queue. It has not yet been on a bench, so it reads **never** in the
instruments table until its first checkup.

**No window uses it yet, and every window refuses it at Connect**,
saying it is a multimeter that sets nothing. Its first role, most
likely a voltmeter beside an SMU in Van der Pauw, Hall and 4PP, is
still to be decided. Nothing changes for any other instrument, and none
is owed a checkup.

**`tools/scpi_console.py` can drive the GPIB-USB-HS adapter directly**,
with `--transport gpib-hs`, as the checkup already could.

## 1.0.12 - IV sweeps on the GSM-20H10 end cleanly again

*2026-11-10*

**Runs on the GW Instek GSM-20H10 no longer end with "Output shutdown
not confirmed" and a blocked instrument.** Since its sweeps began to be
stepped from the PC (1.0.8), every IV sweep ended that way: the
instrument's expected `824 Cannot exceed compliance range`, logged when
a measure range is sent before the limit that holds it, stayed in the
error queue and was read at shutdown as a possibly ignored output-off.
That code is now recognised as something switching the output off
cannot cause; it is noted in the console and the run ends normally. Any
other error at shutdown still blocks the instrument as before. The
Keithley 2401 handles ranges the same way and gets the same fix. Both
need a checkup before their next measurement.

## 1.0.11 - Van der Pauw and Hall check the contacts before each sweep

*2026-11-09*

**Before each sweep, Van der Pauw and Hall now read once at each end of
the sweep's current, and refuse the run if the contacts look wrong.** A
run is refused, with nothing recorded, when a reading sits at the
voltage limit (an open contact, or a limit too low for the current), or
when its resistance is ten times or more the largest this sample has
given on either tab. The dialog names the corners the current goes
through. Both are faults that fit a convincing straight line and were
otherwise only visible afterwards. On a sample's first run there is
nothing to compare with, so only an open contact is caught. A **Check
contacts first** checkbox under the position, ticked by default, turns
the check off. Each run records whether it was on and what it read
(`contact_check`, `contact_check_ohm`, `contact_reference_ohm`).

## 1.0.11 - Hall's Save also saves the Van der Pauw tab

*2026-11-09*

**Pressing Save on the Hall tab now writes the Van der Pauw tab's runs
too**, under the same save id, with one dialog listing every file. A
Hall result quotes the Van der Pauw sheet resistance, so the two are now
always on disk together. Van der Pauw's own Save still saves only Van
der Pauw.

**A save now refreshes the summary of every sample it touches**, not
only the sample the saving tab calculated. A save from a tab with no
result, while the other tab has one, used to write no summary at all.

## 1.0.11 - Every run names the instrument that measured it

*2026-11-09*

**Each saved run now has an `instrument_source` column**, naming the
model and address that measured it, for example `Keithley 2611A @
GPIB0::26`. This applies to every tab. The file schema goes from 3 to 4;
the change only adds columns.

## 1.0.10 - Hall results with an empty I box are saved

*2026-11-09*

**A Hall calculation made with the I box empty now reaches the saved
CSV, the sample summary and Equations.** Before, such a result went
stale the moment it was made, so only its raw data were saved, and the
panel showed nothing wrong. Saves from earlier versions with I left
empty carry no Hall results; recalculate and save again to get them.

**An empty I now means the mean current the four copied runs measured**,
the current their voltages belong to. It used to mean the sweep set in
the setup panel, which describes the next run and can be edited after
the runs. The CSV header records where the current came from
(`I_A_from`). If the voltages were typed in by hand, there is no
measured current, and Calculate asks for I to be typed. The Hall plot
marks the current in use with dashed lines at -I and +I.

**Calculate now checks whether its own result is stale**, rather than
always showing it as fresh. A fault like this one now shows on the
panel.

## 1.0.10 - No false compliance flags on Van der Pauw and Hall

*2026-11-09*

**Van der Pauw and Hall flag a run as clamped only when its readings
reach the compliance limit.** A second rule, which looks for a flat run
of readings, misfired on their sweeps: across a low-resistance film the
voltage barely changes, and three equal readings at the meter's
resolution looked like a clamp. A real clamp, such as an open contact
pinning every reading at the limit, is still flagged. A clamp below the
typed limit, at a range ceiling, is no longer caught on these two tabs.
The IV sweep, Fixed sourcing and the 4-point probe keep both rules.

## 1.0.9 - Pillow 13, clearing the dependency audit

*2026-10-26*

**Pillow, the image library behind the 4-point probe's geometry diagram
and the app icon, is now locked at 13.0.0.** The weekly dependency audit
found 37 published vulnerabilities in the 12.3.0 that was locked, all
fixed in 13.0.0, and none in any other package. The supported range in
`pyproject.toml` already allowed 13, so only the lock changed. The calls
this app makes into Pillow behave the same under 13.

## 1.0.8 - The time left follows the run as it is taken

*2026-10-15*

**The progress bar's time left is now worked out from the run itself,
point by point, and should stay close to the truth from the first few
points.** Three things made it wrong before. A sweep's points only
counted once the whole sweep was over, so a single IV sweep showed its
settings estimate throughout. That estimate left out the time a reading
takes, which at a long integration time is most of a point. And once
readings did count, the pace charged the set-up and the start delay to
the first few of them, so early in a run the time left read several
times too long. Now each sweep's points count as they are taken, the
pace is measured from the points alone, and start delays and periodic
standby holds are counted down separately. This applies to IV sweep,
Van der Pauw, Hall and the 4-point probe; Fixed sourcing already ran on
its set duration. At the end of every run the console says how long it
took, against the first estimate and with the time per point it
measured, so a figure that is still off can be traced to its settings.

## 1.0.8 - The Keithley 487 is named in the address list

*2026-10-15*

**GPIB address 3 now appears as "Keithley 487" in the address
dropdown**, beside the other GPIB instruments on this bench. The 487
does not answer the question other instruments are recognised by, so
its name in the list is what tells it apart before Connect. An address
typed with a leading zero, `GPIB0::03`, is matched as the same address.

## 1.0.8 - The GSM-20H10 steps its sweeps from the PC too

*2026-10-15*

**The GW Instek GSM-20H10 no longer uses its hardware staircase; its
sweeps are stepped from the PC, like the 2611A's since 1.0.7.** The
staircase had the same flaw: the instrument does not say how far a
sweep has got until it has finished. The driver already waited long
enough not to lose the run, but while it waited Stop and output-off
could not reach the instrument - over three minutes on 200 points at
1 s. Now Stop takes effect within a point. Sweeps take a little longer,
about 14 ms per point at the shortest integration time, and the 2500-point
buffer limit no longer applies. Readings and levels are unchanged, and
each run's `sweep_kind` column says which way a sweep was taken. The
miniSMU keeps its onboard sweep, which does report progress. The GSM
needs a checkup before its next measurement, as the whole fleet already
does.

## 1.0.7 - Long sweeps on the Keithley 2611A no longer stop the link

*2026-10-15*

**The 2611A now steps its sweeps from the PC, like the 2635B, and a
sweep of any length runs.** It used to run them inside the instrument
and ask it, every so often, how many points were in. The 2611A does not
answer that question until the whole sweep has finished, and the
question waited at most 5 s, so a longer sweep - 100 points at 0.2 s,
for one - ended in "The instrument stopped answering" and lost the run.
While it waited, Stop and output-off could not reach the instrument
either. Readings and levels are unchanged; the point spacing now comes
from the PC rather than the instrument's clock, and every run's
`sweep_kind` column says which way a sweep was taken. Sweeps that did
complete the old way are sound. The 2611A needs a checkup before its
next measurement, as the whole fleet already does.

## 1.0.6 - A warning before any run goes above 50 V

*2026-10-15*

**A run that can put more than 50 V on an instrument's terminals now
asks first, and clearly.** That is the Keithley 487, to 505 V, and the
2450, 2611A, 2635B, GSM-20H10 and B2901A, to about 200 V - none of which
has a working interlock on this bench, so nothing would switch it off if
someone touched the terminals. Such runs stay allowed. After Run, every
tab works out the highest voltage its run can reach - a level, a sweep's
ends or a held bias when sourcing voltage, the compliance when sourcing
current, which is what the terminals reach the moment a contact opens -
and above 50 V shows a red **DANGER: HIGH VOLTAGE** warning naming it.
The run starts only after a box is ticked and the button naming the
voltage is pressed; Cancel is the default. It tells everyone to stay
clear of the sample and the probes for the whole run, and the console
says so again as the run starts. Runs at 50 V or less are unchanged.

## 1.0.5 - The test suite no longer writes to the documentation

*2026-10-14*

**Running the tests cannot damage a documentation page any more.** One
test proved that a rebuild keeps the hand-written section of the
instrument guide by editing the real page and putting it back
afterwards. Under the parallel runner on Windows, putting it back could
fail, and it once left the page with that section deleted. The test now
shows the build an edited copy in memory and catches what it would
write, and it checks that the page on disk is unchanged.

## 1.0.5 - The Keithley 487 joins the fleet

*2026-10-14*

**The Keithley 487 picoammeter and voltage source has a driver.** It
holds up to ±505 V and measures 10 fA to 2 mA, and runs IV sweeps in
voltage mode and fixed-voltage traces. It answers no `*IDN?`, so it is
never detected automatically: choose **Keithley 487** from the driver
list at Connect, and run its checkup with `--driver "Keithley 487"`. It
has not been near the instrument yet - see
[its note](docs/instruments/keithley-487.md#open-questions) for what the
first bench session has to confirm.

**Its reset does not trust the instrument's saved setup.** A device
clear on the 487 restores whatever was last saved at its front panel,
and the factory set has zero check on and an external trigger. The
driver sends every setting it depends on and then reads the status word
back, and refuses the instrument if zero check, the trigger mode, the
data format, V/I ohms or rel did not take. It never saves over the
stored setup.

**The current limit is a menu of two**, 25 µA or 2.5 mA, offered
read-only in IV sweep and Fixed sourcing. It protects the sample only:
on the 487 the measurement range is left to the instrument's autorange,
so a 25 µA limit still measures picoamps.

**First bench session, the same day.** Every reply matched the manual
and the reset took. The checkup's two failures were its own: it took
the 487's missing voltage for a reply that would not parse, and its
report claimed the measurements ran 4-wire. Both are fixed, the
firmware (`B07`) now reaches the report header, and the re-run is owed.
What an instrument measures is now declared on every instrument, beside
what it sources, before the fleet re-check rather than after it.

**A second session found a race in how the 487 was triggered.** It took
each reading by being addressed to talk - but on the 487 every talk is
a trigger, the ones that fetch status words included, so status queries
in quick succession refused each other's triggers, and once a reading
was lost the link timed out. The instrument now idles in a mode where a
talk triggers nothing and switches only for the reading itself, and a
reset no longer reports a flag left over from a previous session.

**A checkup that did not finish now says so in its headline.** Two
later 487 runs lost a reading inside the sweep and stopped, and their
reports were headed "PASS WITH WARNINGS" with no failure naming the
timeout, above a banner saying they had not finished; the command-line
tool exited as if it had passed. An unfinished run is now headed
**INCOMPLETE**, names the point where it stopped, and exits with an
error - for every instrument, not only the 487. And
`tools/bench_487_trigger.py` asks the question two lost readings could
not answer: after what, exactly, a reading goes missing. Its first run
lost nothing in 720 readings, so it now also varies the instrument's
own trigger delay - the one thing every lost reading had and that run
did not - and every command trace now records when each exchange
began, not only how long it took.

**The 487's lost readings were its trigger delay.** With the
instrument's own delay between trigger and integration at 10 ms, about
one reading in a hundred never came; with it at 0, none in over a
thousand - and every reading the checkup had lost was taken with the
10 ms it leaves set. The driver no longer uses that delay: a settle
time is now a wait in the software before each reading, which means
the same thing and cannot lose one.

`tools/bench_487.py` asks the rest of the 487's open questions in one
sitting: what `*IDN?` does to it, its offset before and after zero
correction, its readbacks against the front panel, and - with a
resistor across it - late readings, a current-limit trip, settling, and
the smallest step it can source. Its first sitting showed the 487's
range and current-limit readbacks matching the front panel exactly, so
they are now trusted; that its offsets are within specification without
zero correction; and that `*IDN?` gets a stale reading rather than a
hang, which leaves Connect offering the driver list as intended. Its
second part, with a resistor across the 487, found no late readings,
a current limit that trips and clears as the compliance column needs
(at 22.3 µA on this unit, inside the specified ±20%), steps settled
before the first reading - and a source about 2 mV off near zero, which
the instrument note now explains for data taken there.

## 1.0.5 - Instruments say which quantities they can hold

*2026-10-14*

**Van der Pauw, Hall and 4PP refuse an instrument that cannot source a
current, at Connect.** Before, they refused only one that could not
source at all, so a voltage-only source would have been accepted and
failed at Run. IV sweep and Fixed sourcing grey out a source mode the
instrument does not have, and the "Bias current" standby with it.

**Every instrument now reads "re-check".** The declarations are in the
shared driver base, which every instrument's checkup record covers, so
the whole fleet is owed a checkup. That was agreed in advance: the 487,
236 and 34401A are expected to be the last additions, and this is the
round in which the shared base was put right once. `ROLE_CAVEATS`, the
power supplies' "by invitation" declaration, moved into the shared base
in the same round, closing the debt that was waiting for it.

## 1.0.4 - A comment in a driver no longer makes its instrument stale

*2026-10-13*

**An instrument stays "checked" when only the comments in its driver
change.** The record of a checkup is a fingerprint of the driver, compared
with the driver as it now is. It was a fingerprint of the file's bytes, so
correcting a comment sent someone back to the bench to re-prove what had
not changed - and writing down what a bench session had just found made
that session's own checkup stale. It is now a fingerprint of what the code
does. Comments, docstrings and layout are left out; every statement,
number, command and message still counts, and so does commenting a line
out.

**Every instrument's record was carried over, and none changed status.**
Each was recomputed under the new rule from files that still matched the
old one byte for byte. The old and new codes are listed in
`docs/reference/schema.md`. A checkup report written before today shows
the old code in its header.

**The one lint exemption that existed because of the byte rule is gone.**
A surplus blank line in `drivers/base_smu.py` could not be removed without
marking the seven SMUs stale. It has been removed.

The TSX3510P's driver now says what the multimeter found, which was the
first comment to be corrected this way.

## 1.0.3 - Two bench power supplies

*2026-10-08*

**The Aim-TTi TSX3510P (35 V, 10 A) and TSX1820P (18 V, 20 A) have
drivers.** They are bench power supplies, here as auxiliaries: to hold a
rail or drive a heater while another instrument measures. One driver
file serves both; each model is held to its own envelope. They set and
read in steps of 10 mV and 10 mA, the current setting does not go below
10 mA, and they work in one quadrant.

**Both have passed their checkups against the driver as it now is.** The
drivers were written from the manual, with no script behind them. Each
unit's bench sessions are written up in its note, with what they
corrected in the manual, and what they measured is in the driver. Each
was then checked once more against that driver, the TSX1820P on
2026-10-08 and the TSX3510P on 2026-10-13, and passed. The voltage and
current readbacks, checked on each unit against values set at the front
panel, count as verified.

**A trace on a supply no longer ends with an "uncertain shutdown"
warning.** These supplies report the bus going quiet for a second after a
query as an error, which is every sample of a slow trace. The driver
recognises that one error and sets it aside; the checkup pauses after a
reading on purpose and requires a clean answer.

**The TSX3510P in this lab puts out more than it is set to, and will stay
that way.** Asked for 10 V it gives 10.4 to 10.5 V, and a 0.91 A current
limit holds 0.80 A. Its readings are right: a multimeter agreed with them.
Recalibration needs the manufacturer and is not planned, and the software
does not correct for it, because the error is not a fixed number. Its
operator page says how to work with it: go by the reading, not the level
typed.

**An over-voltage trip that persists ends a run as a lost link.** While a
supply is tripping and recovering it answers nothing. Once the cause is
gone it reports the trip, and the output stays off until switched on.

**A supply connects to Fixed sourcing vs time and to nothing else.**
Every window identifies it. The IV sweep, Van der Pauw, Hall and the
four-point probe refuse it at Connect and say why: their measurements
are far below its smallest step. An experiment now states which
limitations of an instrument it accepts, and an instrument with one
nobody accepted is refused.

**Power supplies are a third kind of driver**, beside source-measure
units and electronic loads, with their own checkup. On a supply the
level and the compliance are the same two settings whichever is being
"sourced", so a fixed-voltage trace records the current limit as its
compliance and says when the supply was holding at it.

**The supply checkup first makes the instrument complain.** These
supplies report errors through registers the driver decodes, and a
decoder reading the wrong one would report "no error" for ever. So the
checkup sends one setting the instrument must reject and requires the
rejection before it trusts a clean register. Whether the current limit
clamps cannot be tested with nothing attached, and the report says so
instead of passing it.

Not offered: the supplies' store and recall, their relative step
commands, and setting the over-voltage trip from a window. The reasons
are in the instrument note.

**`tools/bench_supply.py` runs a supply's first bench session from one
command.** It runs the checkup, then asks the instrument what the manual
left open, then asks for a power resistor and takes the supply into
current limit and back. It picks the resistor's levels from its value and
rating, and never sends a query the manual does not list. After the first
session it also reads the error registers after every exchange in the
parts where the stray query error appeared, and at the over-voltage trip
it waits for the supply to recover before asking it anything.

## 1.0.2 - Solar cells on the electronic load

*2026-10-07*

**A sweep on the load now says when the load did not reach its levels.** A
load does not refuse a level it cannot hold: it reports what is across its
terminals and the sweep completes, so a run it could not carry out looked
like one it did. After each IV sweep the readings are compared with the
levels asked for, and a "Setpoints not reached" warning names what happened
and what to change:

- *below what the load can reach*: fully on, the load and the force leads
  are a resistance the source cannot be pulled under. The message gives the
  loop resistance and the voltage to start the sweep from.
- *held below the setpoint while still sinking*: the voltage loop has
  stopped responding, which it does on a weak source. Sweep current instead.
- *sinking nothing with the source above the setpoint*: the input is off or
  a protection has tripped.
- *more current than the source delivers*, in a current sweep. The message
  gives the current to end the sweep near.

The run is kept either way, and the same line is in the log. An SMU is not
asked: it has compliance, and the existing warning covers it.

**A current sweep on the load is no longer limited to 8.33 A.** The limit
check multiplied the swept current by the voltage *range* beside it, 18 V or
120 V, and refused the run against the 150 W rating, 1.25 A on the 120 V
range. On an SMU that second number is a compliance the instrument regulates
at; on a load it is a measurement range. The level and the range are now each
checked against their own maximum and polarity. The load's own over-power
protection, which switches the input off, is what guards a real 150 W. SMUs
are unchanged.

**A Delay shorter than the load's 0.45 s settling time is refused** before
the run, in both modes. The load takes that long to settle on a new level,
and refreshes its reading only about every 0.2 s, so a faster sweep recorded
readings from between two levels.

**A current sweep on the load picks its current range from its own span**:
3 A for a sweep that stays under 3 A, 30 A above. It was 30 A always, a
13.5 mA accuracy floor where 3 A gives 1.35 mA. A voltage sweep still takes
the current range chosen in the window.

**A sweep that ends exactly on a limit runs.** 0.7 V down to 0.1 V computed
its last level a rounding error under the 0.1 V floor and was refused, and a
current sweep back to 0 A ended a rounding error above zero and was refused
as a request to source. A level within a nanovolt of the floor, or a picoamp
of zero, is now sent as the floor or as zero.

**The load's notes carry the first solar-cell session**: four-wire sensing
is switched on with SHIFT + CW at the front panel, the lowest voltage a sweep
reaches is set by the force wiring, and a voltage sweep locks up on a cell
under room light. See
[Multicomp Pro 72-13200](docs/instruments/multicomp-72-13200.md). The load
was checked against the instrument again after these changes, and passed.

## 1.0.1 - A Start delay before every sweep

*2026-10-01*

**Every sweep holds its first level for a Start delay before the first
reading.** It is a box under Delay in the IV sweep, Van der Pauw, Hall and
4PP windows, in seconds, 2 s by default. Without it the first point or two
of a sweep could lag the source: the step from zero, a bias or the last
sweep's stop to the start value is the largest in the sweep. The first point
still waits its own Delay on top. Stop cuts the hold short and discards the
run, like any other wait. Each run saves the value as `start_delay_s`, and
the plotter shows it with the run's other settings.

**The IV sweep's fixed 2 s pre-sweep wait is now the Start delay, held at the
start value.** Before, nothing set the start level first, so the 2 s was spent
wherever the output happened to be. The output now also comes up at the start
value rather than at the previous sweep's stop.

**Van der Pauw and Hall take Delay in seconds**, like the IV sweep and 4PP: it
was milliseconds, so one box in the suite used a different unit from the rest.
The default is still 0.1 s. A Delay that cannot be read is refused, where it
used to be replaced with 50 ms, and 0 is allowed.

**The Hall V-I plot is 1.6 in tall, down from 1.8 in**, to make room for the
new row within the window height budget on Linux.

## 1.0.0 - Version one, and a [?] that opens the guide

*2026-09-26*

**The suite is at 1.0.0**, the first version its owner calls a release. The
user guide describes every window and every instrument. Two parts are still new
to the bench: Fixed sourcing vs time has only run against the demo instrument,
and the Van der Pauw and Hall sweeps arrived in 0.9.14.

**A [?] button opens this window's page in the user guide.** It is at the top
of every measurement window, under Light/Dark, and in the plotter's toolbar.
It opens the page for the window, or for the tab in front in the Van der Pauw
+ Hall window, rather than the guide's front page. With no browser set up, the
address is written to the console instead. `tests/test_help_link.py` fails if
a window points at a page the site does not have.

**Every window opens maximised.** At its natural size a window could run
off a laptop screen at high display scaling, leaving controls out of reach.
The restore button still gives the natural size. The plotter opens maximised
too.

**Fixed sourcing's "Sourced" label stays on the right axis.** With **Also plot
the sourced level** ticked, every redraw after the first moved the right axis's
label to the left, on top of the Measured axis's numbers. Clearing a matplotlib
twin axis resets its label to the left. The label is now put back on the right
every time.

**The guide's screenshots are read from the window itself.**
`tools/capture_screens.py` used to grab the screen, so a video call or a
notification over a window ended up in its picture. It now reads each window's
own pixels (`PrintWindow`) and no longer keeps the window on top. A window that
runs off its screen stops the capture with a message, because Windows leaves the
off-screen part undrawn.

## 0.9.14 - Van der Pauw and Hall sweep, and use the box's positions

*2026-09-25*

**A Van der Pauw or Hall run is a current sweep through zero**, from Start
to Stop in a number of points, like the IV sweep, where it used to be one
level read repeatedly at +I and then at -I. The default is -1 µA to +1 µA in
80 points, 100 ms per point. The sweep's negative and positive halves stand
where the two polarity blocks stood, and R(ave), the Van der Pauw solve and the
eight-term Hall average take them unchanged, as do their golden files. Each run
is saved with `start_A`, `stop_A` and every reading's commanded `level_A`.

**Positions are the switch box's.** Van der Pauw uses **A** and **B**. The
two reversed arrangements the notebook also measured are equal by
reciprocity, so Copy ticked → Calc now takes two runs, not four, and A and B
each fill both inputs of their pair. Hall uses **C** and **D**, in the
calculation slots its positions 1 and 2 used to fill. The contact diagrams
are drawn as the box is, with Hi, Lo, Sense Hi and Sense Lo.

**The Hall tab has a V-I plot**, and **B starts at 0.487597 T**, the lab
magnet's field. Hall's Set level button is gone, since a sweep has no single
level to apply. Its I box, when empty, falls back to the sweep's mean current.

**The Keysight U2722A cannot take these sweeps.** On its widest range it
refuses currents below about 73 µA, and a sweep through zero passes through
them. A two-point sweep, -I and +I at 75 µA or more, is the form it can run;
the guide says so on both its page and the Van der Pauw + Hall page. The
plotter reads the new files, keeps reading those saved before this, and
opens both experiments on a V against I view.

## 0.9.13 - Getting started, troubleshooting, and two windows tidied

*2026-09-25*

**Getting started and Troubleshooting join the user guide.** Getting started
takes a bare PC to a first measurement you can trust: install, open, check
against a 10 kΩ resistor, and the handful of safety points for the bench.
Its install steps are the README's, copied in by `tools/build_docs.py` from
the README's own sections, so the two cannot drift. Troubleshooting runs
symptom-first, from an instrument missing from the list to a Hall carrier
type with the wrong sign.

**Fixed sourcing vs time shows the sample name once.** It had the strip
across the top as well as its own fields in Timing, so the sample name, next
number and save folder each appeared twice. It keeps them in Timing, as the
IV sweep keeps them in its setup, and the window is a row shorter.

**The plotter's Compare tab fits its buttons.** Copy table was cut to "Cop"
at the default size. The buttons now have a row of their own, and the
right-hand pane starts wider.

**Every changelog entry names its version.** The entries for 0.9.4 to 0.9.13
had been headed "Unreleased" and never renamed. Each now carries the version
and date of the push that shipped it. `tests/test_docs.py` fails if a heading
says "Unreleased", or if the newest heading is not the current version.


## 0.9.13 - A user guide, apart from the developer notes

*2026-09-25*

The site now has two tabs. The **User guide** is for someone running a
measurement who does not need to know how the suite is built. The
**Developer** tab holds everything else. The guide has one page per window -
IV sweep, Van der Pauw + Hall, Fixed sourcing vs time, the Ossila 4-point
probe and the plotter - and one for the controls every window shares. Each page
covers what the window
measures, how to wire the sample, a run step by step, and how to read the
result, with screenshots in both looks. It also tabulates every control and
what it does.

Those tables are the windows' own tooltips, read out of the windows by
`tools/build_guide.py`, so the guide and the hover help cannot disagree.
`tests/test_guide.py` fails when they do. The screenshots are taken from the
real windows in demo mode by `tools/capture_screens.py`, on Windows, and a
test fails if a page shows one that does not exist. The instruments page
gains a table of which windows each instrument can run, read from the same
declarations the connection panel checks.

The plotter has hover help now, like every measurement window, and
`tests/test_tooltip_coverage.py` covers it with files open.

**Instruments are compared, not chronicled.** The guide's Instruments page is
a matrix with one column per instrument and one row per feature: power limits,
smallest ranges, fastest reading, where sweeps run, sensing, over-voltage
protection, high-Z off, compliance reporting, connection, checkup status, and
which windows each can run. It is read from the drivers and the notes, so it
cannot drift. Each instrument's own page is written for an operator, covering
what to choose it for, when to look elsewhere, and what to know at the bench,
around the same facts. What older files got wrong, and when it was fixed, stays
in the developer notes, and nothing in the guide is copied from them any more.
The window pages' "what this means for your data" sections are rewritten the
same way. The Keithley 2450, which is not in this lab, is left out of the guide
(`in_user_guide: false`), and each note gains a `connection` field. GPIB
instruments get a note on connecting from a laptop without National
Instruments' software.

The bench pages moved from `docs/bench/` into the guide: `docs/guide/instruments/`
(with the matrix as its index) and `docs/guide/good-data/`.
Commissioning moved to `docs/workflow/`. The developer index moved to
`docs/developer/index.md`. Links were rewritten to match, including three in
older entries below, and nothing else in those entries changed.


## 0.9.12 - A documentation site

*2026-09-24*

`docs/` is now published as a website, rebuilt on every merge to `main`:
https://jcgutierrezg.github.io/SMUniversal_Lab_Suite/. It is built by
Zensical, the successor to Material for MkDocs, and shares the windows' look,
with the lab notebook in light mode and the front panel in dark.

The bench pages moved from `bench/` to `docs/bench/`, and every section's
`_index.md` is now `index.md`, so the site is built from one folder with no
copying step. Links were rewritten to match, including three in older entries
below; nothing else in those entries changed. `docs/` is no longer set up to be
opened as an Obsidian vault.

The site's navigation is generated by `tools/build_docs.py`, so a new page
cannot be published with no way to reach it. Pull requests build the site in
strict mode, which fails on a dead link, and `tests/test_docs.py` now also
fails on a link that leaves `docs/`, which the site cannot serve. Zensical is
in a `docs` dependency group, so the bench install is unchanged. How to
preview a change: `docs/workflow/documentation-site.md`.


## 0.9.11 - One install, no extras

*2026-09-24*

Every instrument's library is part of the default install again: the miniSMU
vendor library, the USB layer and the direct GPIB-USB-HS driver. `uv sync` is
the whole install on every machine, and the desktop shortcut no longer passes
any flags. The optional extras narrowed the install at the cost of making it
easy to get wrong - a machine that forgot one lost an instrument, silently in
the USB layer's case - and having them all interferes with nothing, since each
is imported only when its own instrument is chosen.

A package missing from a broken install still fails legibly, now naming
`uv sync` as the fix, and the direct GPIB transport is still used only when
picked by hand. `tests/test_missing_packages.py` fails if an extra reappears.


## 0.9.10 - A desktop icon, with no console

*2026-09-24*

The suite has an icon, and a bench PC gets it on the desktop by running
`tools/make_shortcut.ps1` once. The shortcut launches through a new
windowless entry point, `smu-lab-suite-gui`, via uv's `uvw.exe`, so no
console opens beside the window. That is a safety change as much as a
convenience: closing a console kills Python before the window can switch the
instruments off, so the window's own close button is now the only way out.

With no console, a launch that fails says so in a dialog, and anything that
would have been printed goes to `launcher.log` beside the single-instance
lock. Every window and the taskbar carry the icon - the taskbar needed an
application id of its own, or it showed Python's.

The icon is a dark instrument tile with an I-V curve in the suite's blue and
four contacts in the experiments' colours, drawn by `tools/make_icon.py`.


## 0.9.9 - Windows fit on Linux again

*2026-09-23*

The layout budget failed on Ubuntu CI: every window was 150-280 px too
wide and the 4PP 10 px too tall. Linux has none of the Windows faces,
falls back to DejaVu Sans, which runs about a tenth wider, and the top
row - header, Instruments, and the stage and console column moved up
beside them - had become the widest thing in every window.

- The Instruments row is one line: "All addresses" sits after the
  status, and the address box and status reserve less width at rest
  (the grid still stretches them).
- The stage's strip is two short lines rather than one long one.
- The plot's Title, Overlap and Redraw sit in the Plot panel's heading
  instead of a row of their own above the figure.
- Hall's and the 4PP's calculated results sit two to a row.
- Header titles are a point smaller.

Also fixed: since 0.9.6 a new window's plot showed bare axes until the
first run, because the initial draw had been lost from the plot panel.
It is back, and `tests/test_theme_gui.py` holds it.


## 0.9.8 - Defaults, and no network scan

*2026-09-23*

- **Tooltips are on by default.** They wait for the pointer to rest, so
  they stay out of the way of an operator moving through a panel they
  know; one who is new to it finds the help without having to know
  there is a box to tick first. "Show tooltips" still switches them off.
- **The 4PP opens on the triangular sweep**, which shows at once whether
  the sample comes back to where it began.
- **4PP reversals default to 1.** A steady contact offset lands in the
  fitted line's intercept, not its slope, so the resistance does not need
  reversals to be right; they are for an offset that drifts during a
  run. The tooltip and the hint under the field now say so.
- **Refreshing the address list no longer searches the network.**
  pyvisa-py broadcast on every network interface and queried mDNS on
  every refresh, whatever pattern it was asked for, because it filters
  only after listing. Its TCP/IP listing is now replaced with an empty
  answer. Opening is untouched, so a typed LAN address still connects,
  and the zeroconf warning at launch is gone.


## 0.9.7 - Help on every control, at the pointer

*2026-09-23*

**Tooltips appear where the pointer rests** and follow it while it stays
on the control, instead of at a fixed spot under the widget - which
often landed across the next field down. They wait for the pointer to
rest, so sweeping across a panel shows nothing, and flip to the other
side of the pointer at the screen's edges.

**Every control in every experiment window now has one** - 185 did not,
including the whole of the fixed-source window and most of the 4PP,
the stage's controls and the Instruments row. Where a field has a label
beside it, the label carries the same words. Help for controls that are
the same in every window - the shared results buttons, NPLC, compliance,
remote sense, the save folder - is written once in `tooltips.HELP`.

`tests/test_tooltip_coverage.py` walks every window and fails on any
control without help, so a new panel cannot quietly go without.


## 0.9.6 - Cards in the chooser, and every plot on paper

*2026-09-23*

**The chooser** is a set of cards rather than a column of buttons. Each
card wears the emblem and colour of the window it opens - the same ones
as that window's header strip - with its name and a sentence on what it
measures, so a window can be picked on sight or, the first time, on
reading. A whole card is the button, by mouse or keyboard. When another
copy holds the instruments the measurement cards are greyed and do
nothing, as the buttons did.

**Every plot is white**, in dark mode as well as light. The live plots
now use the plotter's own validated figure style - surface, series
order, axis chrome, and its reserved colour for the fit line - instead
of a second, dark-mode palette nobody had checked for colour vision. A
live plot now looks like the file it saves to. Only the toolbar under
it follows the mode.

## 0.9.5 - The console and the stage move out

*2026-09-22*

Two things that were taking permanent space for occasional use now open
in windows of their own, from buttons in the header strip.

**The console.** It was a panel at the foot of every window, folded by a
checkbox, costing ~180 px of the scarcest thing the layout has. The log
itself is unchanged in the way that matters: the lines belong to
`app.console_log`, not to the widget, so nothing is lost while the
window is closed and opening it an hour into a session shows the whole
hour. Bounded at `MAX_LINES` so a console left open for days cannot grow
without limit.

**The temperature stage.** The reading - temperature, setpoint, and what
the stage is doing - is a strip in the top row, visible mid-run as it
always was. The port, Connect, the setpoint and PID are behind the Stage
button. Closing that window changes nothing about the stage: the
connection, the PID and the polling belong to the controller. The stage
also stopped being the one panel whose colours were still hard-coded;
heating and cooling now keep their own hues in both modes, like the
carrier types.

Between them that returned ~180 px of height and a ~200 px column to the
measurement panels. Every window is now 716-818 px tall against a budget
of 860, where four of them were within 20 px of failing it, and
`tests/test_layout.py` went from two budgets to one.


## 0.9.4 - A look, in two modes

*2026-09-22*

The windows have a look of their own, held in one place
(`core/gui/theme.py`) instead of in forty hard-coded colours. **Dark is
the default**, built to sit beside the instruments; light is the lab
notebook, reusing the plotter's paper, ink and gridlines so a window and
its figures match. The button in the header strip switches them in
place - no restart, and a run in progress is not disturbed - and the
choice is remembered for the next launch.

**Each experiment now says which it is.** A header strip beside the
Instruments panel carries an emblem of the sample setup, the
experiment's name and what it measures, in a colour that experiment
owns. In the Van der Pauw + Hall window it follows the tab in front. The
colour is identity only: plot lines keep the plotter's palette, and the
safety cues - Stop, the output lamp, a connection made or not - are the
same red and green in both modes on every tab.

Panels no longer name colours. They name what a label *is* - a hint, a
warning, a stale result - and the palette decides; a test fails if a
literal colour reappears outside the three files allowed one. Every text
colour is checked against WCAG AA on both grounds, and both modes are
held inside the layout budget.

The plotter's chrome follows the mode; its figures deliberately stay on
paper in both, because they are what gets saved and put in a report, and
their palette was validated on that ground.

See [The look, and how it switches](docs/architecture/theme.md).

## The instrument dropdown lists this bench, by name

**Version 0.9.3**, carrying this and the two entries below it.

**No more network scan.** The VISA scan asks for GPIB, USB and serial
resources by name instead of `?*`, which is what was scanning the subnet
for TCPIP instruments on every refresh - slow, two warnings, and an
arbitrary address from the network in the list. A LAN instrument can
still be reached by typing its address.

**The list is this bench's instruments.** Every GPIB address is kept;
USB and serial addresses are kept when their bus ids say they are an
instrument. That removes the phantom `ASRL1`/`ASRL3` motherboard ports
and everything that is not an instrument. **Show all addresses** turns
the filter off.

**They are named**: `Keithley 2401 - GPIB0::24::INSTR` rather than the
raw string, from a table in `core/addresses.py` filled from this bench's
own commissioning reports. The name is a label; identity still comes
from `*IDN?` at connect.

**The miniSMU is matched by its USB ids** - `303A:82A6`, Espressif's
vendor id under Undalogic's product id, read off the bench. Windows
describes it as plain "USB Serial Device", so nothing else separates it
from any other serial adapter. Recorded in
[Undalogic miniSMU MS01](docs/instruments/undalogic-minismu.md#bench-findings).

**A serial instrument is recognised by the device, never by its COM
number**, which changes with the machine and the order things were
plugged in: USB ids first, then what the device says about itself in its
descriptors, so the miniSMU and the load are told apart from any other
USB-serial adapter. No port is opened to find out - that toggles DTR and
resets an ESP32-based device. A successful connect teaches the list what
answered, for the session.

## Hover help on every panel, and an Equations window

**Every panel explains itself, when asked.** A "Show tooltips" box beside
the Console switch turns on hover help across the window: what each panel
does, and what a wrong value costs on the fields where that matters. Off
by default and for the session only, so a window opens quiet.

**Van der Pauw, Hall, the 4PP and the IV sweep each have an Equations
window**, opened beside Calculate. It typesets the formulas that tab
computes, names their symbols and units, and - when the calculation is
fresh - shows the same formulas with the result's own numbers in them.
The numbers are withheld while a result is stale, as they are from the
saved file. The formulas live in each experiment's math module beside
the functions that evaluate them, and `tests/test_equations.py` holds
them in step with `core.calculation.METHODS`.

## A progress bar, a Sample column, and a warning for clamped runs

**Version 0.9.2.**

**Every run shows a progress bar and roughly how long is left**, to the
second, under Run and Stop on every tab. It starts from an estimate made
from the run's settings and switches to the pace of the readings once a
few are in; a run past its estimate says "finishing...". The IV sweep's
separate periodic ETA is gone in favour of it.

**Every results table has a Sample column.** The IV sweep, 4PP and Fixed
source tables gained one; Van der Pauw and Hall already had it.

**A run that looks clamped is flagged and warned about.** After a run is
kept, its readings are checked for values at 98 % of the applied
compliance, or three or more stuck at one value while the setpoint
changed. Either, or the instrument's own compliance flag, records
`compliance_suspected = yes` on the run and opens one dialog naming it.
It reads the data, so it works on instruments with no compliance flag.
Thresholds are in `core/clamping.py`.
[Reading your data](docs/guide/good-data/reading-your-data.md#columns-that-describe-how-the-measurement-was-taken).

## Van der Pauw plots and fits every run; typed current and thickness

**Version 0.9.1.** The number had stayed at 0.1.0 through every change
since it was introduced. It now reads `MAJOR.SESSION.PUSH` and moves with
every push. [The version number](docs/workflow/delivering-work.md#the-version-number).

**Van der Pauw draws each run and fits a line through it.** Voltage
against measured current, both polarities together, one fitted line per
run in the curve's colour, beside the calculation under the results
table. The slope is the run's resistance and the intercept its offset
voltage. Each run's file row gains `fit_slope`, `fit_intercept`,
`fit_r_squared` and `R_fit_ohm`, and the table an R(fit) and R² column.
R(ave) still feeds the calculation; which one should is to be decided
from bench data. [Van der Pauw](docs/experiments/van-der-pauw.md#operating-it).

**The source current is typed on Van der Pauw and Hall.** Van der Pauw's
locked dropdown and Hall's editable one are plain entry boxes that take
`100u`, `100 µA` or `1e-4`. An unreadable, zero or negative level is
refused; Hall used to run at 100 µA instead.

**Thickness takes a unit, and a bare number is nanometres.** `100 nm`,
`1.5 µm`, `2 mm` on the shared session strip. Files write
`thickness_nm` instead of `thickness_um`, and the header
`180 nm (1.8e-07 m)`. Typing `180` meaning micrometres now means
nanometres.

**Test windows no longer appear on screen.** The GUI tests build them
transparent and off-screen; `SMU_TEST_SHOW_WINDOWS=1` shows them.

## The CSV plotter, and what reading the files back found

**One window opens every experiment's saved CSVs.** `python main.py
plotter`, or a choice of its own in the launcher. It identifies each
file from its title, its name and its columns, reports when those
disagree, and offers the plots and run details that experiment's data
is for; ticked runs overlay, and **Saved value by run** compares one
number across files and experiments. It opens no instrument, so it
takes no single-instance lock and runs beside a measurement window.
Schema 2 files onwards. See [The CSV plotter](docs/architecture/plotter.md)
and [Reading your data](docs/guide/good-data/reading-your-data.md#plotting-your-data).

**It keeps up with a session and hands the data on.** **Reload** re-reads
the open files and opens their later saves (`_1`, `_2`…), keeping ticks
and never dropping a file it could not re-read. **Export data...** writes
the ticked runs' readings to one long-form CSV, and the Compare tab's
settings copy to the clipboard or save as a table; an export says it is
one and cannot be opened as a measurement. On a Fixed source trace,
**Scale** shows drift as a % change from the first reading or the run
mean, with the reference stated.

**Fixed source files had two columns named `compliance`.** The run's
limit and each sample's trip flag. A reader keyed on names kept one and
lost the other without an error. The flag is now `compliance_tripped`,
`build_sample_csv` refuses a run key that equals a reading key, and
`FILE_SCHEMA` is 3. [Fault 47](docs/faults/47-one-column-name-written-twice.md).

**Calculation inputs were written with the wrong unit.** The typed text
went beside the SI unit it had been converted into: `input_width_m:
10 m` for a 10 mm side, `input_thickness_m: 180 m` for 180 µm, on the
4PP, Van der Pauw and Hall. The results were right; the record of what
went in was not. Lines now read `10 mm (0.01 m)`. Staleness is unchanged.
[Fault 46](docs/faults/46-a-typed-number-beside-the-si-unit.md).

## The 2026-09-14 round: the fleet is commissioned

**Seven instruments, seven passes, no failures.** <!-- lint-ok --> Run at 7020239 with
the namespace move and the shared code of this wave in place, so every
note's `bench_code` now matches the code that is running and
`checkup-owed` says *nothing owed* for the first time. The 2450 stays
where it was: there is no access to it, and the page says so in its own
section rather than counting it as debt.

**Twelve warnings retired, and they were the same warning.** The range
and compliance readbacks that Wave D marked trusted are now confirmed
against hardware on the 2401, 2611A, 2635B and B2901A - three rows each,
moved from *agrees, but nothing has checked it* to *pass*. What is left
is the unmeasured source-voltage floor on every model but the U2722A,
and the 2635B's power limit, which stays untrusted by decision.

**The GSM-20H10 needed four attempts.** Three runs aborted on a query
that never answered - twice on the error-queue drain after `reset()`,
once on the drain after `OUTP 1` - each ending a 3 s read budget at
4.02 s of wall time. Same fault as 2026-08-27 and still unexplained, but
the round narrowed it: the failures land on the first query after a
transition, and the *whole fleet* delays that query. The 2611A waits
~48 ms after a switch to sourcing current, the 2635B a fixed 502 ms, the
B2901A 36-80 ms and 284 ms after `:OUTP ON`, the 2401 822 ms after
`NPLC 10`. Only the GSM's tail reaches past three seconds. Its read
budget was deliberately left alone: raising it means editing a driver,
which would invalidate the fingerprint this round just established.

**A lost link during an error-queue drain now de-energises.**
`check_queue()` and `_drain_quietly()` re-raised `TransportDesynchronised`
past `_on_desynchronised()`, which is where the output-off is commanded
and the reason recorded - so the abort that matters most was the one
case that did neither. The 11:33:38 run proves it: its trace ends at the
failed query with no `OUTP 0` after it, and its results end at
`output_on()` with nothing to say why. Both drains route through the
handler now, and `tests/test_checkup.py` kills a link on the error queue
with the output live.

**And the JSON says whether the run finished.** `stopped_early` reached
the Markdown banner and not the JSON, so the three aborted GSM runs
arrived as sheets of passes with nothing failed. The JSON is the half
that gets sent to someone else; it can now be read on its own.

## Hall and Van der Pauw share their setup

Review A-08, third and last step. **What the two four-contact
experiments had copied from each other is one class**,
`experiments/four_contact.py`: the instrument configuration run before
the output goes on, the pre-run refusals, the thickness and voltage
inputs, the stage temperature and the results-table tick box. The eight
methods were identical in everything but their comments. What differs —
the run sequence, what happens to the two polarities, the calculation —
stays in each experiment.

No behaviour changed; the Van der Pauw and Hall tests and the offline
experiment checkup are the evidence.

**The rest of the split is parked with a trigger** in the plan: the
first fix that has to be made in more than one controller. What remains
in the large controllers differs from tab to tab.

**`test_provenance.py` could fail with nothing wrong.** Run alongside
`test_docs.py`, which plants a folder in the checkout on purpose, its
two `git status` readings could describe two different trees. It now
takes git's answer on both sides and uses a reading the tree held still
for.

## The checkup, one module per tier

Review A-08, second step. **`core/checkup.py`, 2,261 lines, is a
package**: `probes` (the levels it sources and the thresholds it judges
by), `base` (recording, the error queue, stopping on a lost link),
`tier1`, `tier2` and `tier3` as mixins on `Checkup`, and `report`. Every
name is importable from `core.checkup` as before, and no behaviour
changed — the checkup's tests, its all-driver run and a demo checkup are
the evidence.

## One set of run controls for every tab

Review A-08, first step.

**The Run/Stop/lamp panel and its four handlers exist once.** Every
experiment carried its own copy of the panel and of `set_lamp`,
`_enter_run_ui`, `_end_run` and `stop_pressed` — identical but for
comments and, on 4PP, a lamp that had drifted to a different green.
They are now `core/gui/run_controls.py` and methods on `Experiment`. A
tab with more buttons lists them (`_idle_only_buttons`,
`_run_only_buttons`) instead of overriding the handlers: IV adds its
periodic button, fixed source its Finish button.

**`_end_run` no longer hides faults.** Each copy swallowed every
exception; the shared one tolerates only a widget already destroyed by a
closing window, and anything else surfaces.

`tests/test_run_controls.py` drives the contract on all five tabs. The
shared close/cancel half of the recommendation was already in place:
`Experiment.on_close()` cancels the run by default since the 4PP close
hook was found missing.

## One namespace for everything the suite installs

Review A-07, the first part of Wave E.

**`core`, `devices`, `drivers` and `experiments` now live under
`smuniversal_lab_suite/`**, and the wheel installs that one package and
the `smu-lab-suite` console script and nothing else. It used to install
all four as top-level packages, plus a top-level `main` module — names
at least as generic as the one the project had already refused to
install, free to collide with anything else in a shared environment.
`main.py` stays in the checkout as the way to run from there; it is no
longer in the wheel. `tests/test_build_artifact.py` now asserts on the
built wheel that its only top-level entry is the namespace.

The layout stays flat, not `src/`, as `docs/workflow/packaging.md`
decided and the audit allows. Every import is namespaced; the docs name
code by its path from the repository root, except a note's `driver` and
`module` fields and the code fingerprint, which are package-relative so
they mean the same files in a checkout and in an installed copy.

Tests that scan the source tree were pointing at folders that no longer
existed, and would have passed over nothing: the desync-not-swallowed
and optional-extras scans now fail on a missing folder, and the
bare-`sum` check fails rather than skips.

The `core.driver_registry` deprecation shim is deleted. It kept one old
import path alive, and after the move no old path works at all.

## An experiment checkup, offline, on every driver

**`tests/test_experiments_on_every_driver.py` runs every daily-use
experiment on every registered driver.** The checkup asks whether a
driver is right about its instrument and the experiment tests run on a
driver with no floor, no range ladder and no dialect, so until now no
experiment had run on a real driver without an instrument attached. The
new file drives IV sweeps through zero in both modes, a 4PP list and a
4PP triangle, one VdP and one Hall position, and a fixed-source trace,
through `app.guard_run` as the Run button does, on each driver connected
the way the app connects one, over that driver's own fake transport.
It asserts that each run completes, records a row and raises no dialog.
With the zero-residue fix removed it fails on exactly the runs that
stopped halfway.

**A 4PP run where every voltage reads 0 V no longer crashes.** The
resistance-spread check divided by the mean per-point resistance, which
is zero then, and the run failed after its data was taken. It now
reports that every voltage read zero and that the 0 Ω fit is probably
the probe or the resolution, not the sample.

**The 2401 and 2450 fakes answer the error queue as the instruments
do.** They answered it with a reading, so a sweep ending at +1 V read
back as error code 1 and the run's shutdown looked unconfirmed.

## A sweep through zero reaches the other side

**A sweep's computed zero is no longer refused as a sub-count level.**
Sweep levels are computed, and for many ordinary point counts the one
that should be zero comes out as about 1e-20: a −100 µA to +100 µA
current sweep in 201 points put −1.36e-20 A at its midpoint, the
sub-count floor exempted only an exact zero, and the run ended there.
That hit a current IV sweep on the 2401, 2635B and B2901A and a 4PP
triangular sweep on every driver with a current floor, since
2026-09-04; and, for longer, current and voltage sweeps on the U2722A,
whose own refusal had the same gap. A level more than a million times
below the floor is now treated as the zero it was meant to be
(`BaseSMU.ZERO_RESIDUE_FRACTION`), on both refusal paths; a level
genuinely below the floor is refused as before.

`tests/test_sweep_through_zero.py` puts the level lists the experiments
actually compute through every real driver's own setter. The checkup
never sweeps through zero and the experiment tests run on a driver with
no floor, which is why nothing saw it.

On the U2722A a level set straight after the range plan lands on the
widest range, where a current below 73 µA is refused; that is decided
behaviour, not a residue, and the test records it as its one expected
exception.

## The 2026-09-11 bench round, closed

A voltage axis for the sub-count pass, a readback verifier, and the
results written into the instrument notes.

**Readback verified on the 2401, 2611A, 2635B and B2901A.**
`RANGE_READBACK_TRUSTED` and `COMPLIANCE_READBACK_TRUSTED` are set on
all four, so an agreeing range or compliance readback is now a pass
rather than a warning. The evidence: each range was set from the front
panel and named by the query, then followed through two bus changes;
each compliance refused a write ten times the model's maximum and kept
reporting the value that survived. The GSM-20H10's range flag stays off
(measure voltage did not follow one bus change) and so does the 2635B's
power limit (it accepted 3000 W, so nothing was refused). Every driver
is stale until the next commissioning round.

**The sub-count floors are refusal thresholds, not converter widths.**
The crossing a halving walk finds follows each instrument's zero
offset, which drifts between sessions — the 2611A's halved in ten days
and its crossing moved with it — and a halving walk makes every level
the range over a power of two, so matching a power-of-two count proves
nothing. The declared floors stand; the driver comments that described
them as measured counts are corrected, as is the 2401's, whose declared
floor came from a level that produced the same output as the one above
it. The U2722A's offset has sat on both sides of its declared floors
across three runs; its note says what that means for polarity at low
levels, and that at 1 PLC its output needs about 0.3 s to settle after
a step.

**Both bench tools changed.** The sub-count pass runs at a stated NPLC,
waits for the output to settle, requires the control within 5% of the
command, fails a level whose halving changed nothing, sets every range
per axis through `RangePlan.for_sourcing`, records the offset per row,
and walks the voltage axis as well. The readback tool compares a range
by the range it names rather than its digits, reads the range before
asking for a different one by hand, and checks compliance and power
limits with a write the instrument has to refuse.

**Parked, in `docs/plan.md`:** a current sweep through zero can stop at
its midpoint on the drivers with a floor; voltage floors; datasheet
offsets; three readback-tool refinements; compliance values a range
change moved.

## A commissioning report that agrees with itself

Two things the checkup said were wrong about instruments that were
working, and the 2026-09-04 round is written into the instrument notes.

**The tier 1 *probe levels* row now states what was sourced.** It was
recorded before tier 3 could substitute a level the active range cannot
express, so on the U2722A it said "source 0.1 V / 1e-06 A ... used
unchanged" while the instrument was handed 73.2 µA — on the only
instrument in the fleet where the substitution happens at all. The row
is now rewritten at the end of the run, names both numbers
(`7.32422e-05 A in place of the nominal 1e-06 A`), and the "nothing
moved" sentence is generated rather than stored so it cannot outlive
the event that falsifies it.
[Fault 44](docs/faults/44-a-summary-that-contradicts-its-own-body.md).

**`compliance survives ranging` distinguishes the two gaps it skips
for.** One sentence covered five drivers and was wrong on three: the <!-- lint-ok -->
2611A, 2635B and B2901A report the compliance *flag* correctly and only
the *limit value* is unreadable. Telling an operator an instrument is
blind when it is not spends attention on a covered risk and teaches
them to discount the same sentence where it is true. The wording is now
asked of the driver rather than read from a list of models, so it stays
correct as the limit readbacks land. The string in `drivers/base_smu.py`
that started it now says *compliance limit* and names the distinction,
so the ambiguous sentence is gone from its source as well as from
everything that renders it.
[Fault 45](docs/faults/45-one-message-for-two-different-gaps.md).

**The 2026-09-04 measurements are in the instrument notes** — reading
time at each model's own minimum integration, first-reading penalty,
output gap across a source-function change, open-circuit current at
0.1 V — with the caveat that makes them readable stated beside them:
the minima span 0.0004 to 1 NPLC, so the per-reading figures are not a
precision ranking, and on the miniSMU the axis is oversampling rather
than a measured integration time at all. `Per reading` in
[choosing an SMU](docs/guide/instruments/index.md) carries the same warning.

They are recorded as **descriptive measurements, not verdicts**. No
note's `last_bench`, `bench_code` or `bench_result` was set from this
round: `7d86900` has since changed `drivers/base_smu.py`, which every
driver's fingerprint covers, so the round no longer describes the code
that is running. A fresh round follows the driver work and sets those.

Model-specific facts recorded: the miniSMU's compliance overshoot
(−1.022 V against a 1.0 V limit, where every other instrument held
within 0.05%) and its 180 mA declaration on a supply it cannot identify
— kept, with the caveat documented; the GSM-20H10's `+824` refusal of a
measurement range wider than the compliance range, its full-scale range
reporting, and `OUTP?` answering 0 with the output on; the U2722A's
`-113` on `SYST:LFREQ`, its hardwired 4-wire sensing, and a 0.1 V
command reading back 0.1062 V on R20V against 0.1003 V on the finer
range; and the 26xx family reporting ranges as 32-bit floats.

**"No access" is now its own status.** The Keithley 2450 sat in
`checkup-owed.md` as `unverified — never run against its instrument`,
beside drivers genuinely waiting for a bench session. There is no
access to a 2450, so that row was the oldest unattended item on a list
it does not belong on. Notes may declare `bench_access` with the reason;
`bench_status()` returns `unavailable`; the checkup-owed page lists
those apart from the work that is pending and says the rows will not
clear; the chooser marks them `no access`.

## The suite can use the whole machine, and mostly should not

`run_tests.py` takes `--jobs` (or `SMU_JOBS`). The default leaves
`RESERVED_CORES` free; `--jobs 1` is unchanged from what this runner
has always done, and is what CI passes.

The budget is **split rather than shared**, because the two kinds of
group behave in opposite ways. Non-GUI files are CPU-bound and divide
the work, so they are dealt across shards. GUI files pump a Tk event
loop and waiting does not divide, so they are capped at `GUI_WORKERS`
however wide `--jobs` is.

Measured with `--all` on one 16-core machine:

| | wall clock | GUI machine-time | slowest GUI group |
|---|---:|---:|---:|
| `--jobs 1` | 836 s | 647 s | 52 s |
| one pool of 12 | 558 s | 4,781 s | 455 s |
| split, 9 + 3 | 440 s | 1,089 s | 110 s |

A single pool of twelve cost 7.4x the machine time to run the same
tests and returned 1.5x for it. It also took `test_combined_window`
from 52 s to 455 s against a 600 s `GROUP_TIMEOUT_S` — a passing test
one slower machine away from being killed and reported as a hang, which
is the failure this runner exists to make impossible.

Tests that assert an **upper** bound on elapsed time now carry a
`timing` marker: deselected from the parallel phase and run afterwards,
alone. `elapsed < 0.26` is a claim about the machine as much as about
the code, and contention has twice sent someone here to investigate a
result that meant nothing. Lower bounds are not marked — contention can
only make those more true.

## The documents stop keeping their own chronology

Audit finding A-10. Records were carrying history in places that are
read for current fact, so a reader had to date a sentence before
trusting it.

**The code review is deleted.**
`LAB54_DEVELOPMENT_REVIEW_AND_WORKFLOW.md` was 1,953 lines, scheduled
for deletion once Wave 7 closed, and still present two waves later — and
about 210 source comments cited it as `review §N` or `group B3`. For
several modules that citation was the only recorded reason the module
existed. Every one was replaced with the house rule, architecture page
or fault note that actually holds the fact, before the file was removed.
Where a cited section held something nothing else recorded, that fact
moved first: the driver state-transition traces are now
[house rule 12](docs/rules/12-configure-before-energising.md), and the
CI shape and the interpreter-source constraint are in
[delivering work](docs/workflow/delivering-work.md).
`tests/test_docs.py` refuses a new citation, so one cannot come back
pointing at nothing.

`docs/reference/review-index.md` and the `review_citations()` /
`REVIEW_CARRIED_BY` machinery in `tools/build_docs.py` go with it. That
index existed to make the deletion safe; it has now done its job.

**The fault catalog has one shape.** All forty notes are
Symptom / Cause / Risk / Detection / Prevention / Status / Evidence, so
two can be compared without reading both end to end. `Detection` and
`Prevention` are separate because most of these faults were survivable
once somebody knew to look, and the looking is the transferable part.
`Status` is new and says what is closed and on what — "closed on the
GSM-20H10, open on the rest of the fleet" is the common case here, and a
note that does not say so reads as closed. No finding, reproduction
detail or bench measurement was dropped; discovery narrative was.

Faults 22 and 23 were missing from `docs/faults/_index.md` and are back
in it.
[A document holding state that git already owns](docs/faults/40-a-document-holding-state-git-owns.md)
is new: `HANDOFF.md` named a branch that had been merged and deleted on
the remote, and three readers of the same repository disagreed about
whether it existed, all reading unpruned tracking refs. The fix is to
remove the dependency, not to update the value.

**`docs/open/technical-debt.md` is a table**, graded by impact —
safety, data, evidence, correctness, maintenance — with evidence, next
action, validation needed and status per row. It was two dozen prose
items of a page each, which is unprioritisable. Every open item
survived; several were split where one bullet held two separable
problems, and the items Wave A and Wave B closed are gone from it,
because this file answers *what is still wrong* and the changelog
already answers the other question.

**`pyproject.toml` and the CI workflow keep their constraints and lose
their stories.** 398 lines to 262 and 134 to 111; comment share 68% to
52% and 43% to 31%. The Python floor, the packaging `packages` list, the
wheel force-include, the exact `ni-gpib-usb-hs` pin, the
`--strict-markers` rationale and every Ruff rule's reason all stay. What
left: the account of the bench machine that installed 3.11 and turned
the goldens red, now in
[fault 18](docs/faults/18-accidental-accuracy.md) with the rule it
taught — *a constraint nothing tests is not a constraint*; and the
Windows `TclError` under a uv-managed interpreter, now in
[delivering work](docs/workflow/delivering-work.md).

**`Wave N` framing is out of the source comments.** A comment saying
when something changed dates itself; one stating the invariant does not.
Every one now says what is true rather than which wave made it so.

<!-- The parallel documentation-truth work (audit finding A-10, the
     onboarding and router documents) belongs in this entry. Its
     summary goes here at merge. -->

## Generated files no longer depend on the machine that made them

Audit finding A-06. One rule underneath four defects: **what a tool
writes must be determined by the repository, and by nothing else about
the machine.**

`tools/build_docs.py` walked `ROOT.rglob("*.py")`, so a `.uv-cache`
inside the checkout and agent worktrees under `.claude/` both fed a
generated page from files no commit contains. `tests/test_docs.py`,
`test_packaging.py` and `test_build_artifact.py` walked the same tree.
All now use `build_docs.owned_files()`, which lists tracked files, with
a filtered walk as the fallback where git cannot answer. Recorded as
[fault 35](docs/faults/35-derived-from-whatever-is-lying-around.md).

Generated pages were written with CRLF on Windows and staleness was
judged with `read_text`, which decodes both forms identically — so every
`--check` that should have caught it passed. Writes go through
`write_lf` and staleness is judged on **bytes**. Measurement CSVs had
the same disagreement: the builders set `lineterminator="\n"` and
`write_atomic()` translated it. **Decided as LF** by preserving what the
builder produced; no schema bump. Recorded as
[fault 36](docs/faults/36-two-ends-disagreeing-about-newlines.md) and in
[the stored-file schema](docs/reference/schema.md).

`.claude/` is now ignored, without a trailing slash, so a symlink of
that name cannot be swept into a patch the way `.venv` once was.

Each fix is proven against a constructed failure rather than a tidy
tree, and the newline fixes are asserted on bytes read back from a file.

## A quality gate that is green, and an install only as wide as the machine

Audit findings A-09 and A-11.

**The lint gate.** Ruff with every rule enabled reports about 12,800
findings here, and a job that starts 12,800 in the red is how a real
failure gets waved through — so the criterion for enabling a rule was
"is it green on this tree today". On: `E9`, `F`, `I`, the comparison
mistakes that read as correct, `E722`, `B`, `S`, `PLE` and `T10`. 93
findings were fixed to get there. Ruff and mypy run as their own CI job.
The valuable-but-noisy rules are listed with counts and reasons in
[technical debt](docs/open/technical-debt.md).

Two findings were defects rather than untidiness, both in the tree since
the first import: `BaseSMU.measure()` was not abstract and returned
`None`, so a driver could omit the one method every experiment calls and
produce a full-length trace of blank readings that commits and saves
([fault 38](docs/faults/38-a-contract-method-that-was-not-abstract.md));
and `FourPointProbeExperiment.delete_ticked()` overrode the base without
calling it, losing both the confirmation and the provenance
invalidation
([fault 39](docs/faults/39-an-override-that-dropped-its-guard.md)).

**The exception policy.**
[House rule 13](docs/rules/13-exceptions-are-not-suppressed-silently.md):
safety, data-preservation and provenance paths do not suppress. `S110`
is deliberately not enabled — a linter sees the shape and not the path,
so it flags a correct `after_cancel` cleanup and a wrong shutdown
identically. `tests/test_exception_policy.py` does what a linter cannot,
over fourteen named modules, checking that a reason was **written**;
no test can check that it is true.

**Types at the boundaries.** `uv run mypy` checks seven files: the
transport protocol, the driver contract, run control, the parameter
snapshots, the ranging plan, the per-model envelope and the readback
answer. It found `nplc`, `high_z`, `ovp` and `voltage_range_v` declared
as bare types with a `None` default, where `None` means "leave the
instrument alone" rather than "send a default". They are `| None` now.

**Optional extras.** `minismu`, `usb`, `direct-gpib` and `bench`.
`uv sync --extra bench` reproduces exactly what a plain `uv sync`
installed before, so the bench workflow is one flag longer and nothing
else. Each extra has a named failure message and a test that provokes
it.

**A dependency audit that does not block.** `pip-audit` runs weekly
against the locked environment, and on demand. Blocking a merge on an
advisory published today would fail whoever opens the next PR for
something they did not do. Nothing found on 2026-09-01.

## Closing the window no longer fails open

Two defects on the same stretch of `core/base_app.py`, both of the shape
where a failure on the exit path produced no symptom.

**The de-energise could not fail**, and could not have reported success
if it had: the stage firmware never acknowledges a command.
`TemperatureController.confirm_pid_off()` now returns a
`StageShutdownReport`, confirmed against a status line broadcast
**after** the OFF, and anything else raises a modal naming the stage.
Recorded as
[fault 29](docs/faults/29-a-shutdown-that-fails-open.md).

**The unsaved-measurement guard reported "nothing to lose" when it
broke.** `unsaved_state()` now returns a count plus the experiments it
could not read. An unknown state, a dialog that raises, and a dialog
that answers with nothing all leave the window open with a diagnostic on
screen. Recorded as
[fault 30](docs/faults/30-a-guard-that-fails-to-all-clear.md).

**`on_close()` is an explicit bounded sequence**: refuse new runs, cancel
every controller, wait for idle while draining the UI queue,
de-energise, disconnect, destroy. The wait is bounded by
`CLEANUP_TIMEOUT_S`, and expiry names the tab in a modal.
`Experiment.on_close()` now cancels the run instead of being an empty
hook, and `LabApp` cancels every controller directly so the guarantee
does not depend on a subclass remembering `super()`.

`tests/test_shutdown_safety.py` injects each failure in turn.

## A setting is a request until something reads it back

`apply_ranges()` reported what it *sent*, and so did every compliance
setter. A refused setting raises nothing on any instrument here, so a
successful write is evidence that the link works and nothing else.

`core/readback.py` gives the compliance, all four ranges and any
applicable power limit a five-state answer — `unsupported`,
`unreadable`, `unverified`, `confirmed`, `mismatched` — of which only
`confirmed` renders as a pass, and only where a bench session has
verified the readback itself. **A `mismatched` is a failure whether or
not the readback is verified**: trust governs what agreement is worth
and nothing else.

Implemented where the spelling is attested: all four axes on the 2611A
and 2635B, both measurement axes on the GSM-20H10. The rest stay
`unsupported` and say so, because an unrecognised query is never
answered, times out and latches the transport. No `*_READBACK_TRUSTED`
flag is set by this change; every one is a claim about a physical
measurement. `limitp` on the 2635B is now watched.

Recorded as [fault 33](docs/faults/33-a-setting-never-read-back.md);
what remains open is in
[technical debt](docs/open/technical-debt.md).

## The checkup probes at levels the instrument can express

`tools/smu_checkup.py` sourced a module-wide `PROBE_CURRENT = 1e-6` at
every instrument, which on the U2722A is a seventh of a count — so the
tool was **structurally unable to pass on a working instrument**.

Nominal levels are now clamped into each model's declared envelope, and
after the ranging plan has been carried out the driver is asked what its
floor is *on the range that is now active*. Every report's tier 1
carries a *probe levels* row saying which levels ran and why.

Sub-count behaviour is declared per axis on every driver — `refused`,
`unmeasured` or `not applicable` — and the checkup **warns** on each
`unmeasured` axis rather than passing over it. No fleet-wide floor was
invented; the refusal mechanism moved to `BaseSMU` so the next driver to
measure its converter declares a floor instead of reimplementing one.

The fakes now select the range that *contains* a written value and
report that range's full scale, because a readback check is untestable
against a model that echoes what was written.

**Nothing here changes what any instrument has been measured to do.**
Recorded as
[fault 34](docs/faults/34-a-probe-the-instrument-cannot-express.md).

## Stored records now identify the build that made them, and cannot collide

**A version that never moved.** `app_version` was `0.1.0` in every
stored file across many waves of behaviour change. Every file now also
carries `build_id` — the release with the commit welded on, `.dirty` on
a modified tree, `+unknown` where no build can be determined. A frozen
build reads a baked-in constant, so correctness does not depend on `git`
being on PATH. `unknown` is written rather than the key omitted.
Stored-file `schema` is 2. Recorded as
[fault 31](docs/faults/31-a-stamp-that-never-moves.md).

**Identifiers narrower than the claim beside them.** The random tail was
32 bits, chosen from a docstring's arithmetic that was wrong by a factor
of forty and quoted the wrong population. The tail is 64 bits now, and
run identifiers carry this process's `SESSION_ID` — a restart inside one
second, or a second bench machine, produced the identical first run
identifier, and `run_id` is the join key between stored rows and the
event log. Old widths still parse. Recorded as
[fault 32](docs/faults/32-arithmetic-in-a-docstring.md).

**Tagged releases, answered** in
[packaging](docs/workflow/packaging.md): the right mechanism for frozen
builds, nothing for the clone model, not adopted because the freeze has
never been run.

## The dialog that hung the suite, and the guard for the next one

A GUI test reached `messagebox.showwarning` without stubbing it, and the
outcome depended on the machine: pumping that spanned the 10 ms timer
opened a window that blocked forever, and pumping that did not discarded
the warning and passed. The discarded message was the one telling an
operator that a sample may still be energised.

`_a_gui_test_never_reaches_a_real_dialog` in `tests/conftest.py` fails
any `gui`-marked test that raises a dialog on a seam nobody stubbed,
shown or merely queued. Removing the stub now fails in about a second,
naming the dialog; before, it ran to the CI limit with an empty log.
Recorded as
[fault 28](docs/faults/28-a-dialog-nobody-stubbed.md).

## A hung test run can now say what hung

`run_tests.py` announced a group only once it had finished, and `print()`
to a pipe is block-buffered, so a run that never finished produced an
empty log and ran toward the platform's six-hour default.

Each group is now announced before it starts, killed if it exceeds
`SMU_GROUP_TIMEOUT_S` (default 600 s), and reported as `TIMEOUT` with
whatever output it had. A timed-out group does not stop the ones after
it. The pytest subprocess runs unbuffered. The CI job carries
`timeout-minutes`, and a test refuses a workflow without one.

No test or driver behaviour changes; this is the harness reporting on
itself.

## The bench pass, run across the fleet

Every instrument now carries a noise/rate envelope and a sub-count floor
in its note, measured 2026-09-01 at 100 uA into 9958 ohm. The floors
divide into two shapes and the difference decides how far each
instrument can be trusted: the B2901A, GSM-20H10 and 2401 run out of
**resolution**, while the 2611A and 2635B **drift**. The U2722A's floor
is declared rather than inferred, and a refusal is now recorded as the
floor rather than crashing the tool.

The 2635B is the fastest instrument here at 287 Hz and 0.001% RSD; the
U2722A's 1 PLC minimum caps it at 14 Hz. No floor was found for the
miniSMU — the probe ran out of ladder, not the instrument out of
resolution. Full figures in each instrument note.

## The bench pass, corrected against its first run

Six faults, all in the tool, found by running it across the bench on
2026-08-28 and again after. <!-- lint-ok -->

The control leg was itself sub-count, so it failed on instruments that
were working. A 1 A range request crashed the miniSMU. The verdict had
no upper bound, so a fixed offset cleared a threshold that shrank with
the request — the GSM reported twenty-one consecutive "sign follows"
rows on readings that were both positive. `RSD 0.000%` was quantisation
rather than quiet, and flattened every curve into something that read as
a perfect result. Both legs must now land on opposite sides of zero. And
the envelope now pins the same range as the sub-count phase, without
which the B2901A read a mean of 4.3e-7 A against a commanded 1e-4 at
every rung and looked like the best on the bench.

The tests are built from the readings the bench actually produced, so
the GSM's frozen rows and the B2901A's real result both have to keep
coming out the way they did. The general lesson is
[A bound checked on one side only](docs/faults/25-a-bound-checked-on-one-side.md).

## What the 2026-08-27 bench round found

Every instrument re-checked. <!-- lint-ok --> The B2901A, 2635B, 2611A,
2401 and miniSMU pass; the U2722A carries its one honest refusal. The
GSM is re-stamped from a clean 2026-08-28 run: 68 pass, no timeouts,
clean tree.

**`D7` is not closed, and the entry saying it was is wrong.** On the
U2722A the limit is overwritten by the range, not the other way round.
It is also narrower than filed: the reconciliation only runs where
source and measure share one knob. Confirmed from traces on every
driver, not from the flag.

**`:TRACe:FEED` on V1.16 rejects the token the manual gives as its own
example.** `SENS` is accepted; `SENSe1`, `SENS1`, `SENSE1` and `RAW` are
refused. The driver's existing probe already lands on `SENS`, so the
`-140`s in every GSM trace are that probe working. Both manual pages are
transcribed with the measured grammar beside them.

**Console scripts move to `probes/`**, gitignored — written into the
repository root they made every checkup report `dirty: True`, and a
provenance flag that is always set is one nobody reads.

The GSM's intermittent read timeout and a latent defect in
`code_fingerprint()` are recorded in
[technical debt](docs/open/technical-debt.md).

## One bench pass per instrument

`tools/bench_envelope.py`, run after `smu_checkup.py` on the same
connection and load, so the answers are comparable.

**The envelope**: at each rung of the NPLC ladder, the achieved sample
rate and the relative standard deviation of a burst. The first reading
is discarded, since every instrument here pays a large one-off after
`output_on()`. Relative standard deviation rather than peak-to-peak,
which is set by the single worst sample and grows with burst length.

**The sub-count floor**: halve the commanded level down from the bias
and ask at each step whether `+X` and `-X` still read differently.
Measured rather than predicted, because no driver here declares its
converter bits. The verdict requires separation greater than the scatter
*and* greater than the level asked for — an offline fake proved the
second is load-bearing by manufacturing the signal the check was looking
for.

Nothing is predicted from the load resistance: it was measured with one
of these instruments, so using it to judge them is circular. **The
reading noise is the detection limit and is not the source floor.**

## A desynchronised link could be un-latched by a device clear

Wave 8a made `connected` a property whose setter cleared the
desynchronised latch, and `NIUSBGPIBTransport.clear()` sets that flag on
its way out — so a device clear silently un-desynchronised a poisoned
session, through exactly the kind of unverified recovery the latch
exists to refuse.

Clearing is now an explicit `_begin_session()`, called from `connect()`
and nowhere else. `tests/test_transport_desync.py` checks over every
`Transport` subclass that each `connect()` calls it and that `clear()`
does not.

**`docs/open/` now holds only what is open.** The commissioned parts of
the direct-GPIB note became
[Direct NI GPIB-USB-HS transport](docs/architecture/direct-gpib-usb-hs.md);
the questions hardware has not answered stayed as debt entries.

## A documentation accuracy pass

Statements that later work made false, found by reading every page
against the code rather than by tripping over one of them.

Six pages described a device clear as the recovery for a timed-out
query. There is no recovery; the transport latches and only a reconnect
clears it. `docs/workflow/delivering-work.md` said patches are applied
with `git apply`; they are applied with `git am`, and the difference is
load-bearing, because `git apply` leaves the tree uncommitted so
anything derived from `git log` still reports pre-patch values.

Two fault pages both claimed number 21; the GPIB-HS page became 27.

`docs/open/technical-debt.md` now deletes a resolved item instead of
marking it closed and leaving it. Closed entries had grown to about half
the page.

## D7 closed: the miniSMU's current range is a measurement range

No driver setting `INDEPENDENT_SOURCE_RANGE = False` can have a source
axis dragged onto the widest range. The U2722A stopped being so on
2026-08-25, and the miniSMU never was: its current range is a
**measurement** range, established from the commands the vendor library
sends. A source current is never judged against it.

The 2026-08-21 note said the same reconciliation was harmless here
"because the autorange is real". The conclusion was right and the reason
was wrong, and the wrong reason had been carried into four places. All
four now say what was measured.

`_apply_source_current_range()` passes `disable_autorange` explicitly,
because none of the three ranging methods this driver uses appears in
the vendor's published API reference, so the default is not ours to
inherit.

Still open and narrowed: the sub-count floor on the Keithleys, the
B2901A and the GSM-20H10.

## Wave 8b

**What a run does about a lost link.** A run that loses its link
de-energises, fails, keeps nothing, and blocks the instrument until it
is reconnected. Runs already in the table survive untouched, with their
unsaved data still unsaved.

That behaviour already worked as a consequence of three separate
mechanisms lining up, and nothing pinned the combination.
`tests/test_link_lost_during_a_run.py` now pins it end to end through a
real experiment, and its mutation round is what establishes it can fail.

`ShutdownReport.link_lost` distinguishes a link that stopped answering
from an instrument that reported a fault. Both block the instrument;
only the first needs a reconnect, and the operator message says so.

The harness mistake found while writing that test is
[fault 26](docs/faults/26-a-fault-injected-below-the-layer.md).

## Wave 8a

**A link that stops answering stops the work.** A query whose reply
never arrives latches the transport into a refusing state, and every
later query raises `TransportDesynchronised` until it is reconnected.
There is no recovery in place: no later reply can be matched to the
question that asked for it, and the reading that was expected did not
happen.

`write()` stays permitted — a write never reads, so it cannot be one
behind, and every driver's `output_off()` is a write, which is what lets
a poisoned session de-energise its sample.

**`confirm_output_off()` no longer reports CONFIRMED on a link that has
stopped answering.** The checkup stops at the break instead of warning
and continuing. `clear()` is demoted to teardown housekeeping: its
return value says a device-clear call did not raise, which is a
different question from whether the stream is back in step.

Every broad `except` around a query names the exception and re-raises.
A driver whose instrument stops answering during `reset()` now ends the
session rather than continuing with a note.

## The fleet, commissioned

Every registered driver carries a `bench_code` matching the code that is
running, from the 2026-08-25 round.

The U2722A carries one failure, and it is the driver correctly refusing
a configuration the instrument cannot perform. `Checkup.setup()` now
grades each step and records an explicit skip for checks that depended
on a failed one, instead of crashing when a driver declines a
configuration.

## Below a count, the sign is not yours

**Deviation 54.** The U2722A refuses a source level below ten counts of
the active range, before the output is energised, naming the range that
would carry it. Below one count there is no signal, only offset residue,
and its polarity is not commanded.

Ten counts is a decision: one count is where a request first means
anything and the error there is 100%; ten caps it at 10%.

**It costs something real.** Nothing below 1.22 mV can be sourced on any
range. The probes behind it, the output capacitance, the asymmetric
clamp on R1uA and the charge that survives `*RST` are in
[Keysight U2722A](docs/instruments/keysight-u2722a.md).

## The GSM-20H10 was never broken

The 2026-08-24 checkup read as a regression. It was a USB-TMC read
timeout leaving the reply stream one behind, so every query returned the
previous command's answer. Re-run 2026-08-25 at `d332432`: 64 pass,
0 fail, with an identical driver fingerprint across the red and green
runs.

`SOUR:FUNC?` is verified against hardware, which is what the trip-axis
rule needs. Detection and latency evidence are in
[GW Instek GSM-20H10](docs/instruments/gwinstek-gsm20h10.md); the fix is
Wave 8a.

## The compliance chooses the range

**Deviations 52 and 53.** On the U2722A a compliance is settable only
between a tenth of the active range's full scale and full scale, which
makes the limit very nearly determine the range. The driver stops
treating them as two knobs: the range is chosen from the limit, a range
change that would strand a limit is declined, a compliance no range can
express is refused before the output goes on, and every limit written is
read back — the bench watched a 100 µA compliance silently become 12 mA
on a range move.

Two bands this instrument cannot express — below 100 nA, and between
10 mA and 12 mA — are in `bench/choosing-an-smu.md`, where somebody
picking an instrument finds them before the bench does. The per-range
windows are in
[Keysight U2722A](docs/instruments/keysight-u2722a.md).

**Unverified against hardware** at the time of writing.

## Reports that say what happened

Three gaps the 2026-08-21 round found in the reports rather than in a
driver.

**An error names the commands it could have come from.** The queue is
drained once per group of writes, so a `-222` could not be attributed.
The commands written since the last drain are now listed — a list rather
than a guess, because SCPI does not require the error queue to be
ordered against writes.

**The miniSMU is traceable.** A recording proxy sits in front of the
vendor client, so calls appear as `client.set_current_limit(...)` rather
than as an invented SCPI string.

**The dirty flag says what was dirty.** A flag that is sometimes
alarming and sometimes not, with no way to tell which, gets ignored —
and the time it is ignored is the time it was real.

## One trip-axis rule for the SCPI drivers

The compliance trip is always on the quantity you are *not* sourcing, so
the axis to query depends on the source function. The GSM-20H10 was
OR-ing both trips, which adds a failure rather than removing one: a
stale value on the unused axis reads as a clamp that is not happening.

The driver now reads `SOUR:FUNC?` and asks the complementary axis. The
B2901A's equivalent stays a separate implementation, because that one is
confirmed against hardware and this one is not. The general shape is
[fault 21](docs/faults/21-wrong-quantity.md).

## Time per reading now means the steady-state cost

Every instrument pays a large one-off on the first reading after
`output_on()` — between 1.3x and 14x the steady figure across this
bench — and the checkup was averaging it into the number it reports.

A warm-up reading is taken and discarded before timing, at both ends of
the aperture fit, and the first read is reported on its own line as the
cost it is: paid once per run, not predictable from the steady figure.
The sweep deadline adds it once rather than per point.

Not cosmetic: the figure is published as the **Per reading** column in
`bench/choosing-an-smu.md`, it sets the sweep deadline, and it is one of
two points `_aperture_cost()` fits a slope through. The published
figures were re-derived from the round's traces rather than left until
the next bench session.

## The compliance probe tells the truth about both edges

The checkup's compliance probe could not distinguish a working
compliance from an absent one. Two faults, opposite directions, one
cause — a threshold checked on one side. Recorded as
[fault 25](docs/faults/25-a-bound-checked-on-one-side.md).

- **It judged an output that was still ramping.** The settle loop now
  polls until two readings agree, and "above the limit and still
  climbing" is expressible, which it was not before.
- **It passed an output beyond its limit**, because a large negative
  reading cleared a floor. An output past its own compliance is now a
  failure, checked before the ramping branch.

`COMPLIANCE_FLOOR` and `COMPLIANCE_CEILING` are named and both edges
come from measured hardware. Three fakes never clamped, so the file
written to stop this probe being non-discriminating was itself
non-discriminating; all three hold their limit now.

Tier 2's `compliance_tripped()` no longer goes through `attempt()`,
where a driver returning `None` passed indistinguishably from one
returning an answer.

## The 2026-08-21 commissioning round, and a staleness rule that survives a merge

Every physical instrument re-checked at `7dc6264`, the first reports to
stamp the commit and firmware they describe. `NOT_SOURCED` is confirmed
against hardware from both directions. The round found no new driver
fault and several in the checkup tool.

- **`bench_code` replaces the commit-date comparison.** A commit date is
  rewritten by `git am`, by a rebase and by a squash-merge, so the same
  bytes answered differently depending on when they were merged.
  Staleness now compares a digest of the driver's contents plus its
  shared dependencies, and consults no git at all. Recorded as
  [fault 24](docs/faults/24-derived-from-a-rewritable-date.md).
- **`bench_result` replaces the inference that a date means a pass.**
  Stale means nobody has checked recently; failing means somebody has
  and it did not pass.

## Direct GPIB-HS: address picker candidates

Selecting **NI GPIB-HS** left the address combobox empty while a typed
`GPIB0::9::INSTR` connected and ran. The panel now offers
`GPIB0::1::INSTR` through `GPIB0::30::INSTR` with no implicit selection,
and discovery still never claims an instrument occupies a GPIB address.
Recorded as
[fault 22](docs/faults/22-direct-gpib-hs-empty-address-picker.md).

## Direct GPIB-HS: Windows/B2901A commissioned

On 2026-08-18 a genuine NI GPIB-USB-HS (`3923:709b`, revision `0x0101`)
bound to WinUSB drove a Keysight B2901A at GPIB address 9 through
`tools/smu_checkup.py --transport gpib-hs`. Tiers 1, 2 and 3 passed,
without NI-VISA or NI-488.2 installed.

Scope stays narrow: VISA remains the default, direct GPIB-HS is explicit
and optional, and no driver or experiment changed. It claims nothing
about SRQ, serial poll, secondary addressing or multi-controller
operation.

## Direct GPIB-HS: Windows needed an IFC pulse

A genuine adapter opened over WinUSB but returned `NO_BUS` for every
command, including a bare UNL. Sending NI USB `IBSIC` to pulse GPIB IFC
fixed it — a bench result, not an inferred workaround.

`NIUSBGPIBTransport` pulses IFC after every controller construction,
including a timeout-recovery reopen. A failed IFC closes the fresh
controller and fails the connection. Recorded as
[fault 27](docs/faults/27-direct-gpib-hs-missing-ifc.md).

## Optional direct NI GPIB-USB-HS transport

A non-default path for the occasional Windows bench that needs a genuine
NI GPIB-USB-HS without NI-VISA or NI-488.2.

`NIUSBGPIBTransport` wraps `ni-gpib-usb-hs==0.1.0` behind the existing
transport contract, as an optional `direct-gpib` extra imported only at
connect time. VISA stays the default and this must be selected
explicitly; there is no silent fallback. Discovery probes only the USB
adapter and never invents occupied GPIB addresses, and both paths
normalise a GPIB resource to one ownership key so two windows cannot
drive it through different stacks.

**Not commissioned on Windows** at the time of writing.
[Direct NI GPIB-USB-HS transport](docs/architecture/direct-gpib-usb-hs.md)
records the WinUSB prerequisite, the upstream scope limits, the
GPL-2.0-only dependency note and the bench questions owed.

## Documentation: the commissioning round as a procedure

No behaviour change. The round produced a way of working that was not
written down, and most of what it cost was learning it.
[A commissioning round](docs/workflow/commissioning-round.md) records
why every instrument is checked in one pass rather than repaired one at
a time, and the probe habits that ended a week of wrong mechanisms.

## The compliance readback, and the check that would have saved a week

D5 and D6. Nothing in this suite ever read a compliance back, which is
why the GSM-20H10's silent collapse from 105 µA to 1 nA on a single
ranging command took a week to find.

- **`read_current_limit()` / `read_voltage_limit()` on `BaseSMU`**,
  returning `None` where a driver cannot ask. Implemented for the
  GSM-20H10 and the U2722A.
- **`COMPLIANCE_READBACK_TRUSTED` is three-valued.** `None` means the
  driver answers and nobody has checked whether it tells the truth. A
  readback an instrument answers dishonestly is worse than none.
- **The checkup gains "compliance survives ranging"**, and deliberately
  sends the limit before the ranges — the order fault 15 exists to
  prevent. That is the point: asking it the safe way round lets the
  experiment's own limit paper over the damage. The correct order is
  restored immediately after, and the output is off throughout tier 2.
- **`compliance_readback` in the contract ledger**, so a driver gaining
  it fails the ledger for every other driver until each records where it
  stands.

## Commissioning tools: say which code and which firmware

Three gaps of the same shape, all found by the tools being wrong about
the GSM-20H10 in ways nobody could see.

- **`core/provenance.py`** — reports carry the commit they ran at,
  whether the tree was dirty, and the instrument's firmware from
  `*IDN?`, in both the JSON and the Markdown header from one call so the
  two cannot drift. Written from the real `*IDN?` replies rather than
  from the SCPI standard, because two of them do not follow it.
- **`tools/timing_scan.py` checks that its readings are readings.** It
  timed `measure()` without looking at the result, so a `(None, None)`
  was timed exactly like a measurement. It now counts blanks and refuses
  to fit when any turn up.
- **It reports noise, not just time.** A longer integration that is not
  quieter is reported plainly: the NPLC setting on that instrument is
  decorative.

## RangePlan: an axis that is not being sourced is not the same as AUTO

`RangePlan.for_sourcing()` put `AUTO` on the source axis of the quantity
a run is *not* sourcing. `AUTO` asks the instrument to choose a range;
the intent was "nothing is coming out of this axis". Drivers could not
tell the two apart — harmless on most of the bench and damaging on two,
in opposite directions.

- **`NOT_SOURCED`**, a sentinel distinct from `AUTO`.
  `BaseSMU._render_not_sourced` turns it back into `AUTO` by default, so
  instruments already commissioned keep their behaviour and only a
  driver checked at the bench overrides it. `renders_not_sourced` in the
  contract ledger records which — `False` means the default was verified
  harmless on that model, not that nobody looked.
- **`RangePlan.widest()`**: an axis carrying nothing no longer wins a
  shared knob.
- **GSM-20H10** sends nothing at all on that axis.

A U2722A driver override was written, passed its tests, and was then
found unreachable by mutation. Removed, with the reason left in its
place: a hook that looks load-bearing and never runs is worse than no
hook.

## GSM-20H10 commissioning: what the 2026-08-20 bench session found

- **`tools/smu_checkup.py` applied limits before ranges** — the order
  fault 15 exists to prevent — costing three failures and taking tier 3
  with them. No measurement was ever at risk: every experiment already
  ordered it correctly.
- **A source-autorange command silently resets the compliance.** One
  command, no error, from 105 µA to 1 nA. Written up as
  [fault 23](docs/faults/23-autorange-resets-compliance.md). Runs
  survive it only because fault 15's ordering puts the experiment's own
  compliance after the ranging block — accidental, not designed.
- **Three other things the instrument does**, all in its note: a
  measurement range can be refused and silently narrowed; `OUTP?`
  returns 0 with the output physically on; and setting the measurement
  range of the sourced quantity is refused by name.
- **First manual extracts in the repository.**
  `docs/reference/manuals/` now holds the GSM-20H10 factory-defaults
  table and four command entries.

## Fixed sourcing vs time: the last sample, and the clock ceiling

Windows CI found an eleven-sample run returning ten; Linux could not
reproduce it. The clock ceiling was pre-empting the sample due at
exactly the duration, because Windows' ~15.6 ms timer granularity puts a
10 ms final wait past the ceiling before that sample is taken.

**The ceiling now has a grace of one interval**, which is the stated
cost of not dropping the final sample. A run a whole interval behind the
agreed window is still stopped.

Two regression tests, deliberately not timing-dependent: one reproduces
the Windows shape on any platform by making a single reading slow; its
pair asserts the grace did not become an amnesty for a runaway run — and
that pair was later rewritten to bound instrument-side work rather than
wall clock, which is
[fault 37](docs/faults/37-a-test-that-measured-the-machine.md).

## Fixed sourcing vs time

The first experiment in this suite that is not a port. It holds one
source level and samples the other quantity against the clock —
leakage, bias stress, relaxation, self-heating — and it is the first
whose independent variable is time.

- **No driver changed.** Everything it needs was already on `BaseSMU`,
  checked before the design was agreed rather than discovered after.
- **Duration is authoritative and the loop is bounded by the clock**,
  not by its position on the nominal grid. The timer exists so nobody
  walks away from a live fixture, so a slow instrument delivers fewer
  samples in the same window rather than the same samples over a longer
  one.
- **`RunContext.expect()` cannot be used here**; an exact expected count
  would fail every honest run on a slow instrument. A conditional floor
  replaces it.
- **Two stop controls, because they are two operations.** "Finish and
  save" commits what was collected; "Stop and discard" is the house
  Stop, unchanged. Neither button talks to the instrument.
- **The time column is measured and the schedule aims at absolute
  deadlines**, avoiding
  [fault 9](docs/faults/09-reconstructed-x-axes.md) and
  [fault 5](docs/faults/05-slept-not-polled.md) in a new place.

26 new tests. 22 deliberate mutations; the first round left four
survivors — two real holes in the tests, and two mutations shaped so
they could not fail.

**Not commissioned** at the time of writing.

## Wave 7g

`uv.lock` regenerated. Wave 7e's `[build-system]` changed how uv
classifies the project itself and the lockfile was never rebuilt, so CI
failed at `uv sync --locked` with an error naming neither what had
changed nor why.

`tests/test_lockfile.py` holds `uv.lock` to `pyproject.toml` — project
name and version, dependency list, Python floor, and whether the project
is a buildable package. Deliberately offline: `uv lock --check` would be
complete but needs an index, and a suite that cannot pass without the
network fails on a bench machine for reasons unrelated to the code. It
cannot catch an upstream package changing its own requirements;
`--locked` in CI still covers that.

## Wave 7f

`lock_directory()` created what it returned — a function named for a
question with a side effect, so *asking* where the lock lives made
directories, including for anything that merely constructed an
`EventLog`. It is now a pure query; the writers create what they need.

Invisible on Linux, where the directories were real and writable. It
took a Windows path whose ACL refuses `mkdir` to turn a silent side
effect into a `PermissionError`.

`lock_directory()` now takes `platform`, `environ` and `home` so both
branches run on either operating system. **This is the more important
half.** The fault reached CI because the only test of the Windows branch
opened with `if sys.platform != "win32": skip`, so on the machine where
the code was written it never ran. A branch that can only be tested on
the platform you cannot run is a branch nobody tests.

Mutation testing then found a second hole in both writers: every test
handed them a `tmp_path` that already existed, so deleting the `mkdir`
broke nothing. That is the first-run path on every bench machine, and
for the event log it would have been silent.

## Wave 7e

Packaging.

- **`[build-system]` added**: the project can be built and installed.
  Before this, `import core` worked only when the working directory
  happened to be the checkout. Verified end to end into a clean 3.14
  environment.
- **Layout stays flat.** A `src/` layout stops source shadowing the
  installed copy, which matters for a library and much less for an
  application with one entry point — and an editable `src/` install
  would not have caught a missing data file anyway. Checking the built
  artifact does, and `tests/test_build_artifact.py` does that.
- **`tests/test_build_artifact.py`** enumerates non-Python files from
  the tree and requires each in a genuinely built wheel, so a new image
  is covered when it is added rather than when somebody remembers a
  rule.
- **The launcher body moved to `core/launcher.py`** and `pyproject.toml`
  declares a `smu-lab-suite` console script, so the application opens
  from any directory. The entry point names `core.launcher`, never
  `main`: a top-level `main` in site-packages collides with every other
  package's idea of that name.

The first build configuration carried `artifacts = ["**/assets/**"]`
with a comment asserting it was essential. It did nothing. Mutation
testing found it; the reasoning is in `docs/workflow/packaging.md`.

## Wave 7d

Operational event log.

Every run leaves a record of how it ended — completed, cancelled or
failed — as JSON Lines in per-machine state. Previously a cancelled
run's only trace was a console line that vanished with the window, so
"nothing was saved" and "somebody stopped it because the probe slipped"
were indistinguishable afterwards.

- **It records that a run happened, never what it measured.** Guarded by
  a test that puts a distinctive value in a run's readings and asserts
  it appears nowhere in the log, so a leak through a field added later
  goes red.
- One line per run, not per state transition: a run is the unit of
  investigation.
- JSON Lines rather than CSV, because the field list will grow. A new
  key is invisible to an old reader; a new CSV column shifts everything
  after it, which is the shape of the Wave 4 sentinel fault.
- Wired at `RunController._record`, the single choke point every
  terminal status passes through, so a future terminal path cannot skip
  logging. The controller takes a callable, not a path, so run control
  keeps no dependency on the filesystem.
- A log that cannot be written never fails a run.
- Stored beside the single-instance lock rather than beside the
  application: a frozen `.exe` under `Program Files` sits where ordinary
  users cannot write, and one on a shared drive would pool every bench's
  runs into one file.

Two silent defects found by the new tests: the parameter fingerprint
used `repr()`, so two identically configured runs produced different
digests from an object's memory address; and a line torn by a power cut
would have had the next run's event glued onto it, losing both.

## Wave 7c-ii

Only one copy of the application may run per machine. Two copies would
each open the same instruments and each believe it controlled the output
state.

The lock is held by the **operating system** — `msvcrt.locking` on
Windows, `fcntl.flock` elsewhere — rather than being a file whose
existence means "running". The OS releases it however the process ends,
so a crash cannot leave the bench locked out of its own software;
`tests/test_single_instance.py` proves that by killing a holder
outright.

The lock file lives in per-machine state, never beside the application:
advisory locks over SMB and NFS are unreliable, and a lock on a shared
drive would be shared between benches.

**Worth knowing at the bench:** a second copy is refused even when it
would have driven a different SMU.

## Wave 7c-i

`run_tests.py` passes `PYTHONDONTWRITEBYTECODE=1` to every pytest
subprocess. CPython validates a cached `.pyc` on the source's mtime and
size, so a same-length edit inside one mtime tick leaves stale bytecode
running — which silently invalidates mutation testing, the technique
most of this project's real defects were found by. Cost three mutation
rounds in Wave 7b before it was spotted.

`tests/test_bytecode_staleness.py` demonstrates the mechanism rather
than trusting it, pinning both mtimes with `os.utime`.

## Wave 7b-ii

Save semantics: immutable snapshot, made legible on disk.

- Every stored file declares `schema` and `app_version`, plus
  `save_kind: snapshot` and a `save_id` shared by every file one press
  of Save writes. Combining two snapshots is
  `drop_duplicates(subset="record_id")`.
- `core/version.py` is the single source of truth for the application
  version; `pyproject.toml` mirrors it and `tests/test_version.py` fails
  if they drift. Not read from packaging metadata, because
  `importlib.metadata` needs an installed distribution and neither a
  checkout nor the intended frozen `.exe` is one.
- The Save button reads **Save snapshot → CSV**, and the confirmation
  says the runs stay in the table.

Exporting only new runs was rejected, and the reasoning is in house
rule 3: the `#` header carries results derived from every run in the
store, so a new-runs-only file would state a sheet resistance computed
from readings it does not contain.

`tests/test_shared_controls.py` found the header row by position; it now
finds it by content, since four new header lines would have aimed it at
a `#` comment where each `in` check is trivially false.

## Wave 7b-i

Run identity, ahead of the save-semantics change that needs it.

The IV sweep bound each stored run to whatever the sample-name box said
when the *sweep finished*, read from the worker thread. Retyping the box
mid-run re-filed the remaining sweeps, and a periodic run could split
its cycles across two samples with nothing logged. It now captures a
frozen `SampleRef` at the Run press, as the other experiments
already did.

`Run` mints its own `record_id`, written as the first CSV column.
`run_id` identifies a lifecycle run and `record_id` a stored row — not
the same thing, because one periodic IV run commits several records
sharing a `run_id`, and de-duplicating on `run_id` would delete real
cycles.

## Wave 7a

Tooling guards, ahead of the persistence work. No production code.

- Every Markdown table must have a header, a separator and at least one
  body row, with square columns. `plan.md`'s status table had been a
  header and a bare `|` since the documentation rebuild, rendering as an
  empty grid rather than as damage.
- `plan.md`'s wave status is checked against `CHANGELOG.md`'s headings,
  so it cannot fall behind the work by omission.
- A GUI test whose dialog recorder has been stolen by another test file
  in the same process now fails, instead of passing its
  absence-of-dialog assertions against a recorder nothing writes to.

## Documentation rebuild

Five patches replacing four root documents that had grown to carry a
plan, a changelog and a reference manual at once — and had begun
disagreeing with the code and with themselves.

- `docs-skeleton-v1` — vault tree, frontmatter schema, generators, guards
- `docs-instruments-v1` — one note per driver, deviations rehomed
- `docs-experiments-v1` — one note per measurement, script archaeology
- `docs-architecture-v1` — house rules, faults, the `core/` map
- `docs-retire-v1` — bench pages, the review index, the old files deleted

What it corrected on the way through is listed in
`docs/reference/migration-status.md`. The mechanism that stops it
recurring: **a documentation claim a machine can check is not written by
a human.** Driver envelopes, commissioning status, deviation numbers and
the review index are all generated, and `tests/test_docs.py` fails if a
committed copy disagrees with a fresh build.

## Wave 6d-ii

Adopt `apply_ranges()` in the experiments and the checkup; delete `set_current_range` / `set_voltage_range`.

Review issues: fault 16.

## Wave 6d-i

Ranging contract: `RangePlan`, `apply_ranges()`, per-axis hooks on every driver. Capability only - nothing adopts it.

Review issues: fault 16.

## Wave 6e

Reconnect after transport failure — delivered with 6c.

Review issues: §33.

## Wave 6c

Sweep traces: hardware sweep setup and completion, arming vs stepping, error-queue drain, abort spelling.

Review issues: §33.

## Wave 6b

Per-driver command traces; dialect hygiene; cross-experiment enforcement of house rule 12.

Review issues: §33, C4.

## Wave 6a

IV run lifecycle + standby/sweep contract + sweep ownership.

Review issues: A7, A8, §19, §20.

## Wave 5c-ii

Per-sample summary file + the save-collision pre-flight.

Review issues: §16, §17.

## Wave 5c-i

In-memory Rs handoff: `UpstreamResult`, the provider seam, the CSV load path deleted.

Review issues: §16, §17.

## Wave 5b

Combined VdP + Hall window, tabbed shell.

Review issues: operator feedback.

## Wave 5a-ii

Rollout: Hall, same pattern.

Review issues: Milestone 3.

## Wave 5a-i

Rollout: Van der Pauw onto the run lifecycle + calculation layer.

Review issues: Milestone 3.

## Wave 4

Calculation integrity: `core/calculation.py`, provenance, method versions, golden files; 4PP pilot.

Review issues: B5–B8, §16–18, §27–28.

## Wave 3

Pilot integration: 4PP only.

Review issues: A4, A6, A8 in situ.

## Wave 2

Typed inputs & identity.

Review issues: B1, B3, B4, §14, §15, §24, §54.

## Wave 1

Run-control core + instrument ownership + connection health; `LabApp` constructor injection.

Review issues: A1, A2, A3, A5, A9, A10, C3.

## Wave 0b

miniSMU dependency, `driver_registry` → `drivers/registry.py`, orphaned VdP `temp_panel.py` deleted, MIT licence, rename, GitHub Actions.

Review issues: C1, D1, D3, D5, D7.

## Wave 0a

pytest conversion: 25 scripts → 166 tests, `check()` as a soft-assert fixture, `run_tests.py` process isolation.

Review issues: C6.
