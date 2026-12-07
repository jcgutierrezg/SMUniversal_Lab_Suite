"""Quick Connect: choose an instrument, and let the suite find the way.

The Manual panel asks for a transport and an address. That is the right
question for a borrowed instrument or a debugging session, and the wrong
one at a bench: on a PC without NI-VISA a GPIB instrument is reached
through the direct GPIB-USB-HS transport, which cannot list what is on
the bus, so the operator has to remember every address.

Quick Connect asks only which instrument. `addresses.BENCH` says where
each one is, and this module decides how to reach it:

* **GPIB** - through VISA when a VISA backend on this PC owns a GPIB
  board, otherwise through the GPIB-USB-HS directly. On Windows the
  adapter is bound either to NI's driver or to WinUSB, never both, so
  the two are never both usable and the choice is not a guess. Asking
  libusb whether it can see the adapter would not settle it: libusb
  lists a device bound to NI's driver too, and only fails to open it.
* **USB-TMC** - the VISA address whose USB ids are the instrument's.
* **USB-serial** - the port whose USB ids are the instrument's. Two
  instruments sharing ids (the Korad loads) are told apart by trying
  each matching port; `LabApp.connect_role(expect=...)` refuses the
  wrong one before its `reset()` runs.

Nothing here opens an instrument until Connect is pressed, and nothing
is written to disk. What answers is still identified by `*IDN?`, so the
table can only send a connection to the wrong place, never connect the
wrong driver.
"""
from smuniversal_lab_suite.core import addresses

#: The dropdown entry that runs the simulated instrument.
DEMO = "Demo (simulated)"


class QuickConnectError(RuntimeError):
    """Nothing usable was found for the chosen instrument. The message
    is written for a dialog and says what was tried."""


class Route:
    """One way to try: a transport class, an address, and how it was
    chosen, for the console and for an error message."""

    __slots__ = ("transport", "address", "how")

    def __init__(self, transport, address, how):
        self.transport = transport
        self.address = address
        self.how = how

    def __repr__(self):
        return f"Route({self.transport.__name__}, {self.address!r})"


def usable(experiment, role, driver_cls):
    """Would `LabApp.check_role_capabilities` accept this driver?

    Asked of the class, before anything is connected, so the dropdown
    offers only instruments the window takes. The same two questions,
    in the same terms: no caveat the role has not accepted, and every
    capability the role requires.
    """
    if experiment.unaccepted_caveats(role, driver_cls):
        return False
    for need in (experiment.ROLE_REQUIRES or {}).get(role, ()):
        asks = getattr(driver_cls, f"supports_{need}", None)
        if asks is None or not asks():
            return False
    return True


def choices(experiment, role, registry, bench=addresses.BENCH):
    """`{name: (entry, driver class)}` for the instruments this role
    takes, in bench order. An entry whose driver is not registered is
    left out rather than offered and refused."""
    offered = {}
    for entry in bench:
        driver_cls = registry.driver_by_display_name(entry.driver)
        if driver_cls is not None and usable(experiment, role, driver_cls):
            offered[entry.name] = (entry, driver_cls)
    return offered


def _usb_identity(address):
    """(ids, serial) for a USB resource, so one instrument listed by two
    backends - `0x0957::0xD618` and `2391::54808` - counts once."""
    parts = str(address).split("::")
    serial = parts[3].upper() if len(parts) > 3 else ""
    return addresses.usb_ids(address), serial


def routes(entry, transports, ports=None):
    """Every way to try `entry`, in order. Raises `QuickConnectError`
    when there is none.

    `transports` is the panel's name -> class mapping, passed in so this
    module does not import the GUI.
    """
    visa = transports["VISA"]

    if entry.gpib:
        address = f"{entry.gpib}::INSTR"
        if visa.gpib_boards():
            return [Route(visa, address, "VISA")]
        return [Route(transports["NI GPIB-HS"], address,
                      "the GPIB-USB-HS directly, because no VISA library "
                      "on this PC reports a GPIB board")]

    if entry.usb_ids:
        found, seen = [], set()
        listed = [a for a in visa.list_available()
                  if addresses.usb_ids(a) == entry.usb_ids]
        # ::INSTR before ::RAW: the second is how an instrument whose
        # TMC interface is unclaimed enumerates, and only a fallback.
        listed.sort(key=lambda a: not a.upper().endswith("::INSTR"))
        for address in listed:
            identity = _usb_identity(address)
            if identity not in seen:
                seen.add(identity)
                found.append(address)
        if not found:
            raise QuickConnectError(
                f"{entry.name} is not visible over USB on this PC. Check "
                f"that it is switched on and its USB cable is plugged "
                f"in, then try again.")
        if len(found) > 1:
            raise QuickConnectError(
                f"More than one {entry.name} is plugged in:\n  "
                + "\n  ".join(found)
                + "\n\nTick Manual and choose the address.")
        return [Route(visa, found[0], "VISA")]

    if entry.serial_ids:
        if ports is None:
            ports = addresses.serial_ports()
        matches = [name for name, info in sorted(ports.items())
                   if tuple(info["ids"]) == tuple(entry.serial_ids)]
        if not matches:
            raise QuickConnectError(
                f"{entry.name} is not visible as a serial port on this "
                f"PC. Check that it is switched on and its USB cable is "
                f"plugged in, then try again.")
        transport = transports[entry.transport]
        return [Route(transport, port, entry.transport) for port in matches]

    raise QuickConnectError(f"The bench table says nothing about how "
                            f"{entry.name} is attached.")


#: What VISA says when the bus was reached and nobody was there.
#: `VI_ERROR_BERR` is NI-VISA opening a GPIB address with no instrument
#: switched on behind it (seen at the bench, 2026-12-07);
#: `VI_ERROR_NLISTENERS` is the same fact reported at a write, and
#: `VI_ERROR_TMO` a query that nothing answered.
NO_ANSWER = ("VI_ERROR_BERR", "VI_ERROR_NLISTENERS", "VI_ERROR_TMO")


def nothing_answered(exc):
    """Did this failure mean the instrument is not there, rather than
    that the way to it is broken?"""
    return any(code in str(exc) for code in NO_ANSWER)


def connect(app, role, entry, driver_cls, transports, ports=None):
    """Connect `entry` in `role`, trying each route in turn.

    Returns `(driver, route)`. A route whose instrument answers as
    something else, or does not answer, is passed over and reported if
    nothing else works. `InstrumentUnsuitable` is raised at once: the
    right instrument was found and the window cannot use it, and trying
    another port will not change that.
    """
    tried = []
    silent = True
    for route in routes(entry, transports, ports):
        app.log(f"[{role}] {entry.name}: trying {route.address} through "
                f"{route.how}")
        try:
            if entry.by_name:
                driver = app.connect_role_manual(
                    role, route.transport(), route.address, driver_cls)
            else:
                driver = app.connect_role(
                    role, route.transport(), route.address,
                    expect=driver_cls)
        except app.InstrumentUnsuitable:
            raise
        except Exception as exc:
            tried.append(f"{route.address} through {route.how}:\n  {exc}")
            silent = silent and nothing_answered(exc)
            continue
        return driver, route

    if entry.gpib and tried and silent:
        # The whole error stays in the console; the dialog says what it
        # means. Under the VISA code, pyvisa-py's advice to install
        # gpib-ctypes is beside the point on a PC whose NI-VISA has
        # just reached the bus.
        app.log(f"[{role}] {entry.name}: " + " ".join(tried))
        primary = entry.gpib.split("::")[-1]
        raise QuickConnectError(
            f"{entry.name} did not answer at GPIB address {primary}.\n\n"
            f"Check that it is switched on and its GPIB cable is "
            f"connected. If it has been set to another address, tick "
            f"Manual and choose the address yourself.\n\n"
            f"The full error is in the console.")

    raise QuickConnectError(
        f"Could not connect to {entry.name}.\n\n"
        + "\n\n".join(tried)
        + "\n\nIf it has been moved to another address, tick Manual and "
          "choose the address yourself.")
