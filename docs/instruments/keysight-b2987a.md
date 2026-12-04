---
type: instrument
title: "Keysight B2987A"
driver_class: KeysightB2987A
idn: "Keysight Technologies,B2987A,MY54320335,2.0.1608.8800"
idn_confirmed: true
physical: true
maintenance: active

# --- bench facts: hand-written, and the schema requires them -------------
bench_ever: true
last_bench: 2026-11-18
bench_notes: "2026-11-18 14:20 at d6e9ced over USB, nothing attached, the fixture's interlock closed: 44 pass, 4 warn, 0 fail, 16 skip. Output-on switched the ammeter input on and confirmed it before the output; the checkup ended with INP 0, so the Ammeter light goes off. compliance_tripped() False with the output off. Warnings: the unmeasured voltage floor (twice) and the two untrusted range readbacks. Earlier runs the same day at 6671b9a and 13b944f found the checkup's readback fault, the flag before a first reading and the input left on"
bench_code: "c80c17a25875"
bench_result: pass
bench_result_note: null
bench_revalidated: null
reading_time: "about 34 ms per reading at 1 PLC on 50 Hz mains, autoranged or fixed (probe, 2026-11-18); 1.4 s with the automatic aperture *RST leaves on"
resolution: null
best_for: "femtoamp currents and very high resistance, sourcing up to 21 V, or 1000 V with the interlock fixture - IV sweeps and fixed-voltage traces only"
connection: "USB (USB-TMC)"

# --- generated from code by tools/build_docs.py: do not hand-edit
driver: drivers/keysight_b2987a.py
model_ids: "['B2987A']"
max_voltage_v: 1000
max_current_a: 0.02
voltage_ranges_n: 2
current_ranges_n: 11
power_envelope_n: 0
sweep_kind: software
nplc_min: 0.0006
nplc_max: 100
high_z_off: false
ovp: false
ovp_trip: false
remote_sense_control: false
compliance_trip: true
fleet: smu
# --- end generated ---
---

# Keysight B2987A

An electrometer: a femtoammeter with a voltage source beside it, on
separate terminals. It measures current from a few femtoamps to 20 mA
and sources up to ±1000 V, and like the
[Keithley 487](keithley-487.md) it does nothing else that this suite
uses: it cannot source a current, and its voltmeter is a separate ±21 V
input, not the source terminals. It joins the SMU fleet as a
voltage-only source-measure unit, not as a fleet of its own - see
[An SMU that sources one quantity is still an SMU](../architecture/devices.md#an-smu-that-sources-one-quantity-is-still-an-smu).
It runs IV sweeps in voltage mode and Fixed sourcing; the four-contact
experiments refuse it at Connect.

## How it was written

From the *B2980 Series SCPI Command Reference* and one probe sitting,
`tools/bench_b2987a.py`, on 2026-11-18 at e6461a7 (report
`checkups/20261118/bench_B2987A_20261118_121508.md`). The commands it
sends, the ranges and the reset values are in
[B2987A command summary](../reference/manuals/b2987a-commands.md).

## Connection

USB, as `USB0::0x0957::0xD618::<serial>::INSTR`; the address list names
it from those ids. It answers `*IDN?`, so it is found without choosing a
driver. GPIB is off at the factory. No battery is fitted on this bench's
unit. Mains 50 Hz.

## What the probe found

- **A level the range in force cannot hold is refused, and the old one
  stays.** `-222`, level unchanged, range unchanged. That includes the
  one-sided 1000 V ranges: −5 V on +1000 V, and +5 V on −1000 V.
- **The range cannot change with the output on**, even at 0 V: `+213
  "Output relay must be off"`, and the output stays on, on the old range.
- **With the interlock open, a level above 21 V is refused when it is
  set**: `-222 "Data out of range; Interlock open"`. The interlock was
  open for the whole sitting.
- **The source holds its current limit; it does not trip.** Through
  323.4 Ω at 10 V it stayed on, held about 25.5 mA (8.24 V across the
  resistor), set status bit 8, and queued no error.
- **With the ammeter input off, a reading is a plausible number**:
  `+2.6E-11 A`, and the input stays off. `*RST` leaves it off.
- **`*RST` does not reset the element list** - eight elements, so a
  driver that relied on reset would parse voltage as current. It leaves
  automatic aperture on (1361 ms a reading against 34 ms at 1 PLC), and
  the low terminal common.
- **Floating, the low terminal returns no current** through the
  ammeter (about 3E-11 A where 5 µA flows with it common).
- Through 0.9978 MΩ, the current matched V/R within 0.1-0.5% at ±1, 5
  and 10 V, and a positive voltage reads as a positive current. It had
  settled by the first 1 PLC reading after a 0 → 10 V step.
- The integration time takes any value (0.5 PLC read back 0.5); a
  current range request snaps up to the next range.
- With no battery, `SYST:BATT?` queues `-241 "Cannot detect battery"`.

## What the driver does with it

**Ranges.** A run inside 21 V goes on the 20 V range. Beyond it, the
1000 V pair, and the interlock is asked first: open, the run is refused
before anything is energised. The ranging plan carries a magnitude, not
a sign, so the driver picks the side of the pair level by level. When a
sweep crosses from one side to the other with the output on - −100 V to
+100 V, say - it takes the source to 0 V, switches the output off (0 V,
then the relay opens), changes range, switches it on again at 0 V, and
then sets the next level. Decided 2026-11-18: two steps, switched at 0
V. The sample sees 0 V on both sides of the switch and floats for the
relay's operation. A level between −1 V and +1 V is reachable on either
side and switches nothing. On the 1000 V ranges each reading also asks
the interlock, so a lid opened mid-run stops the run.

**Compliance.** No command sets one. The compliance is a menu of the
two limits the source holds: 20 mA on the 20 V range and 1 mA on the
1000 V pair (decided 2026-11-18: wired as a compliance like every other
SMU's, though it is really the range's). 20 mA is first, so a fresh form
defaults to it. 20 mA with a level beyond 21 V is refused at Run, and 1
mA on the 20 V range when the run starts: either would record a
protection the sample did not have. Nothing is sent. A reading at the
limit is flagged from status bit 8. The compliance does not choose the
measurement range, which is autoranged.

**Reset.** `*RST`, then every setting stated: low terminal common,
output-off NORM, 20 V range at 0 V, current only, automatic aperture
off at 1 PLC, autorange, filters and null off, the instrument's settling
waits on (decided 2026-11-18), ASCII `CURR,STAT`, and the input on,
last. The input, output, low terminal, aperture and element list are
read back, and the error queue drained; any of them wrong refuses the
connect.

**Readings.** One `MEAS?`, the current and its status word. An overflow
is no reading. The run's source delay is a wait before each `MEAS?`.

**Off** is `SOUR:VOLT 0`, then `OUTP 0`: 0 V and the relay open.

## The first checkups

2026-11-18 at 6671b9a, nothing attached, once with the interlock open
and once with the fixture's interlock closed. The interlock read open,
then closed, and with it closed the 1000 V range was taken without an
error.

- **One failure, the checkup's own.** With the interlock closed the
  source range readback reported a SAFETY failure: asked 0.1 V, the
  instrument on its 1000 V range. The checkup had read the range while
  its all-AUTO plan was still in force - it relied on an earlier step to
  put the probe plan back, and that step stops early on a driver with no
  compliance readback. With the interlock open AUTO is the 20 V range,
  which holds 0.1 V, so the first run passed by luck. The readback now
  puts its own plan in force.
- **`compliance_tripped()` answered None before a first reading**, so
  the checkup called it unimplemented. It now takes a reading when it
  has none.
- Readings at the checkup's 0.0006 PLC: 14 ms each, and up to 90 nA of
  noise at open circuit - the shortest aperture, not a fault.

A third run at 13b944f, interlock closed, passed: 44 pass, 4 warn, 0
fail, the flag answering False with the output off.

**The ammeter input stayed on after it** - the front panel's Ammeter
light still green - because nothing ever switched it off: the checkup
ends with a reset, which switches it on, and the app's disconnect had
nothing for it. Off, the input's centre conductor is tied to circuit
common, which is the state to rewire in. And the front-panel switch
turns it off even under remote, after which a reading is the plausible
input-off current. So the input now goes off at disconnect and at the
end of a checkup (`release_front_panel()`), and on again, confirmed, at
every output-on.

A fourth run at d6e9ced, interlock closed, passed the same way - 44
pass, 4 warn, 0 fail - with the input switched on and confirmed before
the output, and `INP 0` the last command sent. Nothing is owed.

## Bench session, 2026-12-04

**Readback: both ranges verified** (`tools/bench_readback.py`,
`checkups/20261204/B2987A readback.txt`). The current range named 2 nA
set at the front panel and followed 2 pA and 20 pA over the bus. The
source range named +1000 V set at the front panel (Meter view, Spot
Source Range) and followed 20 V and 1000 V over the bus - the second
bus leg going back to the hand-set range, since the source reads back
two ranges. `RANGE_READBACK_TRUSTED` is set.

**The voltage floor is not declared.** `tools/bench_envelope.py --axis
voltage`, 9958 Ω from Voltage Source HI to the ammeter input, the
current read through the load: the sign followed down to 3.9 mV and not
at 2.0 mV, with an offset of about +2.8 mV that held from 1 V down. That
offset is about 280 nA through the load, and the walk had the ammeter on
its 20 mA range - the tool ranges the measurement to the compliance,
and the 20 V range holds 20 mA - so it is more likely the ammeter's
offset on that range than the source's. Declared as counts it would also
scale to 1.9 V on the 1000 V range. The axis stays `unmeasured` until a
walk with the ammeter on a range that carries the bias.

## Not done yet

- **A sweep through zero beyond 21 V on a real sample**: an IV sweep
  from the app, −50 V to +50 V into a 1 GΩ resistor in the fixture at
  the 1 mA compliance. It exercises the switch at 0 V, the interlock
  asked on each reading, and whether `ZERO_HOLD_S` is long enough.
- **The ammeter's own over-current emergency.** The source holds about
  25.5 mA and the ammeter's top range is 20 mA, so a shorted sample in
  the normal wiring may set it off, switching the source off and asking
  for `*TST?`. Not provoked on purpose.
