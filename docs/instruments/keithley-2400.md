---
type: instrument
title: "Keithley 2400"
driver_class: Keithley2400
idn: "KEITHLEY INSTRUMENTS INC.,MODEL 2400,0797936,C22   May 21 2001"
idn_confirmed: true
physical: true
maintenance: active

# --- bench facts: hand-written, and the schema requires them -------------
bench_ever: true
last_bench: 2026-11-19
bench_notes: "2026-11-19 12:23 checkup at af6a8c0, GPIB, firmware C22, nothing attached: 65 pass, 9 warn, 0 fail, 6 skip. Readings at 0 and 0.1 V, open-circuit current 22 nA, current sourcing into the 1 V limit with compliance_tripped() True, a 5-point software sweep. Burst check 10 of 10 on bursts of up to 15 writes, slowest reply 90 ms. Warnings: the five untrusted readbacks (all agreeing) and the three unmeasured floor checks. The 12:01 run at 2d72012 failed on :OUTP:ENAB 0 in reset(), which C22 does not know; dropped from the shared reset in between. Both sittings were on a second adapter (GPIB1::23); it lives on GPIB0::23"
bench_code: "b26e09712068"
bench_result: pass
bench_result_note: null
bench_revalidated: null
reading_time: "31.4 ms at NPLC 0.01 (its declared minimum), +74 ms first read - 2x"
resolution: null
best_for: "general-purpose IV and four-contact work up to 210 V, or 1 A up to 21 V"
connection: "GPIB"

# --- generated from code by tools/build_docs.py: do not hand-edit
driver: drivers/keithley_2400.py
model_ids: "['MODEL 2400']"
max_voltage_v: 210
max_current_a: 1.05
voltage_ranges_n: 4
current_ranges_n: 7
power_envelope_n: 2
sweep_kind: software
nplc_min: 0.01
nplc_max: 10
high_z_off: true
ovp: false
ovp_trip: false
remote_sense_control: true
compliance_trip: true
fleet: smu
# --- end generated ---
---

# Keithley 2400

The 200 V member of the 2400 series: the [Keithley 2401](keithley-2401.md)
with one more voltage range. It speaks the 2401's dialect, through the
same code, and runs every experiment the 2401 does - IV sweeps, Fixed
sourcing, Van der Pauw, Hall and the 4-point probe.

## How it was written

From the *Model 2400 Series SourceMeter User's Manual* (2400S-900-01,
the same PDF as the 2401's, in `manuals/2401 SMU/`) and the 2401's
commissioned driver. No probe: the command reference is one for the
whole family, and every command this driver sends has already been
checked at the bench on the 2401.

**Where the code lives.** On 2026-11-18 the 2401's driver was split in
two. Everything that speaks the dialect went into
`drivers/keithley_2400_series.py`, unchanged, and both models build on
it. Each model file holds only what is its own: identity, envelope, and
the numbers measured on that unit. An edit to the series file stales
both checkups - see
[Checkup owed](../open/checkup-owed.md).

## Identity and envelope

| | 2400 | 2401 |
|---|---|---|
| Voltage ranges | 200 mV, 2 V, 20 V, **200 V** | 200 mV, 2 V, 20 V |
| Maximum voltage | ±210 V | ±21 V |
| Current ranges | 1 µA to 1 A | the same |
| Envelope | 21 V at 1.05 A, **or** 210 V at 105 mA | 21 V at 1.05 A |

The envelope is declared as two corners, as on the
[GW Instek GSM-20H10](gwinstek-gsm20h10.md), so a run asking for more than
105 mA of compliance above 21 V is refused before anything is sent.
Above 50 V the run asks first, as on every SMU here that can get there.

It is matched on `MODEL 2400` only. A bare `2400` would match a serial
number that contains it; the 2401's longer `MODEL 2401` still wins for a
2401 whose serial does.

## No borrowed bench claims

The 2401's readbacks and floors come from sessions with that unit
(serial 4084766), and none of it was carried over. The 2400's own
session, below, earned them separately - and its current floor came out
one halving higher than the 2401's.

## Bench session, 2026-12-04 (serial 0797936, firmware C22)

`tools/bench_readback.py` and `tools/bench_envelope.py`, the latter at
100 µA / 1 V into 9958 Ω, 1 PLC
(`checkups/20261204/2400 readback.txt`, `2400 envelope.txt`).

**Readback: every subject verified.** Each of the four ranges named the
1 µA or 0.2 V range set at the front panel (reported as full scale,
1.05e-06 and 0.21) and followed two bus changes. Both compliances
refused a write ten times the maximum (`-222 Parameter data out of
range`) and kept reporting the value that survived.
`RANGE_READBACK_TRUSTED` and `COMPLIANCE_READBACK_TRUSTED` are set.

| Axis | Last level whose output changed | Zero offset | Declared |
|---|---|---|---|
| current, 100 µA range | 6.104 nA | about −1.3 nA | 16384 counts: 61 nA |
| voltage, 2 V range | 61.04 µV | about −3 to −7 µV | 32768 counts: 0.61 mV |

On both axes the level below gave the same output as the one above it,
and the walk stopped there. The envelope: 23.9 ms a reading at 0.01 PLC,
RSD 0.002% at 1 V, quantised at 10 PLC.

## Reset defaults that had to be overridden

The 2401's, by the same code: `:SYST:RSEN 1` (4-wire, as the rigs are
wired) and `:SOUR:CLE:AUTO 0` (the level held between points). See
[the 2401's note](keithley-2401.md#reset-defaults-that-had-to-be-overridden).

## First checkup, 2026-11-19

This unit runs firmware **C22** (May 2001). It failed one check: the
error queue after `reset()` held `-113, "Undefined header"`. Of the
commands sent after `*CLS`, `:SYST:RSEN` and `:SOUR:CLE:AUTO` were sent
again later in the run without an error, which leaves
`:OUTP:ENAB 0` - the output-enable line, which C22 does not know
although the manual says every 2400 has it.

The command was not doing anything: `*RST` already leaves the
output-enable line off. It was dropped from the shared reset, so both
models' checkups went stale and both are owed again. The firmware is
staying at C22.

Everything live passed: readings at 0 V and 0.1 V, current sourcing
into the 1 V limit with the trip reported, and the software sweep.

**The re-run at 12:23 passed** on the reset without it: 65 pass, 9 warn,
0 fail, 6 skip, the error queue empty after `reset()`. The nine
warnings are what a 2400 with no bench claims of its own should show -
five readbacks that agree but are not yet trusted, and the unmeasured
floors.

## Connection

GPIB, address **23** on the bench's GPIB0. The first checkup ran on a
second adapter (GPIB1) for that sitting only; the address list records
it on GPIB0, where it lives. Both models leave the factory on 24, and
the 2401 here has that.

## Not done yet

- **Over-voltage protection.** `:SOUR:VOLT:PROT` would be a hardware
  backstop on the 200 V range; `*RST` leaves it at NONE. Left for a
  change of its own, since the 2401 has nothing like it.
