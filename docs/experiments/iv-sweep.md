---
type: experiment
title: "IV sweep"
module: experiments/iv_sweep
origin: "IV_Meas_2611A_-_Basic.py, -_Development.py, -_Long_bias.py"
---

# IV sweep

A voltage or current sweep with an optional straight-line fit, and an
optional periodic mode that repeats the sweep with a bias held between
repetitions.

## Three scripts merged into one

`Basic`, `Development` (identical to a file also called `Improved`) and
`Long_bias` were additive versions of one another, so they became one
experiment with optional panels rather than three subclasses.

The only genuine difference was `alreadyOn`. With `alreadyOn=False`,
`Long_bias`'s `voltage_sweep` is **instrument-identical** to
`Development`'s — the guards wrap only the output ON and OFF writes. It
is a safe superset, so one boolean (`hold_output`) carries the whole
difference.

Two unrelated changes had crept in at the `Basic → Development` step,
and those were the interesting ones: the linear fit had been commented
out in `Long_bias` (it appended `0.0, 0.0, 0.0` instead), and the settle
wait had been rounded to whole seconds. Deviations 7 and 3.

**The bias-mode lock was dropped.** The original refused to change bias
mode without closing the program, which existed only because the
compliance dropdown was *constructed* by the lock handler. It is built
once now and repopulated on mode change, so there is nothing to protect
against. Mode changes are refused while measuring, which is the real
constraint.

## Deviations from the originals

**Deviation 3 — sweep completion is polled, not timed.** The originals
slept `round(points × delay × 1.30)` seconds. `round()` puts the wait on
a whole-second grid, so a 10-point 0.1 s sweep waited 1 s rather than
1.3 s — and `waitcomplete()` was sent with `write()` and never read
back, so it never blocked the host at all. **That sleep was the only
thing between firing the sweep and reading the buffer**, so a short
sweep could read a partly-filled buffer and silently return fewer points
than requested. Now polls until the requested count arrives.

**Deviation 4 — the x-axis is read back, not reconstructed.** The
originals rebuilt it with `np.arange(start, stop, step)`, assuming the
SMU hit every requested level exactly. The instrument is now asked what
it actually sourced, with the old reconstruction as a *logged* fallback.

This is the deviation with the widest reach. Reconstructing an x-axis
means the saved file describes the sweep that was *requested*, and every
instrument-side reason the real levels differ — the 2401's rounding, the
U2722A's range clipping, a compliance clamp — becomes invisible in the
one place you would look for it.

**Deviation 5 — single-point "sweeps" are refused.** The `Vo == Vf`
branch is dropped; one version of it crashed on a float/string
concatenation the moment anyone reached it.

**Deviation 6 — sensing is explicit and defaults to 4-wire.** The
original set `SENSE_REMOTE` inside the periodic path and nowhere else,
so a *single* sweep inherited whatever the instrument was last left in —
4-wire after a periodic run, 2-wire after a reset. **Same sample,
different reading, nothing on screen to say so.**

**Deviation 7 — the linear fit is a toggle.** One original had it
commented out because not every sample is ohmic: a diode returns a
straight-line resistance that is meaningless but looks like a result
once it is in the CSV. Per-sample now, rather than
commented-out-permanently.

**The 2 s before a sweep is held at the start value, and is the
operator's.** The originals slept a flat 2 s before firing each sweep,
meaning to let the source settle at the start level - but nothing had
sourced the start level, so the wait was spent wherever the output
happened to be: the last sweep's stop, a bias, or a reset level. Since
1.0.1 the start value is set before the output comes on and held for
the **Start delay** box, 2 s by default, before the sweep fires; the
first point then waits its Delay on top. The same hold now precedes
every sweep in the suite - Van der Pauw, Hall and 4PP had none - and
each run saves it as `start_delay_s`.

## The run lifecycle, and what Stop does

Wave 6a moved this experiment onto the same run lifecycle as the other
three, and added the standby/sweep contract. Two things worth knowing:

**Stop discards all data on a periodic run**, for consistency with the
other experiments. A partial periodic run is not a shorter periodic run
— the repetitions are the measurement.

**A source-function change requiring the output to be interrupted is
allowed, with a warning dialog**, and the measured gap is recorded as
`bias_gap_s`. The gap is a real fact about what happened to the sample,
so it is written down rather than assumed to be negligible.

## Which instrument sweeps, and how

Some of the instruments sweep on their own timebase and the rest are
stepped from the host - the [instruments page](../instruments/index.md)
says which - and every run records `sweep_kind` for exactly
that reason. A hardware sweep and a software one are not equivalent
measurements: one has spacing set by the instrument's clock, the other
by host and bus latency. See [sweeps](../architecture/index.md).

The miniSMU is the first instrument where two datasets from the *same
box* can honestly disagree, because its onboard sweep is voltage-only
and a current sweep falls back to software on the same connection.

## The per-run instrument settings

Four settings sit alongside the sweep parameters, and **all of them are
applied on every run rather than once at connect.** That is the whole point:
applied at connect, the instrument keeps whatever the last experiment left it
in, and the same sample reads differently depending on history. That is
[inherited state](../faults/06-inherited-state.md), and Deviation 6 above is
one instance of it that reached real data.

- **Sensing** — an explicit checkbox, applied on every sweep and recorded
  with the data. Defaults to 4-wire, matching how the rigs are wired.
- **Integration time (NPLC)** — how many mains cycles the ADC averages per
  reading. At 1 NPLC the mains hum on the leads completes a whole number of
  cycles inside the window and averages to zero, which is why 1 is the
  default rather than merely a middling value. Shutter speed on a camera:
  longer exposure, less grain, but nothing that moves stays sharp. Shared
  with Van der Pauw and Hall.
- **High-Z output off** — whether "output off" opens the output relay and
  disconnects the sample, or just sources 0 V into it. A light switch versus
  pulling the plug out of the wall. Defaults **off**, because the relay has a
  finite number of operations in it and a periodic run can cycle the output
  hundreds of times.
- **Overvoltage protection** — a hard ceiling on the source, separate from
  compliance. The case it earns its place for is a 4-wire sense lead falling
  off mid-run: the instrument reads 0 V at the sample, decides it is
  undershooting, and winds the output up to compensate.

Each is offered only where the connected driver *declares* it, and greys out
to `n/a` on the rest — the declaration is what the panel reads, which is why
a capability implemented but not declared stays invisible forever. All of
them land in the CSV.

## Choosing the Delay: the settling check

**A sample and its leads take time to follow each step.** To first order
they are a resistance with a capacitance across it - the cables, the
switch box and the instrument's input, plus what the contacts and the
film add - so after a step the reading approaches its new value as
exp(-t / tau), with tau = R x C. Picofarads of cable on a gigaohm of
sample make tau tenths of a second. A Delay shorter than several tau
reads each point on its way rather than where it ends, and a current
ramp into a capacitance gives a voltage that grows with the square of
the current: the parabolic curves high-resistance samples give at a
short Delay, which straighten as the Delay grows.

**Settling...**, beside the Delay box, measures tau for the sample in
front of it. On demand, not before every run: tau belongs to the sample
and its wiring, so it is measured when a sample goes on and again when
something changes. The check:

1. configures the instrument exactly as **Run** would - mode,
   compliance, ranges, sense, NPLC - and brings the output on at zero
   for a second;
2. steps to whichever end of the sweep is further from zero, the
   step the Start delay has to settle and the largest signal;
3. reads as fast as the instrument allows, timing each reading from the
   step to its start - the way a sweep's Delay is timed - and draws the
   readings live in a window of their own;
4. stops once the readings have settled with a tail half as long again
   behind them (at least 3 s of reading, at most 5 minutes), and turns
   the output off.

A single exponential is fitted with its settled value left free, and the
window gives tau and **the Delay that reads each point within 0.1 %** of
where it settles - ln(1000) tau, about 7 tau, or the time the readings
themselves took to stay within the band if that was longer, rounded up
to two figures. Each point of a sweep steps by less than the reading it
lands on, so a Delay that settles one step to 0.1 % of itself settles
every point but the first to better than 0.1 % of its reading.

**Use ... as Delay** puts that wait in the Delay box. It also raises the
Start delay to it if the Start delay is shorter, and never lowers it:
the Start delay covers the instrument's own output-on as well, which the
check does not time.

The window says when the answer is not a plain one:

- **did not settle** - still moving at the end. A reading that keeps
  creeping in a straight line rather than levelling off is heating,
  mobile ions or traps, not capacitance, and a longer Delay will not
  straighten that curve; no Delay is suggested. One that was still
  curving is given the fitted curve's time, flagged;
- **noise-limited** - the scatter between readings is wider than 0.1 %
  of the reading, so the end of the curve is hidden and the time is the
  fit's. Raising NPLC narrows it;
- **settled before the first reading** - the sample follows faster than
  the instrument reads; settling does not limit the Delay, and the time
  of the first reading is given as an upper bound;
- the reading reaching **the compliance limit** ends the check with no
  result: a clamped reading has no settling to time.

**Stop** ends a check early and analyses what was read, which on a
sample whose tau is tens of seconds is still worth having; it is flagged
*stopped early*. Nothing from a check goes in the results table.

**Runs record it.** Every run carries `settling_tau_s`,
`settling_delay_s`, `settling_target` (0.001) and `settling_note`, from
the last check of the same sample, and empty when there was none - so a
file says what its Delay was chosen from.

The arithmetic is `core/settling.py`; the check is
`experiments/settling_check.py`, shared with Van der Pauw and Hall.

**A curved sweep is flagged.** With Linear fit ticked, a parabola is
fitted beside each sweep's line (`core/curvature.py`). A sweep whose bow
- the largest gap between the two, as a fraction of the line's span - is
2 % or more, with the square term at least five standard errors from
zero so that noise alone never trips it, is warned about once the run
is in the table, and kept. A Delay too short for the sample is one cause
and **Settling...** the remedy; contacts that are not ohmic, and
heating, are the others, and the check cannot tell them apart. Only an
even bend is measured: an S-shaped curve is not. Runs record
`fit_curvature` and `curvature_suspected`, both empty with the fit
unticked, when the sample is not expected to be ohmic.

A steady sweep through a sample that simply lags its source - one R and
one C - is mostly *shifted* rather than bent: each point falls short of
its level by about the same amount, which moves the intercept and leaves
the slope. What bends it is the start, the step from zero to Start still
settling when the first points are read. A Delay of several tau settles
both, so a sweep still curved at the Delay **Settling...** suggests
points away from settling: at the contacts, at heating, or at a sample
whose relaxation is slower than one exponential.

## Working with the results

Each sweep is one row in the results table and one dataset in the plot. Tick
rows and press **Copy ticked → Plot** to overlay them; the newest sweep is
always drawn beside the ticked ones, so a sweep that has just finished never
waits behind them. That is the same button the other experiments label
**Copy ticked → Calc**: a sweep's fit is per-sweep, so there is no cross-run
calculation to copy into, and the plot is where ticked runs go instead.

**A sweep is drawn as it is taken**, its legend entry marked *(running)*,
from the points the software sweep has stepped so far. A sweep that bends -
the sign of a Delay too short for a high-resistance sample - or runs into
compliance shows it within a few points, and Stop is there before the end.
With repeats, each finished sweep stays on the plot while the next is taken.
The fit line is drawn when the run commits. A hardware sweep (the miniSMU
sourcing voltage) keeps its points in the instrument until it ends, so it is
drawn then, as before.

## What this means for your data

**Old sweeps may contain fewer points than they claim, or the wrong
x-axis.** The originals waited a rounded number of seconds and then read
the buffer regardless, and rebuilt the x-axis from the requested levels
rather than asking what was sourced. A short sweep could return a
partly-filled buffer with no error; a clamped or rounded source level
never showed up at all. Both are fixed, and neither is recoverable from
an old file.

**Check the sensing column on old single sweeps.** The original only set
4-wire inside the periodic path, so a single sweep used whatever the
instrument was last left in. The same sample measured before and after a
periodic run could differ, with nothing recorded to say why.

**The linear fit is optional, and should stay off for anything
non-ohmic.** A diode will happily return a slope with a convincing R².
That number is not a resistance.

**Stop discards a periodic run entirely.** If you need what has been
collected so far, let the current repetition finish rather than
stopping.

## Open questions

- **The dual-SMU variant was deliberately not ported** — see
  [Keithley 2401](../instruments/keithley-2401.md) for what the script actually did and the one
  question that decides whether it is one experiment or two.
