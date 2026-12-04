---
type: state
title: "Known technical debt"
---

# Known technical debt

Recorded so it is not rediscovered as a surprise. **This file answers
one question: what is still wrong?**

**A resolved item is deleted from this file**, once `CHANGELOG.md`
records it. It is not marked "Closed" and left in place - the changelog
already answers *what was fixed*, with the date and the reasoning.
Closed entries left here had grown to roughly half the file, which is
how a page meant to be read before starting work becomes a page nobody
reads.

The exception is an item whose resolution changed what it is rather than
removing it. Those are rewritten, not deleted, and say what changed.

## How to read the impact column

Sorted within each table by impact, so the top of a table is where to
start.

| Grade | Means |
|---|---|
| **safety** | could leave hardware energised, or a sample protected by a limit nobody chose |
| **data** | could produce, preserve or lose a wrong number |
| **evidence** | a clean report means less than it says - "none observed", not "none" |
| **correctness** | the software does the wrong thing, visibly |
| **maintenance** | cost and churn, not risk |

## Instruments

| Item | Impact | Evidence | Next action | Validation needed | Status |
|---|---|---|---|---|---|
| **A sub-count source level is unguarded on every axis nobody has measured.** Below one count of the active range, is the output residue with uncommanded sign, as it is on the U2722A? The U2722A refuses it on both axes; the GSM-20H10, 2401, 2611A, 2635B and B2901A refuse it on the current axis. | safety | Deviation 54 refuses a level below ten counts of the active range on the U2722A, after the bench established that `-1 µA` and `+1 µA` produced the same output on R120mA, and that during the commissioning round the residue pointed the wrong way and drove the output to the range rail. Nothing about that mechanism is specific to the U2722A - any fixed-range converter has a bottom count. | It is now *declared* rather than absent: every driver carries `SUB_COUNT_LEVELS` per axis with one of `refused`, `unmeasured`, `not applicable`, the contract ledger forces the decision, and the checkup raises a **warning** on every `unmeasured` axis. Close each with a measurement, not an edit. | Command plus and minus a small fraction of a count on a wide range, and see whether the output follows the sign. | Open and unmeasured on the voltage axes of the B2987A (its 2026-12-04 walk read the ammeter's offset on its 20 mA range rather than the source's) and the miniSMU (whose AUTO-only range would need an absolute floor). Every other measured axis refuses: the 2400 and 236 since 2026-12-04. The refusal mechanism is in `BaseSMU` (`source_level_floor()`, `guard_source_level()`), so a driver that measures its converter declares a floor and gets the refusal. **No fleet-wide floor was invented**: a threshold on an instrument nobody has measured would refuse levels that may be perfectly good |
| **Readbacks still to confirm at the bench.** Each is implemented and compared by the checkup, so a disagreement already fails; until it is confirmed, an agreement reports `unverified` - a warning, never a pass. Power limit: 2635B (`limitp`, which overrides whichever of the three limits is lower) - on 2026-12-04 it took 3000 W, and stored a write of −1 W as 1 W, which tells nothing apart. The U2722A's source current range has no known query at all. | evidence | The other drivers' readbacks were confirmed at the bench and are trusted; the miniSMU's vendor library exposes none, and that is recorded in the contract ledger as a fact rather than a gap. `SOUR:CURR:RANG?` on the U2722A is an open question in its note. | One bench step per readback, at the next checkup round. | Set a distinctive value from the front panel, ask for it over the bus, confirm the answer names what is physically selected; then set the driver's `*_READBACK_TRUSTED` and record it in the contract ledger. **Never guess a query**: an unrecognised query is never answered, times out and latches the transport. | Open |
