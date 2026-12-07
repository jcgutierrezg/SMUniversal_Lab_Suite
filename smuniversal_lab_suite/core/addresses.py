"""Which addresses belong to this bench, and what to call them.

The dropdown used to show whatever a VISA scan returned. On this machine
that is a dozen entries, most of which are not instruments: phantom
`ASRL1::INSTR` motherboard COM ports, `TCPIP::…::INSTR` entries invented
by a network scan, and `::RAW` duplicates of the same USB device. The
four that matter are in there somewhere, spelled
`USB0::8580::125::gew852313::0::INSTR`.

Two jobs, kept apart
--------------------
**Keeping** decides whether an address is one of this bench's
instruments. **Naming** decides what to call it. An address can be kept
without being named - every GPIB address is kept, because the GPIB
adapter is this bench's own, whether or not the map below says what is
plugged into it.

Why a table here rather than on the drivers
-------------------------------------------
A driver identifies an instrument by what it answers to `*IDN?`, which
is the honest question and needs the instrument to be open. This table
answers a different one - "is this address worth showing before anything
is opened" - from the bus id alone. Putting it on the drivers would mean
touching every driver file to add a fact about *this bench's wiring*,
and a driver's bench note goes stale on any change to the code in the
files its commissioning covers.

Nothing here is load-bearing for a measurement. At worst a wrong entry
mislabels a dropdown row; the instrument is still identified from
`*IDN?` at connect, and a mismatch is refused there.
"""
import re


class BenchInstrument:
    """One instrument this bench owns, and how to reach it.

    Quick Connect offers these by name and connects without asking for
    a transport or an address; the Manual panel's dropdown labels its
    addresses from the same entries. Exactly one of `gpib`, `usb_ids`
    and `serial_ids` is set:

    * `gpib` - the primary address set on the instrument's front panel,
      in `gpib_key()`'s spelling (`GPIB0::23`). It travels with the
      instrument, so it is the same on every PC.
    * `usb_ids` - a USB-TMC instrument, found through VISA by its
      (vendor, product) pair.
    * `serial_ids` - a USB-serial instrument, found by the ids of the
      port it brings up. `transport` names the panel transport to open
      it with.

    `driver` is the registered driver's `DISPLAY_NAME`. `by_name` marks
    an instrument that answers no `*IDN?`: Quick Connect opens it with
    that driver directly, and the driver's own `identify()` and
    `reset()` confirm the model, as they do when it is picked by hand.
    """

    __slots__ = ("name", "driver", "gpib", "usb_ids", "serial_ids",
                 "transport", "by_name")

    def __init__(self, name, driver=None, *, gpib=None, usb_ids=None,
                 serial_ids=None, transport="Serial", by_name=False):
        self.name = name
        self.driver = driver or name
        self.gpib = gpib
        self.usb_ids = usb_ids
        self.serial_ids = serial_ids
        self.transport = transport
        self.by_name = by_name

    def __repr__(self):
        return f"BenchInstrument({self.name!r})"


#: Every instrument on this bench. **Bench wiring, not a fact about the
#: instruments**: re-address one on its front panel and its entry is
#: wrong until it is edited here. What actually identifies an instrument
#: is its `*IDN?` reply at connect, and Quick Connect refuses an
#: instrument that answers as something other than the one chosen.
#:
#: The GPIB addresses are read off the 2026-12-04 checkup reports in
#: `checkups/`, which record where every checkup was run. Some of those
#: were run on a PC whose adapter is `GPIB1`; the primary address is
#: what the instrument holds, so they are entered as `GPIB0`.
BENCH = (
    BenchInstrument("Keithley 487", gpib="GPIB0::3", by_name=True),
    BenchInstrument("Keysight B2901A", gpib="GPIB0::9"),
    BenchInstrument("Aim-TTi TSX3510P", gpib="GPIB0::11"),
    BenchInstrument("Aim-TTi TSX1820P", gpib="GPIB0::12"),
    BenchInstrument("Keithley 6485", gpib="GPIB0::14"),
    BenchInstrument("Keithley 236", gpib="GPIB0::16", by_name=True),
    BenchInstrument("Keysight 34401A", gpib="GPIB0::22"),
    BenchInstrument("Keithley 2400", gpib="GPIB0::23"),
    BenchInstrument("Keithley 2401", gpib="GPIB0::24"),
    # Two of one model, told apart by the address each is set to.
    BenchInstrument("Keithley 2611A (unit 1)", "Keithley 2611A",
                    gpib="GPIB0::25"),
    BenchInstrument("Keithley 2611A (unit 2)", "Keithley 2611A",
                    gpib="GPIB0::26"),
    BenchInstrument("Keithley 2635B", gpib="GPIB0::27"),
    BenchInstrument("GW Instek GSM-20H10", usb_ids=(0x2184, 0x007D)),
    BenchInstrument("Keysight U2722A", usb_ids=(0x0957, 0x4118)),
    # Read off the B2987A's resource string at its probe sitting,
    # 2026-11-18: USB0::0x0957::0xD618::MY54320335::INSTR.
    BenchInstrument("Keysight B2987A", usb_ids=(0x0957, 0xD618)),
    # The two Korad loads bring up identical USB bridges, so their ids
    # cannot tell them apart. Quick Connect asks each matching port's
    # `*IDN?` before choosing - see `core/quick_connect.py`.
    BenchInstrument("Multicomp Pro 72-13200", serial_ids=(0x0416, 0x5011)),
    BenchInstrument("Multicomp Pro MP710772", serial_ids=(0x0416, 0x5011)),
    BenchInstrument("TDK-Lambda Z36-24", serial_ids=(0x2504, 0x0001)),
    BenchInstrument("Undalogic miniSMU MS01", serial_ids=(0x303A, 0x82A6),
                    transport="miniSMU"),
)

#: GPIB address -> what is plugged into it, from `BENCH`. Matched in
#: `gpib_key()`'s spelling - no trailing `::INSTR`, no leading zero - so
#: `GPIB0::3` covers `GPIB0::3::INSTR` and `GPIB0::03::INSTR`.
GPIB_MAP = {entry.gpib: entry.name for entry in BENCH if entry.gpib}

#: USB (vendor id, product id) -> instrument, for the USB-TMC members of
#: the fleet, from `BENCH`. Ids are as VISA spells them in the resource
#: string, which is decimal on some backends and `0x`-prefixed hex on
#: others, so both are normalised to integers before lookup.
USB_IDS = {entry.usb_ids: entry.name for entry in BENCH if entry.usb_ids}

#: Serial (vendor id, product id) -> instrument, matched against what
#: pyserial reports for a COM port.
#:
#: **Keyed on the device, never on the port.** A COM number is assigned
#: by whichever machine the device is plugged into, in whichever order
#: things were plugged in; the same miniSMU is COM5 here and COM12 on a
#: laptop. Nothing in this module keys on one - a COM number is only
#: ever printed as a label.
SERIAL_IDS = {
    # Both Korad loads. Their USB bridges report the same pair - read
    # off the MP710772 on 2026-11-17, the 72-13200's since 2026-09-15 -
    # so the ids say "one of these two" and no more. Naming either
    # would label the other wrongly in the dropdown until a connect;
    # after one, `*IDN?` names it (see `LEARNED`), and the two are told
    # apart by their USB serial numbers from then on.
    (0x0416, 0x5011): "Multicomp Pro 72-13200 or MP710772",
    # Read off the bench on 2026-09-18. 0x303A is Espressif's vendor id
    # - the MS01 is an ESP32-S3 with native USB - and 0x82A6 is
    # Undalogic's own product id under it, so the pair is specific to
    # this instrument in a way the vendor id alone is not.
    (0x303A, 0x82A6): "Undalogic miniSMU MS01",
    # Read off the bench on 2026-11-17. Windows binds its own "USB
    # Serial Device" driver to it, so the description says nothing and
    # the ids are what name it. The same pair is in the driver's
    # `USB_IDS`, which is a different job: that one decides who is sent
    # `INST:NSEL` before `*IDN?`, this one only labels a dropdown row.
    (0x2504, 0x0001): "TDK-Lambda Z36-24",
}

#: Tokens in a port's USB descriptor strings -> instrument, tried when
#: the ids are not in the table above. A device that says what it is in
#: its product or manufacturer string is telling the truth about itself
#: as surely as its ids do, and this is what separates the miniSMU from
#: the next USB-serial adapter on the bench - the generic bridges
#: (CH340, CP210x, FTDI) say the chip's name and nothing else.
#:
#: This is the fallback, not the main match. The miniSMU is the case it
#: was written for and does **not** need it: Windows describes it as
#: "USB Serial Device" and nothing else, so its ids in `SERIAL_IDS` are
#: what names it. A device that does say what it is gets named without
#: anyone editing a table.
SERIAL_HINTS = (
    ("minismu", "Undalogic miniSMU MS01"),
    ("undalogic", "Undalogic miniSMU MS01"),
    # A model number is specific; the brand is not - there are two
    # Multicomp Pro loads - so the models are tried first.
    ("72-13200", "Multicomp Pro 72-13200"),
    ("mp710772", "Multicomp Pro MP710772"),
    ("multicomp", "Multicomp Pro 72-13200 or MP710772"),
)

#: What a connect identified, for the rest of this session:
#: identity key -> `DISPLAY_NAME`. Filled by `remember()` from the
#: `*IDN?` reply, which is the only authority on what an instrument is,
#: so it is consulted before the tables above.
#:
#: Session-scoped on purpose. A remembered name written to disk would be
#: a second place bench wiring lives, and it would go stale silently the
#: first time something was swapped while the app was closed.
LEARNED = {}

#: Interfaces this bench uses. Everything else - TCPIP above all - is
#: not scanned for and not shown; a LAN instrument is still reachable by
#: typing its address into the box, which stays editable.
KEPT_INTERFACES = ("GPIB", "USB", "ASRL")

_ADDRESS = re.compile(r"^(?P<interface>[A-Za-z]+)(?P<board>\d*)::(?P<rest>.*)$")


def _number(text):
    """`0x05E6`, `1510` or `05E6` as an int, or None."""
    text = str(text).strip()
    try:
        return int(text, 0)
    except ValueError:
        pass
    try:
        return int(text, 16)
    except ValueError:
        return None


def gpib_key(address):
    """A GPIB address in one spelling: `GPIB0::3`, for `GPIB0::03::INSTR`,
    `gpib0::3` or `GPIB::3::INSTR` alike. None if it is not GPIB.

    The 487 has been typed as `GPIB0::03` at every bench sitting, and
    VISA lists it as `GPIB0::3`. They are the same instrument, so they
    must find the same name.
    """
    match = _ADDRESS.match(str(address).strip())
    if match is None or match.group("interface").upper() != "GPIB":
        return None
    primary = match.group("rest").split("::")[0].strip()
    if not primary.isdigit():
        return None
    return f"GPIB{match.group('board') or '0'}::{int(primary)}"


def interface_of(address):
    """`GPIB`, `USB`, `ASRL`, `TCPIP`... or "" if it is not an address."""
    match = _ADDRESS.match(str(address).strip())
    return match.group("interface").upper() if match else ""


def usb_ids(address):
    """(vendor, product) from a USB resource string, or None."""
    parts = str(address).split("::")
    if len(parts) < 3 or not parts[0].upper().startswith("USB"):
        return None
    vendor, product = _number(parts[1]), _number(parts[2])
    if vendor is None or product is None:
        return None
    return (vendor, product)


def com_port_of(address):
    """`ASRL3::INSTR` -> `COM3`, the name pyserial knows it by.

    Windows only in effect, which is where this bench is. On anything
    else the ASRL number is not a COM number and this returns None, so
    the port is matched by its own name instead.
    """
    match = _ADDRESS.match(str(address).strip())
    if match is None or match.group("interface").upper() != "ASRL":
        return None
    digits = match.group("board")
    if not digits:
        # `ASRL::3::INSTR` rather than `ASRL3::INSTR`; both spellings
        # exist in the wild and mean the same port.
        digits = match.group("rest").split("::")[0]
    return f"COM{digits}" if digits.isdigit() else None


def serial_ports():
    """`{port name: {ids, description, text, serial_number}}` for this host.

    A port with no vendor id is not a USB device: on this bench those
    are the motherboard's own UARTs, which is what `ASRL1::INSTR` and
    `ASRL3::INSTR` are, and no instrument has ever been on one. That is
    the difference `keep()` uses.

    Empty when pyserial is missing, which leaves every serial address
    unnamed and unkept rather than raising - the same shape the
    transports take.
    """
    try:
        from serial.tools import list_ports
    except Exception:
        return {}
    out = {}
    try:
        for port in list_ports.comports():
            out[port.device] = {
                "ids": (port.vid, port.pid),
                "description": (port.description or "").strip(),
                # Everything the device says about itself. Read from the
                # descriptors the host already has; **no port is
                # opened**, deliberately. Opening a serial port toggles
                # DTR, and that resets an ESP32-based device like the
                # miniSMU - a refresh must never do that to an
                # instrument somebody is using.
                "text": " ".join(str(value) for value in (
                    port.description, port.product, port.manufacturer,
                    port.serial_number, port.hwid) if value),
                "serial_number": port.serial_number,
            }
    except Exception:
        return {}
    return out


def port_info(address, ports=None):
    """What pyserial knows about the port behind a serial address."""
    port = com_port_of(address) or str(address).strip().upper()
    return (ports if ports is not None else serial_ports()).get(port)


def identity_key(address, ports=None):
    """What to remember a connected instrument under.

    A serial device is remembered by its **USB identity**, not by its
    port: the same miniSMU is COM5 on this machine and COM12 on the next
    one, and a name pinned to the port number would follow the port
    rather than the instrument. Everything else is remembered by its
    address, which is where it is wired.
    """
    text = str(address).strip()
    if interface_of(text) == "ASRL" or text.upper().startswith("COM"):
        info = port_info(text, ports)
        if info and info["ids"][0] is not None:
            return ("usb-serial", info["ids"], info.get("serial_number"))
        return None
    return ("address", gpib_key(text) or text.upper().replace("::INSTR", ""))


def remember(address, name, ports=None):
    """Record what a connect identified at `address`, for this session."""
    key = identity_key(address, ports)
    if key and name:
        LEARNED[key] = name
    return key


def describe(address, ports=None):
    """What to call this address, or None when nothing here knows.

    `ports` is the mapping `serial_ports()` returns, passed in so a
    dropdown refresh enumerates the host's ports once rather than once
    per address.
    """
    text = str(address).strip()
    interface = interface_of(text)

    # What a connect actually found beats every table here: the tables
    # describe the wiring somebody wrote down, and `*IDN?` describes the
    # instrument that answered.
    learned = LEARNED.get(identity_key(text, ports))
    if learned:
        return learned

    if interface == "GPIB":
        return GPIB_MAP.get(gpib_key(text))

    if interface == "USB":
        return USB_IDS.get(usb_ids(text))

    if interface == "ASRL" or text.upper().startswith("COM"):
        info = port_info(text, ports)
        if not info:
            return None
        named = SERIAL_IDS.get(info["ids"])
        if named:
            return named
        haystack = info.get("text", "").lower()
        for token, name in SERIAL_HINTS:
            if token in haystack:
                return name
        # Not one of ours by ids or by name, but the host knows what the
        # device calls itself. "Silicon Labs CP210x UART Bridge" is not
        # an instrument's name and is still more use than `ASRL5`.
        return info.get("description") or None

    return None


def keep(address, ports=None):
    """True if this address is one of the bench's instruments.

    GPIB is kept whatever is on it: the adapter is this bench's own, and
    an instrument moved to a new address must not vanish from the list
    because a table was not updated. USB and serial are kept when the
    bus ids say which instrument they are, which is what removes the
    phantom `ASRL1::INSTR` ports and every device that is not an
    instrument at all.
    """
    interface = interface_of(address)
    if interface == "GPIB":
        return True
    if interface == "USB":
        return usb_ids(address) in USB_IDS
    if interface == "ASRL" or str(address).upper().startswith("COM"):
        # Kept when it is a USB device, named or not: an instrument
        # whose ids are not in `SERIAL_IDS` yet must still be in the
        # list. A port with no USB ids behind it is a motherboard UART.
        info = port_info(address, ports)
        return bool(info and info["ids"][0] is not None)
    return False


def label(address, ports=None):
    """The dropdown entry: `Keysight B2901A - GPIB0::9::INSTR`.

    The address stays in the label rather than being replaced by the
    name. Two of the same model would otherwise be one entry written
    twice, and the address is what a person compares against the sticker
    on the back of the instrument.
    """
    name = describe(address, ports)
    return f"{name} - {address}" if name else str(address)


def address_of(label_text):
    """The address back out of a label, for connecting.

    A typed address is returned unchanged, so the box stays a box: this
    only has to undo what `label()` did.
    """
    text = str(label_text).strip()
    return text.split(" - ", 1)[1].strip() if " - " in text else text


def filtered(addresses, show_all=False, ports=None):
    """`(labels, mapping)` for the dropdown, in the order given.

    `show_all` keeps everything the scan found, still labelled where a
    name is known, for a borrowed instrument that is not in the tables.
    """
    if ports is None:
        ports = serial_ports()
    labels, mapping = [], {}
    for address in addresses:
        if not show_all and not keep(address, ports):
            continue
        text = label(address, ports)
        if text not in mapping:
            labels.append(text)
            mapping[text] = str(address)
    return labels, mapping
