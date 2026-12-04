---
type: index
title: "Instruments"
---

# Instruments

One note per driver in `KNOWN_DRIVERS`, and the bijection is a test:
a driver without a note fails the suite, and so does a note without a
driver. That is the same mechanism as the capability `LEDGER` in
`tests/test_driver_contract.py` - the cost of adding an instrument
includes deciding what to say about it, collected when the driver is
written rather than at a bench six months later.

Each note carries the same headings so they are comparable at a glance:

| Heading | Holds |
|---|---|
| Identity and envelope | the observed `*IDN?`, what it can source |
| Reset defaults that had to be overridden | the single most productive section - every driver written from a manual has had at least one |
| Decisions and deviations | why the driver does what it does |
| Bench findings | what commissioning actually caught |
| What this means for your data | what older files got wrong, and when it was put right - history the user guide leaves out |
| Open questions | linked from `open/` |

The capability comparison is not here and not hand-written: it is
generated into `docs/guide/instruments/index.md` from the driver classes
and the notes' frontmatter. Each instrument's operator page beside it is
written by hand; see [the documentation site](../workflow/documentation-site.md#the-user-guide).

## The notes

- [Keithley 2401](keithley-2401.md) - general-purpose, 21 V
- [Keithley 2400](keithley-2400.md) - the 2401's dialect with a 200 V range
- [Keithley 2611A](keithley-2611a.md) - TSP, matched V/I conversion
- [Keithley 2635B](keithley-2635b.md) - TSP, measures to 100 pA
- [Keithley 487](keithley-487.md) - picoammeter and 505 V source; voltage only, no `*IDN?`
- [Keithley 236](keithley-236.md) - 110 V / 100 mA SMU, 10 fA resolution; measures only what it does not source, no `*IDN?`
- [Keysight B2901A](keysight-b2901a.md) - highest current; self-energising out of reset
- [Keysight U2722A](keysight-u2722a.md) - permanently 4-wire, 14-bit, slow slew
- [GW Instek GSM-20H10](gwinstek-gsm20h10.md) - per-quantity compliance, over-voltage protection
- [Undalogic miniSMU MS01](undalogic-minismu.md) - driven through a library, not a wire protocol
- [Dummy SMU (demo mode)](dummy-smu.md) - simulated
- [Multicomp Pro 72-13200](multicomp-72-13200.md) - electronic load; sinks only
- [Aim-TTi TSX3510P](aimtti-tsx3510p.md) - power supply, 35 V / 10 A; by invitation only
- [Aim-TTi TSX1820P](aimtti-tsx1820p.md) - power supply, 18 V / 20 A; shares the 3510's driver
- [Keithley 6485](keithley-6485.md) - picoammeter; measures only, refused by every window
- [Keysight 34401A](keysight-34401a.md) - multimeter; measures only, refused by every window
- [Keysight B2987A](keysight-b2987a.md) - electrometer; voltage only, to 1000 V with the interlock
- [Multicomp Pro MP710772](multicomp-mp710772.md) - electronic load, 40 A / 500 W; sinks only
- [TDK-Lambda Z36-24](tdk-lambda-z36-24.md) - power supply, 36 V / 24 A; USB only

## The pattern worth carrying forward

Three of these drivers were written from a manual with no original
script behind them, and **each one audited the drivers that came
before it.** The GSM's sentinel handling, then the B2901A promoting it
to `BaseSMU`, then the 2635B finding that no driver had ever set
`format.asciiprecision`.

A new driver written carefully is the most reliable audit of the
existing ones this project has. Budget for that when adding the next
one: the findings will not all be about the new instrument.
