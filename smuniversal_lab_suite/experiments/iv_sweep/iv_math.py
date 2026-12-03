"""
IV sweep arithmetic: straight-line fit, resistance, R².

Ported from the regression block in IV_Meas_2611A_-_Development.py. The
maths is unchanged - the least-squares line the original's np.polyfit
computed, and R² from the residual and total sums of squares - but it
lives here instead of inline in the measurement routine, so it can be
tested against known data without an instrument or a GUI. The sums are
written out rather than handed to numpy; see `linear_fit`.

Two things the original did that are preserved deliberately:

  * The fit is measured-against-sourced, in that order. For a voltage
    sweep that is I against V, so the slope is a conductance and the
    resistance is its reciprocal.
  * R² is computed against the mean of the measured values, which is the
    standard coefficient of determination.

One thing that is *not* preserved: the original rounded the stored
resistance to 3 decimal places and the intercept and R² to 10 before
saving them. Rounding a resistance to 3 dp throws away everything below
a milliohm, which is silently destructive for low-resistance samples -
a 0.0004 Ω contact reads as 0.0. Values are kept full-precision here and
formatted only for display.
"""
import math

from smuniversal_lab_suite.core.calculation import Equation


def linear_fit(x_values, y_values):
    """Least-squares straight line through (x, y).

    Returns (slope, intercept, r_squared).

    Uses plain sums rather than numpy so that the maths is readable and
    the module has no import cost - it is the same normal equations
    np.polyfit(deg=1) solves.

    Every sum is `math.fsum`, not the built-in `sum`. That is not a
    micro-optimisation, it is a correctness fix: CPython 3.12 changed
    the built-in to use Neumaier compensated summation for floats, so
    the same inputs gave last-bit-different means on 3.11 and 3.12, and
    the exact-comparison goldens went red on a bench machine that had
    picked the older interpreter. `fsum` is exactly rounded - it returns
    the correctly rounded true sum regardless of ordering or
    interpreter - so the answer no longer depends on which CPython
    happens to be installed, and is more accurate than either previous
    behaviour into the bargain.

    Raises ValueError when the points can't define a line: fewer than
    two of them, mismatched lengths, or every x identical (a vertical
    line has no finite slope).
    """
    xs = [float(x) for x in x_values]
    ys = [float(y) for y in y_values]

    if len(xs) != len(ys):
        raise ValueError("x and y must be the same length.")
    n = len(xs)
    if n < 2:
        raise ValueError("Need at least 2 points to fit a line.")

    mean_x = math.fsum(xs) / n
    mean_y = math.fsum(ys) / n

    ss_xx = math.fsum((x - mean_x) ** 2 for x in xs)
    if ss_xx == 0:
        raise ValueError("All x values are identical - slope is undefined.")

    ss_xy = math.fsum((x - mean_x) * (y - mean_y)
                      for x, y in zip(xs, ys))
    slope = ss_xy / ss_xx
    intercept = mean_y - slope * mean_x

    # R² against the mean of y, matching the original's ss_total /
    # ss_residual formulation.
    ss_total = math.fsum((y - mean_y) ** 2 for y in ys)
    ss_residual = math.fsum((y - (slope * x + intercept)) ** 2
                          for x, y in zip(xs, ys))
    if ss_total == 0:
        # every measured value identical: the line is flat and perfect,
        # which is degenerate but not an error
        r_squared = 1.0 if ss_residual == 0 else 0.0
    else:
        r_squared = 1.0 - (ss_residual / ss_total)

    return slope, intercept, r_squared


def resistance_from_fit(slope, mode):
    """Convert a fitted slope into a resistance in ohms.

    `mode` is the sweep's source function:

        'voltage'  sourced V, measured I  ->  slope is 1/R, so R = 1/slope
        'current'  sourced I, measured V  ->  slope is R directly

    Getting this backwards is the easiest mistake in the whole
    experiment and produces a plausible-looking wrong number, which is
    why it is one named function rather than an inline reciprocal at
    each call site.

    Returns None for a zero slope - an open circuit in voltage mode, a
    short in current mode - rather than raising, because a single bad
    sweep shouldn't abort a periodic run.
    """
    if mode not in ("voltage", "current"):
        raise ValueError(f"Unknown sweep mode: {mode!r}")
    if slope == 0 or not math.isfinite(slope):
        return None
    resistance = (1.0 / slope) if mode == "voltage" else float(slope)
    return resistance if math.isfinite(resistance) else None


def fit_sweep(sourced, measured, mode):
    """Fit one sweep and return (slope, intercept, r_squared, resistance).

    Returns (None, None, None, None) when the data can't be fitted,
    so a caller can record the run without its fit rather than losing
    the raw points.
    """
    try:
        slope, intercept, r_squared = linear_fit(sourced, measured)
    except (ValueError, TypeError):
        return (None, None, None, None)
    return (slope, intercept, r_squared, resistance_from_fit(slope, mode))


# --------------------------------------------------------------------
# what the Equations window shows
# --------------------------------------------------------------------
#: See the note on the matching table in `vdp_math.py`.
EQUATIONS = (
    Equation(
        method="iv_linear_fit",
        title="Straight-line fit, measured against sourced",
        # `\sum_i` rather than `\sum (`: the second reads as a bare
        # `sum(` call to `tests/test_no_bare_sum.py`, which is right to
        # be suspicious of one and cannot tell a formula from code.
        latex=r"y = m x + c,\qquad "
              r"R^2 = 1 - \frac{\sum_i (y_i - \hat{y}_i)^2}"
              r"{\sum_i (y_i - \bar{y})^2}",
        symbols=(
            ("x", "the quantity sourced: volts in a voltage sweep, amps "
                  "in a current sweep"),
            ("y", "the quantity measured, the other one"),
            ("m", "the slope. Sourcing volts makes it a conductance, so "
                  "R = 1/m; sourcing amps makes it the resistance"),
            ("c", "the intercept - an offset voltage or a leakage "
                  "current, depending on the direction"),
            ("R^2", "how much of the variation the line accounts for. A "
                    "sweep that ran into compliance still fits a "
                    "convincing line, which is what the compliance "
                    "check is for"),
        ),
    ),
)
