"""What an instrument can hold, and what its compliance can be.

Three declarations arrived with the Keithley 487, all on
`BaseInstrument` so that an experiment asks them of whatever it is
holding:

* `SOURCE_FUNCTIONS` - the quantities `set_source_function()` takes.
  The 487 holds a voltage only, and a four-contact tab has to refuse it
  at Connect rather than fail at Run.
* `COMPLIANCE_CHOICES` - a compliance that is a menu, not a number.
* `COMPLIANCE_SETS_MEASURE_RANGE` - False where the compliance is a
  protection only, so the measurement range is not derived from it.

Tested here against stand-ins rather than the 487's driver, so a failure
is a failure of the contract and of the panels' helpers, not a quirk of
one model. The 487 is held to them in its own file.
"""
from smuniversal_lab_suite.core.checkup.probes import probe_levels_for
from smuniversal_lab_suite.core.gui.widgets import (
    compliance_label_text,
    compliance_values,
    measure_range_for,
    refresh_source_modes,
    require_source_mode,
    settle_compliance,
)
from smuniversal_lab_suite.core.limits import SMULimits
from smuniversal_lab_suite.core.ranges import AUTO
from smuniversal_lab_suite.drivers.base_instrument import BaseInstrument
from smuniversal_lab_suite.drivers.keithley_487 import Keithley487
from smuniversal_lab_suite.drivers.keysight_b2987a import KeysightB2987A
from smuniversal_lab_suite.drivers.registry import (
    KNOWN_LOADS,
    KNOWN_METERS,
    KNOWN_SMUS,
    KNOWN_SUPPLIES,
)
from smuniversal_lab_suite.experiments.fixed_source.experiment import (
    FixedSourceExperiment,
)
from smuniversal_lab_suite.experiments.hall.experiment import HallExperiment
from smuniversal_lab_suite.experiments.iv_sweep.experiment import (
    IVSweepExperiment,
)
from smuniversal_lab_suite.experiments.ossila_4pp.experiment import (
    Ossila4PPExperiment,
)
from smuniversal_lab_suite.experiments.vanderpauw.experiment import (
    VanDerPauwExperiment,
)

MENU = (25e-6, 2.5e-3)

#: A voltage source beside an ammeter, on separate terminals: they
#: measure current only, and their off always opens a relay.
_VOLTAGE_SOURCE_AMMETERS = (Keithley487, KeysightB2987A)


class VoltageOnly:
    """A 487-shaped instrument: holds a voltage, limit on a menu."""

    DISPLAY_NAME = "Voltage-only (test double)"
    CAN_SOURCE = True
    SOURCE_FUNCTIONS = ("voltage",)
    COMPLIANCE_CHOICES = {"current": MENU}
    COMPLIANCE_SETS_MEASURE_RANGE = False
    HAS_COMPLIANCE = True
    LIMITS = SMULimits(max_voltage=505.0, max_current=2.5e-3,
                       voltage_ranges=[50.5, 505.0],
                       current_ranges=[2e-9, 2e-6, 2e-3])

    source_functions = classmethod(BaseInstrument.source_functions.__func__)
    supports_sourcing = classmethod(BaseInstrument.supports_sourcing.__func__)
    supports_current_sourcing = classmethod(
        BaseInstrument.supports_current_sourcing.__func__)
    supports_setting_a_level = classmethod(
        BaseInstrument.supports_setting_a_level.__func__)
    supports_compliance = classmethod(
        BaseInstrument.supports_compliance.__func__)
    compliance_choices = classmethod(
        BaseInstrument.compliance_choices.__func__)
    compliance_sets_measure_range = classmethod(
        BaseInstrument.compliance_sets_measure_range.__func__)


class Radio:
    def __init__(self):
        self.state = "normal"

    def config(self, state):
        self.state = state


class Var:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


def test_every_registered_instrument_holds_both_quantities(check):
    """Until the 487, every driver took both, and the default says so.
    A driver that narrows it has to mean it."""
    check("the default is both",
          BaseInstrument.SOURCE_FUNCTIONS == ("voltage", "current"))
    for cls in (*KNOWN_SMUS, *KNOWN_LOADS, *KNOWN_SUPPLIES):
        if cls.SOURCE_FUNCTIONS != ("voltage", "current"):
            continue
        check(f"{cls.__name__} holds both",
              set(cls.source_functions()) == {"voltage", "current"})


def test_current_sourcing_needs_both_a_source_and_a_current(check):
    """A load holds a current by sinking it, so it is not a current
    source. The 487 sources, but not a current. Only the two together
    are what a four-contact measurement needs."""
    for cls in KNOWN_SMUS + KNOWN_SUPPLIES:
        if "current" in cls.SOURCE_FUNCTIONS:
            check(f"{cls.__name__} pushes a current",
                  cls.supports_current_sourcing())
    for cls in (*KNOWN_LOADS, *KNOWN_METERS):
        check(f"{cls.__name__} does not",
              not cls.supports_current_sourcing())
    check("a voltage-only source does not",
          not VoltageOnly.supports_current_sourcing())
    check("but it does source", VoltageOnly.supports_sourcing())


def test_four_contact_tabs_refuse_a_voltage_only_source(check):
    """By capability: the role names `current_sourcing`, and the
    instrument declares it cannot."""
    for experiment in (VanDerPauwExperiment, HallExperiment,
                       Ossila4PPExperiment):
        required = experiment.ROLE_REQUIRES.get("source", ())
        check(f"{experiment.__name__} requires current sourcing",
              "current_sourcing" in required, f"{required}")
        refused = [c for c in required
                   if not getattr(VoltageOnly, f"supports_{c}")()]
        check(f"{experiment.__name__} refuses it",
              refused == ["current_sourcing"], f"{refused}")
    for experiment in (IVSweepExperiment, FixedSourceExperiment):
        required = experiment.ROLE_REQUIRES.get("source", ())
        check(f"{experiment.__name__} takes it",
              all(getattr(VoltageOnly, f"supports_{c}")()
                  for c in required), f"{required}")


def test_the_radio_for_a_missing_mode_is_greyed_and_the_form_moves(check):
    radios = {"voltage": Radio(), "current": Radio()}
    var = Var("current")
    logged = []
    moved = refresh_source_modes(radios, var, VoltageOnly, logged.append)
    check("current greyed", radios["current"].state == "disabled")
    check("voltage live", radios["voltage"].state == "normal")
    check("the form moved to voltage", var.get() == "voltage")
    check("and said so", moved and logged, f"{logged}")

    # And back: an instrument with both re-enables what was greyed.
    class Both(VoltageOnly):
        SOURCE_FUNCTIONS = ("voltage", "current")

    moved = refresh_source_modes(radios, var, Both)
    check("re-enabled", radios["current"].state == "normal")
    check("nothing to move", moved is False)


def test_a_missing_mode_is_refused_at_run(check):
    """The radio is greyed at connect, but a mode can arrive from a form
    filled in before the instrument was connected."""
    try:
        require_source_mode(VoltageOnly, "current")
    except ValueError as exc:
        check("names what it can do", "voltage" in str(exc), str(exc))
    else:
        check("current refused", False)
    require_source_mode(VoltageOnly, "voltage")
    require_source_mode(None, "current")


def test_a_compliance_menu_is_offered_as_a_menu(check):
    values, menu = compliance_values(VoltageOnly, "voltage", ["1"])
    check("the menu, safest first", values == ["2.5e-05", "0.0025"],
          f"{values}")
    check("read-only", menu is True)

    class Plain(VoltageOnly):
        COMPLIANCE_CHOICES = None

    values, menu = compliance_values(Plain, "voltage", ["1"])
    check("otherwise the range list", values == ["2e-09", "2e-06", "0.002"],
          f"{values}")
    check("editable", menu is False)
    values, menu = compliance_values(None, "voltage", ["1"])
    check("and the fallback with nothing connected",
          (values, menu) == (["1"], False))


class _Var:
    """The two methods of a `tk.StringVar` that `settle_compliance` uses."""

    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


def _settle(typed, values, menu, keep_typed):
    var, said = _Var(typed), []
    settle_compliance(var, values, menu, keep_typed=keep_typed,
                      log=said.append, instrument="the stand-in")
    return var.value, said


def test_connect_keeps_the_compliance_the_operator_typed(check):
    """The IV window's 1e-3 was replaced by 0.0001 at every Connect to an
    instrument whose range list spells it 0.001: the check compared
    spellings, not values. A newcomer then ran a 1 kOhm sample into a
    0.1 mA limit without having changed anything."""
    ranges = ["1e-06", "0.0001", "0.001", "0.1"]
    check("a range list keeps a typed value it does not list",
          _settle("1e-3", ranges, False, True) == ("1e-3", []))
    check("or one between its ranges",
          _settle("2m", ranges, False, True) == ("2m", []))
    check("a menu takes it by value, in the menu's spelling",
          _settle("2.5e-5", ["2.5e-05", "0.0025"], True, True)
          == ("2.5e-05", []))

    value, said = _settle("1e-3", ["2.5e-05", "0.0025"], True, True)
    check("a value off the menu is replaced, safest first",
          value == "2.5e-05", value)
    check("and the console says so",
          len(said) == 1 and "1e-3" in said[0] and "the stand-in" in said[0],
          f"{said}")
    value, said = _settle("abc", ranges, False, True)
    check("an unreadable value is replaced by the middle range",
          value == "0.001" and len(said) == 1, f"{value} {said}")


def test_a_mode_change_resets_the_compliance(check):
    """Amps become volts: the number in the box meant something else."""
    volts = ["0.2", "2", "20", "200"]
    check("not listed: the middle of a range list",
          _settle("1e-3", volts, False, False) == ("20", []))
    check("not listed: the head of a menu",
          _settle("1e-3", ["2.5e-05", "0.0025"], True, False)
          == ("2.5e-05", []))
    check("listed: kept", _settle("2", volts, False, False) == ("2", []))


def test_a_protection_only_compliance_leaves_the_range_to_the_instrument(
        check):
    """The reason the declaration exists: 25 uA would otherwise pin a
    picoammeter to its 200 uA range."""
    check("AUTO on the 487 shape",
          measure_range_for(VoltageOnly, 25e-6) is AUTO)

    class Plain(VoltageOnly):
        COMPLIANCE_SETS_MEASURE_RANGE = True

    check("the compliance elsewhere",
          measure_range_for(Plain, 1e-4) == 1e-4)
    check("the compliance with nothing connected",
          measure_range_for(None, 1e-4) == 1e-4)
    label, note = compliance_label_text(VoltageOnly, "voltage")
    check("still called a compliance", "compliance" in label, label)
    check("and the note says it is a protection only",
          "protection only" in note, note)


def test_the_checkup_probes_at_a_value_on_the_menu(check):
    """A compliance off the menu is refused outright, so the probe
    cannot be clamped onto one - it takes the safest entry."""
    probe = probe_levels_for(VoltageOnly())
    check("current compliance on the menu",
          probe.compliance_i == MENU[0], f"{probe.compliance_i}")
    check("and said so",
          any("nothing else" in note for note in probe.notes),
          f"{probe.notes}")


def test_what_each_instrument_measures_is_declared(check):
    """Both by default, and the two voltage-source ammeters the
    exceptions - the 487 and the B2987A, whose `measure()` never reports
    a voltage, and the checkup has to know that a None from them is the
    answer rather than a reply that would not parse."""
    check("the default is both",
          BaseInstrument.measure_functions() == ("voltage", "current"))
    for cls in (*KNOWN_SMUS, *KNOWN_LOADS, *KNOWN_SUPPLIES):
        expected = (("current",) if cls in _VOLTAGE_SOURCE_AMMETERS
                    else ("voltage", "current"))
        check(f"{cls.__name__} measures {expected}",
              cls.measure_functions() == expected,
              f"{cls.measure_functions()}")
    # A meter reads the one quantity it is configured for: DC volts on
    # the 34401A, current on the 6485 picoammeter, which has nothing
    # else to read.
    for cls in KNOWN_METERS:
        expected = (("current",) if cls.__name__ == "Keithley6485"
                    else ("voltage",))
        check(f"{cls.__name__} measures {expected}",
              cls.measure_functions() == expected,
              f"{cls.measure_functions()}")


def test_only_the_voltage_source_ammeters_declare_an_off_that_disconnects(
        check):
    """Claimed only where it is known - the 487's standby relay, and the
    B2987A's NORM off, 0 V and the relay open: every other instrument
    says what its off does through HIGH_Z_OFF."""
    check("not by default", BaseInstrument.OUTPUT_OFF_DISCONNECTS is False)
    for cls in (*KNOWN_SMUS, *KNOWN_LOADS, *KNOWN_SUPPLIES):
        check(f"{cls.__name__}",
              cls.OUTPUT_OFF_DISCONNECTS is (cls in _VOLTAGE_SOURCE_AMMETERS))
