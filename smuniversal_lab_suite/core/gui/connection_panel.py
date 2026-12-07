"""
Connection panel - one row per role the experiment declares.

A single-SMU experiment gets one row; the dual-SMU IV setup will get two
from the same code, because the rows are generated from
experiment.ROLES rather than hardcoded.

Each row starts in **Quick Connect**: pick the instrument by name, and
Connect finds the transport and address from the bench table - see
`core/quick_connect.py`. Ticking **Manual** in the panel's title shows
the full row instead: transport type and address (with a Refresh that
asks the transport what's available), for a borrowed instrument or a
debugging session. Both share the Connect/Disconnect button and the
status label that shows the detected model once identified.
"""
import tkinter as tk
from tkinter import messagebox, ttk

from smuniversal_lab_suite.core import addresses, quick_connect
from smuniversal_lab_suite.core.gui.tooltips import tip
from smuniversal_lab_suite.core.transports.minismu_transport import (
    MiniSMUTransport,
)
from smuniversal_lab_suite.core.transports.ni_gpib_usb_hs_transport import (
    NIUSBGPIBTransport,
)
from smuniversal_lab_suite.core.transports.null_transport import NullTransport
from smuniversal_lab_suite.core.transports.serial_transport import (
    SerialTransport,
)

# The registry is reached through `app.registry` rather than imported,
# so the one-way dependency rule holds for core/gui/ too and a test can
# hand the app a registry holding a single fake driver.
from smuniversal_lab_suite.core.transports.visa_transport import (
    VisaPyTransport,
    VisaTransport,
)

# SMUs go over VISA; raw serial stays available for non-VISA devices and
# as a fallback when a VISA layer isn't cooperating. Demo needs no
# hardware at all - it resolves to the simulated DummySMU driver through
# the same *IDN? path as everything else.
DEFAULT_TRANSPORT = "VISA"

TRANSPORTS = {
    "VISA": VisaTransport,
    # Same class, pinned to pyvisa-py. Worth its own entry because a
    # vendor backend that opens an instrument and then misbehaves is
    # not something the merged listing can rescue - see the U2722A note
    # in core/transports/visa_transport.py.
    "VISA (pyvisa-py)": VisaPyTransport,
    # A deliberately separate hardware stack. Never a fallback from VISA:
    # selecting it opts into direct PyUSB/libusb control of GPIB-USB-HS.
    "NI GPIB-HS": NIUSBGPIBTransport,
    "Serial": SerialTransport,
    # Not a text transport: it wraps the vendor's Python library. See
    # core/transports/minismu_transport.py for why.
    #
    # It has to be picked deliberately, and the driver refuses anything
    # else: the MS01 answers *IDN? over plain serial, so choosing
    # "Serial" here connects fine and auto-detects correctly, then hands
    # the driver a transport it cannot drive.
    "miniSMU": MiniSMUTransport,
    "Demo": NullTransport,
}


def build_connection_panel(app, parent):
    """Build a connection row for every role in app.experiment.ROLES.
    Stores per-role widgets in app.conn_widgets."""
    # `text` stays although the title below replaces it on screen: it is
    # what `tools/build_guide.py` names the panel by.
    frame = ttk.LabelFrame(parent, text="Instruments", padding=8)
    tip(app.experiment, frame,
        "The instrument this window measures with. Pick it by name and "
        "Connect - the model is recognised from its own reply, and a "
        "model this tab cannot use is refused rather than connected.")

    # The mode switch sits in the frame's title rather than on a row:
    # the window has no spare row and the first row no spare width -
    # see `tests/test_layout.py`.
    title = ttk.Frame(frame)
    ttk.Label(title, text="Instruments",
              style="TLabelframe.Label").pack(side="left")
    app.manual_connection_var = tk.BooleanVar(master=app.root, value=False)
    manual = ttk.Checkbutton(
        title, text="Manual", variable=app.manual_connection_var,
        command=lambda: _mode_changed(app))
    manual.pack(side="left", padx=(8, 0))
    tip(app.experiment, manual,
        "Off: choose the instrument by name, and Connect finds its "
        "transport and address. On: choose the transport and address "
        "yourself - for a borrowed instrument, an instrument moved to "
        "another address, or debugging.",
        name="Manual")
    frame.configure(labelwidget=title)
    # Column 1: the header strip has column 0 of this row. The panel
    # never filled the width, and the window has no spare row - see
    # `core/gui/header.py`.
    frame.grid(row=0, column=1, sticky="ew")
    frame.grid_columnconfigure(2, weight=1)

    app.conn_widgets = {}

    roles = app.experiment.ROLES or {"source": "SMU"}
    for row, (role, description) in enumerate(roles.items()):
        _build_row(app, frame, row, role, description)

    # The escape hatch for the filtering in `core/addresses.py`: a
    # borrowed instrument, or one whose bus ids nobody has written down,
    # is behind this box rather than behind an edit to the code.
    app.show_all_addresses_var = tk.BooleanVar(master=app.root, value=False)
    show_all = ttk.Checkbutton(
        frame, text="All addresses",
        variable=app.show_all_addresses_var,
        command=lambda: [_refresh(app, key) for key in app.conn_widgets])
    # On the first row, after the status, rather than a row of its own:
    # that row cost the whole top of the window a line of height, and
    # the height budget is the one that binds - see tests/test_layout.py.
    show_all.grid(row=0, column=6, sticky="w", padx=(10, 0))
    app.show_all_addresses_box = show_all
    tip(app.experiment, show_all,
        "Off: only this bench's instruments - every GPIB address, and "
        "the USB and serial devices that are instruments. On: every "
        "address the scan returned, including ports that are not "
        "instruments at all.")

    # Quick Connect first: the manual controls are built, and hidden.
    _show_mode(app)


def _build_row(app, frame, row, role, description):
    """One role's worth of connection controls."""
    ttk.Label(frame, text=f"{description}:").grid(row=row, column=0, sticky="w", pady=2)

    transport_var = tk.StringVar(value=DEFAULT_TRANSPORT)
    transport_combo = ttk.Combobox(
        frame, textvariable=transport_var, values=list(TRANSPORTS),
        state="readonly", width=11)
    transport_combo.grid(row=row, column=1, padx=(6, 6))
    tip(app.experiment, transport_combo,
        "How the instrument is attached: VISA for GPIB, USB and LAN "
        "instruments; NI GPIB-HS to drive an NI GPIB-USB-HS adapter "
        "directly; Serial for RS-232; miniSMU for the Undalogic board; "
        "Demo for a simulated sample. Changing it rescans for addresses.",
        name="Connection")

    address_var = tk.StringVar(value="")
    # Narrow at rest and stretched by the grid when there is room: the
    # labels are short names ("Keithley 2400 - GPIB0::23::INSTR"), and
    # a wide minimum here is width the whole window must find on a
    # machine whose fonts run wide - Linux's DejaVu, on CI.
    address_combo = ttk.Combobox(frame, textvariable=address_var, width=16)
    address_combo.grid(row=row, column=2, sticky="ew", padx=(0, 6))
    tip(app.experiment, address_combo,
        "Where the instrument answers. The list shows this bench's "
        "instruments by name; you can also type an address, which is "
        "opened exactly as written. Tick All addresses to see "
        "everything the scan found.",
        name="Address")

    # A minimum, not a cap: a longer model name widens it. In ttk that is
    # a negative width - a positive one is fixed, and cut "DEMO -
    # simulated" and every model name over 13 characters short.
    status = ttk.Label(frame, text="Not connected", style="Bad.TLabel",
                       width=-13)
    status.grid(row=row, column=5, sticky="w", padx=(8, 0))

    # Quick Connect's one control, over the same three columns as the
    # transport, address and Refresh it stands in for.
    offered = quick_connect.choices(app.experiment, role, app.registry)
    instrument_var = tk.StringVar(value="")
    instrument_combo = ttk.Combobox(
        frame, textvariable=instrument_var, state="readonly", width=16,
        values=[*offered, quick_connect.DEMO])
    instrument_combo.grid(row=row, column=1, columnspan=3, sticky="ew",
                          padx=(6, 6))
    tip(app.experiment, instrument_combo,
        "The instrument to connect. Only instruments this window can use "
        "are listed. Connect finds how it is attached and at which "
        "address; Demo runs a simulated sample.",
        name="Instrument")

    widgets = {
        "transport_var": transport_var,
        "transport_combo": transport_combo,
        "address_var": address_var,
        "address_combo": address_combo,
        "status": status,
        "instrument_var": instrument_var,
        "instrument_combo": instrument_combo,
        "offered": offered,
    }
    app.conn_widgets[role] = widgets

    refresh_btn = ttk.Button(frame, text="Refresh", width=8,
                             command=lambda: _refresh(app, role))
    refresh_btn.grid(row=row, column=3, padx=(0, 4))
    widgets["refresh_btn"] = refresh_btn
    tip(app.experiment, refresh_btn,
        "Scan again for instruments on the chosen connection - after "
        "plugging one in or switching one on. The console lists what "
        "was found, per backend.")

    connect_btn = ttk.Button(frame, text="Connect", width=10,
                             command=lambda: _connect_pressed(app, role))
    connect_btn.grid(row=row, column=4)
    tip(app.experiment, connect_btn,
        "Find the instrument, identify the model and take charge of it. "
        "Once connected this becomes Disconnect, which switches the "
        "output off before releasing the instrument.")
    widgets["connect_btn"] = connect_btn

    # Changing transport is an explicit opt-in point. Clear an address
    # discovered by the previous transport before probing the newly chosen
    # one; in particular this is the only automatic path that probes the
    # direct GPIB-USB-HS backend.
    transport_combo.bind(
        "<<ComboboxSelected>>",
        lambda _event: _transport_changed(app, role),
    )

    # The address dropdown is filled the first time Manual is ticked,
    # not here: Quick Connect does not need it, and a VISA scan every
    # time a window opens costs seconds.
    widgets["scanned"] = False


def _show_mode(app):
    """Grid the chosen mode's controls and hide the other's."""
    manual = app.manual_connection_var.get()
    for w in app.conn_widgets.values():
        for key in ("transport_combo", "address_combo", "refresh_btn"):
            (w[key].grid if manual else w[key].grid_remove)()
        if manual:
            w["instrument_combo"].grid_remove()
        else:
            w["instrument_combo"].grid()
    box = getattr(app, "show_all_addresses_box", None)
    if box is not None:
        (box.grid if manual else box.grid_remove)()


def _mode_changed(app):
    """Switch modes, scanning for addresses the first time Manual shows."""
    _show_mode(app)
    if app.manual_connection_var.get():
        for role, w in app.conn_widgets.items():
            if not w.get("scanned"):
                w["scanned"] = True
                _refresh(app, role)


def _connect_pressed(app, role):
    """Connect in whichever mode is showing, or disconnect."""
    if app.is_connected(role):
        _disconnect(app, role)
    elif app.manual_connection_var.get():
        _connect(app, role)
    else:
        _quick_connect(app, role)


def _disconnect(app, role):
    w = app.conn_widgets[role]
    app.disconnect_role(role)
    w["status"].config(text="Not connected", style="Bad.TLabel")
    w["connect_btn"].config(text="Connect")
    app.log(f"[{role}] disconnected")


def _quick_connect(app, role):
    """Connect the instrument chosen by name. Runs on a background
    thread, like a manual connect: finding the way can block for
    seconds."""
    w = app.conn_widgets[role]
    name = w["instrument_var"].get()
    if name == quick_connect.DEMO:
        _connect_with(app, role, NullTransport, "<simulated sample>",
                      demo=True)
        return
    if name not in w["offered"]:
        messagebox.showwarning("No instrument", "Choose an instrument first.")
        return
    entry, driver_cls = w["offered"][name]
    w["connect_btn"].config(state="disabled")
    app.log(f"[{role}] connecting to {name} ...")

    def task():
        try:
            driver, route = quick_connect.connect(
                app, role, entry, driver_cls, TRANSPORTS)
            addresses.remember(route.address, driver.DISPLAY_NAME)
            app.ui(w["status"].config, text=entry.name, style="Good.TLabel")
            app.ui(w["connect_btn"].config, text="Disconnect")
        except app.InstrumentUnsuitable as e:
            app.log(f"[{role}] refused:", e)
            app.ui(messagebox.showerror, "Wrong instrument for this tab",
                   str(e))
        except Exception as e:
            app.log(f"[{role}] connection failed:", e)
            app.ui(messagebox.showerror, "Connection failed", str(e))
        finally:
            app.ui(w["connect_btn"].config, state="normal")

    app.run_in_background(task)


def _transport_changed(app, role):
    """Forget stale discovery state, then scan only the chosen transport."""
    w = app.conn_widgets[role]
    w["address_var"].set("")
    w["address_combo"]["values"] = ()
    _refresh(app, role)


def _refresh(app, role):
    """Ask the selected transport what addresses are available.

    What comes back is filtered to this bench's instruments and labelled
    with their names - see `core/addresses.py`. The box stays editable
    and a typed address is opened as written, so filtering can hide an
    entry but can never make one unreachable.
    """
    w = app.conn_widgets[role]
    transport_cls = TRANSPORTS[w["transport_var"].get()]
    found = transport_cls.list_available()
    choices = found
    choice_provider = getattr(transport_cls, "address_choices", None)
    if choice_provider is not None:
        choices = choice_provider()

    show_all = bool(getattr(app, "show_all_addresses_var", None)
                    and app.show_all_addresses_var.get())
    ports = addresses.serial_ports()
    labels, mapping = addresses.filtered(choices, show_all, ports)
    w["address_map"] = mapping
    w["address_combo"]["values"] = labels
    # Discovery and candidates are different claims, and only the first
    # may fill the box or be counted. The direct GPIB backend offers all
    # thirty primary addresses as candidates without claiming any of
    # them is occupied; filling the box from those would put an address
    # nobody has seen behind a Connect press, and counting them would
    # report thirty instruments on an empty bus.
    discovered, _ = addresses.filtered(found, show_all, ports)
    if discovered and not w["address_var"].get():
        w["address_var"].set(discovered[0])

    hidden = len(found) - len(discovered)
    note = f", {hidden} not this bench's" if hidden > 0 else ""
    app.log(f"[{role}] {len(discovered)} address(es) available{note}")

    # Break the count down per backend. An empty dropdown has several
    # very different causes - no vendor library, pyvisa-py without
    # pyusb, an instrument enumerating as ::RAW - and they are
    # indistinguishable from the count alone. Only VISA transports have
    # more than one backend to report on.
    summary = getattr(transport_cls, "scan_summary", None)
    if summary is not None:
        for line in summary():
            app.log(f"[{role}]   {line}")


def _connect(app, role):
    """Connect, auto-detect the model, and update the row. Runs on a
    background thread - VISA connection can block for seconds."""
    w = app.conn_widgets[role]
    # The box holds a label - "Keithley 2401 - GPIB0::24::INSTR" - when
    # the operator picked one, and whatever they typed when they did
    # not. Both resolve to the address itself.
    chosen = w["address_var"].get().strip()
    address = w.get("address_map", {}).get(chosen)         or addresses.address_of(chosen)
    is_demo = w["transport_var"].get() == "Demo"
    if not address and not is_demo:
        messagebox.showwarning("No address", "Pick or type an instrument address first.")
        return

    if app.is_connected(role):
        _disconnect(app, role)
        return

    transport_cls = TRANSPORTS[w["transport_var"].get()]
    w["connect_btn"].config(state="disabled")
    app.log(f"[{role}] connecting to {address} ...")

    def task():
        try:
            driver = app.connect_role(role, transport_cls(), address)
            # What answered is the authority on what is at this address,
            # so the dropdown learns it: a serial device by its USB
            # identity, which follows it to another COM number or
            # another machine, and anything else by its address.
            addresses.remember(address, driver.DISPLAY_NAME)
            app.ui(w["status"].config,
                   text=driver.DISPLAY_NAME, style="Good.TLabel")
            app.ui(w["connect_btn"].config, text="Disconnect")
        except app.registry.UnknownInstrumentError as e:
            # instrument answered but nothing claims it - offer the
            # manual driver list rather than dead-ending
            app.log(f"[{role}] unrecognised instrument")
            app.ui(_offer_fallback, app, role, transport_cls, address, str(e),
                   "Unrecognised instrument")
        except app.InstrumentUnsuitable as e:
            # The instrument answered and is exactly what it says it is.
            # It simply cannot do this experiment, so there is no
            # fallback to offer: picking a different driver for it would
            # not give it an ability it does not have, and the manual
            # dropdown would invite exactly that.
            app.log(f"[{role}] refused:", e)
            app.ui(messagebox.showerror, "Wrong instrument for this tab",
                   str(e))
        except Exception as e:
            # nothing answered at all: wrong address, cable out, VISA
            # backend missing. Demo mode is usually what you want here.
            app.log(f"[{role}] connection failed:", e)
            app.ui(_offer_fallback, app, role, transport_cls, address,
                   f"Could not connect to {address}.\n\n{e}",
                   "Connection failed")
        finally:
            app.ui(w["connect_btn"].config, state="normal")

    app.run_in_background(task)


def _offer_fallback(app, role, transport_cls, address, message, title):
    """Shown when a connection attempt doesn't yield a usable driver -
    either nothing answered, or something answered that no driver claims.

    Offers two ways forward instead of a dead end:
      - pick a driver by hand, if you know what's on the other end
      - run against the simulated sample, for developing with no hardware
    """
    w = app.conn_widgets[role]
    win = tk.Toplevel(app.root)
    win.title(title)
    win.transient(app.root)
    win.grab_set()

    ttk.Label(win, text=message, wraplength=430, justify="left").pack(
        padx=14, pady=(14, 10))
    ttk.Separator(win, orient="horizontal").pack(fill="x", padx=14)

    # --- option 1: demo ---
    demo_box = ttk.Frame(win)
    demo_box.pack(fill="x", padx=14, pady=(10, 4))
    ttk.Label(demo_box,
              text="Run a simulated instrument instead?",
              style="Bold.TLabel").pack(anchor="w")
    ttk.Label(demo_box, wraplength=430, justify="left",
              style="Hint.TLabel",
              text="Demo mode drives a simulated resistive sample. Every "
                   "part of the app works normally - only the hardware is "
                   "absent.").pack(anchor="w", pady=(2, 0))

    def use_demo():
        win.destroy()
        w["transport_var"].set("Demo")
        w["address_var"].set("<simulated sample>")
        _connect_with(app, role, NullTransport, "<simulated sample>", demo=True)

    ttk.Button(demo_box, text="Run demo instead",
               command=use_demo).pack(anchor="w", pady=(8, 0))

    ttk.Separator(win, orient="horizontal").pack(fill="x", padx=14, pady=(10, 0))

    # --- option 2: manual driver ---
    manual_box = ttk.Frame(win)
    manual_box.pack(fill="x", padx=14, pady=(10, 4))
    ttk.Label(manual_box, text="Or choose a driver manually:",
              style="Bold.TLabel").pack(anchor="w")

    names = [n for n in app.registry.all_driver_names()
             if "simulated" not in n.lower()]
    choice = tk.StringVar(value=names[0] if names else "")
    row = ttk.Frame(manual_box)
    row.pack(anchor="w", pady=(6, 0))
    ttk.Combobox(row, textvariable=choice, state="readonly", width=26,
                 values=names).pack(side="left", padx=(0, 6))

    def use_manual():
        driver_cls = app.registry.driver_by_display_name(choice.get())
        win.destroy()
        _connect_with(app, role, transport_cls, address,
                      driver_cls=driver_cls)

    ttk.Button(row, text="Use this driver", command=use_manual).pack(side="left")

    ttk.Button(win, text="Cancel", command=win.destroy).pack(pady=(12, 12))


def _connect_with(app, role, transport_cls, address, driver_cls=None, demo=False):
    """Shared connect-and-update helper for the fallback paths.

    With `driver_cls` given the driver is forced; otherwise normal
    *IDN? detection runs, which is what demo mode relies on (NullTransport
    identifies as the dummy, so it resolves through the usual route).
    """
    w = app.conn_widgets[role]

    def task():
        try:
            if driver_cls is None:
                driver = app.connect_role(role, transport_cls(), address)
            else:
                driver = app.connect_role_manual(role, transport_cls(),
                                                 address, driver_cls)
            if demo:
                label, style = "DEMO - simulated", "Warn.TLabel"
                app.log("Running in demo mode - readings are simulated, "
                        "not measured.")
            elif driver_cls is not None:
                label, style = (f"{driver.DISPLAY_NAME} (manual)",
                                "Warn.TLabel")
            else:
                label, style = driver.DISPLAY_NAME, "Good.TLabel"
            app.ui(w["status"].config, text=label, style=style)
            app.ui(w["connect_btn"].config, text="Disconnect")
        except app.InstrumentUnsuitable as e:
            app.log(f"[{role}] refused:", e)
            app.ui(messagebox.showerror, "Wrong instrument for this tab",
                   str(e))
        except Exception as e:
            app.log(f"[{role}] connection failed:", e)
            app.ui(messagebox.showerror, "Connection failed", str(e))

    app.run_in_background(task)
