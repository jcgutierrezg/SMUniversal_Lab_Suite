---
type: instrument
title: "Keithley 2611A"
driver_class: Keithley2611A
idn: "Keithley Instruments Inc., Model 2611A, 1314733, 2.2.2"
idn_confirmed: true
physical: true
maintenance: active

# --- bench facts: hand-written, and the schema requires them -------------
bench_ever: true
last_bench: 2026-11-09
bench_notes: "2026-11-09 fleet round at 0472d2481f13, the 15:48 run on serial 1314733 at GPIB 25: 75 pass, 2 warn, 0 fail, 5 skip - the same as 2026-09-16, and the first round since its sweeps are stepped from the PC (1.0.7): start_linear_sweep() now checks the software sweep. A second unit, serial 4003242 at GPIB 26, had its first checkup at 16:06 with the same result (13.1 ms a reading, +81 ms first read). Burst check 10 of 10 on bursts of up to 10 writes on both. Both warnings are the unmeasured source-voltage floor"
bench_code: "660b387e0dcc"
bench_result: pass
bench_result_note: null
bench_revalidated: null
reading_time: "13.6 ms at NPLC 0.001 (its declared minimum), +71 ms first read - 5x"
resolution: "not range-limited"
best_for: "matched V and I in one conversion; Hall measurements; up to 200 V"
connection: "GPIB (GPIB-USB adapter)"

# --- generated from code by tools/build_docs.py: do not hand-edit
driver: drivers/keithley_2611a.py
model_ids: "['MODEL 2611A', '2611A']"
max_voltage_v: 200
max_current_a: 1.5
voltage_ranges_n: 4
current_ranges_n: 9
power_envelope_n: 2
sweep_kind: software
nplc_min: 0.001
nplc_max: 25
high_z_off: true
ovp: false
ovp_trip: false
remote_sense_control: true
compliance_trip: true
fleet: smu
# --- end generated ---
---

# Keithley 2611A

One of two instruments here speaking **TSP** rather than SCPI. TSP is <!-- lint-ok -->
Lua: `smu.source.leveli = 1e-4` rather than `:SOUR:CURR:LEV 1e-4`. Same
concepts, incompatible syntax, which is the entire reason the driver
layer exists.

Ported from the `IV_Meas_2611A_*` scripts and the Ossila 4PP script.

## Identity and envelope

200 V, 1.5 A, nine current ranges. The 10 A range is pulse-mode only and
is correctly absent from `LIMITS`.

Its sweeps are **stepped from the PC**, through the software sweep
every instrument without one of its own inherits. Until 2026-10-15 it ran
them inside the instrument, with the TSP sweep factory filling
`nvbuffer1`; that was retired after a long sweep stopped the link - see
[Decisions and deviations](#decisions-and-deviations). Every run records
`sweep_kind` in its CSV, so sweeps taken either way stay
distinguishable.

## Reset defaults that had to be overridden

Four, and three of them arrived as slightly-wrong data rather than as
errors. All were found by writing the [Keithley 2635B](keithley-2635b.md) driver from the
sibling manual. **A new driver written carefully is the most reliable
audit of the existing ones this project has**, and that has now held
three times.

| Attribute | Resets to | Set to | Why it matters |
|---|---|---|---|
| `format.asciiprecision` | 6 | 16 | six significant figures on every reading this driver had ever taken |
| `source.offmode` | `OUTPUT_NORMAL` | stated explicitly | "off" is a driven 0 V source, not a disconnection |
| `source.offlimiti` | 1 mA | stated explicitly | the compliance available across a sample between runs |
| `localnode.linefreq` | auto-detected | **read, then written only if wrong** | writing it disables `autolinefreq` permanently, in nonvolatile memory |

The last row is the delicate one. The 2600A manual states that setting
`linefreq` explicitly sets `autolinefreq` false and keeps it that way. A
driver writing 50 Hz on every connect would silently disable automatic
detection on an instrument somebody had deliberately left detecting, and
nothing would ever turn it back on. So the driver reads first and writes
only on disagreement — worth confirming in a trace, because on a unit
already at 50 Hz the correct behaviour is a read and **no write**.

Source and measure autoranging are re-enabled on all four axes on every
reset. Fault 11 does not apply to ranging on this family: the
`measure.rangeY` page states that setting a range explicitly disables
autoranging for that function by itself, so no `AUTORANGE_OFF` first
step is needed. The B2901A needs the opposite treatment, and the driver
test asserts the absence of the SCPI habit so nobody copies it across.

## Decisions and deviations

**2026-10-15 — the hardware sweep is retired; sweeps are stepped from the
PC.** On 2026-10-14 an IV sweep of 100 points at 0.2 s ended in "The
instrument stopped answering", partway through
`print(smu.nvbuffer1.n)`; the same sweep at 0.1 s completed. The driver
started the sweep with `SweepVLinMeasureI(...)` and polled the buffer
count for progress, and every checkup since August shows what that poll
does on this instrument: it is not answered until the sweep command has
finished (the 5-point checkup sweep's first poll waited 2.1 s and
returned all 5). The poll waits at most 5 s, so any sweep that kept the
instrument busy longer than that stopped the link. Why the 0.1 s sweep
(10 s nominal) got through was never explained, and neither was the
430 ms each sweep point cost against 14 ms for a reading.

Rather than lengthen the poll to cover a mechanism nobody understood,
the driver now inherits `BaseSMU`'s software sweep, as the 2635B always
has. Two further reasons: while the poll waited, nothing else could
reach the instrument - Stop and output-off would have queued behind it
for the length of the sweep - and the software path is the one already
proven on the 2635B. What it gives up is the instrument's own point
spacing; at the 0.1-0.2 s delays used here, the PC's few milliseconds of
jitter is small beside the delay. The four sweep methods
(`start_linear_sweep`, `sweep_points_ready`, `read_sweep`,
`abort_sweep`) are gone from the driver, and
`test_a_long_sweep_is_stepped_from_the_pc` pins it against a fake that,
like the instrument, does not answer while a sweep factory runs.

**Deviation 39 — `measure.iv()` replaces `measure.v()` then
`measure.i()`.** The original driver said TSP had no matched-pair call.
It does. The bench checkup timed a reading at 1034 ms with NPLC 25 —
exactly two 0.5 s apertures — confirming the voltage was integrated over
the first half-second and the current over the *next* one. Beyond being
twice as slow, the V and I of a single "point" described two different
moments, which matters on a sample that drifts or self-heats and matters
most to Hall. `iv()` returns **current first**, the opposite order, so
the parse is reversed and pinned by test. Verified afterwards: `iv()`
costs exactly one aperture (15.6 ms at NPLC 0.001, 515.6 ms at NPLC 25,
slope 1.00), so the change halved reading time as well — 1034 ms to
516 ms at NPLC 25.

**A1 — replies were truncated to six significant figures.** The 2600A
manual lists `format.asciiprecision` as governing `print`, `printnumber`
*and* `printbuffer`, with a reset default of 6. Nothing in this codebase
had ever set it, so every reading this driver took came back at six
figures — through `measure()` and, because the hardware sweep it then
ran read back with `printbuffer`, through every sweep point too. It arrived as
slightly-wrong data, never as an error, and a *different* six-figure
problem in the same measurement — a test asserting against a display
string — kept it hidden.

**A2 — "output off" was a driven 0 V source.** `set_output_off_mode()`
existed and was correct, but nothing stated the mode or the limit at
reset, so the off-state was whatever reset had left.

The family shape differs here, and that is what vindicates keeping the
two TSP drivers as separate files: the 2600B adds an `offfunc` attribute
selecting between a 0 V and a 0 A off-state; **the 2600A has none** —
normal-off is always 0 V. A subclass would have sent the 2635B's third
attribute into a Lua interpreter with no such field.

**A4 — `compliance_tripped()` implemented.** `smu.source.compliance`,
read-only, a Lua boolean. The 2600A page describes it per source
function — the voltage limit reached when sourcing current, or the
current limit when sourcing voltage — and unlike the 2600B wording says
nothing about a power limit, so nothing is claimed about `limitp`.
Unparseable and failed replies return `None` rather than `False`,
because `False` means "everything was fine" and a wrong reassurance is
worse than an honest silence.

**A5 — the error queue is split on tabs.** `print()` separates arguments
with a tab and `errorqueue.next()` returns four of them, so splitting on
whitespace put severity and node on the end of the message and broke
multi-word messages across fields.

**Wave 6c removed two calls from `start_linear_sweep()`.** It was
setting the source function under a live output, and re-enabling source
autoranging — which silently discarded the source range the experiment
had just fixed through its `RangePlan`. Both removals are right by every
argument available: a sweep that autoranges its source crosses range
boundaries, and each crossing leaves a step where the two segments were
sourced with different gain and offset errors. A straight line fitted
across that step absorbs it as slope, and slope is resistance. No error,
an excellent R², and a wrong answer.

**Deviation 50 applies here by inheritance, not by fault.** The buffer
stride problem was the GSM's; this driver reads back a documented
element list. Recorded because the two TSP drivers share a `REPLY_ORDER`
table in the test suite and the 2611A's reversal is pinned in it twice.

## Bench findings

### 2026-09-14 - commissioning round: clean

The record this instrument's `last_bench` pointed at until 2026-09-16. Run at commit
`702023916de6`, fingerprint `bf52e9d13a02`: **72 pass, 2 warn, 0 fail,
5 skip**, first attempt.

| Measured | Value |
|---|---|
| Steady-state reading at NPLC 0.001 | 13.5 ms |
| First reading after the output comes up | 68.7 ms, 5x the steady state |
| Output gap across a source-function change | 33 ms de-energised |
| Open-circuit current at 0.1 V | 81 nA, at 0.1004 V |
| Hardware sweep | 5 points in 2.14 s |

**The readback trust is confirmed**: the three rows that warned on
2026-09-04 - source-voltage range, measure-current range, compliance
surviving ranging - all pass here against values the driver had set.

**430 ms per sweep point, again.** 2.14 s for 5 points against 2.15 s
on 2026-09-04, at a different commit and a different fingerprint, so
nothing in the waves since introduced it. The same instrument answers a
software reading in 13.5 ms under the same autorange and NPLC, which
places the cost inside the sweep path rather than in the reading. Still
unexplained.

**A reply that waited on a source-function change.** The error query
following `smu.source.func = smu.OUTPUT_DCAMPS` took 48.1, 49.6 and
47.2 ms across the run, against 5-13 ms for every other drain, and only
on the switch to current. `set_source_function()` is a single write with
no sleep in it, so the wait is the instrument's.

### 2026-09-11 — voltage floor, offsets, readback

`tools/bench_envelope.py` and `tools/bench_readback.py`, 100 µA / 1 V
into 9958 Ω, 1 PLC.

| Axis | Last level the sign followed | Zero offset |
|---|---|---|
| current, 100 µA range | 6.1 nA | −9 nA |
| voltage, 2 V range | 122 µV | +55 µV |

**Declared 2026-12-03:** the voltage axis refuses below ten counts of
the active source range, at 16384 counts per range - 1.2 mV on the 2 V
range.

**The current crossing moved with the offset.** On 2026-09-01 the
offset was about −18 nA and the crossing 12.2 nA; ten days later both
had halved. On this instrument the floor the walk finds is the offset,
not a converter step, and the offset is not fixed. Each leg of the
current walk also reads about 11 nA further from zero than the command,
at every level, which is why the walk ends on the separation bound
rather than on the signs.

**Readback: every subject verified.** Each of the four ranges was read
first, set to a different range from the front panel and named by the
query, then followed through two bus changes. Both compliance limits
refused a write ten times the maximum (`1101 Parameter too big`) and kept
reporting the value that survived. `RANGE_READBACK_TRUSTED` and
`COMPLIANCE_READBACK_TRUSTED` are set on that evidence.

### 2026-09-04 — fleet round: what this instrument measured

Descriptive measurements from the round of 2026-09-04, run at commit
`727022f`. **Not a commissioning record**, and deliberately not copied
into `last_bench` / `bench_code` / `bench_result`: the readback fix that
followed changed `smuniversal_lab_suite/drivers/base_smu.py`, which every driver's
fingerprint covers, so this round no longer describes the code that is
running. A fresh round was owed once the driver work landed.

| Measured | Value |
|---|---|
| Steady-state reading at NPLC 0.001 | 13.4 ms |
| First reading after the output comes up | 80.5 ms, 6× the steady state |
| Output gap across a source-function change | 30 ms de-energised |
| Open-circuit current at 0.1 V | 102 nA, at 0.1001 V |

**The reading time is not comparable with another instrument's.** Every
instrument in the round ran at its own declared minimum NPLC, and those
minima span 0.0004 to 1 — three orders of magnitude of integration
window. 13.4 ms at NPLC 0.001 is a very short aperture; a longer-NPLC
instrument's larger number is not a slower instrument.

The 102 nA open-circuit reading is the largest of the mains-powered
instruments by an order of magnitude, and it is a reading at 0.001 PLC
on an autoranged current axis rather than a leakage measurement. It is
recorded because it is what a run at this instrument's fastest setting
actually returns into an open circuit, and because anything below about
a microamp measured this way is offset, not signal.

#### Ranges are reported as 32-bit floats

`9.999999747378752e-05` comes back for the 1e-4 range: the value has
been through a `float32`, and it is *below* the number that was asked
for. A readback comparison that requires the reported range to carry
the requested value reads that as a range silently narrowed — which is
what this round's two reported failures were, on this instrument and
the 2635B. Both were the checkup being wrong about a working
instrument, and the tolerance is fixed in `7d86900`.

The durable fact is the family property, not the fix: **anything
reading a range back from a 26xx must not test it for exact equality**,
because the instrument's own float width will always land a few parts
in 10^8 short.

#### It reports the compliance flag, but not the limit value

`compliance_tripped()` returned True while the output was riding its
1 V limit, and did so correctly. What this driver cannot do is read the
compliance **limit** back, so `compliance survives ranging` skips. The
two are different gaps and the report now says which this is: a limit
that moved to a value nobody chose would be unseen here, but an output
sitting on its limit during a run would not. See
[fault 45](../faults/45-one-message-for-two-different-gaps.md).

### 2026-09-01 — noise/rate envelope and sub-count floor

100 uA into 9958 ohm, 2 V compliance, current range pinned to the bias.

| NPLC | per reading | rate | RSD |
|---|---|---|---|
| 0.001 | 6.8 ms | 148 Hz | 0.101% |
| 0.0076 | 12.9 ms | 78 Hz | 0.007% |
| 0.057 | 13.9 ms | 72 Hz | 0.001% |
| 0.44 | 13.5 ms | 74 Hz | 0.000% |
| 3.3 | 76.7 ms | 13 Hz | 0.000% |
| 25 | 513 ms | 1.9 Hz | 0.000% |

**Sub-count floor: 12.2 nA on the 100 uA range - the highest on this
bench, and it is a drift rather than quantisation.** A negative offset
grows as the level falls: at 98 nA the negative leg reads -127 nA, at
24 nA it reads -54 nA, at 12 nA it reads -42 nA. More than three times
the commanded value, with the sign still correct.

That is the dangerous shape. A number that quantises to zero is
obviously unusable; a number that is wrong by a factor and still points
the right way is not. **Below about 100 nA on this instrument the
magnitude should not be trusted.**

- **2026-08-21:** the checkup at `7dc6264` returned 59 pass, 2 skip, no
  failures. `print(smu.source.compliance)` returned `true` at 0.9997 V
  against a 1 V limit — a clamping check that passed because the output
  really was clamping, rails in 66 ms.

  `compliance survives ranging` skipped: this driver reports its trip
  state but not its compliance *level*. That is awkward on this
  instrument in particular, because `source.autorangei` **is** the
  compliance range here — the configuration fault 23 is about — so the
  one collapse worth watching for is the one that cannot be seen.

- **The hardware sweep is unexplained.** 2.145 s for 5 points — 430 ms
  each — against a 15.9 ms steady-state reading, which makes it slower
  per point than the 2401's *software* sweep. Recorded rather than
  guessed at; `choosing-an-smu.md` may be understating a 200-point sweep
  by a large factor. A timing scan with the measure range fixed would
  settle it.

Commissioned 2026-08-13; probed again 2026-08-14.

- **`format.asciiprecision` resets to 6** and governs `print()` and
  `printnumber()` **identically** — closing a decision that had been
  open on whether the two differed. The explicit raise to 16 is
  confirmed necessary.
- **A source-function change does not drop the output** on TSP, unlike
  the 2400 family. The sequence still takes the output down
  deliberately, so behaviour is identical across the fleet.
- **The first reading after any configuration change costs three
  apertures**, not one — measured twice, a day apart, both exactly
  1.000 s longer at NPLC 25. That is autozero measuring an internal
  reference and zero alongside the signal. Not an error; if anything
  that reading is the better one.
- **A reading is one integration**, confirmed by the slope of the
  NPLC-versus-time line.

## What this means for your data

**IV sweeps taken before 2026-10-15 ran on the instrument; later ones
are stepped from the PC.** The `sweep_kind` column says which. The
hardware sweeps that completed are sound - a poll was either answered
with the whole sweep in the buffer or it timed out and the run was
discarded, so the failure could not leave a partial sweep behind. Only
the point spacing differs: the instrument's clock then, the PC's now.

**Hall runs taken before 11 August 2026 recorded six significant figures
rather than sixteen.** The instrument was returning six; nothing was
wrong with the wiring or the sample.

For sheet resistance, IV sweeps and four-point probe this makes no
practical difference — six figures is about five parts per million. It
matters for Hall, because the Hall voltage is recovered by subtracting
two nearly-equal readings, so the precision of the *difference* is much
worse than that of either reading. At a raw reading near 1 V, six
figures means steps of about 10 µV, which can be larger than the Hall
voltage being measured. If you have Hall results from that period that
looked noisy or irreproducible, that may be why. Runs from 11 August
onward are unaffected.

**"Output off" does not disconnect the sample.** Off means the
instrument sources 0 V into it with 1 mA of compliance available. Tick
high-Z if the sample must actually be isolated — that opens the output
relay, which has a finite number of operations in it, so it is a setting
to opt into rather than leave on.

**The 200 V range needs the interlock line held high.** The output will
not turn on above ~20 V otherwise, and if a fixture lid opens the output
goes off and *stays* off until the line is set high again. No command
overrides this; it is a physical line on the Digital I/O port. The app
prints one line about it the first time you start a run here.

**On this bench the interlock is jumpered permanently.** The lid-open
cutout the manual assumes is therefore not in circuit, so 200 V at up to
100 mA can stay live on an open fixture. The manual also notes the
interlock line's reliability degrades after roughly 10,000 operations,
which a permanent jumper never exercises — so if the wire is ever
removed, do not assume the line still works without checking it.

**A slow first point is not a fault.** After any configuration change
the first reading takes three integration periods rather than one. On a
software sweep or a bias hold that shows up as one slow point at the
start.

**This is the best instrument here when V and I must describe the same
instant** — one matched conversion, which matters most for Hall.

## Open questions

- **No `limitp` is written on this model**, unlike the 2635B next door.
  The 2600A page describes `source.compliance` per source function and
  does not mention a power limit, so there is no ceiling of this
  driver's to confirm — recorded rather than assumed away, because this
  model and the 2635B are the same TSP family and the difference is not
  where anyone would look for it.
- **Is the off-state limit sufficient on a 2600A?** The off-state
  *function* and *limit* are written here now, but a cross-driver grep
  during the 2635B work found no driver setting an off-state function
  and only two setting the mode. Worth confirming against the 2600A
  reset table, which is not yet transcribed into
  [the manual extracts](../reference/manuals/index.md).
