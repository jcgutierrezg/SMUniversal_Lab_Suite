"""The connection panel's Quick Connect row and its Manual switch.

Driven through the real panel in a real window, with the transports
faked: what the operator sees first, that nothing is scanned or probed
until it is needed, and that a press of Connect reaches the instrument
the table names - or refuses the one that answers instead.
"""
import time
import tkinter as tk

import pytest

pytestmark = [pytest.mark.gui]

from smuniversal_lab_suite.core import addresses, quick_connect
from smuniversal_lab_suite.core.addresses import BenchInstrument
from smuniversal_lab_suite.core.base_app import LabApp
from smuniversal_lab_suite.core.gui import connection_panel
from smuniversal_lab_suite.core.transports.ni_gpib_usb_hs_transport import (
    NIUSBGPIBTransport,
)
from smuniversal_lab_suite.core.transports.null_transport import NullTransport
from smuniversal_lab_suite.drivers.dummy_smu import DummySMU
from smuniversal_lab_suite.drivers.keithley_2400 import Keithley2400
from smuniversal_lab_suite.experiments.iv_sweep.experiment import (
    IVSweepExperiment,
)


class _Dialogs:
    def __init__(self):
        self.shown = []

    def showerror(self, title, message):
        self.shown.append(("error", title, message))

    def showwarning(self, title, message):
        self.shown.append(("warning", title, message))


class _FakeVisa(NullTransport):
    """A VISA that owns a GPIB board and answers as the dummy SMU."""

    opened = []

    @classmethod
    def gpib_boards(cls):
        return ["GPIB0::INTFC"]

    def connect(self, address=None, **kwargs):
        type(self).opened.append(address)
        return super().connect(address, **kwargs)


@pytest.fixture
def window(monkeypatch):
    dialogs = _Dialogs()
    monkeypatch.setattr(connection_panel, "messagebox", dialogs)
    # A connect teaches the session what answered at an address; keep
    # that lesson inside this test.
    monkeypatch.setattr(addresses, "LEARNED", {})
    scans = []
    monkeypatch.setattr(
        connection_panel.VisaTransport, "list_available",
        classmethod(lambda cls: scans.append(cls) or []))
    monkeypatch.setattr(
        NIUSBGPIBTransport, "_probe_adapters",
        staticmethod(lambda: pytest.fail("the direct adapter was probed")))
    monkeypatch.setattr(
        connection_panel.VisaTransport, "gpib_boards",
        classmethod(lambda cls: pytest.fail("GPIB boards were probed")))
    root = tk.Tk()
    app = LabApp(root, IVSweepExperiment)
    # The connect task runs inline. These tests are about which address
    # is opened and what the row says, not threading; on a worker
    # thread, `on_connected` would touch Tk outside a running mainloop.
    monkeypatch.setattr(app, "run_in_background",
                        lambda fn, on_error=None: fn())
    root.update_idletasks()
    try:
        yield app, root, dialogs, scans
    finally:
        root.destroy()


def _until(root, condition, deadline_s=10.0):
    """Pump the event loop until `condition()` holds. A liveness bound,
    not a timing claim: it fails only if the connect never finishes."""
    end = time.monotonic() + deadline_s
    while time.monotonic() < end:
        root.update()
        if condition():
            return True
        time.sleep(0.01)
    return False


def _row(app):
    return app.conn_widgets["source"]


def test_the_panel_opens_on_quick_connect_without_scanning(window):
    """Nothing is scanned or probed by opening a window: Quick Connect
    looks only when Connect is pressed, and the Manual dropdown is
    filled the first time Manual is ticked."""
    app, root, _, scans = window
    w = _row(app)
    assert app.manual_connection_var.get() is False
    assert w["instrument_combo"].winfo_manager() == "grid"
    for key in ("transport_combo", "address_combo", "refresh_btn"):
        assert w[key].winfo_manager() == "", key
    assert app.show_all_addresses_box.winfo_manager() == ""
    assert scans == []


def test_manual_shows_the_full_row_and_scans_once(window):
    app, root, _, scans = window
    w = _row(app)
    app.manual_connection_var.set(True)
    connection_panel._mode_changed(app)
    assert w["transport_combo"].winfo_manager() == "grid"
    assert w["instrument_combo"].winfo_manager() == ""
    assert app.show_all_addresses_box.winfo_manager() == "grid"
    assert len(scans) == 1

    app.manual_connection_var.set(False)
    connection_panel._mode_changed(app)
    app.manual_connection_var.set(True)
    connection_panel._mode_changed(app)
    assert len(scans) == 1, "Manual rescanned on every tick"


def test_the_list_holds_this_windows_instruments_and_the_demo(window):
    app, *_ = window
    values = list(_row(app)["instrument_combo"]["values"])
    assert "Keithley 2400" in values
    assert "Keithley 2611A (unit 2)" in values
    # Refused by every window, so never offered.
    assert "Keysight 34401A" not in values
    assert values[-1] == quick_connect.DEMO


def test_connect_with_nothing_chosen_asks_for_an_instrument(window):
    app, root, dialogs, _ = window
    connection_panel._connect_pressed(app, "source")
    assert dialogs.shown and dialogs.shown[0][0] == "warning"
    assert not app.is_connected("source")


def test_the_demo_connects_from_the_quick_row(window):
    app, root, dialogs, _ = window
    _row(app)["instrument_var"].set(quick_connect.DEMO)
    connection_panel._connect_pressed(app, "source")
    w = _row(app)
    assert _until(root, lambda: w["connect_btn"].cget("text")
                  == "Disconnect"), dialogs.shown
    assert app.is_connected("source")
    assert w["status"].cget("text") == "DEMO - simulated"
    assert dialogs.shown == []


def _offer(app, monkeypatch, entry, driver_cls):
    w = _row(app)
    w["offered"][entry.name] = (entry, driver_cls)
    w["instrument_var"].set(entry.name)
    monkeypatch.setitem(connection_panel.TRANSPORTS, "VISA", _FakeVisa)
    _FakeVisa.opened = []


def test_quick_connect_opens_the_tables_address(window, monkeypatch):
    app, root, dialogs, _ = window
    entry = BenchInstrument("Bench dummy", DummySMU.DISPLAY_NAME,
                            gpib="GPIB0::5")
    _offer(app, monkeypatch, entry, DummySMU)
    connection_panel._connect_pressed(app, "source")

    w = _row(app)
    # The row is updated through the UI queue after the role is taken,
    # so wait for the row, not the role.
    assert _until(root, lambda: w["connect_btn"].cget("text")
                  == "Disconnect"), dialogs.shown
    assert app.is_connected("source")
    assert _FakeVisa.opened == ["GPIB0::5::INSTR"]
    assert w["status"].cget("text") == "Bench dummy"
    assert w["connect_btn"].cget("text") == "Disconnect"

    connection_panel._connect_pressed(app, "source")
    assert not app.is_connected("source")
    assert w["connect_btn"].cget("text") == "Connect"


def test_a_different_instrument_answering_is_refused(window, monkeypatch):
    """The 2400 is asked for; the dummy answers. Refused with what did
    answer, and the role is left empty."""
    app, root, dialogs, _ = window
    entry = BenchInstrument("Keithley 2400", gpib="GPIB0::23")
    _offer(app, monkeypatch, entry, Keithley2400)
    connection_panel._connect_pressed(app, "source")

    assert _until(root, lambda: dialogs.shown)
    kind, title, message = dialogs.shown[0]
    assert kind == "error"
    assert "answered as" in message and "Manual" in message
    assert not app.is_connected("source")
