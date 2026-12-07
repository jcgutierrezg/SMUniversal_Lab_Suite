"""Quick Connect: the bench table, the routes it chooses, and connecting.

No Tk here. `core/quick_connect.py` is kept free of the GUI so that how
an instrument is reached can be tested without a window;
`test_quick_connect_panel.py` covers the panel.
"""
import pytest

from smuniversal_lab_suite.core import addresses, quick_connect
from smuniversal_lab_suite.core.addresses import BENCH, BenchInstrument
from smuniversal_lab_suite.core.base_app import (
    InstrumentMismatch,
    InstrumentUnsuitable,
    LabApp,
)
from smuniversal_lab_suite.drivers import registry
from smuniversal_lab_suite.drivers.dummy_smu import DummySMU
from smuniversal_lab_suite.drivers.keithley_2400 import Keithley2400
from tools.build_docs import measurement_windows, runs_window

# ------------------------------------------------------------------
# the bench table
# ------------------------------------------------------------------


def test_every_bench_entry_names_a_registered_driver(check):
    for entry in BENCH:
        check(f"{entry.name}: driver registered",
              registry.driver_by_display_name(entry.driver) is not None,
              entry.driver)


def test_every_bench_entry_says_exactly_one_way_it_is_attached(check):
    for entry in BENCH:
        ways = [w for w in (entry.gpib, entry.usb_ids, entry.serial_ids) if w]
        check(f"{entry.name}: one way", len(ways) == 1, repr(ways))


def test_no_two_instruments_share_a_gpib_address():
    gpib = [entry.gpib for entry in BENCH if entry.gpib]
    assert len(gpib) == len(set(gpib)), gpib


def test_gpib_addresses_are_in_the_spelling_the_dropdown_matches(check):
    """`GPIB_MAP` is looked up by `gpib_key()`, so an entry in any other
    spelling would never name its dropdown row."""
    for entry in BENCH:
        if entry.gpib:
            check(f"{entry.name}: {entry.gpib}",
                  addresses.gpib_key(entry.gpib) == entry.gpib)


def test_by_name_is_exactly_the_instruments_without_an_idn(check):
    """An instrument that answers `*IDN?` is identified, never assumed;
    one that does not has no other way in."""
    for entry in BENCH:
        driver = registry.driver_by_display_name(entry.driver)
        check(f"{entry.name}: by_name matches an empty MODEL_IDS",
              entry.by_name == (not driver.MODEL_IDS),
              f"by_name={entry.by_name}, MODEL_IDS={driver.MODEL_IDS}")


def test_serial_instruments_are_also_labelled_in_the_manual_dropdown(check):
    for entry in BENCH:
        if entry.serial_ids:
            check(f"{entry.name}: ids in SERIAL_IDS",
                  entry.serial_ids in addresses.SERIAL_IDS)


def test_the_dropdown_maps_are_read_off_the_bench_table():
    assert addresses.GPIB_MAP["GPIB0::26"] == "Keithley 2611A (unit 2)"
    assert addresses.GPIB_MAP["GPIB0::16"] == "Keithley 236"
    assert addresses.USB_IDS[(0x0957, 0xD618)] == "Keysight B2987A"


# ------------------------------------------------------------------
# which instruments a window is offered
# ------------------------------------------------------------------


def test_the_offer_agrees_with_the_instrument_guide(check):
    """`usable()` and the guide's yes/no table must never disagree, or
    the dropdown offers what Connect refuses. Both read the same
    declarations; this proves they read them the same way."""
    for _name, hosted in measurement_windows():
        for experiment in hosted:
            if len(experiment.ROLES) != 1:
                continue
            (role,) = experiment.ROLES
            for driver in registry.KNOWN_DRIVERS:
                check(f"{experiment.__name__} / {driver.DISPLAY_NAME}",
                      quick_connect.usable(experiment, role, driver)
                      == runs_window(driver, [experiment]))


# ------------------------------------------------------------------
# routes
# ------------------------------------------------------------------


class _Visa:
    BOARDS = []
    LISTED = []

    @classmethod
    def gpib_boards(cls):
        return list(cls.BOARDS)

    @classmethod
    def list_available(cls):
        return list(cls.LISTED)


class _Direct:
    pass


class _Serial:
    pass


TRANSPORTS = {"VISA": _Visa, "NI GPIB-HS": _Direct, "Serial": _Serial,
              "miniSMU": _Serial}

K2400 = BenchInstrument("Keithley 2400", gpib="GPIB0::23")


def test_gpib_goes_through_visa_when_visa_owns_a_board(monkeypatch):
    monkeypatch.setattr(_Visa, "BOARDS", ["GPIB0::INTFC"])
    (route,) = quick_connect.routes(K2400, TRANSPORTS)
    assert route.transport is _Visa
    assert route.address == "GPIB0::23::INSTR"


def test_gpib_goes_direct_only_when_no_visa_backend_owns_a_board(monkeypatch):
    """The one place the direct transport is chosen without being picked.

    Mutation: return `_Direct` regardless, and the VISA test above fails;
    return `_Visa` regardless, and this one does.
    """
    monkeypatch.setattr(_Visa, "BOARDS", [])
    (route,) = quick_connect.routes(K2400, TRANSPORTS)
    assert route.transport is _Direct
    assert route.address == "GPIB0::23::INSTR"


B2987A = BenchInstrument("Keysight B2987A", usb_ids=(0x0957, 0xD618))


def test_usb_picks_the_address_with_the_instruments_ids(monkeypatch):
    monkeypatch.setattr(_Visa, "LISTED", [
        "GPIB0::9::INSTR",
        "USB0::0x2184::0x007D::GEW852313::0::INSTR",
        "USB0::0x0957::0xD618::MY54320335::INSTR",
    ])
    (route,) = quick_connect.routes(B2987A, TRANSPORTS)
    assert route.address == "USB0::0x0957::0xD618::MY54320335::INSTR"


def test_one_instrument_listed_by_two_backends_counts_once(monkeypatch):
    """The vendor VISA spells ids in hex, pyvisa-py in decimal. Counted
    twice, one instrument would be reported as two."""
    monkeypatch.setattr(_Visa, "LISTED", [
        "USB0::2391::54808::MY54320335::RAW",
        "USB0::0x0957::0xD618::MY54320335::INSTR",
        "USB0::2391::54808::MY54320335::INSTR",
    ])
    (route,) = quick_connect.routes(B2987A, TRANSPORTS)
    assert route.address == "USB0::0x0957::0xD618::MY54320335::INSTR"


def test_two_of_one_usb_model_is_refused_rather_than_guessed(monkeypatch):
    monkeypatch.setattr(_Visa, "LISTED", [
        "USB0::0x0957::0xD618::MY1::INSTR",
        "USB0::0x0957::0xD618::MY2::INSTR",
    ])
    with pytest.raises(quick_connect.QuickConnectError, match="More than one"):
        quick_connect.routes(B2987A, TRANSPORTS)


def test_a_usb_instrument_not_plugged_in_says_so(monkeypatch):
    monkeypatch.setattr(_Visa, "LISTED", ["GPIB0::9::INSTR"])
    with pytest.raises(quick_connect.QuickConnectError, match="not visible"):
        quick_connect.routes(B2987A, TRANSPORTS)


KORAD = (0x0416, 0x5011)
PORTS = {
    "COM6": {"ids": KORAD},
    "COM4": {"ids": KORAD},
    "COM7": {"ids": (0x2504, 0x0001)},
    "COM1": {"ids": (None, None)},
}
LOAD = BenchInstrument("Multicomp Pro MP710772", serial_ids=KORAD)


def test_serial_offers_every_port_with_the_instruments_ids():
    routes = quick_connect.routes(LOAD, TRANSPORTS, ports=PORTS)
    assert [r.address for r in routes] == ["COM4", "COM6"]
    assert all(r.transport is _Serial for r in routes)


def test_a_serial_instrument_not_plugged_in_says_so():
    with pytest.raises(quick_connect.QuickConnectError, match="not visible"):
        quick_connect.routes(LOAD, TRANSPORTS, ports={"COM1": PORTS["COM1"]})


# ------------------------------------------------------------------
# connecting
# ------------------------------------------------------------------


class _App:
    """Records what Quick Connect asked of the app."""

    InstrumentUnsuitable = InstrumentUnsuitable
    InstrumentMismatch = InstrumentMismatch

    def __init__(self, answers):
        # address -> driver class that answers there, or an exception
        self.answers = answers
        self.calls = []
        self.lines = []

    def log(self, *parts):
        self.lines.append(" ".join(str(p) for p in parts))

    def connect_role(self, role, transport, address, expect=None):
        self.calls.append(("auto", address))
        answer = self.answers[address]
        if isinstance(answer, Exception):
            raise answer
        if expect is not None and answer is not expect:
            raise InstrumentMismatch(f"{address} answered as {answer}")
        return answer

    def connect_role_manual(self, role, transport, address, driver_cls):
        self.calls.append(("manual", address))
        return driver_cls


class _MP:
    DISPLAY_NAME = "Multicomp Pro MP710772"


class _Other:
    DISPLAY_NAME = "Multicomp Pro 72-13200"


def test_a_shared_port_id_is_resolved_by_what_answers():
    """The Korad loads: the first port holds the other load, which is
    passed over, and the second holds the one asked for."""
    app = _App({"COM4": _Other, "COM6": _MP})
    driver, route = quick_connect.connect(
        app, "source", LOAD, _MP, TRANSPORTS, ports=PORTS)
    assert driver is _MP and route.address == "COM6"
    assert app.calls == [("auto", "COM4"), ("auto", "COM6")]


def test_when_nothing_works_every_attempt_is_reported():
    app = _App({"COM4": _Other, "COM6": ConnectionError("no reply")})
    with pytest.raises(quick_connect.QuickConnectError) as raised:
        quick_connect.connect(app, "source", LOAD, _MP, TRANSPORTS,
                              ports=PORTS)
    text = str(raised.value)
    assert "COM4" in text and "COM6" in text and "no reply" in text
    assert "Manual" in text


def test_an_unsuitable_instrument_stops_the_search():
    """The right instrument answered and the window cannot use it; another
    port will not change that, and trying one would hide the reason."""
    app = _App({"COM4": InstrumentUnsuitable("cannot"), "COM6": _MP})
    with pytest.raises(InstrumentUnsuitable):
        quick_connect.connect(app, "source", LOAD, _MP, TRANSPORTS,
                              ports=PORTS)
    assert app.calls == [("auto", "COM4")]


#: What the dialog showed at the bench, 2026-12-07: an NI-VISA PC with
#: nothing on the bus switched on.
BENCH_BERR = (
    "No VISA backend could open 'GPIB0::25::INSTR'. Tried 2 backend(s) - "
    "default: VI_ERROR_BERR (-1073807304): Bus error occurred during "
    "transfer.; @py: Please install linux-gpib (Linux) or gpib-ctypes "
    "(Windows, Linux) to use this resource type.")

UNIT1 = BenchInstrument("Keithley 2611A (unit 1)", "Keithley 2611A",
                        gpib="GPIB0::25")


def test_nothing_answering_on_gpib_says_so_plainly(monkeypatch):
    monkeypatch.setattr(_Visa, "BOARDS", ["GPIB0::INTFC"])
    app = _App({"GPIB0::25::INSTR": ConnectionError(BENCH_BERR)})
    with pytest.raises(quick_connect.QuickConnectError) as raised:
        quick_connect.connect(app, "source", UNIT1, object, TRANSPORTS)
    text = str(raised.value)
    assert "did not answer at GPIB address 25" in text
    assert "switched on" in text
    assert "gpib-ctypes" not in text and "VI_ERROR" not in text
    # Nothing is lost: the whole error is in the console.
    assert any("VI_ERROR_BERR" in line for line in app.lines)


def test_any_other_gpib_failure_keeps_the_full_error(monkeypatch):
    """A broken way to the bus is not an instrument switched off, and
    saying it was would send the operator to the wrong place."""
    monkeypatch.setattr(_Visa, "BOARDS", [])
    app = _App({"GPIB0::25::INSTR": ConnectionError(
        "Could not open the NI GPIB-USB-HS directly. On Windows the "
        "adapter must be bound to WinUSB")})
    with pytest.raises(quick_connect.QuickConnectError) as raised:
        quick_connect.connect(app, "source", UNIT1, object, TRANSPORTS)
    text = str(raised.value)
    assert "WinUSB" in text
    assert "did not answer" not in text


def test_an_instrument_without_an_idn_is_opened_with_its_driver(monkeypatch):
    monkeypatch.setattr(_Visa, "BOARDS", ["GPIB0::INTFC"])
    entry = BenchInstrument("Keithley 487", gpib="GPIB0::3", by_name=True)
    app = _App({})
    quick_connect.connect(app, "source", entry, object, TRANSPORTS)
    assert app.calls == [("manual", "GPIB0::3::INSTR")]


# ------------------------------------------------------------------
# LabApp.connect_role(expect=...)
# ------------------------------------------------------------------


class _Transport:
    def __init__(self):
        self.closed = False

    def connect(self, address, **kwargs):
        pass

    def close(self):
        self.closed = True


class _Shell:
    """Just enough of a LabApp for `connect_role` to reach `identify`."""

    def __init__(self):
        self.registry = self
        self.instruments = {}
        self.reset_ran = False

    def disconnect_role(self, role):
        pass

    def identify(self, transport):
        return DummySMU(transport), "SIMULATED,DUMMY"

    def check_role_capabilities(self, role, driver):
        pass

    def _initialise_driver(self, role, driver):
        self.reset_ran = True


def test_a_different_instrument_is_refused_before_it_is_reset():
    shell, transport = _Shell(), _Transport()
    with pytest.raises(InstrumentMismatch, match="not Keithley 2400"):
        LabApp.connect_role(shell, "source", transport, "GPIB0::23::INSTR",
                            expect=Keithley2400)
    assert transport.closed
    assert not shell.reset_ran
    assert "source" not in shell.instruments
