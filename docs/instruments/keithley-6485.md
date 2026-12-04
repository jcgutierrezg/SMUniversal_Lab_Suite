---
type: instrument
title: "Keithley 6485"
driver_class: Keithley6485
idn: "KEITHLEY INSTRUMENTS INC.,MODEL 6485,1120259,B04   Jun 20 2006 16:11:55/A02  /E"
idn_confirmed: true
physical: true
maintenance: active

# --- bench facts: hand-written, and the schema requires them -------------
bench_ever: true
last_bench: 2026-12-01
bench_notes: "2026-12-01 re-run at c164cfb317cb (13:17), GPIB1::14 while the bench was being set up (the unit's own address is GPIB0::14), nothing attached, firmware B04/A02: 71 pass, 0 warn, 0 fail, 2 skip. The eleven readback warnings of the 2026-11-30 first session are gone, since the integration-time and range readbacks were trusted on that session's evidence and the probe script's. The two skips are the absent terminal switch and function query. Burst check 10 of 10 on bursts of up to 22 writes, no pacing; a pause after a reading left no error. 25 ms a reading at 0.01 PLC with autozero and autoranging; 0.34 s at 5 PLC against 0.60 s expected. Open input -59 fA at 1 PLC"
bench_code: "2c506c1bf283"
bench_result: pass
bench_result_note: null
bench_revalidated: null
reading_time: "11 ms at NPLC 0.01 without autozero (open input, probe 2026-11-30); 75 ms at 1 PLC and 0.33 s at the reset 5 PLC with autozero, 34 ms and 0.13 s without - a 50 Hz mains"
resolution: "5.5 digits; 10 fA on the 2 nA range (manual)"
best_for: "nothing yet - a driver only, refused by every window until a role for a picoammeter is decided"
connection: "GPIB0, address 14 (the factory setting)"

# --- generated from code by tools/build_docs.py: do not hand-edit
driver: drivers/keithley_6485.py
model_ids: "['MODEL 6485']"
max_voltage_v: 220
max_current_a: 0.021
voltage_ranges_n: 0
current_ranges_n: 8
power_envelope_n: 0
sweep_kind: software
nplc_min: 0.01
nplc_max: 5
high_z_off: false
ovp: false
ovp_trip: false
remote_sense_control: false
compliance_trip: false
fleet: meter
# --- end generated ---
---

# Keithley 6485

A 5½-digit picoammeter: one BNC input, current only, from 20 fA to
21 mA on eight ranges. It has no voltage source and no voltmeter. It
sets nothing.

That is what puts it in the **meter** fleet beside the
[34401A](keysight-34401a.md), and not in the SMU fleet with the
[487](keithley-487.md) and the [B2987A](keysight-b2987a.md). Those two
are picoammeters as well, but each has a voltage source beside its
ammeter and answers every question of the voltage half of the SMU
contract. The 6485 answers none of them. See
[A meter sets nothing](../architecture/devices.md#a-meter-sets-nothing).

**Driver only, for now (decided 2026-11-19).** Every experiment refuses
it at Connect, with the meter's own reason. The role a picoammeter is
for - in series with a source, reading the current far below what an
SMU resolves - needs an experiment that drives a source and a meter
together, which none does yet, and is its own discussion.

Joining as a current meter made `BaseMeter` read current as well as
voltage: a pair of range methods, `set_voltage_range()` and
`set_current_range()`, and a neutral layer the checkup uses so it does
not care which quantity a meter reads. That changed `base_meter.py`, so
the 34401A read stale until its re-check on 2026-12-01.

Written from the *Model 6485 Picoammeter Instruction Manual* (2001)
before the unit had been asked anything, then checked against it with a
probe script on 2026-11-30 (see [Bench answers](#bench-answers-2026-11-30)).
The command and reset tables it was written from are in
[6485 command summary](../reference/manuals/6485-commands.md).

## Identity and envelope

**`*IDN?` is answered, so it is auto-detected.** The manual gives
`KEITHLEY INSTRUMENTS INC.,MODEL 6485,<serial>,<firmware>`. `MODEL_IDS`
matches on `MODEL 6485`, which no other reply contains - the 6487, a
6485 with a voltage source, says `MODEL 6487`. This unit's reply is in
`idn` above (measured).

**The GPIB language has to be SCPI** (or 488.1, which still takes SCPI
commands). The third choice, DDC, emulates the old Model 485, and in it
`*IDN?` is never answered, so Connect latches the link. If Connect
hangs, check *COMM → CONFIG* on the front panel first. Changing the
language resets the instrument. RS-232 is SCPI only.

GPIB address 14 from the factory, and this lab's unit is left there, on
`GPIB0::14`. Only one of GPIB and RS-232 is enabled at a time, chosen in
the COMM menu.

| | |
|---|---|
| Current ranges | 2 nA, 20 nA, 200 nA, 2 µA, 20 µA, 200 µA, 2 mA, 20 mA; 5% over-range |
| Resolution | 10 fA on 2 nA, a decade coarser per range |
| Accuracy (1 year) | 0.4% + 400 fA on 2 nA; 0.1% + 1 µA on 20 mA |
| Integration time | 0.01 to 5 power-line cycles at 50 Hz (6 at 60 Hz), continuous; the unit also takes 6 and 10 (measured) |
| Voltage burden | under 200 µV, under 1 mV on 20 mA |
| Input limits | 220 V peak, 21 mA; input LO within 42 V of chassis |

`LIMITS` holds the input's ratings, not a source envelope: a meter has
none.

## What this means for your data

Nothing yet, because no window will take it. When a role arrives, these
are the facts it will have to carry:

- **Zero check makes every reading look fine.** With zero check on, the
  input is shunted to low inside the meter and every reading is the
  meter's own offset, not an error. Measured: about +70 to +80 pA
  shunted, against tens of femtoamps with the input open. `*RST` leaves
  it **on**. `reset()` turns it off as its last command and the checkup
  reads it back. In a circuit that carries picoamps, nothing in the
  data tells a shunted input from a connected one.
- **Zero check goes back on at the end.** The manual says to leave it on
  while connecting or disconnecting the input, so disconnecting in the
  app, or the end of a checkup, turns it on. Switching it either way
  puts a short transient on the input through an internal resistance:
  11 MΩ on the nA ranges, down to 500 Ω on the mA ranges.
- **Autozero triples the reading time.** It is on by default, and the
  manual says to switch it off only briefly, because the zero and gain
  references drift without it. Measured: 0.33 s against 0.13 s a
  reading at 5 PLC, 75 ms against 34 ms at 1 PLC.
- **The source in series has to stay under about 20 mA.** 21 mA or
  220 V peak damages the input. On the 2 mA and 20 mA ranges, more than
  60 V across the input switches it from a current limit to a 1-3 MΩ
  input (OVRVOLT on the display). Whatever role pairs it with a source
  has to set that source's compliance accordingly.

## Reset defaults that had to be overridden

`*RST` leaves zero check **on**. `reset()` sends `SYST:ZCH OFF` as its
**last** command, after everything that shapes a reading.

`FORM:ELEM READ` is sent so `READ?` answers one number. `*RST` leaves
all four elements (reading, units, timestamp, status): measured, a
reading then arrives as `+6.765091E-11A,+3.406543E+01,+5.120000E+02`.

Measured `*RST` state on this unit: zero check on, zero correct off,
`FORM:ELEM` `READ,UNIT,TIME,STAT`, autorange on (on the 200 µA range,
limits 2.1 nA and 21 mA), 5 PLC, autozero on, line frequency 50, median
and averaging filters off, mX+b and Rel off with a Rel value of 0, one
arm and one trigger, no trigger delay. All as the manual's table.

Every other reset default is sent explicitly too, so that no reading
depends on a setting nobody sent (fault 17): autorange with its limits
at 2 nA and 20 mA, 5 PLC, autozero on, median and averaging filters off,
mX+b off, Rel off, zero correct off, one immediate arm and trigger, no
trigger delay.

Rel (`CALC2:NULL:STAT OFF`) and zero correct (`SYST:ZCOR OFF`) matter
most of those. A Rel value, or an acquired zero, left on by the last
person subtracts from every reading without a word, and the reset table
is not clear that `*RST` clears either.

## Decisions and deviations

- **No zero correct (decided 2026-11-19).** As for the 487: zero check
  off at reset, back on at release, and no zero-correct step until a
  bench shows the offset matters. It would cost a sequence at every
  reset (zero check on, set the range, trigger, acquire, zero check off)
  and a re-zero whenever the range moves down.
- **The integration time is clamped, not snapped.** The 6485 takes any
  value from 0.01 to 5 PLC, so a request outside that span is moved to
  its nearer end and anything inside it is sent as asked. The
  specifications page says 50 PLC at 50 Hz; the SCPI table says 5. The bench
  took 6 and 10 PLC and refused 0.005 (−222); 50 is untried, so 5 stays
  the ceiling until a probe asks for 50 and 51.
- **A fixed range is sent after `RANG:AUTO OFF`**, rather than relying
  on the range command to switch autorange off by itself. Measured: it
  does switch it off by itself, so the extra command is belt and
  braces, and costs nothing.
- **The range is read back as its name (measured 2026-11-30).**
  `CURR:RANG?` answers the range's 105% full scale, `2.100000E-06` on
  the 2 µA range, which the 1% readback comparison would take for a
  different range. `read_current_range()` maps a reply at a range's
  name or its full scale to the name, and returns anything else as it
  came, so a wrong range still fails.
- **The readbacks are trusted (2026-11-30).** Integration time and
  range, on evidence other than the command each followed: a refused
  integration time or range left the query on the value that survived,
  `CURR:RANG 3E-9` read back the 20 nA range the meter chose, a fixed
  range turned the autorange query off by itself, and reading times
  tracked the integration time. The range evidence is the thinner: no
  range was shown by an overload, which needs a current at the input.
- **The read timeout grows with the integration time**, as the 34401A's
  does. At 5 PLC with autozero and autoranging a reading is about 0.6 s
  by the driver's arithmetic, and measured 0.33 s. The first reading
  after zero check goes off took 1.15 s, still inside the 3 s floor.
- **A units suffix is stripped.** If the units element were ever in
  force, the reading would arrive as `+1.234E-12A`; the parse tolerates
  it. Several elements are refused rather than guessed at.
- **`output_off()` sends nothing**, because there is nothing to switch
  off. It succeeds, since every exit path calls it. Every source method
  refuses.
- **Refused at Connect by every window**, as the 34401A is: it has
  nothing it can be told to hold, so it fails
  `supports_setting_a_level()`, which every experiment's `source` role
  requires. A caveat, `measures_only`, did this until 2026-12-03.

## Bench answers (2026-11-30)

Questions 1 to 8 the manual left open, asked by
`probes/6485-first-session.txt` through `tools/scpi_console.py`, with
nothing connected to the input. Probe scripts are not committed. The
probe ran on `GPIB1::14` while the bench was being set up; the unit's
own address is `GPIB0::14`.

| Question | Answer |
|---|---|
| What does `*IDN?` say? | `KEITHLEY INSTRUMENTS INC.,MODEL 6485,1120259,B04 Jun 20 2006 16:11:55/A02 /E`; `SYST:VERS?` 1996.0 |
| What does `*RST` leave? | As the manual's table: see [Reset defaults](#reset-defaults-that-had-to-be-overridden) |
| What does a reading with zero check on look like? | +68 to +80 pA; with it off, the same open input reads −50 to −71 fA |
| Does `READ?` return a Rel'd reading? | No. With a 1 nA Rel on, `READ?` gave −56 fA and `CALC2:DATA?` gave −1.000 nA |
| Is an integration time above 5 PLC accepted? | 6 and 10 are; 0.005 is refused (−222). 50 is untried |
| Does a fixed range switch autorange off by itself? | Yes. 3 nA lands on the 20 nA range; 50 mA is refused (−222) and leaves the range as it was |
| How long is a reading? | With autozero: 129 ms, 75 ms and 334 ms at 0.01, 1 and 5 PLC. Without: 11 ms, 34 ms and 128 ms. The mains is 50 Hz |
| How long does `*RST` take? | The next query was answered within 5 ms: no hold on the bus |

Also seen: `CURR:RANG?` answers the range's full scale, not its name
(see [Decisions](#decisions-and-deviations)), and `SYSTem:BOGus` gives
−113, as the checkup expects.

The first checkup, the same day, answered the two the probe left:

| Question | Answer |
|---|---|
| Does a quiet bus after a query raise an error? | No |
| Does an unpaced configuration block drop commands? | No: 10 of 10 bursts answered, up to 22 writes each, the slowest reply 116 ms. `WRITE_DELAY_S` stays zero |

It also read an open input at −60 fA (1 PLC) and −82 fA (5 PLC), and
between −3.4 pA and +0.1 pA at 0.01 PLC. The first reading after
`reset()` took 0.43 s at 1 PLC, the settle after zero check goes off.

## Open questions

1. **Is 50 PLC accepted?** Only if a longer integration time is ever
   wanted: two lines of probe, `CURR:NPLC 50` and `CURR:NPLC 51`.
