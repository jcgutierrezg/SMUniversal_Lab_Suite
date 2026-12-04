---
type: index
title: "Manual extracts"
---

# Manual extracts

Command summary tables and per-attribute reset-default tables,
transcribed from the instrument manuals into Markdown.

## What is here

- [GSM-20H10 reset defaults](gsm-20h10-reset-defaults.md) — the Factory Settings
  table, pp. 160–164, confirmed against the instrument.
- [GSM-20H10 output and source commands](gsm-20h10-output-and-source.md) — `:OUTPut`,
  `:SOURce:CLEar`, `:INITiate`, `:ROUTe:TERMinals`.
- [TSX-P command summary](tsx-p-commands.md) — the whole command list,
  the three error registers and the reset table for the two Aim-TTi
  power supplies, with what their bench sessions corrected.
- [Keithley 487 command summary](487-commands.md) — the device-dependent
  commands, the three status words read off the manual's figures, and
  the reset table.
- [Keithley 236 command summary](236-commands.md) — the device-dependent
  commands the SMU's driver sends, the trigger model, the reading format
  and the status words read off the manual's figures.
- [34401A command summary](34401a-commands.md) — the SCPI commands the
  multimeter's driver sends and never sends, the reset table, reading
  times and the errors it can meet.
- [MP710772 command summary](mp710772-commands.md) — no manual exists,
  so this is what the load answered to a bench probe: the 72-13200's
  dialect, confirmed command by command.
- [Z+ command summary](zplus-commands.md) — the TDK-Lambda Z36-24's SCPI
  commands, the selection and error enable the manual leaves unclear,
  and the voltage and trip rules, as two bench probes found them.
- [B2987A command summary](b2987a-commands.md) — the electrometer's SCPI
  commands, its three source ranges, the status word and the reset
  values the driver overrides, as one bench probe found them.
- [6485 command summary](6485-commands.md) — the picoammeter's SCPI
  commands, the default-settings table with the zero check it leaves
  on, the ranges and their accuracy, and the input limits.
- [72-13200 command summary](72-13200-commands.md) — the electronic
  load's command table, from a document written for the product family
  rather than this model.
- [GSM-20H10 buffer feed and error queue](gsm-20h10-buffer-and-errors.md)
  — `:TRACe:FEED` and the error queue as the manual describes them,
  beside what firmware V1.16 actually does.
- [U2722A source limit commands](u2722a-source-limit.md) —
  `[SOURce:]CURRent:LIMit` and `[SOURce:]VOLTage:LIMit`, the manual's
  text only.

The rest arrive as each driver's note is written.

## Why transcribe at all

The PDFs are not in the repository (see `manuals/README.md`), and even
where they are on disk, a PDF cannot be grepped, diffed, or linked to
from a driver note. These tables are the parts every driver here was
actually written from.

The reset-default table is the one that keeps earning its place: every
driver written from a manual so far has had at least one setting whose
reset value had to be overridden, and in the worst cases there was no
command in the log to trace the behaviour back to. Read the *Affected
by* column — a setting that reset does not touch needs the opposite
treatment from one it does.

## The honest cost

A table transcribed by hand is a table that can be transcribed wrong,
and a wrong reset default produces a driver that is confidently
incorrect. So each one is checked against the PDF once, at the point of
writing, and thereafter it is the reference. Where a value could not be
read with confidence it is recorded as unknown rather than guessed —
the same rule the frontmatter applies to `*IDN?` strings.
