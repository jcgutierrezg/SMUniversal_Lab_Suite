---
type: bench
title: "Running a checkup"
---

# Running a checkup

A checkup tries every command the software relies on against the real
instrument and writes down what it found. Run one before trusting an
instrument: a new one, one that has been moved, one whose data looks odd,
or one whose page says it needs a re-check. It takes about three minutes.

## Before you start

- **Disconnect everything from the outputs.** The checkup sources real
  voltages and currents and expects an open circuit. It asks you to
  confirm before it switches anything on.
- **Close any measurement window** that is connected to the instrument.
  Only one program can hold an instrument at a time.

## Running it

The checkup runs in PowerShell rather than from a window. Open the
suite's folder in File Explorer, type `powershell` in the address bar and
press Enter: PowerShell opens in that folder.

Try it once without an instrument, to see what it does:

```powershell
uv run tools/smu_checkup.py --demo
```

Then find the instrument's **address**: the text the suite uses to reach
it. It is shown in a measurement window's **Address** list, or list
every address the PC can see with:

```powershell
uv run tools/smu_checkup.py --list
```

An address looks like `GPIB0::23::INSTR` (a GPIB instrument at address
23), `USB0::0x0957::0x4118::MY62030002::INSTR` (a USB instrument) or
`COM5` (a USB serial one). Then run the checkup on it:

```powershell
uv run tools/smu_checkup.py --address GPIB0::23::INSTR --trace
```

A serial instrument also needs its connection named:
`--transport serial`. An instrument too old to say what it is - the
**Keithley 487** or **236** - needs its model named, as you would choose
it at Connect:

```powershell
uv run tools/smu_checkup.py --address GPIB0::22::INSTR --driver "Keithley 487" --trace
```

## Reading the result

It prints a summary at the end, and writes a full report to the
`checkups` folder inside the suite's folder: a `.md` file you can open in
any text editor, and a `.json` file beside it for the software. Keep the
report. It can be compared with the next one.

- **No failures:** the instrument does what the software expects.
- **Warnings:** read each one. Most are worded to be acted on, and some
  only mean that something was connected to the outputs.
- **Failures:** do not measure with that instrument until it is
  understood. Pass the report to whoever looks after the suite.
  Recording it in the documentation is described in
  [A commissioning round](../../workflow/commissioning-round.md#recording-a-checkup).

## Why it exists, and why the test suite is not a substitute

The software has a large automated test suite, and it passes. It cannot
tell you whether an instrument agrees with what the driver believes
about it — that is a different question, and it is where **half the
faults this project has found** came from.

They are all the same shape: an instrument disagreeing with a reasonable
assumption, rather than code disagreeing with itself. A command accepted
and ignored. A setting that only applies before something is armed. A
compliance clamped to a range nobody had widened yet. **None of them
raised an error**, and none of them were reachable without an instrument
attached.

## What "checked" means, and when it stops being true

A driver is only *commissioned* while the code that was checked is the
code that is running. Change the driver and the checkup's answers were
about software that no longer exists.

That is derived automatically — [checkup-owed](../../open/checkup-owed.md) compares a
digest of each driver's code against the one recorded at its last checkup — so
it is never a matter of anyone remembering. If an instrument's page carries
the warning **"The software for this instrument has changed since it was
last checked against it"**, that is what it means: the measurement may well be fine,
and nobody has confirmed it.
