"""
How long a sample takes to follow a step - the arithmetic behind the
settling check (the Settling... button beside the Delay box).

Why a sweep needs a delay at all
--------------------------------
A sample and its leads behave, to first order, like a resistance with a
capacitance across it: the cables, the switch box and the instrument's
own input, plus whatever the contacts and the film add. Step the source
and the reading approaches its new value as

    y(t) = y_final + (y_0 - y_final) * exp(-t / tau),     tau = R * C

so a reading taken `t` after the step is still short of the settled
value by a fraction exp(-t / tau) of the step. With picofarads of cable
and a gigaohm of sample, tau is tenths of a second; a delay shorter than
a few tau reads each point on its way rather than where it ends. Swept
with a current ramp, a capacitor's voltage lags by an amount that grows
with the level, and a resistor's straight line comes out bent - the
parabolic V-I curves high-resistance films give at a short Delay.

Reaching a fraction `target` of the step takes ln(1 / target) * tau:
about 6.9 tau for the 0.1 % this module aims at by default. Each point
of a sweep steps by less than the reading it lands on, so a Delay that
settles one step to 0.1 % of itself puts every point but the first
within 0.1 % of its own reading.

What is measured
----------------
The check steps the source from zero to the sweep's largest level and
reads as fast as the instrument allows, timing each reading from the
step. `analyse()` fits the single exponential above to those readings
with the settled value left free - the readings need not have reached
it - and reports:

* **tau**, and from it the time to settle within `target`;
* the **measured** time after which every reading stayed within the
  band, which also covers a sample whose tail is slower than one
  exponential (dielectric absorption, traps);
* **did not settle** - the readings were still moving at the end. A
  reading that keeps drifting rather than levelling off is heating,
  ions or traps rather than capacitance, and a longer Delay will not
  straighten that curve;
* **noise-limited** - the scatter between readings is larger than
  `target` of the reading, so 0.1 % cannot be seen directly and the time
  given is the fitted curve's;
* **too fast to resolve** - the first reading had already settled; the
  sample follows faster than the instrument reads, and settling does not
  limit the Delay.

The times are measured from the step to the *start* of each reading,
which is how a sweep's Delay is timed: the level is set, the Delay is
waited, then the reading begins. A Delay equal to the suggestion reads
each point as the check's own reading at that time did.

Pure: numbers in, numbers out. No Tk, no instrument, no clock.
"""
import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize_scalar

#: The fraction of the step a reading may still be short by: 0.1 %.
TARGET = 1e-3

#: Fewer readings than this cannot tell a curve from a line.
MIN_POINTS = 8

#: Noise is quoted as this many standard deviations when deciding
#: whether a reading lies within the band - three, so a settled tail of
#: a few hundred readings is not called unsettled by one stray reading.
NOISE_SIGMAS = 3.0

#: How many tau values the coarse search tries before refining.
_GRID = 80

#: The most readings the fit is given. A fast instrument at a low NPLC
#: reads hundreds a second, and the check re-fits four times a second;
#: an evenly spread subset fits the same curve at a bounded cost. The
#: noise and the measured settling time still use every reading.
MAX_FIT_POINTS = 2000


@dataclass(frozen=True)
class Settling:
    """What one step response says. See the module docstring."""

    #: Fitted time constant, in seconds. None when it could not be
    #: found - too few readings moving, or no signal.
    tau_s: float | None
    #: The settled reading the fit converges on, in the measured unit.
    final: float | None
    #: The fitted deviation from `final` at the moment of the step.
    amplitude: float | None
    #: One standard deviation of the scatter between readings.
    noise: float
    #: The fraction of the reading aimed for.
    target: float
    #: Time of the first and the last reading, from the step.
    first_s: float
    last_s: float
    points: int
    #: From the fit: when the curve comes within `target` of `final`.
    model_settle_s: float | None
    #: From the readings: the time after which every one stayed within
    #: the band. None if the last reading was still outside it.
    measured_settle_s: float | None
    settled: bool
    noise_limited: bool
    too_fast: bool
    #: The settled reading is within the noise of zero, so there is no
    #: scale to take a fraction of.
    no_signal: bool

    @property
    def band(self):
        """Half-width of the band a settled reading lies within: the
        target, or the noise when that is wider."""
        if self.final is None:
            return None
        return max(self.target * abs(self.final),
                   NOISE_SIGMAS * self.noise)

    @property
    def settle_s(self):
        """The wait the readings support, in seconds, before rounding.

        The longer of the fitted and the measured times, so neither a
        slow tail the exponential misses nor noise that hides the last
        of the curve gives a wait too short. Too fast to resolve: the
        first reading's time, which is an upper bound. None when the
        readings say nothing usable.
        """
        if self.no_signal:
            return None
        if self.too_fast:
            return self.first_s
        if not self.settled and (self.tau_s is None
                                 or self.tau_s > self.last_s / 3.0):
            # The readings never bent: a tau this long beside the record
            # is a straight creep given a name, and a wait taken from it
            # would be invented.
            return None
        times = [t for t in (self.model_settle_s, self.measured_settle_s)
                 if t is not None]
        return max(times) if times else None

    @property
    def suggested_delay_s(self):
        """`settle_s` rounded up to two significant figures."""
        seconds = self.settle_s
        return None if seconds is None else round_up(seconds)

    def curve(self, times):
        """The fitted curve at `times`, or None without a fit."""
        if self.tau_s is None or self.final is None:
            return None
        t = np.asarray(times, dtype=float)
        return self.final + self.amplitude * np.exp(-t / self.tau_s)

    def notes(self):
        """The flags, as short phrases for a file column and a log."""
        notes = []
        if self.no_signal:
            notes.append("no signal above the noise")
        if self.too_fast:
            notes.append("settled before the first reading")
        if not self.settled and not self.no_signal:
            notes.append("did not settle")
        if self.noise_limited and not self.no_signal:
            notes.append("noise-limited")
        return notes


def round_up(seconds, figures=2):
    """`seconds` rounded *up* to `figures` significant figures:
    0.371 -> 0.38, 12.01 -> 13. A wait rounded down would be short."""
    if seconds <= 0 or not math.isfinite(seconds):
        return 0.0
    exponent = math.floor(math.log10(seconds)) - (figures - 1)
    step = 10.0 ** exponent
    # The small allowance stops 0.38 becoming 0.39 because 0.38 / 0.01
    # is 38.00000000000001 in floating point.
    count = math.ceil(seconds / step - 1e-9)
    return round(count * step, max(0, -exponent))


def noise_of(values):
    """One standard deviation of the reading-to-reading scatter.

    From second differences of the later half, not from the spread
    about a mean or from first differences: both of those count a tail
    that is still creeping as noise, and a check stopped early would
    call itself noise-limited. A second difference removes a straight
    creep entirely and all but a sliver of an exponential's.
    """
    tail = np.asarray(values, dtype=float)[len(values) // 2:]
    if len(tail) < 4:
        return 0.0
    return float(np.std(np.diff(tail, 2), ddof=1) / math.sqrt(6.0))


def _fit_at(t, y, tau):
    """Best final value and amplitude for one tau, and the residual sum
    of squares. Linear in the two once tau is fixed."""
    design = np.column_stack([np.ones_like(t), np.exp(-t / tau)])
    coeffs, _, rank, _ = np.linalg.lstsq(design, y, rcond=None)
    if rank < 2:
        # Every exponential term has died before the first reading:
        # the curve is a constant, and the amplitude is meaningless.
        final = float(np.mean(y))
        return final, 0.0, float(np.sum((y - final) ** 2))
    residual = y - design @ coeffs
    return float(coeffs[0]), float(coeffs[1]), float(residual @ residual)


def fit_exponential(times, values):
    """`(tau, final, amplitude)` of the single exponential that best
    fits the readings, settled value free.

    Tau is found by a coarse search over a log-spaced grid, refined
    between the neighbours of the best; for each tau the other two are
    a linear least-squares fit. Robust where a three-parameter
    nonlinear fit is not: it needs no starting guess and cannot wander
    off to a negative tau.
    """
    t = np.asarray(times, dtype=float)
    y = np.asarray(values, dtype=float)
    spacing = np.diff(t)
    spacing = spacing[spacing > 0]
    smallest = float(spacing.min()) if len(spacing) else 1e-3
    low = max(smallest / 10.0, 1e-6)
    high = max(10.0 * float(t[-1]), 10.0 * low)
    grid = np.geomspace(low, high, _GRID)
    costs = [_fit_at(t, y, tau)[2] for tau in grid]
    best = int(np.argmin(costs))
    lo = grid[max(best - 1, 0)]
    hi = grid[min(best + 1, len(grid) - 1)]
    tau = float(grid[best])
    if hi > lo:
        refined = minimize_scalar(
            lambda log_tau: _fit_at(t, y, math.exp(log_tau))[2],
            bounds=(math.log(lo), math.log(hi)), method="bounded")
        if refined.success and refined.fun <= costs[best]:
            tau = math.exp(float(refined.x))
    final, amplitude, _ = _fit_at(t, y, tau)
    return tau, final, amplitude


def analyse(times, values, target=TARGET):
    """Read a step response. See the module docstring.

    `times` are seconds from the step to the start of each reading,
    increasing; `values` the readings, in whatever unit was measured.
    Raises ValueError with fewer than `MIN_POINTS` readings.
    """
    if len(times) != len(values):
        raise ValueError("times and values differ in length")
    if len(times) < MIN_POINTS:
        raise ValueError(f"settling needs at least {MIN_POINTS} readings, "
                         f"got {len(times)}")
    t = np.asarray(times, dtype=float)
    y = np.asarray(values, dtype=float)
    noise = noise_of(y)
    if len(t) > MAX_FIT_POINTS:
        pick = np.unique(np.linspace(0, len(t) - 1,
                                     MAX_FIT_POINTS).astype(int))
        tau, final, amplitude = fit_exponential(t[pick], y[pick])
    else:
        tau, final, amplitude = fit_exponential(t, y)

    base = dict(noise=noise, target=target, first_s=float(t[0]),
                last_s=float(t[-1]), points=len(t))
    if abs(final) <= NOISE_SIGMAS * noise or final == 0:
        return Settling(tau_s=None, final=final, amplitude=None,
                        model_settle_s=None, measured_settle_s=None,
                        settled=False, noise_limited=True, too_fast=False,
                        no_signal=True, **base)

    goal = target * abs(final)
    band = max(goal, NOISE_SIGMAS * noise)
    noise_limited = NOISE_SIGMAS * noise > goal

    # The readings' own answer: the first one after which none left
    # the band. Taken against the fitted final value, which is the best
    # estimate of where the readings are heading.
    outside = np.nonzero(np.abs(y - final) > band)[0]
    if len(outside) == 0:
        measured = float(t[0])
    elif outside[-1] == len(t) - 1:
        measured = None
    else:
        measured = float(t[outside[-1] + 1])

    too_fast = len(outside) == 0
    if too_fast:
        # Nothing to fit: every reading was already where it ended.
        return Settling(tau_s=None, final=final, amplitude=None,
                        model_settle_s=None, measured_settle_s=measured,
                        settled=True, noise_limited=noise_limited,
                        too_fast=True, no_signal=False, **base)

    if abs(amplitude) > goal:
        model = tau * math.log(abs(amplitude) / goal)
    else:
        model = 0.0
    # Settled: the fitted curve is within the target by the last
    # reading, the readings agree, and the fit's tau is short enough
    # beside the record that `final` was seen rather than extrapolated.
    settled = (measured is not None and model <= float(t[-1])
               and tau <= float(t[-1]) / 3.0)
    return Settling(tau_s=tau, final=final, amplitude=amplitude,
                    model_settle_s=model, measured_settle_s=measured,
                    settled=settled, noise_limited=noise_limited,
                    too_fast=False, no_signal=False, **base)


def describe(result, label, unit):
    """`result` as console lines, each starting "Settling <label>:".
    `unit` is the measured quantity's. None - too few readings - is
    said as such."""
    where = f"Settling {label}"
    if result is None:
        return [f"{where}: too few readings to analyse."]
    if result.no_signal:
        return [f"{where}: the settled reading is within the noise of "
                f"zero; nothing to time."]
    lines = []
    final = f"{result.final:.4g} {unit}"
    if result.too_fast:
        lines.append(f"{where}: settled to {final} before the first reading "
                     f"at {result.first_s:.3g} s; settling does not limit "
                     f"the Delay.")
    elif result.tau_s is not None:
        lines.append(f"{where}: tau = {result.tau_s:.3g} s, settling to "
                     f"{final}.")
    delay = result.suggested_delay_s
    if delay is not None and not result.too_fast:
        lines.append(f"{where}: within {result.target * 100:g} % after {delay:g} s"
                     f" - suggested Delay {delay:g} s.")
    notes = result.notes()
    if notes:
        lines.append(f"{where}: " + "; ".join(notes) + ".")
    return lines


def enough(result, min_record_s):
    """Whether a check can stop reading: settled, with a tail at least
    half as long again as the time it took to settle, and no shorter
    than `min_record_s` - long enough that the flat end was seen rather
    than glimpsed."""
    if result is None or not result.settled:
        return False
    seconds = result.settle_s or 0.0
    return result.last_s >= max(1.5 * seconds, min_record_s)
