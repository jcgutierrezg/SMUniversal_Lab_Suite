---
type: guide
title: "Every window"
---

# Every window

Every measurement window is built the same way: a header strip across
the top, an **Instruments** panel to connect with, the measurement's own
settings on the left, **Run** and **Stop** under them, and the results
table and plot on the right. This page covers the parts they share. Each
window's own page covers the rest.

The pictures are of the IV sweep window. The others differ only in their
colour and in what their panels hold.

Every window opens maximised, so it fits the screen it is on however
large the display scaling. The title bar's restore button shrinks it to
its natural size, as in the pictures.

## The usual order

1. **Connect.** In **Instruments**, choose the instrument by name and
   press **Connect**. The suite finds how it is attached and its
   address, and the status turns to the instrument's name. For an
   instrument that is not on the list, or one moved to another address,
   tick **Manual**: then you pick how it is attached and its address
   yourself, and **Refresh** scans again after switching one on.
2. **Name the sample.** The sample name goes into every saved file's name
   and into the file itself.
3. **Set up** the measurement in the window's own panels, then press
   **Run**. The output lamp is green while the sample is live.
4. **Look** at the result in the table and the plot. Runs stay in the
   table until you save or discard them, so a spoiled run can be deleted
   before anything is written.
5. **Save.** Press **Save snapshot → CSV**. Nothing reaches the disk until
   you do. Files go to your **Documents** folder until you choose another
   with **Save path...**, which also makes a folder for the day inside it.

<!-- generated:controls shared -->
## Header strip

![The Header strip panel](../../assets/screens/shared/header-strip-light.png#only-light)
![The Header strip panel](../../assets/screens/shared/header-strip-dark.png#only-dark)

| Control | What it does |
|---|---|
| **Window emblem** | Which measurement this window makes. Its colour runs through the window - panel titles, Run, the progress bar - so windows side by side are told apart at a glance. |
| **Light / Dark** | Switch between the dark and light look. It changes this window as it stands - nothing is restarted, a run in progress is not disturbed - and the choice is remembered for next time. |
| **Help** | Open this window's page in the user guide, in your web browser: what it measures, how to run it, and what every control does. The guide is on the internet, so it needs a connection. |
| **Stage...** | The stage's controls - port, Connect, setpoint and PID - in a window of its own. The reading beside this button is live whether that window is open or not. |
| **Console** | Open the log in its own window. It records everything this window does whether it is open or not, so opening it later still shows the whole session. |
| **Show tooltips** | Hover help on the panels and the fields inside them. On by default; switched off, it stays off until this window closes. |

## Instruments

![The Instruments panel](../../assets/screens/shared/instruments-light.png#only-light)
![The Instruments panel](../../assets/screens/shared/instruments-dark.png#only-dark)

The instrument this window measures with. Pick it by name and Connect - the model is recognised from its own reply, and a model this tab cannot use is refused rather than connected.

| Control | What it does |
|---|---|
| **Manual** | Off: choose the instrument by name, and Connect finds its transport and address. On: choose the transport and address yourself - for a borrowed instrument, an instrument moved to another address, or debugging. |
| **Connection** | How the instrument is attached: VISA for GPIB, USB and LAN instruments; NI GPIB-HS to drive an NI GPIB-USB-HS adapter directly; Serial for RS-232; miniSMU for the Undalogic board; Demo for a simulated sample. Changing it rescans for addresses. |
| **Address** | Where the instrument answers. The list shows this bench's instruments by name; you can also type an address, which is opened exactly as written. Tick All addresses to see everything the scan found. |
| **Instrument** | The instrument to connect. Only instruments this window can use are listed. Connect finds how it is attached and at which address; Demo runs a simulated sample. |
| **Refresh** | Scan again for instruments on the chosen connection - after plugging one in or switching one on. The console lists what was found, per backend. |
| **Connect** | Find the instrument, identify the model and take charge of it. Once connected this becomes Disconnect, which switches the output off before releasing the instrument. |
| **All addresses** | Off: only this bench's instruments - every GPIB address, and the USB and serial devices that are instruments. On: every address the scan returned, including ports that are not instruments at all. |

## Run controls

![The Run controls panel](../../assets/screens/shared/run-controls-light.png#only-light)
![The Run controls panel](../../assets/screens/shared/run-controls-dark.png#only-dark)

| Control | What it does |
|---|---|
| **Run** | Take the settings as they are now and measure. Nothing typed after this press changes the run in flight, and nothing is saved to disk until you press Save. |
| **Stop** | Cancel the run and discard its readings. The output is taken down by the thread that owns the instrument, so it happens at the next safe point rather than instantly. |
| **Output lamp** | Green while the instrument's output is on and the sample is live. It follows the run, not the button. |
| **Progress bar** | How far through the run is, and roughly how long is left. An estimate from the settings until a few points are in, then the pace the points are actually being taken at - counted point by point, a sweep's included - plus whatever start delays and standby holds are still to come. When the run ends, the console says how long it took against the first estimate. |

## Results

![The Results panel](../../assets/screens/shared/results-light.png#only-light)
![The Results panel](../../assets/screens/shared/results-dark.png#only-dark)

The runs of this session, held in memory until saved. Tick a row with the box at its left; the buttons below act on the ticked rows.

| Control | What it does |
|---|---|
| **Delete ticked** | Discard the ticked runs and their readings. This is why nothing saves automatically: a run spoiled by a poor contact never reaches the disk at all. |
| **Clear all** | Empty the table and the plot. If anything in it has not been saved you are asked first. |
| **Save snapshot → CSV** | Write every run in the table to CSV, one file per sample. Nothing reaches disk until you press this; the table can be saved again as it grows. |

## Plot

![The Plot panel](../../assets/screens/shared/plot-light.png#only-light)
![The Plot panel](../../assets/screens/shared/plot-dark.png#only-dark)

The newest run and any runs ticked in the table above, with a run in progress drawn as it goes. The toolbar zooms and pans, and saves the figure as an image - the data itself is saved from the table.

| Control | What it does |
|---|---|
| **Plot title** | The heading drawn over the plot, and on the image when the figure is saved from the toolbar. Press Redraw to apply it. |
| **Overlap runs** | Ticked: the runs you have ticked in the table share the axes with the newest run. Unticked: only the newest run is drawn - during a run, the one being taken. |
| **Redraw** | Draw the plot again from the table - after changing the title, or to reset a zoom. |
| **Plot** | The newest run and any runs you have ticked, and a run in progress point by point. Zoom or pan with the toolbar below; Redraw puts it back. |
<!-- /generated:controls -->
