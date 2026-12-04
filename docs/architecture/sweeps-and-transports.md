---
type: reference
title: "Sweeps and transports"
---

# Sweeps and transports

Two seams that both exist for the same reason: the layer above should
not have to know which instrument is underneath.

## Sweeps

Some instruments sweep on their own timebase; the rest are stepped from
the host. `BaseInstrument` owns the software sweep, and a driver that has a
hardware one overrides it. `SWEEP_KIND` declares which, and **every run
records it in the CSV.**

That column is not bookkeeping. A hardware sweep's point spacing comes
off the instrument's clock; a software sweep's comes off host and bus
latency, which depends on what else the machine was doing. They are not
equivalent measurements, and a file that does not say which it was
cannot be compared with one that does.

The 2611A ran a hardware sweep until 2026-10-15, through a TSP sweep
factory polled for progress. It was retired because the instrument did
not answer the poll until the sweep had finished, so a sweep longer than
the poll's 5 s window stopped the link - and while the poll waited, Stop
and output-off could not reach the instrument either. A hardware sweep
is only worth having if its progress can be asked about while it runs.
The GSM-20H10's staircase was retired the same day: its progress query
also waited for the sweep to end, so even with that wait sized to the
sweep, Stop could not reach the instrument until it had finished.
The miniSMU's onboard sweep is **voltage-only**, so a current sweep falls
back to software on the same connection — the first instrument where two
datasets from one box can honestly disagree about `sweep_kind`.

Two hardware sweeps are deliberately not wired up — the 2635B's and the
B2901A's — on the grounds that the GSM's cost three separate bench-found
deviations that no offline test could reach. The inherited software
sweep reads back every level it sources, so the measurement is sound and
only the timing is host-dependent. Upgrading either is one file, and
nothing in `experiments/` changes.

**Anything a sweep changes, a sweep must put back.** See
[State left behind by a sweep](../faults/13-state-left-by-a-sweep.md).

## Transports

`smuniversal_lab_suite/core/transports/base.py` is the contract: open, write, read, query,
clear, and a `connection_key()` that [Instrument ownership](ownership.md) locks on.

**A transport is a state machine, not a pipe.** It has health. Once an
exchange has failed part-way it latches into a desynchronised state and
`query()` refuses rather than returning a string that would be
well-formed and answer the previous command. Only a reconnect clears it.

`write()` stays permitted in that state, deliberately: a write never
reads, so it cannot be one behind. Every driver's `output_off()` is a
write, and that asymmetry is what lets a poisoned session still
de-energise its sample. What a write cannot do is *confirm* anything,
because confirming means querying.

The assumption worth naming is **request/response**. One command, at
most one reply, in order. Everything above the transport depends on it,
and three things have broken it:

- **A timed-out query is not a self-contained failure.** The late reply
  sits in the output buffer and the next query collects it, putting the
  session one command out of step. One slow reading on a 2401 became
  three consecutive failures and a warning. The transport now latches
  instead; `clear()` used to be the recovery for this and is teardown
  housekeeping only, because its return value says a device-clear call
  did not raise, which is a different question from whether the stream
  is back in step.
- **TSP has no query punctuation.** A 2600B replies when the script
  calls `print()`, so a tool deciding what to read by looking for `?`
  sends every `print(...)` as a write and reads the previous line's
  answer thereafter — see
  [A diagnostic tool with the fault it diagnoses](../faults/20-a-tool-with-the-fault-it-diagnoses.md).
- **A library is not a wire.** The miniSMU's documented interface is a
  Python package that opens the port itself, so `MiniSMUTransport` wraps
  an object rather than moving text. Its `_write`/`_read` raise; only
  `*IDN?` is mapped, to keep auto-detection on the same path as every
  other instrument.

`VisaTransport` scans **every** VISA backend and merges the results for
listing, falling through at connect. A vendor library and pyvisa-py do
not enumerate the same instruments, and the symptom is an instrument
plugged in, powered on, and simply absent from the dropdown —
deviations 35 and 36. `tools/visa_doctor.py` is the diagnostic for
exactly that.

### What the scan asks for, and what the dropdown shows

`VisaTransport` asks each backend for GPIB, USB and serial resources by
name rather than for `?*`, and **nothing searches the network**. Nothing
on this bench is on it.

The patterns alone were not enough. A vendor VISA applies a pattern
before it searches, but pyvisa-py asks every interface it supports for
its resources and filters by the pattern only afterwards - so its TCP/IP
discovery, a UDP broadcast on every network interface plus an mDNS query
for HiSLIP, ran on every refresh whatever was asked for. That is what
made a refresh slow, what printed the `psutil` and `zeroconf` warnings,
and what once put an arbitrary address from the subnet in the dropdown.
`silence_network_discovery()` replaces the listing of pyvisa-py's TCP/IP
session classes with an empty answer before any backend is asked.

Only listing is replaced. A LAN instrument's address typed into the box
is still opened as written; it just never appears in the list by
itself. `tests/test_no_network_scan.py` fails if a refresh reaches for a
socket.

What comes back is then filtered and labelled by
[`core/addresses.py`](core-modules.md): every GPIB address is kept,
because the adapter is this bench's own; USB and serial addresses are
kept when their bus ids say they are an instrument, which is what
removes the phantom `ASRL1`/`ASRL3` motherboard ports. Known addresses
are shown as `Keithley 2401 - GPIB0::24::INSTR`. **All addresses**
turns the filter off for a borrowed instrument.

A serial instrument is matched by **what the device is, never by which
COM number it landed on**: the same miniSMU is COM5 here and COM12 on a
laptop. In order, a port is named by its USB vendor and product ids, by
what it says about itself in its descriptors - `miniSMU`, `Undalogic`,
`Multicomp` - and failing both by the description the host has for it,
so an Arduino on a generic CH340 bridge is kept and is not given an
instrument's name. Nothing opens a port to find out: opening one toggles
DTR, which resets an ESP32-based device like the miniSMU, and a dropdown
refresh must never do that to an instrument in use.

A connect teaches the list. What answered `*IDN?` is remembered for the
session - a serial device by its USB identity, so the name follows it to
another port or another machine, and anything else by its address - and
that outranks the tables below, which are somebody's note about how
things were plugged in last time.

The names come from a table of this bench's wiring, read off the
commissioning reports in `checkups/`. It is a label only - what
identifies an instrument is still its `*IDN?` reply at connect, and a
mismatch is refused there - so a re-addressed instrument shows the wrong
name until the table is edited, and measures correctly regardless.

`NIUSBGPIBTransport` is intentionally **not another VISA backend**. It is an
explicit opt-in path for a genuine NI GPIB-USB-HS using PyUSB/libusb directly.
Normal startup still selects and scans `VISA`; the direct adapter is probed only
after the operator selects **NI GPIB-HS**, and a GPIB-looking address passed to
`smu_checkup.py` still infers `visa` unless `--transport gpib-hs` is stated.
That makes a change of hardware stack visible rather than a silent fallback.
The third-party package is part of every install but imported only at connect time.
Its current 0.1.0 scope is primary addressing and synchronous write/read/query:
no secondary addresses, SRQ, serial poll, parallel poll, or multi-controller
sharing. On Windows, 0.1.0 also needs an explicit IFC pulse after controller
initialisation before it can issue command bytes; without it a genuine adapter
returned `NO_BUS`. It has been commissioned on Windows against a B2901A, all
three checkup tiers; what remains open is listed from
[Direct NI GPIB-USB-HS transport](direct-gpib-usb-hs.md).

The direct path still has to obey the transport timeout contract. Upstream
0.1.0 exposes GPIB/USB timeout values only as controller fields, so the adapter
temporarily changes those fields around `_read(timeout_s)` and the
dependency is pinned exactly. `clear()` closes and reopens the USB controller
and sends an IEEE-488 Selected Device Clear; if that recovery fails it marks
the transport disconnected rather than allowing later checks to look
independent when they may not be.

`NullTransport` is demo mode, and it goes through the **real** connect
path: it answers `*IDN?` with a dummy identity and the registry resolves
it like anything else, so demo exercises the threading and
dropdown-refresh code rather than bypassing it.
