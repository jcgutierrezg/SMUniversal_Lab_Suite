---
type: guide
title: "Words used in this guide"
---

# Words used in this guide

The instrument words the windows and this guide use, in plain terms. You
do not need any of them to press **Run**. You need them to read the
[Instruments](instruments/index.md) table and to understand why a run was
refused.

## Instruments

**SMU (source-measure unit).** An instrument that sets one quantity on the
sample and measures the other in the same breath: it holds a voltage and
measures the current that flows, or drives a current and measures the
voltage it takes. Every measurement window is built around one.

**Electronic load.** An instrument that only *takes* power: it draws
current from something that makes its own, such as an illuminated solar
cell or a battery. It cannot push current into a passive sample, so it
can run an IV sweep of a solar cell but not a Van der Pauw measurement.
The table calls this "sinks only".

**Power supply.** Sets a voltage or a current in coarse steps and reads
back roughly what it is giving. It is for holding a rail or driving a
heater, not for measuring a sample.

**Picoammeter, electrometer.** Instruments built to measure very small
currents, down to picoamps or below. The electrometer can also source a
voltage; the picoammeter sources nothing.

**Multimeter (DMM).** Measures, sets nothing.

## Setting up a run

**Source voltage, measure current** (or the reverse). Which quantity the
instrument holds and which it reads. Holding a voltage and reading a
current is the usual choice for an IV sweep.

**Compliance.** The ceiling on the quantity you are *not* setting: the most
current the instrument may drive while it holds a voltage, or the most
voltage while it drives a current. It is what protects the sample. When the
sample would need more, the instrument stops at the compliance, and the
readings from then on describe the limit, not the sample. A run that
reaches it is flagged, and a flat top or bottom on the curve is the sign.

**Range.** The span the instrument is measuring over at the moment, such
as 1 mA or 10 µA full scale. A smaller range gives finer resolution. On
most instruments here the compliance also picks the measurement range.

**Integration time, NPLC.** How long each reading is averaged for, counted
in cycles of the mains supply ("number of power-line cycles"). On 50 Hz
mains, 1 NPLC is 20 ms. Longer is quieter and slower. Whole cycles also
cancel mains hum, which is why 1 is a good default. Two runs at different
NPLC are not directly comparable, so it is saved with the data.

**Power limit.** An instrument cannot give its largest current at its
highest voltage. The table states which combinations it can reach, for
example "up to 1.05 A at 21 V or 105 mA at 210 V". A request outside that
is refused before the output comes on.

**2-wire and 4-wire (remote sense).** With 2 wires the same pair of leads
carries the current and measures the voltage, so the resistance of the
leads and contacts is added to the sample's. With 4 wires a second pair
measures the voltage right at the sample, and that error drops out. It
matters most below about 100 Ω.

**Over-voltage protection (OVP).** A hard ceiling on the output voltage,
separate from compliance. It catches a sense lead falling off in 4-wire
work, when the instrument would otherwise wind its output up to make up
for the voltage it can no longer see.

**High-Z output off.** What the instrument does to the sample between
runs. Normally "off" still holds 0 V on it. High-Z opens the output relay
instead, so nothing is connected to the sample at all.

**Output lamp.** Green while the output is on. Treat the sample and
fixture as live while it is green.

**Sweep runs on the PC, or on the instrument.** Whether each step of a
sweep is sent from the computer or the instrument steps through a list on
its own clock. Stepping from the PC is slower and the most consistent
across instruments, which is why most of them use it.

**OSR (oversampling ratio).** The miniSMU's equivalent of NPLC: how many
samples it averages per reading.

## Connecting

**GPIB.** An older instrument cable and bus, still common on bench
instruments. It reaches the PC through a GPIB-USB adapter. Each instrument
on the bus has an **address**, a number from 0 to 30 set on its front
panel.

**VISA.** The software layer the suite uses to talk to GPIB and most USB
instruments. **VISA** in the connection list uses the vendor library
(NI-VISA or Keysight IO Libraries), which GPIB needs. **VISA (pyvisa-py)**
uses a Python-only one, which can reach some USB instruments with nothing
else installed.

**USB-TMC.** A USB instrument that VISA can talk to directly, with no
adapter.

**USB serial.** A USB instrument that appears to Windows as a COM port.

**NI GPIB-HS.** Drives a National Instruments GPIB-USB-HS adapter
directly, on a PC without NI's software. Choosing an instrument by
name picks it when it is needed. See
[Connecting a GPIB instrument without NI's software](instruments/index.md#connecting-a-gpib-instrument-without-nis-software).

**Demo.** A simulated instrument with a 1 kΩ resistor behind it, for
learning the windows without hardware. Its status reads **DEMO -
simulated**, and every file saved from it names *Dummy SMU (simulated)*
as the instrument.

## Trusting a result

**Checkup.** A script that tries every command a driver relies on against
the real instrument and records what it found. See
[Running a checkup](good-data/running-a-checkup.md).

**Checked against the instrument.** Whether the software has passed a
checkup on that model. *re-check* means it passed once but the software
has changed since. *never* means it has not met the real instrument.

**Compliance suspected.** Saved with every run: *yes* when readings sat at
the compliance limit, so the values from them describe the limit, not the
sample.
