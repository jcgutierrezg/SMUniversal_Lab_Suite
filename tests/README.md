# Test suite

## Running

```bash
uv sync
uv run python run_tests.py --all
```

The one install: the environment every bench machine has, and the one
CI installs. The tests about a package missing from a broken install
simulate the absence in a child process rather than depending on this
environment.

```bash
uv run python run_tests.py --all              # leaves 4 cores free
uv run python run_tests.py --all --jobs 4
uv run python run_tests.py --all --jobs 1     # the reference path
```

Every group is its own process, so several run at once. GUI groups are
capped at `GUI_WORKERS` however wide `--jobs` is, the non-GUI files are
dealt round-robin across the rest, and tests marked `timing` run alone
afterwards. `--jobs 1` is the reference, and CI passes it: a result
that differs between `--jobs 1` and `--jobs 12` is evidence about the
parallelism, not the code. The measurements behind the split are in
`run_tests.py`'s docstring.

## The rule about plain `pytest`, stated once

This is the only place it is written down, and everything else links here.

**The suite runs through `run_tests.py`.** A change is not green until
`uv run python run_tests.py --all` is green. `--all` matters: the
default deselects `slow`, so a green run without it has not exercised
everything.

**Plain `pytest` on a single file is fine while you are working on that
file**, and it is the fast loop everybody uses:

```bash
uv run pytest tests/test_iv_math.py
```

What it is not is evidence. Collecting the whole suite in one process
breaks it in two ways the runner exists to isolate:

- **Loudly, on Windows.** Many files build real Tk windows, and past
  roughly the tenth root in one process the shared Tcl runtime fails
  with errors unrelated to the test that hits them
  (`invalid command name "tcl_findLibrary"`, or `couldn't read file
  "...spinbox.tcl"` about a file that exists). The runner gives each
  GUI file its own process; its docstring has the detail.
- **Silently, everywhere.** GUI files patch `messagebox` at import time,
  so in one process the last file imported wins and every earlier
  file's dialog recorder stays empty. Refusal tests then error, and
  assertions that *no* dialog was shown pass whatever the code does. Do
  not silence those errors by relaxing assertions; they are the canary.
  Measured in [the test suite audit](../docs/reference/test-suite-audit.md#the-second-reason-run_testspy-is-load-bearing).

So a green one-process `pytest` run says nothing about the suite. Never
report a change as green on the strength of one.

On Linux without a display, prefix the same runner with `xvfb-run -a`. On
Windows it runs directly. CI uses this process-isolated path on both systems.

The windows a test builds are fully transparent and placed off the
desktop by `tests/conftest.py`, so a run does not cover what you are
doing. They are still real, mapped windows. Set
`SMU_TEST_SHOW_WINDOWS=1` to watch a test drive its window.

### A group that stops making progress

Each group is announced before it starts and killed if it exceeds a
budget; `SMU_GROUP_TIMEOUT_S` overrides the budget in seconds. A run
names every group that hung rather than stopping at the first.
Announcing first matters because output to a pipe is block-buffered: a
runner that printed only on completion once left a hung CI job with an
empty log, which could not say which group hung.

Reaching the budget is a finding, not an obstacle. Raise it for a
machine slower than any seen so far; do not raise it for a group that
has started taking longer than it used to.

## Markers

| Marker | Meaning |
|---|---|
| `slow` | More than ~5 s. Excluded by default. `test_checkup` alone is ~58 s because its fault scenarios include deliberate stalls. |
| `gui` | Builds a real Tk window. |
| `hardware` | Needs a physical instrument. Never run in CI. Nothing carries this yet; it exists for the hardware-in-the-loop protocol. |
| `timing` | Asserts an *upper* bound on elapsed wall-clock time. Held out of a parallel run and run alone afterwards. Lower bounds do not need it: contention only makes them more true. |

## A new test has to prove it can fail

A first-time green assertion is not enough. For every new guarantee, mutate the
production code so that guarantee is false, run `uv run python run_tests.py --all`,
and require a red result. Revert that one mutation before trying the next. This
is part of adding the test, not a later audit step: several past mutation rounds
found holes in the test rather than in the code.

Where the guard is a golden file or byte-for-byte equality check, regenerate the
golden under the mutation before running the suite. Otherwise the stale fixture
can be the thing that fails and falsely make an unrelated test look
discriminating.

**Every check has a control.** "The output was actually turned on",
"the instrument was actually configured", "the queue reports a known-bad
header". Without one, a test that examined nothing passes - which has
happened here with a count that reset already satisfied, with state the
fake's own reset had set, and with an empty results table that a
cancelled run and an abandoned sweep both produce.

**Ordering is tested by running the thing.** Every call can be
individually correct and the sequence still put a compliance after the
output came on, so experiments are driven through a recording proxy and
the resulting command order inspected.

The suite must also leave the checkout exactly as it found it. Capture
`git status --porcelain` immediately before and after the full runner and compare
the outputs. A test that writes a generated file owns its cleanup/restoration,
including on failure.

**Timing is not evidence.** Wait on facts and events and drain queues
explicitly; never add a sleep whose only job is to hope the worker has
reached the expected state. The same goes for an upper bound: count the
work rather than the seconds, or make the bound a generous liveness
deadline. A looser bound keeps the defect and makes it rarer. See
[fault 37](../docs/faults/37-a-test-that-measured-the-machine.md).

### Mutating outside the runner

`run_tests.py` passes `PYTHONDONTWRITEBYTECODE=1` to every pytest
subprocess, because CPython validates a cached `.pyc` on the source's
mtime and size: a same-length edit inside one mtime tick leaves stale
bytecode running, so a mutation can persist after it is reverted, or be
masked. **A bare `python -c`, a hand-run script or an editor's test
runner still caches**, so clear `__pycache__` when mutating outside
`run_tests.py`. `tests/test_bytecode_staleness.py` demonstrates the
mechanism.

## Driving a run from a test

Two shapes, and the difference matters when a test fails.

`vdp_harness.run_vdp()` and `test_4pp.py`'s `run_sync()` call `_do_run()`
directly on the main thread. That is right for physics, geometry rules,
saving and grouping, and it means those files say **nothing** about
threading, cancellation or ownership - the worker path is never entered.

`test_vdp_lifecycle.py`, `test_4pp_lifecycle.py` and
`test_hall_lifecycle.py` press Run through `run_pressed()`, so the
measurement runs on a background thread exactly as it does at the bench,
and then press Stop at a precisely known instant. Keep the split:
merging would make the fast physics tests pay the threading tests'
runtime and hide which of the two a failure belongs to.
`test_4pp_lifecycle.py` is the slowest GUI file (~95 s), because every
row of its matrix builds a Tk root and waits for a real threaded run to
unwind.

Both shapes run on the DummySMU, which declares no floor, no range ladder
and no dialect - so neither says anything about a real driver.
`test_experiments_on_every_driver.py` does: every daily-use run (IV sweeps
through zero in both modes, a 4PP list and triangle, one VdP and one Hall
position, a fixed-source trace) through `app.guard_run`, on every
registered driver over its own fake transport. It asserts that each run
completes, records a row and raises no dialog. A run that does not
complete by design is listed in its `EXPECTED`, with the reason, and
fails if it starts completing.

### Choosing the instant, not timing it

`stage_blocking_smu.py` is a `DummySMU` that blocks at a named stage and
waits on an event. The test waits for `reached` - a fact - acts while the
run is parked, then releases. Sleeping and hoping is a coin toss on a
loaded CI runner and on Windows's 15.6 ms clock.

The stages are named after what the worker is doing, not which driver
method is called. Their call indices differ per experiment - 4PP's
polarity flip is the third `set_current_level`, Van der Pauw's the
second - but a stage fires only when a test arms it.

Two things worth not rediscovering:

* **A driver call already entered cannot be interrupted.** The guarantee
  "nothing energising issued after Stop" is about the checkpoint after
  the call, not the call itself.
* **Drain the UI queue before asserting.** Work handed back with
  `app.ui()` is pumped by a timer the main thread owns, so the controller
  reaches IDLE before the row is in the table. `wait_idle()` drains it;
  asserting the instant idle goes true fails about one run in three.

## Shared state: assert through the widget, not around it

`test_combined_window.py` guards the window where two experiments share
one sample name, thickness, counter and temperature stage. Every failure
it covers is silent: one tab reads a number belonging to the other and
nothing raises.

Checking that both experiments and the app hold the same variable object
is not enough. A private `tk.StringVar` assigned over
`exp.app.sample_name_var` leaves every reader agreeing while the box the
operator types into does nothing. So the tests drive the `Entry` the way
a finger does, and `core.gui.session_strip.bound_variable()` checks the
wiring directly, for every session widget in every window shape.

## Property-based tests

`hypothesis` is used in `test_validation.py` and lightly in
`test_identity.py`, only where an invariant is stronger than a table of
examples - for instance, for any text, `whole_number` either raises or
returns exactly the number that was typed. The dependency is there for
the shrinking: a failure is reduced to `'0.5'` with a seed to reproduce
it. Keep the tables too; they document what the validators promise.

## Two styles of test

The suite began as standalone scripts and was converted to pytest
mechanically, so two styles coexist:

1. **Section tests** call `check(name, condition, detail)`, a fixture in
   `conftest.py` implementing *soft assertions*: a failing check is
   recorded rather than raising, so one run reports every broken check
   in that test. The test fails at teardown with the full list.
2. **Collector tests** keep functions renamed `_collect_*` that return a
   list of failures; a `test_*` wrapper asserts the list is empty.

## Which file answers which question

These overlap in subject and not in method, so a fault shows up in
exactly one of them.

| File | Question it answers |
|---|---|
| `test_sweep_ownership.py` | Can two software sweeps write into one buffer? |
| `test_iv_lifecycle.py` | Does Stop discard, and is anything configured while the sample is live? |
| `test_house_rule_12.py` | The same question for Van der Pauw, Hall and 4PP - by running them, not by reading them |
| `test_range_before_limit.py` | Are ranges widened before compliances are set? |
| `test_dialect_hygiene.py` | Does any driver speak another driver's dialect? |
| `test_transition_traces.py` | Exact output-transition spellings, and whether a driver defers configuration past an output-on |
| `test_range_plan.py` | The ranging contract: every axis stated, and the one axis no plan may set |
| `test_sweep_traces.py` | Arming versus stepping; abort spelling; error-queue drain |
| `test_reconnect.py` | What the application does when the connection breaks |
| `test_4pp.py` | 4PP correction-table edges, geometry rules, plot filtering, copy-to-calculation precision |
| `test_4pp_lifecycle.py` | 4PP cancellation, ownership and threading |
| `test_quick_connect.py` | Is the bench table consistent, which transport and address does Quick Connect choose, and is a different instrument refused before its reset? |
| `test_quick_connect_panel.py` | The Quick Connect row and the Manual switch in a real window: nothing scanned until needed, the table's address opened |

## Known limitations

**Some files are order-dependent.** The original scripts shared a Tk app
or fake-driver class between sections, and that sharing is kept with
`global` declarations; pytest runs a file's tests in definition order.
In these files a single test cannot be run alone, and `pytest-xdist`
would break them: `test_4pp`, `test_checkup`, `test_checkup_all_drivers`,
`test_gsm20h10`, `test_minismu`, `test_timing_scan`, `test_u2722a`,
`test_visa_backends`. Convert a file's shared setup to fixtures when its
experiment is next touched.

**The Windows `TclError` is unresolved.** `_retry_tk_construction` in
`conftest.py` retries a failed `tk.Tk()` and logs whether the retry
helped. Do not remove it for being quiet; if the fault returns, that log
line is the first thing to read. What has been ruled out is in
[delivering work](../docs/workflow/delivering-work.md#the-windows-tclerror).

## The golden files

`tests/golden/*.json` hold a known set of inputs and the outputs each
calculation produced when its current version was declared in
`core.calculation.METHODS`. `tests/golden_cases.py` holds the inputs and
the function behind each method; `tools/make_goldens.py` writes the
files. They are split so that no single edit can move both an input and
the value it is supposed to produce.

When one goes red, **a formula now returns a different number for an
input it already accepted**. Two legitimate responses:

* it was an accident - revert; the guard did its job;
* it was intended - bump the version in `core.calculation.METHODS`, run
  `uv run python tools/make_goldens.py`, and commit the moved numbers in
  the same change as the formula, so the diff shows what the revised
  correction actually did.

Regenerating the files to clear a red run without reading what moved
turns the guard into a rubber stamp. If the numbers moved and you cannot
say why, that is the finding.

These are not the notebook-parity tests. `test_hall_math.py` and
`test_iv_math.py` ask "is this the right formula"; the golden files ask
"is this still the formula that produced the numbers on disk".

Comparison is exact everywhere the arithmetic is pure `math`. The 4PP
chain runs through SciPy's `CubicSpline` and `griddata` and gets a
`1e-12` relative tolerance, far tighter than the physics supports and
loose enough that a SciPy point release does not turn a CI job red.

## The suite does not look for instruments

`_no_instrument_discovery` in `conftest.py` is autouse: it stubs
`list_available()` and `scan_summary()` on every registered transport,
for every test that does not carry the `instrument_discovery` marker.
`build_connection_panel()` populates the address dropdown as soon as it
is built, and pyvisa-py's TCPIP discovery **scans the network**, so
without the stub every GUI test asked the lab's network (or GitHub's)
what was plugged in. Do not install `psutil` or `zeroconf` to silence
pyvisa-py's warnings about them: that makes the scan wider.

`test_no_network_in_tests.py` asserts the stub is in force.
`test_visa_backends.py` opts out with the marker, because it *is* the
test of `list_available()`, and substitutes its own fake pyvisa. Nothing
here stops the application or `tools/smu_checkup.py` scanning.

## A guard that counts imported GUI modules will fail this runner

`pytest -m "not gui"` **imports every module it collects before
deselecting any of them.** So a guard phrased as "fail if more than one
GUI module is imported into this process" fails the runner's own non-GUI
pass. `_dialog_recorder_belongs_to_this_file` in `conftest.py` checks
ownership by identity at the moment a GUI test runs instead.
Collection-time imports are not evidence of what a test touches.
