---
type: fault
fault: 49
title: "A closed window freed on the wrong thread"
---

# 49. A closed window freed on the wrong thread

## Symptom

On a PC without NI-VISA, with no GPIB adapter plugged in, the first
press of Quick Connect closed the whole application. No dialog, and
nothing in `launcher.log`. Windows recorded an `APPCRASH` in
`pythonw.exe`, faulting module `tcl86t.dll`, exception `0x80000003`.
The second press, after restarting, failed normally with a dialog.

## Cause

The window chooser is a `Tk` interpreter of its own. Its cards'
callbacks refer back to it, so closing it leaves a reference cycle, and
the Python object - with the interpreter inside it - lives on until the
garbage collector next runs.

The collector runs on whichever thread happens to allocate enough to
trigger it. Quick Connect's worker allocates a good deal - VISA
resource managers, the USB layer - and the collector ran there. Freeing
a Tcl interpreter from a thread other than the one that created it is
fatal by design: Tcl prints `Tcl_AsyncDelete: async handler deleted by
the wrong thread` and aborts. Under `pythonw` there is nowhere for the
message to go, so only the `0x80000003` was left.

## Risk

Any worker could be the one: a Connect, a run, a checkup. A crash
during a run ends the process without `on_close()`, so the outputs are
**not** switched off and unsaved runs are lost. Rare, because it needs
the collector to run on a worker before it has run on the main thread,
and silent, because nothing is logged.

## Detection

A crash with no traceback in `launcher.log`: read the Windows
Application log (`Get-WinEvent`, provider *Application Error*) for the
faulting module. `tcl86t.dll` with `0x80000003` is Tcl's panic.

Then count what is still alive: `sum(isinstance(o, tk.Tk) for o in
gc.get_objects())` after a window has closed. More than the windows on
screen means one is waiting for the collector.

## Prevention

`launcher.pick_window()` collects on the main thread as soon as the
chooser's frame has returned, so its interpreter is freed where it was
made and nothing is left for a worker to free.

A `Tk` built and closed before the main window has to be released the
same way. The other short-lived roots in `launcher.py` - the refusal and
start-up failure dialogs - are followed by the process exiting.

## Status

Closed for the chooser. Not guarded in general: a new temporary `Tk`
with a callback cycle would bring it back.

## Evidence

Reproduced 2026-12-07 with this PC's interpreter: the chooser alive
after `pick_window()`, a `gc.collect()` on a worker thread, and the
process aborted with the `Tcl_AsyncDelete` message; with one collection
on the main thread first, the worker survived.
`tests/test_chooser.py`
(`test_the_chooser_is_freed_before_any_worker_can_free_it`) fails if the
collection is removed. Retested at the bench on 1.2.9, 2026-12-07: the
same press on the same PC, from the chooser with no adapter plugged in,
gave the "not plugged in" dialog and no crash.
