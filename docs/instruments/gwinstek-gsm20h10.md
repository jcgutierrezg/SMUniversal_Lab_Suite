---
type: instrument
title: "GW Instek GSM-20H10"
driver_class: GWInstekGSM20H10
idn: "GWInstek,GSM-20H10,GEW852313,V1.16"
idn_confirmed: true
physical: true
maintenance: active

# --- bench facts: hand-written, and the schema requires them -------------
bench_ever: true
last_bench: 2026-11-09
bench_notes: "2026-11-10 checkup at 10d0453f7c25, the 13:43 run, after the driver declared +824 as an error output-off cannot raise (fault 48): 73 pass, 5 warn, 0 fail, 5 skip - the same as 2026-11-09. Unpaced, the query after 22 writes went unanswered on burst 1 of 10, which is what the declared 5 ms write pacing prevents. Warnings: the unmeasured voltage floor twice, and three range readbacks never checked against a known value"
bench_code: "e7df5ad557c1"
bench_result: pass
bench_result_note: null
bench_revalidated: null
reading_time: "14.7 ms at NPLC 0.01 (its declared minimum), +282 ms first read - 19x"
resolution: "not characterised"
best_for: "knowing you hit compliance; over-voltage protection"
connection: "USB serial"

# --- generated from code by tools/build_docs.py: do not hand-edit
driver: drivers/gwinstek_gsm20h10.py
model_ids: "['GSM-20H10', 'GSM20H10', '20H10']"
max_voltage_v: 210
max_current_a: 1.05
voltage_ranges_n: 4
current_ranges_n: 7
power_envelope_n: 2
sweep_kind: software
nplc_min: 0.01
nplc_max: 10
high_z_off: true
ovp: true
ovp_trip: false
remote_sense_control: true
compliance_trip: true
fleet: smu
# --- end generated ---
---

# GW Instek GSM-20H10

Speaks a Keithley-like SCPI dialect and differs from it in several
places. **Those differences caused four of the nine faults found across
all commissioning**, which is why it is now the best-instrumented driver
in the suite.

Ported from `IV_Meas_20H10.py` and a `_-_RandomBackup.py` predecessor.

## Identity and envelope

210 V, 1.05 A, seven current ranges. Sweeps are **stepped from the
PC**; the instrument's hardware staircase (up to 2500 points) was used
until 2026-10-15 and is now retired - see
[Decisions and deviations](#decisions-and-deviations).

It is the one instrument here that reports compliance **per quantity**,
which makes it the best choice when you are unsure whether a measurement
is riding its limit. The B2901A and the 2635B report it too, but the
2635B's flag covers voltage, current and power together without saying
which — so this one still answers the question most directly.

Per quantity means the driver has to pick which one to ask, and the
manual states the rule in both `TRIPped?` entries: `:CURRent:
PROTection:TRIPped?` reports the compliance state of the **V-Source**,
`:VOLTage:PROTection:TRIPped?` reports the **I-Source**. The limit is
always on the quantity you are not setting. So `compliance_tripped()`
reads `SOUR:FUNC?` and asks the complementary axis — see **Decisions and
deviations** for why it no longer asks both.

## Reset defaults that had to be overridden

| Command | Why |
|---|---|
| `OUTP:ENAB 0` | disables the rear-panel output-enable interlock |
| `SYST:LFR:AUTO 1` | NPLC cancels mains hum only if the instrument knows the mains period |
| `SOUR:CLE:AUTO 0` | so a sweep holds its level between points |
| `ROUT:TERM FRON` | front terminals, as the rig is wired |
| `TRAC:FEED:CONT NEV` | buffer storage must be disarmed before `TRAC:FEED` can be changed |
| `FORM:ELEM VOLT,CURR` | sent, and then not trusted — see deviation 50 |

**`OUTP:ENAB 0` is the one that would have stopped everything.**
`reset()` is where it lives, and until Wave 0 nothing in the app called
`reset()` at all — every driver had one, two were tested, and no code
path invoked them. With nothing wired to the rear-panel interlock pin,
the instrument refuses to turn its output on. The first GSM run would
have failed with no obvious cause.

## Decisions and deviations

**2026-10-15 — the hardware staircase is retired; sweeps are stepped
from the PC.** The lab's choice, made when the Keithley 2611A's hardware
sweep was retired for the same underlying behaviour: slower but
consistent over faster but fragile. `TRAC:POIN:ACT?`, the progress
query, is not answered until the staircase has finished (measured
2026-09-16, below). The driver had already sized that query's wait to
the sweep, so it did not time out the way the 2611A's did, but the wait
held the link: Stop and output-off could not reach the instrument until
the sweep ended, which on 200 points at 1 s is over three minutes with
up to 210 V on the terminals. That longer wait was never tried on a long
sweep at the bench, either. Behind it was a path that had cost three
bench-found deviations - state left behind by the sweep, a buffer
setting that only applies before arming, and an element list accepted
and ignored - plus a buffer count that is the high-water mark of every
sweep since the last clear.

The driver now inherits `BaseSMU`'s software sweep: one `READ?` per
point, about 14 ms at NPLC 0.01 on top of the delay, and Stop is felt
within a point. The connect-time staircase probe, the buffer handling
and the sweep's own abort (`TRIG:CLE`) are gone with it. The bench
findings about the staircase below are kept as a record; none of them
applies to a sweep taken from 1.0.7 on. Reset still disarms buffer
storage by name, since this instrument was once found with it armed.

**The trip query follows the sourced function, and does not OR both
axes.** Until 2026-08-21 `compliance_tripped()` queried
`SENS:CURR:DC:PROT:TRIP?` and `SENS:VOLT:DC:PROT:TRIP?` and returned
True if either was set, on the argument that it cost one extra query and
removed a way to get the answer wrong.

Against the meaning the manual gives these queries it added one. On a
voltage source, the voltage trip describes the **I-Source**, which is
not running. A value left on that flag from an earlier run would be
reported as a clamp that is not happening — and the checkup's clamping
check would then pass on a stale flag while the mechanism the
experiments depend on was broken. A check that passes for free is worse
than no check.

Whether these flags latch on this model is **unmeasured**: the manual's
`TRIPped?` entries have no *Affected by* column. Selecting the axis
makes it moot for this answer, since the inactive flag is never read,
but it is still worth a probe — source current into an open circuit
until it rides the voltage limit and read both, then switch to sourcing
voltage with nothing clamping and read both again. The interesting
answer is the second one; the first passes whether or not the flags are
per-axis.

`MEMory` is a third value of `SOUR:FUNC` on this model — a saved
sequence of setups, recalled in turn — and in it neither trip query
describes what the instrument is doing. The driver returns None there,
which the report renders as "cannot say" rather than as a False nobody
measured.

This is the same rule the B2901A uses under its own spellings. They are
deliberately two implementations rather than one shared helper: the
B2901A's is confirmed against hardware and this one is not, and folding
them together now would mean a red test afterwards could not say which
instrument caused it. The driver contract ledger is what catches drift
between them.

**Deviation 11 — `READ?` instead of `MEAS?` per point.** `MEAS?` is
`:CONF` followed by `:READ?`, so it reconfigures the instrument on every
point and undoes the ranging and compliance set beforehand. The original
selected a current compliance from its dropdown once, before the loop,
then called `MEAS?` at each point — so the compliance it asked for was
being reset before the first reading was taken. Identical to the fault
in the 2401 original, and found the same way.

**Deviation 12 — source levels are no longer rounded to 4 decimals.** On
the 200 mV range that quantises to 100 µV, a hundred times coarser than
the instrument's 1 µV programming resolution.

**Deviation 13 — the instrument's own staircase sweep is used.** The GSM
has a sequence engine and the original ignored it, setting each level
over the bus. All the staircase spellings have since been checked
against the manual's Command List; the connect-time probe was kept
regardless, because a command existing in a manual and being accepted by
the instrument in front of you are different claims.

**Deviation 14 — concurrent measurement is switched on explicitly.**
With `[:SENSe]:FUNCtion:CONCurrent` off, only one function is measured
and the other field of the reply is filled from the **source setting**.
Sourcing 1 V, the voltage column reads back exactly 1.000000 V — the
requested value, not the value across the sample — so lead and contact
drops disappear and a 4-wire rig silently returns a 2-wire measurement.
The original never set it.

**Deviation 15 — `:ABORt` does not exist on this model**, despite being
present on the 2400. Sweeps are stopped with `:TRIGger:CLEar`. Note that
`:SOURce:SWEep:CABort` is *not* the abort action despite the name; it
configures what a sweep does on hitting compliance.

**Deviation 17 — NAN and over-range sentinels are dropped rather than
recorded.** The GSM reports "no reading" as a number: `+9.91e37` for NAN
and `+9.9e37` for over-range. Nothing raises — they parse as ordinary
floats and enter the data as points thirty-seven orders of magnitude
out, which drags a least-squares fit entirely to themselves while still
returning a respectable R². Dropped in matched pairs so the two columns
stay aligned, and the count is reported rather than swallowed. This
driver handled it from the start, which turned out to be the whole of
the protection across the suite until it was promoted to `BaseSMU`.

**Deviation 18 — output-off mode is a per-run choice.** The driver
briefly pinned `OUTP:SMOD HIMP` at reset. HIMPedance opens the output
relay to disconnect the sample, which is right for some measurements —
but the manual explicitly warns against it "for tests that turn the
output on and off frequently", and IV sweep's periodic mode can cycle
the output hundreds of times in an unattended run. The relay has a
finite number of operations in it, so the setting that costs hardware is
now one you opt into. Recorded per run in the `output_off_mode` column.

**Deviation 44 — the staircase fallback left the source in sweep mode.**
Found on the bench, 2026-08-05. The instrument refused the staircase
setup with `-140`, the driver correctly fell back to the software sweep,
and left `SOUR:VOLT:MODE SWE` in force. The software sweep steps by
sending `SOUR:VOLT <level>`, which in SWE mode is read as a sweep
*endpoint* rather than a level to hold — so the source never moved. Five
points returned, no error, **every point at 0 V**. The fallback meant to
rescue the run was the thing that broke it. `MODE FIX`, `TRIG:COUN 1`
and `ARM:COUN 1` are now restored before falling through.

**Deviation 45 — a rejected staircase command names itself.** `-140:
Character data error` identifies a *kind* of mistake, not which of
fifteen setup commands made it. On failure only, the setup is replayed
one command at a time to find the offender, which then appears in the
sweep note.

**Deviation 46 — buffer storage must be disarmed before `TRAC:FEED` is
changed.** The command list states plainly that it cannot be changed
while storage is active. The setup armed storage with `CONT NEXT` at the
end of every sweep and never turned it off, so from the second sweep
onward the feed command was refused — and took the whole staircase setup
down with it, dropping every sweep to the software path.

**Deviation 50 — the buffer's element count is read back, not assumed.**
Told `FORM:ELEM VOLT,CURR`, the GSM accepted it, queued no error, and
returned **three** numbers per reading: voltage, current, resistance. A
fixed stride of two turned 5 readings (15 numbers) into 7 pairs; 4 held
the resistance NAN and were dropped; the 3 that survived were readings
1, 3 and 5 — genuine V/I pairs, fitting a straight line perfectly well.
**A silently decimated sweep that looked entirely correct.** Only the
point-count check caught it.

Reading the configuration back does not help either: `FORM:ELEM?`
answers `VOLT,CURR` — the list it was *given* — while the buffer keeps
sending three columns. The instrument's account of itself is wrong in
both directions, and neither the request nor the read-back can be
trusted. What cannot lie is arithmetic: `read_sweep()` asks how many
readings the buffer holds, counts the numbers that come back, and takes
the ratio as the stride.

**Deviation 51 — `TRAC:FEED SENS1` really is rejected**, even with
storage disarmed. The probe fell through to the un-numbered `SENS`,
which the instrument accepted, so this implementation does not honour
the SCPI abbreviation for the numbered node and the manual's `SENSe1` is
not usable as written. Both readings of the `-140` turned out to matter:
the ordering fix was needed *and* so was the token fallback.

## Bench findings

### 2026-12-04 - both range readbacks verified

`tools/bench_readback.py`, now taking the narrowest ranges first and
reading the error queue after every range write
(`checkups/20261204/20H10 readback.txt`). Measure current named 1 µA
set at the front panel and followed 10 µA and 100 µA over the bus;
measure voltage named 0.2 V set at the front panel and followed 2 V and
20 V. No range write was refused. Both compliances again refused a write
ten times the maximum (`-222`) and kept reporting the value that
survived. `RANGE_READBACK_TRUSTED` is set.

### 2026-09-16 - the timeout was a dropped command

**Not a commissioning record.** Probes at the SCPI console, not a
checkup, so `last_bench`, `bench_code` and `bench_result` still point
at 2026-09-14. Firmware V1.16, over a vendor VISA.

The probe sends the twenty-five writes an IV sweep sends before its
first query - `reset()`, then `_prepare()` - and then that query,
`SYST:ERR:ALL?`, with a 30 s budget. Ten runs per row, each a fresh
connection. `tools/probes/20h10_burst_then_one_query.txt`.

| Writes | Answered | Wait, when answered | Error queue |
|---|---|---|---|
| unpaced | 3 of 10 | 315-665 ms | three different ones |
| 5 ms after each | 10 of 10 | 151-563 ms | the same every run |
| 5 ms, queue read after each write | 3 of 3 | 10 ms | `+824` on the measure-current range, nothing else |

**The reply was never late.** The seven failures each waited the full
31.0 s and got nothing; every success arrived inside 0.7 s. There is no
tail between the two, so no budget would have rescued a run.

**It is not the USB backend.** This was on a vendor VISA, through
pyvisa's ctypes wrapper. The open question below attributed the fault
to libusb-win32; it is not specific to it.

**Commands are being dropped.** Twenty-five identical commands straight
after `*RST` gave three different error queues in the three runs that
answered, one of them clean. Identical input cannot give three outcomes
unless different commands arrived. When the lost one is a setting, the
run is configured by whatever survived; when it is the query, nothing is
ever generated to read.

**Pacing fixes it.** 5 ms after each write took it from 3 in 10 to 10
in 10 and made the queue deterministic. `WRITE_DELAY_S` on the driver
now declares it and the transport holds the link for it inside its lock.
5 ms is the value tested, not a measured threshold.

**The first-read penalty after a transition was the burst too.** With
the queue read after every write, so that no burst ever forms, the query
after the configuration block answered in 10 ms rather than 150-660.

Why nothing saw it before: `IV_Meas_20H10.py` alternated a level write
with a `MEAS?`, and the console in its default mode reads the queue
after every write. Neither builds a burst. The suite does, because its
configuration block grew one correct fix at a time.

Two things found on the way:

- **`+824` is real.** The measure-current range is sent before the
  compliance, so after `*RST` a request for 100 mA meets the 105 µA
  reset compliance, is refused, and the range stays narrow. Every
  first run after a connect has been measuring on a range nobody chose.
  The reverse order is [fault 15](../faults/15-limit-before-range.md),
  so on this instrument neither order is safe on its own. **Fixed in
  the driver and confirmed on the bench the same day:** the measurement
  range is remembered and sent again once the compliance that must hold
  it has arrived (`_resend_measure_range()`), and tier 2 of the checkup
  asks for a range a decade wider than the compliance in force and
  reads it back - 1.05 mA and 21 V after the refusals. **The voltage
  axis refuses too, with a different code:** a 20 V range against a 1 V
  compliance is `+826 Attempt to exceed power limit`, not `+824`. That
  is very likely what the `+826` "on a microwatt" noted under
  2026-08-20 was, and the 200 V range that did not take on 2026-09-11.
  **The refusal still happens and still beeps** once per axis, on any
  run whose compliance is higher than the one already set; the range in
  force afterwards is the one asked for. Both codes are listed in
  `ERRORS_NOT_FROM_OUTPUT_OFF`, so `confirm_output_off()` notes them
  rather than calling the shutdown uncertain: `+824` since
  [fault 48](../faults/48-a-drain-that-was-doing-a-second-job.md),
  `+826` since 2026-12-03, on the evidence of this round and the
  checkup traces since.
- **A latched session can leave the instrument unreachable.** After one
  run latched, ten fresh connections in a row failed `*IDN?` with
  `VI_ERROR_IO`; a power cycle cleared it. **Not repeated:** later the
  same day, after the burst check had dropped a query, the next
  connection worked without one. One observation each way.

A `-140 Character data error` in the paced runs came from the probe
itself, which sent `SOUR:VOLT:PROT 20 V` where the driver sends
`SOUR:VOLT:PROT 20`. Recorded so nobody chases it.

#### The buffer keeps an older, longer sweep - and the count waits

Found when the first paced checkups returned 10 readings for a 5-point
sweep. `tools/probes/20h10_doubled_sweep.txt` and
`tools/probes/20h10_stale_buffer.txt` settled it:

| Question | Measured |
|---|---|
| Does `TRAC:CLE` empty the buffer? | No. It zeroes `TRAC:POIN:ACT?` until the next reading lands; the readings stay |
| Does `*RST` or `TRAC:POIN <n>`? | No |
| What does `TRAC:POIN:ACT?` count? | The buffer's high-water mark: 10 after a 3-point sweep that followed a 10-point one |
| A sweep shorter than one before it | Its own readings first, then the older sweep's tail - identical to seven digits across three runs and a reset |
| A sweep as long or longer | Entirely its own readings |
| `TRAC:POIN:ACT?` sent while a staircase runs | Not answered until it ends: 1034 ms for 10 points at 100 ms, 324 ms for 3 |

So a poll never reads a sweep part-way, and the harm was confined to
shorter sweeps - but a fixed 5 s budget on that waiting query would
have failed any sweep longer than 5 s. `read_sweep()` then kept the
first N readings of the sweep that was armed, `sweep_points_ready()`
capped the count at N, and the query's budget was sized from the sweep
(`_sweep_wait_budget()`). The GSM's versions of all three went when the
staircase sweep was retired on 2026-10-15: sweeps are stepped from the
PC now (`BaseInstrument`'s software sweep), and the driver turns buffer
storage off (`TRAC:FEED:CONT NEV`). Confirmed in the 16:08 checkup: 60 readings
held for its 5-point sweep, 55 discarded. `TRAC:POIN?`, `TRIG:COUN?`,
`ARM:COUN?` and `SOUR:SWE:POIN?` all answer on V1.16, which nothing had
asked before.

#### What pacing costs

The output is down about 80 ms across a source-function change where it
was 1 ms on 2026-09-14: roughly fourteen paced writes sit between
`OUTP 0` and `OUTP 1`. Every GSM checkup that day finished on its first
attempt.

### 2026-09-14 - commissioning round: clean on the fourth attempt

The record this instrument's `last_bench` pointed at until 2026-09-16. Run at commit
`702023916de6`, fingerprint `098699572dad`: **72 pass, 3 warn, 0 fail,
5 skip** - the same counts as 2026-09-04, and the same three warnings.

| Measured | Value |
|---|---|
| Steady-state reading at NPLC 0.01 | 14.4 ms |
| First reading after the output comes up | 325.3 ms, 23x the steady state |
| Output gap across a source-function change | 1 ms de-energised |
| Open-circuit current at 0.1 V | 3.4 nA, at 0.1000 V |
| Hardware sweep | 5 points in 0.10 s |

Auto-ranging left the current compliance at 1 nA until the driver set it
again, which is [fault 23](../faults/23-autorange-resets-compliance.md)
behaving as recorded. The 2401 was asked the same question in the same
round and held its 100 uA.

#### Three runs aborted before this one

Same shape as 2026-08-27, and the timings are the new part.

| Run | Died on | Wall time |
|---|---|---|
| 11:33:15 | the drain after `reset()` | 4.02 s |
| 11:33:24 | the drain after `reset()` | 4.02 s |
| 11:33:38 | the drain after `OUTP 1` | 4.02 s |
| 11:33:47 | nothing - the clean run | - |

Both positions are the first query after a burst of writes that makes
the instrument go and do something: the reset block, which ends with
`SYST:LFR:AUTO 1` and its line-frequency detection, and the output-on
transition. The budget is 3 s (`read_error(timeout_s=3.0)`); the extra
second to 4.02 s is the backend abandoning the transfer.

**The same query at the same position took 0.151 s, 0.567 s, and twice
more than 3 s**, in four runs nine seconds apart. That looks like a long
tail rather than a reply that was never sent - but nothing here proves
the reply would have arrived, and the budget was deliberately left alone
so that this round's fingerprints stay valid. It does not contradict the
2026-08-27 probe that found `SYST:ERR?` answering 1.7 ms after `*RST`:
that timed one command interactively, this is the whole block at the
tool's own pace.

**It is not peculiar to this instrument, only extreme here.** Every
model in the round delays its next reply after a transition:

| Instrument | After | Delay |
|---|---|---|
| 2611A | source function to current | 47-50 ms |
| B2901A | any source-function change | 36-80 ms |
| B2901A | `:OUTP ON` | 284 ms |
| 2635B | source function to current | 502 ms |
| 2401 | `SENS:VOLT:NPLC 10` | 822 ms |
| GSM-20H10 | the reset block | 151 ms, 567 ms, or past 3 s |

Four vendors, three buses, one shape. Only this one's tail reaches far
enough to break a run.

### 2026-09-11 — voltage floor, offsets, readback

`tools/bench_envelope.py` and `tools/bench_readback.py`, 100 µA / 1 V
into 9958 Ω, 1 PLC, each reading taken after the output settles.

| Axis | Last level the sign followed | Zero offset |
|---|---|---|
| current, 100 µA range | 3.05 nA | +2 nA |
| voltage, 2 V range | 30.5 µV | +25 µV |

**Declared 2026-12-03:** the voltage axis refuses below ten counts of
the active source range, at 65536 counts per range - 0.31 mV on the 2 V
range.

The crossing sits where the level drops below the offset, as it did on
2026-09-01. On the voltage axis the output at 15.3 µV was identical to
the output at 30.5 µV: the source stops resolving there.

**Readback.** The measure-current range passed every leg — a range set
from the front panel was named, and two bus changes were followed. The
measure-voltage range named the front-panel range but stayed on it when
the bus asked for 200 V; the error queue was not read. The `+826`
voltage-range refusal found on 2026-09-16 (above) very likely explains
it. `RANGE_READBACK_TRUSTED` stays False. Both compliance limits
refused a write ten times the maximum (`-222`) and kept reporting the
value that survived — the flag set on 2026-08-20, confirmed by a second
method.

One envelope run read 2.5 nA, this instrument's zero offset, at every
rung against 100 µA commanded; a re-run minutes later was normal. The
cause was not found. The envelope now records the voltage as well,
which separates an open circuit (about 2 V, at the compliance) from
nothing being sourced (about 0 V).

### 2026-09-04 — fleet round: what this instrument measured

Descriptive measurements from the round of 2026-09-04, run at commit
`727022f`. **Not a commissioning record**, and deliberately not copied
into `last_bench` / `bench_code` / `bench_result`: the readback fix
that followed changed `smuniversal_lab_suite/drivers/base_smu.py`, which every driver's
fingerprint covers, so this round no longer describes the code that is
running. A fresh round was owed once the driver work landed, and those
fields were set from its report headers.

| Measured | Value |
|---|---|
| Steady-state reading at NPLC 0.01 | 14.4 ms |
| First reading after the output comes up | 323 ms, 22× the steady state |
| Output gap across a source-function change | 4 ms de-energised |
| Open-circuit current at 0.1 V | 3.3 nA, at 0.1001 V |

**The reading time is not comparable with another instrument's.** Every
instrument in the round ran at its own declared minimum NPLC, and those
minima span 0.0004 to 1 — three orders of magnitude of integration
window. A smaller number buys less averaging, not more speed at the
same quality.

The 4 ms output gap is the shortest in the round, and it is the
measured version of the hazard
[fault 14](../faults/14-output-across-function-change.md) describes:
the output really does come down across a source-function change here,
it simply comes back quickly.

#### A measurement range cannot exceed the compliance range

Set a compliance of 10 µA and then ask for the 100 µA measurement
range, and the instrument answers `+824 "Cannot exceed compliance
range"` and **stays on the narrower range**. Every reading afterwards
is taken on a range nobody chose, and one above 10.5 µA overranges into
a sentinel rather than reading.

Verified directly in `checkups/20260820/outp4.txt`: after `*RST`,
`SENS:CURR:DC:PROT:LEV 1.000000e-05` then `SENS:CURR:DC:RANG
1.000000e-04` leaves `SENS:CURR:DC:RANG?` reporting `1.050000E-05`.
Sent in the other order — no compliance set — the same range request is
accepted and reads back `1.050000E-04`. This is why the compliance has
to follow the range here, not lead it
([fault 15](../faults/15-limit-before-range.md)).

#### Ranges and compliances are reported by full scale

`1.050000E-04` for the 100 µA range, and `+1.050000e-04` for the reset
default compliance. Any equality test against the nominal decade will
call a correct answer a mismatch, which is why `smuniversal_lab_suite/core/readback.py`
compares a range with a carries-it matcher rather than a fraction.

#### `OUTP?` has been seen answering 0 with the output on

`checkups/20260820/readback.txt`: `OUTP ON`, then three consecutive
`OUTP?` queries each replying `0`, then a `READ?` returning
`+1.100000e-04,...` — the output was on and sourcing. A readback that
lies is worse than none, and this is the observation `UNVERIFIED`
exists for.

### 2026-09-01 — noise/rate envelope and sub-count floor

100 uA into 9958 ohm, 2 V compliance, current range pinned to the bias.

| NPLC | per reading | rate | RSD |
|---|---|---|---|
| 0.01 | 10.3 ms | 97 Hz | 0.008% |
| 0.040 | 10.9 ms | 92 Hz | 0.004% |
| 0.159 | 18.9 ms | 53 Hz | 0.001% |
| 0.63 | 68.5 ms | 15 Hz | 0.000% |
| 2.5 | 269 ms | 3.7 Hz | 0.000% |
| 10 | 1.06 s | 0.9 Hz | 0.000% |

**Sub-count floor: 3.1 nA on the 100 uA range.** Tracks the command
accurately over four decades, then both legs go positive and the
readings freeze at about +3 nA and +0.4 nA.

### 2026-08-27/28 — `TRAC:FEED` grammar, and a readback nobody was using

`:TRACe:FEED` on V1.16 **rejects the token the manual gives as its own
example, and the token the instrument itself reports.** Measured across
five spellings — full table in
[buffer feed and error queue](../reference/manuals/gsm-20h10-buffer-and-errors.md):

- `SENS` — accepted
- `SENSe1`, `SENS1`, `SENSE1`, `RAW` — all `-140 Character data error`
- `CALCulate1` — accepted, in full long form with its suffix

So it is not a long-versus-short mnemonic rule. `TRAC:FEED?` returns
`SENSe1`; writing `SENSe1` back is refused.

`BUFFER_FEED_TOKENS` in the driver probed `SENS1`, `SENSe1`, `SENS` in
order and cached the first accepted, so the driver landed on `SENS`.
**The two `-140`s that appeared in every GSM checkup trace were that
probe working, not a fault.** Recorded because they read exactly like a
defect, and did: a whole bench session was spent on them. The probe
went with the staircase sweep on 2026-10-15; nothing selects a buffer
feed now.

`:TRACe:FEED?` exists, is undocumented in the manual section, and
answers in ~10 ms. Nothing uses it. It is the only way to know what the
buffer is actually storing, and a buffer left on `CALCulate1` returns
math results where raw readings are expected — plausible numbers with
nothing in them to say so.

### 2026-08-27 — six checkups died at the first query, four passed the next day

Six consecutive runs failed identically: every write of `reset()`
accepted, then `SYST:ERR?` timed out after 4.01 s and the transport
latched. Four runs the following morning passed 68/68 with no timeout,
same backend, same commit.

**Not explained.** What was excluded, each by probe rather than by
argument:

- the command is implemented — the manual documents it and it answers
  interactively
- it is not empty-queue silence — it returns `0,"No error"` on an empty
  queue in 8 ms
- `*RST` is not still executing — `SYST:ERR?` answers 1.7 ms after it
- no single command in the reset block is guilty — all ten answer
  individually
- it is not the rate — the entire session replayed back to back over the
  console answers in 9.9 ms

  **This exclusion was wrong** (2026-09-16). The console read the error
  queue after every write, so the replay never sent two writes in a row
  - and a burst of writes with no read between them is exactly what
  fails. The measurement was accurate; it measured a different traffic
  pattern from the failing one.

The pre-patch pair of 2026-08-25 is the useful comparison. The failing
run of that day has a **median query latency of 1.4 ms across 1423
queries** on `libusb-win32`, which is the desynchronised stream in its
pure form — replies arriving twenty times faster than the link's own
latency because they were already buffered. Fifty-six of that run's
"passes" were taken one reply out of step. The clean run 37 seconds
later, on USB-TMC, has a median of 20.1 ms and no timeout at all.

So on `libusb-win32` the fault is established and Wave 8a's latch is
clearly right. On USB-TMC there is no evidence of a pre-existing
swallowed timeout, and the 2026-08-27 failures remain open.


- **2026-08-25:** the checkup at `d332432` returned **64 pass, 0 fail**.
  That is the whole fleet green on this branch, and the first clean run
  this instrument has had since the driver changed under P4.

  **`SOUR:FUNC?` is verified against hardware.** It has been carried as
  unverified since P4 introduced it — the trip-axis rule asks the
  instrument which quantity it is sourcing and then queries the
  *complementary* protection bit, and until now nobody had watched it
  answer. It answered `VOLT` while sourcing voltage and `CURR` after the
  source function changed, tracking correctly across the switch, and the
  complementary trip query followed it. The rule works.

  **The C1 failure of 2026-08-21 is gone.** The checkup no longer asks
  `compliance_tripped()` while the output is ramping, so the question
  that produced a correct `0` and a red line is no longer asked that
  way.

  Timing on the clean run: readings settle around 14 ms, with a 255 ms
  first read after `OUTP 1` and a further 319 ms first read after the
  source function changed — the first-read penalty is per *transition*,
  not once per session.

- **2026-08-24 and 2026-08-25, the transport:** three runs in this round
  hit an intermittent USB read timeout, and one of them wasted a
  diagnosis before it was understood. Recorded in full because the
  symptom is the most dangerous shape this project has: **plausible
  numbers from the wrong question.**

  The instrument is the only one in the fleet on USB-TMC —
  `USB0::8580::125::gew852313::0::INSTR` through pyvisa-py on
  libusb-win32 — while the rest reach their machines over Prologix. It
  is also the only one that failed.

  What happens: a bulk-in read times out, `libusb0-dll:err
  [_usb_reap_async] timeout error`, and **the reply stream is left one
  behind**. Every query after that point returns the *previous*
  command's answer. The instrument says so itself, with `-230, "Data
  corrupt or stale"`, and the timing gives it away unmistakably:

  | Run | Query median before the timeout | After |
  |---|---|---|
  | 2026-08-24 | 12.7 ms | 1.28 ms across 1381 queries |
  | 2026-08-25 (first) | 28.9 ms | 1.42 ms across 1386 queries |

  A reply that arrives in a tenth of the usual time was already sitting
  in the buffer. The clean run of 2026-08-25 has a 20.1 ms median
  throughout and five scattered fast replies — no collapse — which is
  how we know it is a real result and not a desynchronised one that
  happened to look ordinary.

  It is not a command interaction. Three timeouts landed on three
  different commands: `SYST:ERR?` and `SYST:ERR:ALL?` after
  `FORM:ELEM VOLT,CURR`, and `READ?` after `OUTP 1`. An earlier note in
  this round claimed a pattern there; it was reading shifted data, and
  the pattern did not survive a third observation.

  **Everything downstream of a timeout is void.** The 2026-08-24 run was
  read as a driver regression — `measure()` returning nothing, the
  instrument reporting the output off after an `OUTP 1` that queued no
  error — and none of that was real. It was `803` and `-230` from
  earlier in the run, arriving late through a shifted stream. The
  driver's fingerprint is `df15115813d3` in all three runs, so nothing
  about the code changed between the red ones and the green one.

  The checkup **does** detect the desync and says so, warning that
  failures below that point may be consequences rather than separate
  faults. What it does not do is stop: it ran 1386 more queries against
  a stream it had already declared unrecoverable. That gap is the
  subject of its own wave.

- **2026-08-21:** the checkup at `7dc6264` returned 62 pass, 1 fail.
  `compliance survives ranging` **passes on hardware** — 100 µA held
  across the ranging sequence on the instrument where source autorange
  used to reset it. That is the first confirmation of `NOT_SOURCED`
  against real hardware rather than a fake transport, and
  `apply_ranges()` now reports `source I=not sourced V=0.1` where it
  used to report `AUTO`.

  The single failure is not this driver. The checkup asked
  `compliance_tripped()` while the output was still ramping — five
  readings climbing 0.23 V apiece, stopped at 0.9151 V against a 1 V
  limit because the settle loop exits at 80% of the limit rather than
  when the reading stops moving. `0` was the correct answer. Recorded at
  the time as C1 in the technical-debt list.

  So `compliance_tripped()` on this driver is still **unproven in both
  directions**: it has not yet been asked at a moment when `True` was
  the right answer.

- **This is the slowest output in the fleet to reach compliance.**
  1.294 s to 0.92 V at 1 µA into an open circuit, against 87 ms on the
  2401 and 66 ms on the 2611A. Roughly 1 µF of output capacitance.

> **Everything below was measured on firmware `V1.16`.** GW Instek
> publish `V1.30` (2026-08-12) on the GSM-20H10 download page, with no
> release notes and no published defect list, so whether any of this is
> fixed there is unknown. Upgrading invalidates these findings; re-run
> the checkup and diff against the last `V1.16` report before trusting
> any of them again. Checkup reports record the firmware from `*IDN?`
> as of 2026-08-20.

- **2026-08-05:** four faults, none reachable from the offline suite —
  deviations 44, 45, 46 and 50 above.
- **2026-08-20:** **a source-autorange command silently resets the
  compliance.** One command, no error, and the limit protecting the
  sample drops by five orders of magnitude:

  | source function | command | compliance before | after |
  |---|---|---|---|
  | voltage | `SOUR:CURR:RANG:AUTO ON` | `+1.050000e-04` | `+1.000000e-09` |
  | current | `SOUR:VOLT:RANG:AUTO ON` | `+2.100000e+01` | `+2.000000e-04` |

  Repeatable: setting the compliance back to 100 µA and issuing the
  command again collapses it again, so this is not a reset artefact.
  Written up as [A ranging command that silently resets the compliance](../faults/23-autorange-resets-compliance.md), because
  the shape is not specific to this instrument even if the numbers are.

  **`+824` and `+826` are consequences of this, not causes.** With the
  compliance sitting at 1 nA, narrowing a measurement range to 100 µA
  genuinely does exceed it, so `+824 Cannot exceed compliance range`
  lands on a command that has nothing wrong with it. In current mode
  the same collapse produces `+826 Attempt to exceed power limit` on
  1 µA into 1 V — a microwatt — which is why that code never made
  sense.

  Runs are currently protected only because [Limit sent before the range that has to hold it](../faults/15-limit-before-range.md) puts the
  experiment's own compliance *after* the ranging block, restoring it.
  That is accidental, not designed: nothing today issues a
  source-autorange command after `apply_ranges`, which is a property of
  the present call order rather than a guarantee.

- **2026-08-20:** **a measurement range can be refused and silently
  narrowed.** Asking for `SENS:CURR:DC:RANG 1.000000e-04` with the
  compliance at 10 µA gives `+824` and leaves `SENS:CURR:DC:RANG?`
  reading `1.050000E-05` — a range the operator did not choose, with
  no exception. `apply_ranges` reports what it *sent*, not what the
  instrument accepted, so nothing in the suite would notice.

  **Something notices now.** `read_measure_current_range()` and its
  voltage twin send exactly the query above, and the checkup compares
  the answer against the range that was asked for; a narrowed range is
  a failure marked SAFETY. The spelling is the one this observation was
  read from, which is why these two axes are implemented here and the
  two `SOURce` ones are not — `SOUR:CURR:RANG:AUTO` is the command that
  silently resets this instrument's compliance, and nobody has asked it
  for a source range at all.

  `RANGE_READBACK_TRUSTED` stays False. The observation above shows the
  query answers and answers meaningfully; it does not show the answer
  being checked against a range known independently, and those are
  different claims. One bench step closes it: select a range from the
  front panel, ask for it over the bus, confirm the answer names it.

- **2026-08-20:** **`OUTP?` and `OUTP:STAT?` do not report the truth.**
  With the output physically on and 10 V sourced from the front panel,
  both returned `0` while `READ?` returned `+9.999960e+00`. Nothing in
  `drivers/`, `core/` or `tools/smu_checkup.py` queries them — the
  checkup infers output state from whether the *write* succeeded — so
  this has never affected a measurement, and it is a reason not to add
  an output-state query to `BaseSMU` without checking each instrument
  first.

- **2026-08-20:** setting the measurement range of the quantity being
  sourced is refused with `+823 Invalid with source read-back on`.
  That is the axis `RangePlan.for_sourcing()` deliberately makes
  unrepresentable, and the instrument enforcing it by name is
  confirmation that the ranging contract was designed correctly.

- **2026-08-20:** the checkup went from **six failures to three** once
  `tools/smu_checkup.py` was fixed to apply ranges before limits. Tier
  3 is green: `measure()` returns `(0.1000629, -8.5e-09)` at 0.1 V,
  `compliance_tripped()` reports True while riding the voltage limit,
  the hardware sweep completes, and a reading costs **75.2 ms at NPLC
  0.01**. The three remaining failures are all the compliance collapse
  above.

- **2026-08-14:** `:ABOR` is **rejected** with `-113 Undefined header`,
  confirming deviation 15 from the instrument rather than from the
  absence of a manual entry. `:TRIG:CLE` is the documented and correct
  route.

## What this means for your data

**A suite run on the GSM with a current compliance above 105 µA, taken
first after a connect, measured current on the 105 µA range.** The
wider range it asked for was refused against the compliance `*RST`
left, and nothing re-sent it. Readings above about 105 µA overranged
into a sentinel and were dropped, so such a sweep came back with fewer
points than it asked for rather than with wrong ones. A sweep whose
currents all stayed under 105 µA is complete, but was measured on a
narrower range than the one recorded in its `ranges` column. **It was
not only the first run:** any run whose compliance was *higher* than
the one already set - the 105 µA `*RST` leaves, or the previous run's -
was ranged against the old compliance the same way. Runs at the same or
a lower compliance than the one before them were unaffected. Fixed in
the driver 2026-09-16.

**A GSM hardware sweep with fewer points than a longer sweep taken
earlier since power-up came back with the longer sweep's tail appended**
- plausible readings at levels the sample was never taken to, in the
same file. Each IV run records `points_requested`; a GSM run holding
more points than that is one of these, and the points past
`points_requested` are the old ones. A sweep as long as or longer than
every earlier sweep is unaffected. Fixed in the driver 2026-09-16.

**Old 20H10 data was taken at whatever compliance and ranging `:CONF`
defaults to, not at the value selected in the dropdown.** The original
script reset it on every point. A run that never approached compliance
is unaffected; one that did was not limited where it was supposed to be.
Worth asking whoever owns that data whether anything was taken near
compliance.

**Any 20H10 4-wire data may in fact be 2-wire**, depending on what state
the instrument was left in. Concurrent measurement was never enabled by
the original, and with it off the voltage column is filled from the
source setting rather than measured. Compare against a known resistor if
it matters.

**Its buffer returns three numbers per reading**, not two — voltage,
current, resistance — regardless of being told otherwise, and it reports
two when asked. If you ever query the buffer by hand, expect three.

**High-impedance output-off is no longer the default.** Runs before this
change used high-impedance off; runs after use normal off unless the box
is ticked. It affects what happens to the sample *between* readings, not
the readings themselves, so no measured value changes — but if a rig
depended on the sample being isolated between sweeps, that no longer
happens by default. The column `output_off_mode` records which you got.

**IV sweeps taken before 2026-10-15 ran on the instrument's staircase;
later ones are stepped from the PC.** The `sweep_kind` column says
which. Only the point spacing differs - the instrument's clock then, the
PC's now.

**This is the instrument to reach for when you need to know whether you
hit compliance.**

## Open questions

- **Which OVP setting does this rig actually want?** The original pinned
  `SOUR:VOLT:PROT MIN`, which the manual defines as **20 V** — not "the
  lowest possible" — with `DEF` (210 V) commented out beside it. 20 V is
  preserved as the default, but it reads like a bench decision made for
  a reason nobody wrote down.
- **Was any data taken near compliance** under the original script? See
  above; this is a question for whoever owns the files, not for the
  code.
- **Why did the measure-voltage range not follow a bus request for
  200 V?** It followed the front panel, and the 2611A, 2635B and B2901A
  all followed the same request. Very likely `+826`: the voltage-range
  refusal found on 2026-09-16. `tools/bench_readback.py` now reads the
  error queue after every range write and takes the narrowest ranges
  first, so the next session will name the refusal if it recurs.
- **What moved the current compliance to 1 A?** It read 1 A when the
  2026-09-11 readback session reached it, where reset leaves 105 µA.
  Nothing but range changes came before — including a 1 A measurement
  range set from the front panel. The 2401 did the same; the TSP
  instruments did not. Experiments set their compliance after their
  ranges, so a run is unaffected; a manual session at the panel is not.
- **Why does this link time out at all?** Answered 2026-09-16: the
  instrument drops commands that arrive in a burst, and a dropped query
  is never answered. Not the backend - it happens on a vendor VISA too.
  Paced by `WRITE_DELAY_S`. What is still open: the smallest pause that
  works (only 5 ms was tested), and whether firmware V1.30 fixes the
  parser. The checkups that aborted in August and on 2026-09-14 fit this
  fault, and the five paced GSM checkups of 2026-09-16 all finished on
  their first attempt.
- **Can the `+824`/`+826` beep be avoided?** The driver sends a range
  and, if refused, sends it again once the compliance arrives - correct
  data, and a beep at the front panel that reads as a fault. Reading the
  compliance back first and holding the range until it fits would avoid
  the refusal, at the cost of a query in configuration on the one
  instrument where configuration queries caused this week's trouble.
  Deferred to its own change and bench check.
- **Can a desynchronised session be resynchronised at all?** Answered by
  Wave 8a: the honest answer is to end the session and reconnect, and
  that is now what happens. `viClear` on this backend was never
  recovering the stream — the 2026-08-25 report says in as many words
  that it could not be resynchronised. No recovery is attempted, because
  a recovery that works sometimes is one nobody can trust, and the
  transport latches until it is reconnected. <!-- lint-ok -->
