"""A sub-count source voltage is refused on every model that measured one.

Decided 2026-12-03, from the 2026-09-11 walks (2026-10-15 for the 487):
below ten counts of the active source range a commanded voltage is the
output's zero offset, with a sign nobody chose. On the 487, which
measures no voltage, that sign is what a run records.

Each case is the count the driver declares, the range it was measured
on, and the level the walk last saw the output change at - so the test
holds the arithmetic in the driver to the measurement in the note. Both
sides of the boundary are exercised: a guard tested only from below
passes against a driver that refuses everything.
"""
import pytest

from smuniversal_lab_suite.core.ranges import RangeError
from smuniversal_lab_suite.core.transports.base import Transport
from smuniversal_lab_suite.drivers.base_smu import BaseSMU
from smuniversal_lab_suite.drivers.gwinstek_gsm20h10 import GWInstekGSM20H10
from smuniversal_lab_suite.drivers.keithley_487 import Keithley487
from smuniversal_lab_suite.drivers.keithley_2400 import Keithley2400
from smuniversal_lab_suite.drivers.keithley_2401 import Keithley2401
from smuniversal_lab_suite.drivers.keithley_2611a import Keithley2611A
from smuniversal_lab_suite.drivers.keithley_2635b import Keithley2635B
from smuniversal_lab_suite.drivers.keysight_b2901a import KeysightB2901A
from smuniversal_lab_suite.drivers.keysight_u2722a import KeysightU2722A
from smuniversal_lab_suite.drivers.registry import KNOWN_SMUS

#: driver -> (declared counts, range measured on in V, measured level in V)
CASES = {
    GWInstekGSM20H10: (65536, 2.0, 30.5e-6),
    Keithley2401: (32768, 2.0, 61e-6),
    Keithley2611A: (16384, 2.0, 122e-6),
    Keithley2635B: (65536, 2.0, 30.5e-6),
    KeysightB2901A: (262144, 2.0, 7.6e-6),
    Keithley487: (25250, 50.5, 2e-3),
}


class Recorder(Transport):
    """Takes every write; answers any query with a zero."""

    def __init__(self):
        super().__init__()
        self.sent = []
        self.connected = True

    def connect(self, address, **kwargs):
        self.connected = True

    def close(self):
        self.connected = False

    def _write(self, text):
        self.sent.append(text)

    def _read(self, timeout_s):
        return "0"


@pytest.mark.parametrize("cls", tuple(CASES), ids=lambda c: c.__name__)
def test_a_sub_count_voltage_is_refused(cls, check):
    counts, measured_on, crossing = CASES[cls]
    check("the declared count reproduces the measured level",
          cls.SOURCE_COUNTS_PER_RANGE["voltage"] == counts
          and abs(measured_on / counts - crossing) / crossing < 0.02,
          f"{measured_on} / {cls.SOURCE_COUNTS_PER_RANGE['voltage']}")
    check("and the axis says it is refused",
          cls.sub_count_state("voltage") == BaseSMU.SUB_COUNT_REFUSED)

    transport = Recorder()
    smu = cls(transport)
    smu._record_source_range("voltage", measured_on)
    floor = smu.source_level_floor("voltage")
    expected = measured_on / counts * cls.MIN_LEVEL_COUNTS
    check("the floor is ten counts of the active range",
          floor is not None and abs(floor - expected) < expected * 1e-9,
          f"{floor} vs {expected}")

    before = len(transport.sent)
    with pytest.raises(RangeError):
        smu.set_voltage_level(floor / 10.0)
    check("nothing was written before the refusal",
          len(transport.sent) == before, transport.sent[before:])

    smu.set_voltage_level(floor)
    check("the floor itself goes out", len(transport.sent) > before,
          transport.sent[before:])
    smu.set_voltage_level(0.0)
    check("zero is never refused", True)


def test_the_2400_shares_the_setter_but_not_the_number(check):
    """The 2401's count is the 2401's. The 2400's converter has not been
    measured, so the shared setter's guard refuses nothing there."""
    check("unmeasured", Keithley2400.sub_count_state("voltage")
          == BaseSMU.SUB_COUNT_UNMEASURED)
    transport = Recorder()
    smu = Keithley2400(transport)
    smu._record_source_range("voltage", 2.0)
    smu.set_voltage_level(1e-6)
    check("a microvolt goes out", bool(transport.sent), transport.sent)


def test_every_refused_voltage_axis_is_tested_here(check):
    """A driver that starts refusing on the voltage axis arrives with a
    case above, so its count is held to a measurement."""
    refusing = {cls for cls in KNOWN_SMUS
                if cls.sub_count_state("voltage") == BaseSMU.SUB_COUNT_REFUSED}
    # The U2722A refuses by its own override, tested in test_u2722a.py.
    untested = refusing - set(CASES) - {KeysightU2722A}
    check("no refusing voltage axis is untested",
          not untested, sorted(c.__name__ for c in untested))
