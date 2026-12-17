---
type: fault
fault: 50
title: "A wait handed to the instrument, inside a read with a timeout"
---

# 50. A wait handed to the instrument, inside a read with a timeout

## Symptom

On 2026-12-17 a 4PP run on the Keithley 2611A stopped at the first point
with "The instrument stopped answering": `print(smu.measure.iv())` was
sent and its reply never arrived (`VI_ERROR_TMO`). The same happened on
every attempt, at any current, after reconnecting and after power-cycling
the instrument. A checkup straight afterwards passed every live check.

## Cause

The 4PP window handed its **Delay** to the instrument with
`set_source_delay()` - on the 2611A, `smu.measure.delay` - so the wait
ran inside every reading. Every driver's `measure()` waits 3 s for the
reply. With the Delay at 5 s, the reading could not exist before the read
gave up, and the transport, rightly, refused to read anything after a
reply that never came.

Present since the first import. Delays below about 2 s fit inside the
window, which is why it was not seen sooner.

## Risk

Not a wrong number: the run is discarded and the output switched off. The
cost is a window that cannot run with a settle time longer than about
3 s, which is exactly what a high-resistance film needs, and a symptom -
an instrument that "stopped answering" - that points at the instrument
rather than the setting.

## Detection

A timeout whose length is a setting the operator chose, and not the
instrument: find every wait an experiment hands to the instrument and
compare it with the read timeout that has to cover it. Van der Pauw,
Hall and Fixed Source already gave the instrument no delay and waited on
the host; only 4PP did not.

## Prevention

The 4PP Delay is waited on the host, with `run.sleep`, between setting a
level and reading it, and the instrument's own delay is set to 0. Stop
during the wait is now immediate as a result.

The general rule: a wait handed to an instrument becomes part of the
next blocking call, and that call's timeout has to know about it. A wait
on the host has no such coupling.

## Status

Closed for 4PP. No other experiment hands a non-zero delay to the
instrument.

## Evidence

The 2026-12-17 bench dialog and `checkups/20261217/` (2611A, 77 passed;
its one failure is a stale TSP error left by the failed run).
`tests/test_4pp.py`
(`test_a_delay_longer_than_the_read_timeout_still_runs`) runs the window
with a 5 s Delay against a dummy that times out the way the instrument
did; it fails if the delay goes back to the instrument or the host wait
is removed.
