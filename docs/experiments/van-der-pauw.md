---
type: experiment
title: "Van der Pauw"
module: experiments/vanderpauw
origin: "VdP_v*.ipynb"
supplies: sheet_resistance
---

# Van der Pauw

Sheet resistance of an arbitrarily-shaped thin film from eight
four-terminal readings. Ported from a Jupyter notebook that existed in
several versions.

## What it measures, and why two positions

Van der Pauw's theorem needs two resistances — one "horizontal", one
"vertical" — measured on a sample with four peripheral contacts. The
notebook measured each in both contact orderings, four positions in all,
and averaged the pairs. The switch box offers two, **A** and **B**: the
other two orderings are A and B with current and voltage contacts
swapped, which reciprocity makes equal, so a second measurement of each
added nothing but time. The calculation still takes the mean of each
pair, with A standing for both horizontal readings and B for both
vertical ones - the arithmetic, the method version and its golden file
are unchanged.

Each position is measured in both current polarities, which is what
cancels the thermoelectric offsets.

The offsets are not a rounding detail. A junction between two dissimilar
metals on a stage that is being heated produces a DC voltage that has
nothing to do with the sample, and it is often comparable to the signal.
Reversing the current reverses the sample's contribution and leaves the
offset alone, so the difference isolates one and the average isolates
the other.

## The solver

`solve_vdp_sheet_resistance(Rh, Rv)` solves the transcendental Van der
Pauw equation numerically — there is no closed form except when
`Rh == Rv`. Guarded by `tests/golden/vdp_sheet_resistance.json`, so a
change to the solver that alters an answer has to be a deliberate act
with a regenerated golden file.

## Operating it

**A run is a current sweep through zero**, Start to Stop in Points
steps with a host-side settle at each, like the IV sweep's, and shared
with Hall in `FourContactExperiment._sweep()`. It used to source one
level, read it Points times, and do the same at the opposite polarity.
The sweep's negative and positive halves are those two blocks now:
R(pos) and R(neg) come from them and average into R(ave), exactly as
the blocks did, so nothing downstream of the run changed. Each half is
sum-V over sum-I rather than the mean of each reading's V/I. With every
reading at one current the two are the same number, which is why the
old results are unchanged; across a sweep, V/I near zero current is an
offset over almost nothing and would swamp the mean. The default is
-1 µA to +1 µA in 80 points, 0.1 s each. Before the first point the
first current is held for the Start delay, 2 s by default, so the step
from zero to the start of the sweep has settled before anything is read;
the first point then waits its Delay on top. Both boxes are in seconds,
like every delay in the suite. Delay was milliseconds until 1.0.1, and
replaced a box it could not read - zero included - with 50 ms; it is
refused now, like every other box on the form.

**Start and Stop are typed**, the way an IV sweep's are: `-1u`, `-1 µA`,
`-1e-6`. Text that cannot be read, and a sweep that does not cross zero,
are refused at Run, never replaced with a default; the limit gate
refuses a level the connected instrument cannot reach. At least two
points - one at each end, the old single reading per polarity - which is
the form the Keysight U2722A can take: on its widest range it refuses
anything below 73 µA, so a sweep through zero cannot run there.

**Thickness takes a unit**, on the session strip it shares with Hall:
`100 nm`, `1.5 µm`, `2 mm`. A bare number is nanometres. The
calculation header records it in nanometres with the SI value beside it,
`180 nm (1.8e-07 m)`, however it was typed, and runs carry a
`thickness_nm` column. Retyping the same length another way (`0.18 µm`
for `180`) does not make a calculation stale; changing the unit does.

**Every run is plotted and fitted.** Voltage against measured current,
the whole sweep, with a straight line through it: the slope is the
run's resistance and the intercept is the offset voltage the reversal
cancels. A sweep that bends, or scatters off its line, shows a bad run
before its number is copied. The newest run is always plotted, with any
ticked rows beside it. The plot is shared with Hall's, in `four_contact.py`.

**The sweep is drawn as it is taken**, point by point, marked *(running)*
in the legend, so a run that bends or clamps can be stopped part-way. Its
line is drawn when it commits; a run that is stopped leaves nothing on the
plot.

The fit sits **beside** R(ave) - in the table as R(fit) and R², and in
the saved file as `fit_slope`, `fit_intercept`, `fit_r_squared` and
`R_fit_ohm`, the IV sweep's names. R(ave) still feeds the calculation.
Which of the two should is to be decided from bench data; until then
both are recorded so they can be compared run by run.

**A contact check runs before each sweep**, here and on Hall
(`FourContactExperiment._check_contacts`). With the output on and the
sweep's own sense and ranges, it reads once at -I and once at +I, at the
sweep's peak current. It refuses the run - `ContactCheckFailed`, nothing
recorded - when a reading sits at the compliance limit, or when the
resistance is `CONTACT_CHECK_RATIO` (10) times the largest the sample
has given on either tab. The reference is taken on the main thread at
Run and frozen into the parameters (`contact_reference_ohm`), and runs
flagged as clamped are left out of it. Both faults it catches were met
at the bench on 2026-11-09: a clean 2 kOhm line on a film whose other
runs read 0.5 Ohm, then an open run at the limit. It is a 4-wire reading
only: switching to 2-wire would reconfigure a live output, and the
U2722A cannot do 2-wire at all. On a sample's first run there is nothing
to compare with, so only an open contact is caught. The checkbox under
the position turns it off; each run records whether it was on and what
it read (`contact_check`, `contact_check_ohm`).

**Settling...** beside the Delay box measures how long the sample takes
to follow a step through the selected position, and suggests the Delay
that reads each point within 0.1 % - for high-resistance films, whose
curves bend at a short Delay. It asks for the switch box as Run does,
configures the instrument as the run would, steps from zero to the
sweep's far end and reads until the reading settles, drawing it in a
window of its own. Nothing goes in the table. Each position is a
different contact pair, so a check is recorded on later runs of the same
sample and position only (`settling_tau_s`, `settling_delay_s`,
`settling_target`, `settling_note`). What the check does and what its
flags mean are on the [IV sweep](iv-sweep.md#choosing-the-delay-the-settling-check)
page; the check is the same on both.

**A curved run is flagged.** Each run's readings are checked for a bow
away from their fitted line (`core/curvature.py`): 2 % of the line's
span or more, and real rather than noise. The run is kept, recorded with
`curvature_suspected = yes` and its `fit_curvature`, and a dialog names
it and the likely causes - a Delay or Start delay too short for the
sample, contacts that are not ohmic, heating. See
[IV sweep](iv-sweep.md#choosing-the-delay-the-settling-check) for the
measure. A clamped run is not warned about twice.

**Equations...** beside Calculate shows the two formulas this tab uses,
with their symbols and units named, and - once a calculation is fresh -
the same formulas with your own numbers in them. The numbers disappear
while the result is stale, for the same reason a stale result cannot
reach a file: a formula filled in from inputs that have since moved is
self-consistent and wrong.

**Hover help** is available on every panel and on the fields where a
wrong value costs a measurement. It is on by default; the "Show
tooltips" box beside the Console switch turns it off for that window.

## Deviations from the original

**Deviation 1 — delay units corrected.** The notebook mixed seconds and
milliseconds in the settle delay. Nothing errored; the settle was simply
a thousand times shorter or longer than intended depending on the path.
The box has been seconds since 1.0.1, the unit every other delay in the
suite is typed in, so a value is never carried from one tab to another
in the wrong unit.

**Deviation 2 — voltage precision raised from 6 to 9 significant
figures.** This one matters more here than it looks, and matters most
next door in [Hall effect](hall.md). See the shared habit below.

## A habit the originals had

**Precision floors.** The notebooks wrote measured voltages at `%.6g`
into both the results table and the calculation boxes — that is, the
displayed value *was* the calculation input. Six significant figures on
a raw reading is fine for a resistance recovered from a slope. It is not
fine for a quantity recovered by subtracting two nearly-equal numbers,
which is what both this experiment's offset cancellation and Hall's
voltage extraction do. `VOLTAGE_FIGURES = 9` now.

The same class of mistake appears in the 2401's four-decimal source
rounding and in the IV scripts using six-figure display values as
calculation inputs. Three separate scripts, one idea: *a number on a
screen is for a person, and a number in a calculation is for a machine,
and they should not be the same number.*

**Background `:READ?` pollers.** Both notebooks ran a thread issuing
`:READ?` while the measurement loop was also issuing `:READ?`, throwing
the result away. Not corrupting — the socket lock made each read atomic
— but it doubled the instrument's work and made point-to-point timing
unpredictable. Dropped from every port.

## What it supplies downstream

`SUMMARY_QUANTITIES` declares `sheet_resistance`, which is what makes
this experiment a *provider*: `LabApp.provider_of("sheet_resistance")`
finds it, and [Hall effect](hall.md) consumes it in memory. See [Hall effect](hall.md#the-handoff)
for what that changed and what it cost.

The declaration is the seam. Nothing is keyed on the experiment's class
name or on a string typed in two places — an experiment that supplies a
quantity says so once, and the GUI and the file output follow.

## What this means for your data

**Sheet resistance is computed from eight readings, not two.** If a run
reports fewer, something interrupted it and the result is refused rather
than computed from what arrived.

**Voltages are now recorded to nine significant figures**, not six.
Results from the original notebook carry a precision floor of about 0.1%
on anything derived from a difference of two readings. Sheet resistance
itself is largely unaffected; the Hall numbers taken alongside it are
not.

**Files record thickness in nanometres** (`thickness_nm`), and each run
records its fitted resistance (`R_fit_ohm`) beside R(ave). On an ohmic
contact the two agree closely; a large gap between them on one position
is worth a second look at that position's contacts.

**A sheet resistance can only be handed to a Hall run in the same
session.** That is deliberate — see [Hall effect](hall.md).

## Open questions

- **One sample label covering two physical coupons defeats the mixing
  guard entirely.** The label typed on the session strip is what
  `smuniversal_lab_suite/core/identity.py` mints a sample identifier from, so two coupons
  measured under one name are one sample as far as every check in the
  suite is concerned — and a sheet resistance from the first carries
  silently onto the second with every number looking right.
  `SampleRegistry.new(label)` exists for exactly this and nothing calls
  it. The decision was that bench labelling practice is disciplined
  enough; that is a judgement about people, not about software, and it
  is the kind that stops being true quietly. The fix, if a result is
  ever suspected of belonging to the wrong coupon, is a "New sample"
  button calling `samples.new()` — not more wording.
