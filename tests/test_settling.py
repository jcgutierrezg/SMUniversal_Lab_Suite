"""The settling arithmetic, on step responses made up to order.

`core/settling.py` decides the Delay a high-resistance sample is
measured with, so each check here is a way it could hand back a wrong
one:

* **Tau and the wait.** A clean exponential must give back its own tau,
  and 0.1 % settling at ln(1000) tau - about 6.9 tau - rounded *up*. A
  wait rounded down would be short of the target it names.
* **The settled value is fitted, not assumed.** A check stopped before
  the readings levelled off still knows where they were heading, so it
  can say how long they would have taken - but must not call itself
  settled.
* **A creep is not a time constant.** A reading that drifts in a straight
  line (heating, ions) has no settling time, and inventing one from a
  fitted tau longer than the record would send the operator to a Delay
  that cannot help.
* **Noise.** Scatter wider than 0.1 % of the reading hides the end of
  the curve; the result must say so, and the noise estimate must not
  count a curve still moving as scatter.
* **Too fast to see.** A sample that has settled before the first
  reading gives an upper bound, not a tau.
* **Sign.** Sourcing negative current gives a negative step; nothing
  may depend on the reading being positive.
"""
import math

import numpy as np
import pytest

from smuniversal_lab_suite.core import settling
from smuniversal_lab_suite.core.settling import (
    MIN_POINTS,
    TARGET,
    analyse,
    describe,
    enough,
    noise_of,
    round_up,
)


def _step(tau, final=1.0, until=6.0, every=0.05, noise=0.0, seed=1,
          start=0.0):
    """Readings from `every` to `until` seconds after a step from
    `start` to `final` with time constant `tau`."""
    t = np.arange(every, until, every)
    y = final + (start - final) * np.exp(-t / tau)
    if noise:
        y = y + np.random.default_rng(seed).normal(0.0, noise, len(t))
    return t, y


# ---- A. tau and the wait ---------------------------------------------

def test_a_clean_step_gives_back_its_tau():
    t, y = _step(0.4)
    result = analyse(t, y)
    assert result.tau_s == pytest.approx(0.4, rel=1e-3)
    assert result.final == pytest.approx(1.0, rel=1e-6)
    assert result.settled and not result.noise_limited
    assert not result.too_fast and result.notes() == []


def test_the_wait_is_ln_1000_tau_rounded_up():
    t, y = _step(0.4)
    result = analyse(t, y)
    assert result.model_settle_s == pytest.approx(0.4 * math.log(1000),
                                                  rel=1e-3)
    assert result.suggested_delay_s >= result.settle_s
    assert result.suggested_delay_s == 2.8


def test_a_step_from_a_charged_start_still_fits():
    """Residual charge from an earlier run changes the step, not tau."""
    t, y = _step(0.4, start=0.3)
    result = analyse(t, y)
    assert result.tau_s == pytest.approx(0.4, rel=1e-3)
    assert result.final == pytest.approx(1.0, rel=1e-6)


def test_a_negative_step():
    t, y = _step(0.3, final=-2.0, until=5.0)
    result = analyse(t, y)
    assert result.tau_s == pytest.approx(0.3, rel=1e-3)
    assert result.final == pytest.approx(-2.0, rel=1e-6)
    assert result.settled and result.suggested_delay_s == 2.1


def test_a_long_tau_on_a_long_record():
    t, y = _step(2.0, until=30.0, every=0.1, noise=1e-4)
    result = analyse(t, y)
    assert result.tau_s == pytest.approx(2.0, rel=0.01)
    assert result.settled
    assert 13.0 <= result.suggested_delay_s <= 15.0


# ---- B. stopped early, and creeping -----------------------------------

def test_stopped_before_settling_extrapolates_but_says_so():
    t, y = _step(0.4, until=1.5)
    result = analyse(t, y)
    assert not result.settled
    assert "did not settle" in result.notes()
    assert result.tau_s == pytest.approx(0.4, rel=1e-2)
    # The fit still knows where it was heading.
    assert result.suggested_delay_s == 2.8
    assert not enough(result, 0.0)


def test_a_straight_creep_has_no_settling_time():
    t = np.arange(0.05, 10.0, 0.05)
    y = 1.0 + 0.01 * t
    result = analyse(t, y)
    assert not result.settled
    assert result.suggested_delay_s is None
    assert "did not settle" in result.notes()


# ---- C. noise ---------------------------------------------------------

def test_noise_wider_than_the_target_is_flagged():
    t, y = _step(0.4, noise=1e-3)
    result = analyse(t, y)
    assert result.noise_limited and result.settled
    assert result.noise == pytest.approx(1e-3, rel=0.2)
    # The fit still gives the 0.1 % time, which the scatter hides.
    assert result.suggested_delay_s == pytest.approx(2.8, abs=0.1)


def test_a_moving_curve_is_not_counted_as_noise():
    """First differences of the still-rising end would read as scatter."""
    t, y = _step(0.4, until=1.5)
    first_differences = np.std(np.diff(y[len(y) // 2:]), ddof=1)
    assert noise_of(y) < first_differences / 10
    # Small enough that the check is not called noise-limited.
    assert settling.NOISE_SIGMAS * noise_of(y) < TARGET * y[-1]
    assert not analyse(t, y).noise_limited


def test_no_signal_gives_no_suggestion():
    t = np.arange(0.05, 5.0, 0.05)
    y = np.random.default_rng(2).normal(0.0, 1e-3, len(t))
    result = analyse(t, y)
    assert result.no_signal
    assert result.suggested_delay_s is None
    assert result.notes() == ["no signal above the noise"]


# ---- D. too fast to resolve -------------------------------------------

def test_settled_before_the_first_reading():
    t, y = _step(0.001, until=4.0, noise=1e-5)
    result = analyse(t, y)
    assert result.too_fast and result.settled
    assert result.tau_s is None
    # An upper bound: the time of the first reading.
    assert result.suggested_delay_s == 0.05
    assert result.notes() == ["settled before the first reading"]


# ---- E. stopping, rounding and refusals --------------------------------

def test_enough_waits_for_a_tail_half_as_long_again():
    t, y = _step(0.4, until=12.0)
    full = analyse(t, y)
    settle = full.settle_s
    short = analyse(t[t < 1.2 * settle], y[t < 1.2 * settle])
    long = analyse(t[t < 1.6 * settle], y[t < 1.6 * settle])
    assert not enough(short, 0.0)
    assert enough(long, 0.0)
    assert not enough(long, 100.0)       # the minimum record holds it


@pytest.mark.parametrize("seconds, expected", [
    (0.371, 0.38), (0.38, 0.38), (12.01, 13.0), (0.004, 0.004),
    (2.7631, 2.8), (0.0, 0.0)])
def test_round_up(seconds, expected):
    assert round_up(seconds) == expected


def test_too_few_readings_are_refused():
    t, y = _step(0.4, until=0.05 * MIN_POINTS)
    with pytest.raises(ValueError):
        analyse(t[:MIN_POINTS - 1], y[:MIN_POINTS - 1])


def test_the_default_target_is_a_tenth_of_a_percent():
    assert TARGET == 1e-3
    assert settling.analyse.__defaults__ == (TARGET,)


# ---- F. what the console says ------------------------------------------

def test_describe_a_settled_check():
    t, y = _step(0.4)
    lines = describe(analyse(t, y), "PosA", "V")
    assert all(line.startswith("Settling PosA: ") for line in lines)
    assert "tau = 0.4 s" in lines[0]
    assert "within 0.1 % after 2.8 s - suggested Delay 2.8 s" in lines[1]
    assert len(lines) == 2


def test_describe_says_what_it_could_not_do():
    assert describe(None, "run", "A") == [
        "Settling run: too few readings to analyse."]
    t, y = _step(0.4, until=1.5)
    assert describe(analyse(t, y), "run", "V")[-1] == (
        "Settling run: did not settle.")
    t, y = _step(0.001, until=4.0, noise=1e-5)
    fast = describe(analyse(t, y), "run", "V")
    assert "before the first reading" in fast[0]
    assert not any("suggested Delay" in line for line in fast)
