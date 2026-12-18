"""The curvature check, on sweeps made to order.

`core/curvature.py` decides whether a sweep fitted as a straight line
bows away from one. What would go wrong without each check:

* **A parabola is caught**, and its bow is the right number: a check
  that measured the bow wrongly would warn at the wrong size of bend.
* **A straight line is not**, even with a small offset and slope in
  awkward units - a microamp sweep has x values of 1e-6, and an
  unscaled square term would be lost in rounding.
* **Noise is not curvature.** A noisy straight line has a best-fit
  parabola too; the t-test is what keeps it from being called curved.
* **A small, real bend is not worth a warning.** A very quiet sweep can
  make a 0.5 % bow statistically certain; the bow limit keeps it quiet.
* **A sweep that cannot be judged says so** (None), rather than
  returning a number from three points or a source that never moved.
* **An S-shaped sweep is outside the check**, as its docstring says.
"""
import math

import numpy as np
import pytest

from smuniversal_lab_suite.core.curvature import (
    BOW_LIMIT,
    MIN_POINTS,
    T_LIMIT,
    measure,
)


def _sweep(n=21, low=-1e-6, high=1e-6):
    return np.linspace(low, high, n)


def test_a_parabola_is_caught_with_its_bow():
    x = _sweep()
    u = x / 1e-6
    y = 1000.0 * x + 0.1e-3 * u * u       # line spans 2 mV; bend 0.1 mV
    result = measure(x, y)
    # Best line through u^2 on [-1, 1]: the gap is largest at the ends,
    # (1 - mean u^2) of the square term's size.
    expected = 0.1e-3 * (1 - np.mean(u * u)) / 2e-3
    assert result.bow == pytest.approx(expected, rel=1e-6)
    assert result.suspected
    assert "bows" in result.describe() and " %" in result.describe()


def test_a_straight_line_is_not():
    x = _sweep()
    result = measure(x, 2.5e3 * x - 3e-5)
    assert result.bow == pytest.approx(0.0, abs=1e-9)
    assert not result.suspected


def test_noise_is_not_curvature():
    x = _sweep(n=80)
    rng = np.random.default_rng(3)
    for _ in range(20):
        y = 1000.0 * x + rng.normal(0.0, 2e-5, len(x))
        result = measure(x, y)
        assert abs(result.t_value) < T_LIMIT or result.bow < BOW_LIMIT
        assert not result.suspected


def test_a_small_real_bend_is_left_alone():
    x = _sweep(n=200)
    u = x / 1e-6
    y = 1000.0 * x + 0.01e-3 * u * u      # about 0.3 % of the span
    result = measure(x, y)
    assert result.t_value == math.inf or abs(result.t_value) >= T_LIMIT
    assert result.bow < BOW_LIMIT
    assert not result.suspected


def test_a_large_bend_in_noise_is_still_caught():
    x = _sweep(n=80)
    u = x / 1e-6
    y = (1000.0 * x + 0.2e-3 * u * u
         + np.random.default_rng(4).normal(0.0, 2e-5, len(x)))
    assert measure(x, y).suspected


def test_an_s_shape_is_outside_the_check():
    x = _sweep()
    u = x / 1e-6
    y = 1000.0 * x + 0.3e-3 * u ** 3
    assert measure(x, y).bow < BOW_LIMIT


@pytest.mark.parametrize("x, y", [
    ([0.0, 1.0, 2.0, 3.0], [0.0, 1.0, 4.0, 9.0]),          # too few
    ([1.0] * 6, [0.0, 1.0, 2.0, 3.0, 4.0, 5.0]),           # never moved
    ([0, 1, 2, 3, 4, 5], [2.0] * 6),                       # no span
])
def test_what_cannot_be_judged(x, y):
    assert measure(x, y) is None


def test_missing_readings_are_left_out():
    x = list(_sweep(n=MIN_POINTS + 2))
    y = [1000.0 * v for v in x]
    y[2] = None
    y[3] = float("nan")
    result = measure(x, y)
    assert result is not None and not result.suspected
