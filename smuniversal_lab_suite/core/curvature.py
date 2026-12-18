"""Does a sweep that should be a straight line bend?

Post-processing on a sweep a run already collected, beside its straight
-line fit. A resistor's V-I curve is a line, and the fit reads its
slope as the resistance whether or not the points lie on one - a sweep
that bows into a parabola still gives a slope and an R-squared close
enough to 1 to pass a glance.

What bends one
--------------
* **A Delay too short for the sample.** A high-resistance sample and
  its leads take R x C to follow each step, and a sweep read before it
  has settled bows - the case this check was written for. The
  Settling... button beside the Delay box measures the wait it needs.
* **Contacts that are not ohmic** - a Schottky barrier, an oxide.
* **Heating**, at the top of a sweep of a low-resistance film.

The check cannot tell these apart, so the warning names all three.

The measure
-----------
A parabola is fitted beside the line, and the **bow** is the largest gap
between the two at any of the sweep's points, as a fraction of the
line's span over the sweep. A sweep is flagged when the bow is at least
`BOW_LIMIT` *and* the parabola's square term stands at least
`T_LIMIT` standard errors clear of zero - so a short, noisy sweep, whose
best parabola is a guess, is not called curved, and a long, quiet one
is not called curved for a bend too small to matter.

Only the even, parabolic bend is measured. An S-shaped curve - two
back-to-back diodes - is odd about its middle and is not caught here.

Tuning
------
Starting values chosen before bench use, 2026-12-18. This is the one
place to change them; the experiments and the tests read them from here.
"""
import math
from dataclasses import dataclass

import numpy as np

#: Bow, as a fraction of the line's span, at which a sweep counts as
#: curved: 2 %.
BOW_LIMIT = 0.02

#: How many standard errors the square term must stand from zero.
T_LIMIT = 5.0

#: Fewest points a parabola can be judged on: three to fit, and two
#: more so its scatter can be estimated.
MIN_POINTS = 5


@dataclass(frozen=True)
class Curvature:
    """What one sweep's shape says."""

    #: Largest gap between the parabola and the line, as a fraction of
    #: the line's span over the sweep.
    bow: float
    #: The square term over its standard error. Infinite for a sweep
    #: that lies exactly on a parabola.
    t_value: float

    @property
    def suspected(self):
        return self.bow >= BOW_LIMIT and abs(self.t_value) >= T_LIMIT

    def describe(self):
        return f"bows {self.bow * 100:.1f} % away from a straight line"


def measure(x_values, y_values):
    """The `Curvature` of a sweep, or None when it cannot be judged:
    too few points, a source that did not move, or a line with no span.

    `x_values` is what was swept, `y_values` what was read; None or
    non-finite readings are left out.
    """
    pairs = [(float(x), float(y)) for x, y in zip(x_values, y_values)
             if x is not None and y is not None
             and math.isfinite(float(x)) and math.isfinite(float(y))]
    if len(pairs) < MIN_POINTS:
        return None
    x = np.array([p[0] for p in pairs])
    y = np.array([p[1] for p in pairs])
    # Centred and scaled, so the square term is well conditioned
    # whatever the units: a current sweep in microamps squared would
    # otherwise put the design matrix at 1e-12.
    middle = (x.max() + x.min()) / 2.0
    half = (x.max() - x.min()) / 2.0
    if half <= 0:
        return None
    u = (x - middle) / half

    line = np.polyval(np.polyfit(u, y, 1), u)
    span = float(line.max() - line.min())
    if span <= 0:
        return None

    design = np.column_stack([np.ones_like(u), u, u * u])
    coeffs, _, rank, _ = np.linalg.lstsq(design, y, rcond=None)
    if rank < 3:
        return None
    parabola = design @ coeffs
    bow = float(np.max(np.abs(parabola - line))) / span

    residual = y - parabola
    dof = len(y) - 3
    variance = float(residual @ residual) / dof
    if variance <= 0:
        return Curvature(bow=bow, t_value=math.inf)
    covariance = variance * np.linalg.inv(design.T @ design)
    error = math.sqrt(float(covariance[2, 2]))
    t_value = float(coeffs[2]) / error if error > 0 else math.inf
    return Curvature(bow=bow, t_value=t_value)
