"""The readback verifier has to catch a query that is lying.

A tool that only confirms honest instruments is worth nothing: an honest
instrument is the case nobody needed a tool for. So every test here
builds a query with a specific way of being wrong and asserts the tool
refuses it - and one honest query, so that "refuses everything" cannot
pass either.

The dishonest shapes are not invented. Each is a way a real instrument
has behaved or could behave with the driver none the wiser:

* **echo** - the query plays back the last value written to it. This is
  the case the front-panel leg exists for, and the reason the leg cannot
  be automated: over the bus an echo and an honest read are the same
  reply.
* **constant** - the query answers the same thing forever. The
  GSM-20H10's `OUTP?` did exactly this on 2026-08-20, answering `0`
  three times with the output on.
* **latch** - the query reports what the instrument was on until the
  first bus write, and that write forever after. Passes the front-panel
  leg and the first bus leg, which is why there are three.

And two honest shapes the first version refused, both from 2026-09-11:
the Keithley and GW Instek full-scale convention (the 1 A range answers
`1.05`), and a hand-set range that was already the one in force, which
proves nothing whatever the query says.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from smuniversal_lab_suite.core.ranges import RangeError  # noqa: E402
from smuniversal_lab_suite.drivers.dummy_smu import DummySMU  # noqa: E402
from tools import bench_readback  # noqa: E402

#: Where the fake instrument's range sits before anyone touches it.
RESET_RANGE = 1e-3


class NullTransport:
    """Enough of a transport for a driver to be constructed."""

    def write(self, text):
        pass

    def query(self, text):
        return "LAB SUITE,MODEL DUMMY SMU,SIMULATED,1.0"

    def close(self):
        pass


def driver_with(reader, refuses=lambda amps: False):
    """A DummySMU whose measure-current range query behaves as given.

    `physical` is the range the instrument is actually on - where a hand
    on the panel or a bus write puts it. `applied` is the last bus write
    and `first_seen` the first. A reader is a rule over those three.

    `refuses` picks the ranges the instrument turns down, as the
    GSM-20H10 does one its compliance cannot hold: the range stays where
    it was and an error is queued.
    """

    class Model(DummySMU):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self.physical = RESET_RANGE
            self.applied = None
            self.first_seen = None
            self.queue = []

        def _apply_measure_current_range(self, amps):
            self.applied = float(amps)
            if refuses(float(amps)):
                self.queue.append((824, "Cannot exceed compliance range"))
                return
            self.physical = float(amps)
            if self.first_seen is None:
                self.first_seen = float(amps)

        def read_measure_current_range(self):
            return reader(self)

        def read_error(self):
            return self.queue.pop(0) if self.queue else (0, "")

    return Model(NullTransport())


def by_hand(driver, amps):
    """The operator: turns the dial to `amps`, then types it."""
    def operator():
        driver.physical = amps
        return repr(amps)
    return operator


def run(driver, operator, log=None):
    """Put the three legs to one subject and return the row."""
    lines = []
    row = bench_readback.one_subject(
        driver, "measure_current", "read_measure_current_range",
        "_apply_measure_current_range", "current_ranges", "A",
        lines.append, scripted=operator)
    if log is not None:
        log.extend(lines)
    return row


# ---------------------------------------------------------------
# ranges
# ---------------------------------------------------------------
def test_an_echoing_query_is_refused(check):
    """The case the front panel exists to catch.

    The instrument is on a range the operator dialled in by hand. A query
    that echoes the last *written* value cannot know that, so it answers
    with whatever it last stored - here, the range reset left.
    """
    driver = driver_with(
        lambda s: s.applied if s.applied is not None else RESET_RANGE)
    row = run(driver, by_hand(driver, 1e-4))
    check("an echo does not survive the front-panel leg",
          row["verdict"] == "not verified", row)
    check("and it is leg 1 that catches it", row.get("leg1") is False, row)


def test_a_constant_query_is_caught_at_the_front_panel(check):
    """Answers the same thing forever - the GSM-20H10's `OUTP?` shape.

    The first version could only catch this at a bus leg, because leg 1
    passed whenever the operator happened to pick the constant's value.
    Reading the query first, and requiring a different range, means the
    hand-set value is never the constant.
    """
    driver = driver_with(lambda s: RESET_RANGE)
    row = run(driver, by_hand(driver, 1e-4))
    check("the constant is refused", row["verdict"] == "not verified", row)
    check("at leg 1", row.get("leg1") is False, row)


def test_the_range_already_in_force_is_not_accepted_by_hand(check):
    """A hand-set range equal to the one before proves nothing.

    A query that never moves would report it, so the tool asks again
    rather than scoring a leg nobody could fail.
    """
    driver = driver_with(lambda s: RESET_RANGE)
    log = []
    row = run(driver, by_hand(driver, RESET_RANGE), log)
    check("nothing is established", row["verdict"] == "skipped", row)
    check("and the operator was told why",
          any("already on" in line for line in log), log)


def test_a_latching_query_is_refused(check):
    """Honest until the first bus write, which it then reports forever.

    Passes the front-panel leg and the first bus leg. This is the whole
    reason there is a third leg: two agreements in a row are not
    evidence when the second could be the first one repeated.
    """
    driver = driver_with(
        lambda s: s.first_seen if s.first_seen is not None else s.physical)
    row = run(driver, by_hand(driver, 1e-4))
    check("a latch is not verified", row["verdict"] == "not verified", row)
    check("it got past leg 1", row.get("leg1") is True, row)
    check("and past leg 2", row.get("leg2") is True, row)


def test_an_honest_query_is_verified(check):
    """The control.

    Without this the tests above are satisfied by a tool that refuses
    everything, which would be useless in the opposite direction.
    """
    driver = driver_with(lambda s: s.physical)
    row = run(driver, by_hand(driver, 1e-4))
    check("an honest query is verified", row["verdict"] == "verified", row)
    check("through all three legs",
          row.get("leg1") and row.get("leg2") and row.get("leg3"), row)


def test_full_scale_with_overrange_names_the_range(check):
    """The GSM-20H10 and 2401 answer `1.05` for the 1 A range.

    The first version compared digits and stopped both instruments at
    leg 1, on four subjects, on answers that were correct.
    """
    driver = driver_with(lambda s: s.physical * 1.05)
    log = []
    row = run(driver, by_hand(driver, 1e-4), log)
    check("an overranged full scale is verified",
          row["verdict"] == "verified", row)
    check("and the log says which range the reply names",
          any("(the 0.0001 A range)" in line for line in log), log)


def test_a_32_bit_float_names_the_range(check):
    """The TSP instruments answer 1e-4 with float32(1e-4)."""
    driver = driver_with(lambda s: s.physical * (1 - 2.5e-9))
    row = run(driver, by_hand(driver, 1e-4))
    check("verified", row["verdict"] == "verified", row)


def test_a_value_the_model_does_not_have_is_refused(check):
    """On 2026-09-11 a 1 V source range was typed for the 2401.

    It has 0.2, 2 and 20 V. The query named the 2 V range, which is
    probably what was set - but the tool cannot know that, and a leg
    scored against a guess is not a leg.
    """
    driver = driver_with(lambda s: s.physical)
    log = []

    def operator():
        driver.physical = 1e-4
        return "0.0005"
    row = run(driver, operator, log)
    check("nothing is established", row["verdict"] == "skipped", row)
    check("and the operator was told why",
          any("not a range this model declares" in line for line in log),
          log)


def test_a_skipped_subject_establishes_nothing(check):
    """No front panel, no verdict.

    The tempting shortcut is to fall back to the bus legs alone when
    nobody is there to turn a dial. That would report `verified` for an
    echo, which is the one answer this tool must never give.
    """
    driver = driver_with(lambda s: s.physical)
    row = run(driver, "")
    check("skipping is not a pass", row["verdict"] == "skipped", row)


def test_an_unanswered_query_is_unreadable(check):
    driver = driver_with(lambda s: None)
    row = run(driver, by_hand(driver, 1e-4))
    check("unreadable", row["verdict"] == "unreadable", row)


def two_ranges(driver):
    driver.LIMITS = type(driver.LIMITS)(
        **{**driver.LIMITS.__dict__, "current_ranges": [1e-4, 1e-3]})
    return driver


def test_two_ranges_verify_by_going_back_to_the_hand_set_one(check):
    """The B2987A's source reads back two ranges. Leg 3 returns to the
    one set by hand, so an honest query still gets three legs."""
    driver = two_ranges(driver_with(lambda s: s.physical))
    log = []
    row = run(driver, by_hand(driver, 1e-4), log)
    check("verified", row["verdict"] == "verified", row)
    check("and the log says why leg 3 repeats a range",
          any("goes back to the one set by hand" in line for line in log),
          log)


def test_two_ranges_still_catch_a_latching_query(check):
    driver = two_ranges(driver_with(
        lambda s: s.first_seen if s.first_seen is not None else s.physical))
    row = run(driver, by_hand(driver, 1e-4))
    check("not verified", row["verdict"] == "not verified", row)
    check("at leg 3", row.get("leg2") is True and row.get("leg3") is False,
          row)


def test_two_ranges_still_catch_an_echo_and_a_constant(check):
    for reader in (lambda s: s.applied if s.applied is not None
                   else RESET_RANGE,
                   lambda s: RESET_RANGE):
        driver = two_ranges(driver_with(reader))
        row = run(driver, by_hand(driver, 1e-4))
        check("not verified", row["verdict"] == "not verified", row)


def test_too_few_ranges_is_inconclusive_not_verified(check):
    """A model with one range cannot rule out a constant.

    Two bus legs need two ranges to move between. Where the ladder
    cannot supply them the honest answer is that nothing was
    established, not that everything was fine.
    """
    driver = driver_with(lambda s: s.physical)
    driver.LIMITS = type(driver.LIMITS)(
        **{**driver.LIMITS.__dict__, "current_ranges": [1e-4]})
    row = run(driver, by_hand(driver, 1e-4))
    check("one range gives an inconclusive verdict",
          row["verdict"] == "inconclusive", row)


def test_the_bus_legs_take_the_narrowest_ranges_first(check):
    """A narrow measurement range is one a compliance can hold."""
    driver = driver_with(lambda s: s.physical)
    run(driver, by_hand(driver, 1e-4))
    narrowest = min(bench_readback.rungs_of(driver, "current_ranges"))
    check("the first bus write is the narrowest range",
          driver.first_seen == narrowest, driver.first_seen)


def test_a_refused_range_is_stepped_past(check):
    """The 2026-09-11 GSM-20H10 shape: a range the compliance cannot
    hold is refused with an error, and the range stays put. That is a
    fact about the request, so it is no leg - the next range is."""
    narrowest = min(bench_readback.rungs_of(
        driver_with(lambda s: 0), "current_ranges"))
    driver = driver_with(lambda s: s.physical,
                         refuses=lambda amps: amps == narrowest)
    log = []
    row = run(driver, by_hand(driver, 1e-4), log)
    check("still verified on the ranges it took",
          row["verdict"] == "verified", row)
    check("the refusal is recorded", len(row.get("refused", [])) == 1, row)
    check("and named in the log, with its error",
          any("refused it (824" in line for line in log), log)


def test_a_query_that_names_a_refused_range_is_refused(check):
    """Refused, yet reported: the query repeats the write."""
    driver = driver_with(lambda s: s.applied if s.applied else s.physical,
                         refuses=lambda amps: amps < 1e-4)
    row = run(driver, by_hand(driver, 1e-4))
    check("not verified", row["verdict"] == "not verified", row)


def test_too_many_refusals_are_inconclusive(check):
    """Every bus range refused: nothing rules out a constant."""
    driver = driver_with(lambda s: s.physical, refuses=lambda amps: True)
    row = run(driver, by_hand(driver, 1e-4))
    check("inconclusive", row["verdict"] == "inconclusive", row)


# ---------------------------------------------------------------
# the refused write
# ---------------------------------------------------------------
class Compliance(DummySMU):
    """A current compliance with a chosen way of handling a bad write.

    `refuse` keeps the old value and queues an error - the U2722A on
    2026-08-24. `clamp` takes the maximum instead. `accept` takes the
    value. `echo` refuses but reports the write anyway.
    """

    def __init__(self, behaviour):
        super().__init__(NullTransport())
        self.behaviour = behaviour
        self.limit = 1.05e-4
        self.echoed = self.limit
        self.queue = []

    def set_current_limit(self, amps):
        amps = float(amps)
        self.echoed = amps
        if self.behaviour == "accept, clamp below" and amps < 1e-6:
            self.limit = 1e-6
        elif amps <= self.LIMITS.max_current:
            self.limit = amps
        elif self.behaviour in ("refuse", "echo"):
            self.queue.append((-222, "Parameter data out of range"))
        elif self.behaviour == "clamp":
            self.limit = self.LIMITS.max_current
        elif self.behaviour in ("accept", "accept, clamp below"):
            self.limit = amps
        elif self.behaviour == "driver refuses":
            raise RangeError(f"{amps} A is not settable")

    def read_current_limit(self):
        return self.echoed if self.behaviour == "echo" else self.limit

    def read_error(self):
        return self.queue.pop(0) if self.queue else (0, "")


def put_to(driver):
    lines = []
    subjects = bench_readback.setting_subjects(driver)
    rows = [bench_readback.refused_write(driver, *s, lines.append)
            for s in subjects]
    return rows, lines


def test_a_refused_write_that_is_not_reported_verifies(check):
    driver = Compliance("refuse")
    rows, log = put_to(driver)
    check("one subject - the voltage compliance has no reader here",
          [r["axis"] for r in rows] == ["current_compliance"], rows)
    check("verified", rows[0]["verdict"] == "verified", rows[0])
    check("and the limit is put back", driver.limit == 1.05e-4,
          driver.limit)


def test_a_query_that_repeats_a_refused_write_is_refused(check):
    """The discriminating case - an echo over the bus."""
    rows, _ = put_to(Compliance("echo"))
    check("not verified", rows[0]["verdict"] == "not verified", rows[0])


def test_a_clamped_write_verifies(check):
    """The instrument holds a value nobody sent, and the query says so."""
    rows, _ = put_to(Compliance("clamp"))
    check("verified", rows[0]["verdict"] == "verified", rows[0])


def test_an_accepted_write_establishes_nothing(check):
    driver = Compliance("accept")
    rows, _ = put_to(driver)
    check("inconclusive", rows[0]["verdict"] == "inconclusive", rows[0])
    check("and the absurd limit is not left behind",
          driver.limit == 1.05e-4, driver.limit)


def test_an_accepted_maximum_is_followed_by_a_minimum(check):
    """Taken above the maximum, clamped below the minimum: the query
    reports a value nobody sent, which is the state."""
    driver = Compliance("accept, clamp below")
    rows, log = put_to(driver)
    check("verified by the fourth leg", rows[0]["verdict"] == "verified",
          rows[0])
    check("which says what it wrote",
          any("leg 4 (below the minimum)" in line for line in log), log)
    check("and the limit is put back", driver.limit == 1.05e-4,
          driver.limit)


def test_a_write_the_driver_refuses_establishes_nothing(check):
    """The U2722A driver refuses out-of-window limits itself.

    Then the instrument never sees the write, and its handling of one
    is exactly what this leg cannot observe.
    """
    rows, _ = put_to(Compliance("driver refuses"))
    check("inconclusive", rows[0]["verdict"] == "inconclusive", rows[0])


class PowerTransport(NullTransport):
    """Holds a TSP `limitp`, refusing anything above `ceiling` and
    anything below `floor`."""

    def __init__(self, ceiling=300.0, floor=0.0):
        self.limitp = 0.0
        self.queue = []
        self.ceiling = ceiling
        self.floor = floor

    def write(self, text):
        if ".source.limitp" in text:
            watts = float(text.split("=")[1])
            if watts > self.ceiling:
                self.queue.append((5007, "Parameter too big"))
                return
            if watts < self.floor:
                self.queue.append((5008, "Parameter too small"))
                return
            self.limitp = watts


class Keithley2635B(DummySMU):
    """Named for the one writer the tool has; nothing else is 2635B."""

    channel = "smua"
    POWER_LIMIT_SETTING = 0.0

    def __init__(self, reports=None, transport=None):
        super().__init__(transport or PowerTransport())
        self.reports = reports

    def read_power_limit(self):
        return (self.transport.limitp if self.reports is None
                else self.reports)

    def read_error(self):
        queue = self.transport.queue
        return queue.pop(0) if queue else (0, "")


def test_the_power_limit_is_verified_and_left_disabled(check):
    driver = Keithley2635B()
    rows, _ = put_to(driver)
    power = [r for r in rows if r["axis"] == "power_limit"]
    check("the power limit is put to the refused write", len(power) == 1,
          rows)
    check("verified", power[0]["verdict"] == "verified", power[0])
    check("and disabled afterwards", driver.transport.limitp == 0.0,
          driver.transport.limitp)


def test_the_power_limit_is_disabled_even_when_a_leg_fails(check):
    """A nonzero ceiling left behind overrides every later compliance."""
    driver = Keithley2635B(reports=0.25)
    rows, _ = put_to(driver)
    power = [r for r in rows if r["axis"] == "power_limit"][0]
    check("a query that ignores writes is not verified",
          power["verdict"] == "not verified", power)
    check("and the ceiling still goes back to disabled",
          driver.transport.limitp == 0.0, driver.transport.limitp)


def test_a_power_limit_that_takes_any_ceiling_is_tried_below_zero(check):
    """The 2635B took 3000 W on 2026-09-11, so the write above the
    maximum told nothing apart. A negative ceiling is refused, and a
    query that keeps naming the ceiling in force is reporting state."""
    driver = Keithley2635B(transport=PowerTransport(ceiling=float("inf")))
    rows, _ = put_to(driver)
    power = [r for r in rows if r["axis"] == "power_limit"][0]
    check("verified by the fourth leg", power["verdict"] == "verified", power)
    check("after the refusal", bool(power.get("leg4_errors")), power)
    check("and disabled afterwards", driver.transport.limitp == 0.0,
          driver.transport.limitp)


def test_a_power_limit_that_takes_everything_is_inconclusive(check):
    driver = Keithley2635B(transport=PowerTransport(
        ceiling=float("inf"), floor=-float("inf")))
    rows, _ = put_to(driver)
    power = [r for r in rows if r["axis"] == "power_limit"][0]
    check("inconclusive", power["verdict"] == "inconclusive", power)
    check("and disabled afterwards", driver.transport.limitp == 0.0,
          driver.transport.limitp)
