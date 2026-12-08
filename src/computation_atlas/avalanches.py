"""Avalanche sizes: a discrete power-law fit with a goodness of fit that means what it says.

The heritage lab fitted its counts with least squares on a log-log histogram, which the tail floor
at count 1 biases. This replaces it with the estimator Clauset, Shalizi and Newman (2009) give for
*integer* data, because an avalanche is a whole number of topplings. The continuous estimator,
``alpha = 1 + n / sum ln(x / xmin)``, is not transplanted onto integer data: a point mass at every
integer makes it prefer a threshold far above the real one, and the exponent it then reports is
honest for the tail it picked while being wrong about the distribution.

The pieces, all deterministic for a seed:

- the likelihood over the Hurwitz zeta, ``L(alpha) = -n ln zeta(alpha, xmin) - alpha sum ln x``
- the discrete Kolmogorov-Smirnov distance, evaluated at the jumps of the two step functions
- a parametric bootstrap that refits each resample, so the p-value is a test of the whole fit rather
  than of one exponent
- :func:`interval`, a percentile bootstrap of the exponent at the fitted threshold, which is how
  well the number is known rather than whether the tail could have come from a power law, and whose
  coverage is tested against seeded samples of a known exponent
- :func:`cutoff_fit`, the same likelihood with an exponential cutoff, ``s**-alpha exp(-s / s_c)``,
  which reports the scale a finite-size collapse is trying to see rather than the scatter of an
  overlay that can always be tuned, and :func:`cutoff_scaling`, which refits it on resampled counts
  so the dimension read off three lattices comes with the sampling error it has

The p-value is conditional on ``xmin``. A far tail with twenty points cannot separate an exponential
from a power law, so :func:`fit` refuses a tail below ``min_tail_fraction`` instead of reporting a
large p-value that a reader would take for evidence. The tests pin both directions: a seeded power
law comes back with its threshold and exponent, and an exponential sample is rejected at
``xmin = 1``.
"""

from __future__ import annotations

import random
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass
from math import exp, fsum, log, log10, sqrt

from .metrics import Interval

#: Terms summed before the Hurwitz zeta is closed by Euler-Maclaurin.
TERMS = 100

#: The asymptotic standard deviation of the Kolmogorov-Smirnov statistic under the null, over
#: ``sqrt(n)``. Thresholds within one of these of the smallest distance are indistinguishable at
#: the tail's size, so the scan takes the smallest of them rather than the strict minimum.
KS_SD = 0.2603

#: The smallest tail worth fitting, in points.
MIN_TAIL = 30

#: The summed region of the sampler; past it a continuous tail stands in.
SAMPLE_LIMIT = 1_000


@dataclass(frozen=True)
class Fit:
    """A fitted tail: its threshold, exponent, distance, and the p-value for the whole fit."""

    alpha: float
    xmin: int
    tail: int
    fraction: float
    distance: float
    p: float
    resamples: int
    seed: int

    def describe(self) -> str:
        return (
            f"alpha = {self.alpha:.3f} above xmin = {self.xmin}, "
            f"tail {self.tail} of {self.fraction:.0%}, KS = {self.distance:.3f}, "
            f"p = {self.p:.2f} ({self.resamples} resamples)"
        )


def zeta(alpha: float, xmin: int, *, terms: int | None = None) -> float:
    """The Hurwitz zeta ``zeta(alpha, xmin)`` for ``alpha > 1``, dependency-free.

    The sum stops after ``terms`` terms and the rest is the Euler-Maclaurin expansion of
    ``sum_{k >= m} (k + xmin)^-alpha``, which is accurate to about ``1e-9`` at the exponents this
    module is used with (1.05 to 6). ``zeta(1.5, 1)`` reproduces the Riemann zeta.

    Far from the threshold a short sum is exact enough -- the expansion's remainder falls as
    ``m ** (-alpha - 3)`` -- so the distance can ask for forty terms per observation rather than
    four hundred.
    """
    if not alpha > 1.0:
        raise ValueError("alpha must be greater than 1")
    if xmin < 1:
        raise ValueError("xmin must be at least 1")
    if terms is None:
        terms = 40 if xmin >= 40 else TERMS
    if terms < 1:
        raise ValueError("terms must be at least 1")
    total = sum(k**-alpha for k in range(xmin, xmin + terms))
    m = float(xmin + terms)
    total += m ** (1.0 - alpha) / (alpha - 1.0)
    total += 0.5 * m ** (-alpha)
    total += alpha * m ** (-alpha - 1.0) / 12.0
    return total


def sample(alpha: float, xmin: int, count: int, *, seed: int = 0) -> tuple[int, ...]:
    """Seeded draws from the discrete power law: exact below :data:`SAMPLE_LIMIT`.

    Past the summed region the tail is drawn from the continuous Pareto with the same exponent,
    labelled here because the difference is the sampler's and not the fit's: at ``xmin = 4`` the
    continuous tail is under one percent of the distribution beyond ``xmin + 1000``.
    """
    if count < 1:
        raise ValueError("count must be at least 1")
    weights = [k**-alpha for k in range(xmin, xmin + SAMPLE_LIMIT)]
    cumulative = []
    running = 0.0
    for weight in weights:
        running += weight
        cumulative.append(running)
    total = zeta(alpha, xmin)
    rng = random.Random(seed)
    drawn = []
    for _ in range(count):
        target = rng.random() * total
        if target < cumulative[-1]:
            drawn.append(xmin + bisect_right(cumulative, target))
        else:
            share = (target - cumulative[-1]) / (total - cumulative[-1])
            drawn.append(
                max(
                    xmin + SAMPLE_LIMIT,
                    int(round((xmin + SAMPLE_LIMIT) / (1.0 - share) ** (1.0 / (alpha - 1.0)))),
                )
            )
    return tuple(drawn)


def alpha(sizes: tuple[int, ...] | list[int], xmin: int) -> float:
    """The maximum-likelihood exponent above ``xmin``, by golden-section on the likelihood."""
    values = list(sizes)
    if not values:
        raise ValueError("sizes is empty")
    if min(values) < xmin:
        raise ValueError("every size must be at least xmin")
    count = len(values)
    logged = sum(log(value) for value in values)

    def negative_log_likelihood(candidate: float) -> float:
        return count * log(zeta(candidate, xmin)) + candidate * logged

    low, high = 1.0001, 8.0
    ratio = (5.0**0.5 - 1.0) / 2.0
    left = high - ratio * (high - low)
    right = low + ratio * (high - low)
    at_left, at_right = negative_log_likelihood(left), negative_log_likelihood(right)
    while high - low > 1e-4:
        if at_left < at_right:
            high, right, at_right = right, left, at_left
            left = high - ratio * (high - low)
            at_left = negative_log_likelihood(left)
        else:
            low, left, at_left = left, right, at_right
            right = low + ratio * (high - low)
            at_right = negative_log_likelihood(right)
    return (low + high) / 2.0


def distance(sizes: tuple[int, ...] | list[int], candidate: float, xmin: int) -> float:
    """The discrete Kolmogorov-Smirnov distance: the largest gap at a support point.

    Both sides are step functions with jumps at the integers, so the supremum is attained at a jump.
    Evaluating the continuous formula on tied integer data instead inflates the gap where the ties
    are dense -- at small ``xmin`` -- and pushes the threshold scan upwards even with a correct
    likelihood, which is why this walks the jumps instead of the observations.
    """
    values = sorted(sizes)
    if not values:
        raise ValueError("sizes is empty")
    total = zeta(candidate, xmin)
    count = len(values)
    seen = 0
    worst = 0.0
    previous = xmin - 1
    mass = 0.0
    for value in sorted(set(values)):
        while seen < count and values[seen] == value:
            seen += 1
        if value - previous <= TERMS:
            mass += sum(k**-candidate for k in range(previous + 1, value + 1))
            model = mass / total
        else:
            model = 1.0 - zeta(candidate, value + 1) / total
            mass = model * total
        previous = value
        gap = abs(seen / count - model)
        if gap > worst:
            worst = gap
    return worst


def fit(
    sizes: tuple[int, ...] | list[int],
    *,
    xmin: int | None = None,
    min_tail_fraction: float = 0.25,
    min_tail: int = MIN_TAIL,
    resamples: int = 200,
    seed: int = 0,
) -> Fit:
    """Fit the tail above ``xmin``, or choose the threshold that minimises the distance.

    ``xmin=None`` scans every size that leaves at least ``min_tail`` points, as Clauset, Shalizi and
    Newman prescribe, and keeps the smallest threshold whose distance is within one standard error
    of the smallest. Closer thresholds are indistinguishable at the tail's size: taking the strict
    minimum let sampling noise pick a threshold several sizes too high on seeded data that was a
    power law from 4. The chosen tail must also cover ``min_tail_fraction``
    of the data -- a p-value computed on a short far tail is a test that cannot reject, and
    reporting it without that context is how a large p-value becomes evidence.

    Raises :class:`ValueError` when no threshold leaves a tail worth fitting, rather than returning
    a fit whose parameters are not identified.
    """
    values = list(sizes)
    if not values:
        raise ValueError("sizes is empty")
    if min(values) < 1:
        raise ValueError("every size must be at least 1")
    if not 0.0 < min_tail_fraction <= 1.0:
        raise ValueError("min_tail_fraction must be in (0, 1]")
    if resamples < 1:
        raise ValueError("resamples must be at least 1")

    ordered = sorted(values)
    if xmin is None:
        candidates = [
            size
            for size in sorted(set(values))
            if len(ordered) - bisect_left(ordered, size) >= min_tail
        ]
    else:
        if xmin < 1:
            raise ValueError("xmin must be at least 1")
        candidates = [xmin]

    rows: list[tuple[float, int, float, int]] = []
    for candidate in candidates:
        tail = [size for size in values if size >= candidate]
        if len(tail) < min_tail:
            continue
        exponent = alpha(tail, candidate)
        if not exponent > 1.0:
            continue
        rows.append((distance(tail, exponent, candidate), candidate, exponent, len(tail)))
    if not rows:
        raise ValueError(f"no threshold leaves a tail of at least {min_tail} points")

    smallest = min(row[0] for row in rows)
    tolerance = KS_SD / sqrt(min(rows, key=lambda row: row[0])[3])
    gap, chosen, exponent, count = next(row for row in rows if row[0] <= smallest + tolerance)
    fraction = count / len(values)
    if fraction < min_tail_fraction:
        raise ValueError(
            f"the best threshold xmin = {chosen} leaves {count} of {len(values)} sizes "
            f"({fraction:.0%}), below the {min_tail_fraction:.0%} floor"
        )

    tail = [size for size in values if size >= chosen]
    p = _bootstrap(tail, chosen, exponent, gap, resamples, seed)
    return Fit(
        alpha=exponent,
        xmin=chosen,
        tail=count,
        fraction=fraction,
        distance=gap,
        p=p,
        resamples=resamples,
        seed=seed,
    )


def interval(
    sizes: tuple[int, ...] | list[int],
    xmin: int,
    *,
    level: float = 0.95,
    resamples: int = 200,
    seed: int = 0,
) -> Interval:
    """The exponent's percentile bootstrap at a fixed threshold.

    Resampling the tail with replacement and refitting at the same ``xmin`` answers *how well is
    this exponent known from these avalanches*, which the p-value does not: a fit can be
    un-rejected and still have an exponent known only to a tenth. The threshold is held fixed
    because re-selecting it inside every resample would fold the scan's own variability into the
    interval and then report that as sampling error in the exponent. Coverage was measured over
    thirty seeded samples: 29 of 30 hold the exponent at 600 sizes, 26 or 27 of 30 at 150.
    Five hundred seeds give 0.946 +/- 0.010 at 600 sizes and 0.922 +/- 0.012 at 150, so the
    short tail is about three points below nominal. The estimate's bias does not explain that:
    at 150 sizes it is a fifth of a standard error, worth about half a point, and
    bias-corrected and jackknife-shifted intervals both left the rate where it was. A
    150-point tail's interval is therefore reported as an interval on the estimate. A likelihood
    interval on the same seeds covers 468 of 500 at 150 sizes and 475 or 476 at 600, so about half
    of the percentile's short-tail loss is its own asymmetry; the two are not separated by enough
    to justify changing methods. The thirty-point floor was measured as well: two hundred seeded
    tails give 186, 186 and 187 of 200 at the three exponents, 0.930 to 0.935 +/- 0.018, so a tail
    too thin to go shorter is not one where the interval stops covering.

    ``mean`` is the point estimate on the sample itself, not the mean of the resamples, so the
    interval is always read around the number the fit actually reported.
    """
    values = list(sizes)
    if not values:
        raise ValueError("sizes is empty")
    if xmin < 1:
        raise ValueError("xmin must be at least 1")
    if not 0.0 < level < 1.0:
        raise ValueError("level must be in (0, 1)")
    if resamples < 1:
        raise ValueError("resamples must be at least 1")
    tail = [value for value in values if value >= xmin]
    if len(tail) < MIN_TAIL:
        raise ValueError(f"a tail of {len(tail)} sizes is below the {MIN_TAIL} needed")
    point = alpha(tail, xmin)
    rng = random.Random(seed)
    count = len(tail)
    drawn = []
    for _ in range(resamples):
        resample = [tail[rng.randrange(count)] for _ in range(count)]
        candidate = alpha(resample, xmin)
        if candidate > 1.0:  # a draw no power law above xmin describes carries no exponent
            drawn.append(candidate)
    if not drawn:
        raise ValueError("no resample produced an exponent above 1")
    drawn.sort()
    low = drawn[int((1.0 - level) / 2.0 * (len(drawn) - 1))]
    high = drawn[int((1.0 + level) / 2.0 * (len(drawn) - 1))]
    return Interval(point, low, high)


@dataclass(frozen=True)
class Bin:
    """One log-spaced histogram bin: its edges, its count, and counts per decade of size."""

    low: float
    high: float
    count: int
    density: float


def histogram(sizes: tuple[int, ...] | list[int], *, ratio: float = 1.5) -> tuple[Bin, ...]:
    """Log-binned counts, the histogram the heritage plots should be drawn from.

    Bins are geometric with the given ratio, so each is one equal width in log size and the
    densities can be compared across bins. A straight line through these points is still a slope
    through a histogram, not an exponent, which is why :func:`compare` reports both.
    """
    values = sorted(sizes)
    if not values:
        raise ValueError("sizes is empty")
    if ratio <= 1.0:
        raise ValueError("ratio must be greater than 1")
    if values[0] < 1:
        raise ValueError("every size must be at least 1")
    first = float(values[0])
    edges = []
    low = first
    while low <= values[-1]:
        edges.append((low, low * ratio))
        low *= ratio
    step = log(ratio)
    counts = [0] * len(edges)
    for value in values:
        index = min(int(log(value / first) / step), len(edges) - 1)
        counts[index] += 1
    width = log10(ratio)
    return tuple(
        Bin(low=low, high=high, count=count, density=count / (len(values) * width))
        for (low, high), count in zip(edges, counts, strict=True)
    )


def least_squares(sizes: tuple[int, ...] | list[int]) -> float:
    """The heritage fit: the slope of ``log10(count)`` against ``log10(size)``.

    Reported beside the maximum-likelihood exponent because the two disagree on the same counts.
    The line is pulled by the small-size bulk, where the histogram's tail floor sits, which is the
    bias this module exists to replace -- not a second opinion of equal standing.
    """
    counts = Counter(sizes)
    if len(counts) < 2:
        raise ValueError("at least two distinct sizes are needed")
    xs = [log10(value) for value in counts]
    ys = [log10(count) for count in counts.values()]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    numerator = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
    denominator = sum((x - mean_x) ** 2 for x in xs)
    if denominator == 0.0:
        raise ValueError("every size is the same")
    return numerator / denominator


@dataclass(frozen=True)
class Comparison:
    """Both fits on one sample, the histogram they are drawn over, and the exponent's interval."""

    mle: Fit
    slope: float
    bins: tuple[Bin, ...]
    interval: Interval

    @property
    def gap(self) -> float:
        """How far the heritage slope sits from the negative of the fitted exponent."""
        return self.slope + self.mle.alpha


def compare(
    sizes: tuple[int, ...] | list[int],
    *,
    ratio: float = 1.5,
    xmin: int | None = None,
    min_tail_fraction: float = 0.25,
    resamples: int = 200,
    interval_resamples: int = 200,
    seed: int = 0,
) -> Comparison:
    """Fit both ways, keep the bins, and put an interval on the exponent the fit chose."""
    fitted = fit(
        sizes,
        xmin=xmin,
        min_tail_fraction=min_tail_fraction,
        resamples=resamples,
        seed=seed,
    )
    return Comparison(
        mle=fitted,
        slope=least_squares(sizes),
        bins=histogram(sizes, ratio=ratio),
        interval=interval(sizes, fitted.xmin, resamples=interval_resamples, seed=seed),
    )


@dataclass(frozen=True)
class Curve:
    """One lattice's histogram, rescaled by ``size ** dimension`` and ``size ** (exponent - 1)``."""

    size: int
    points: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class Collapse:
    """Rescaled curves and how far apart they sit, given the exponents rather than fitting them."""

    dimension: float
    exponent: float
    curves: tuple[Curve, ...]
    residual: float


def collapse(
    samples: dict[int, tuple[int, ...] | list[int]],
    *,
    dimension: float,
    exponent: float,
    ratio: float = 1.5,
    bins: int = 24,
) -> Collapse:
    """Rescale each size's histogram by ``size**dimension`` and ``size**exponent``.

    The exponents are arguments, not estimates. Fitting them needs a model and more lattice sizes
    than the lab has, and a collapse that fits its own exponents can always be made to overlay.
    ``residual`` is the root-mean-square scatter of ``ln`` density about the across-size mean in
    common rescaled bins: an overlay check, not a goodness-of-fit test.

    ``density`` is counts per decade, which for ``p(s) ~ s**-alpha`` goes as ``s**(1 - alpha)``, so
    the rescaling multiplies by ``s**(alpha - 1)``. Multiplying by ``s**alpha`` instead leaves a
    factor of ``s`` in the ordinate: the curves then climb across the whole range and the scatter
    measures that error rather than the collapse.
    """
    if not samples:
        raise ValueError("samples is empty")
    curves = _curves(samples, dimension=dimension, exponent=exponent, ratio=ratio)
    return Collapse(
        dimension=dimension,
        exponent=exponent,
        curves=curves,
        residual=_scatter(curves, bins=bins),
    )


def _curves(
    samples: dict[int, tuple[int, ...] | list[int]],
    *,
    dimension: float,
    exponent: float,
    ratio: float,
) -> tuple[Curve, ...]:
    """One rescaled curve: ``x = s / L**dimension``, ``y = density * s ** (exponent - 1)``."""
    curves = []
    for size, sizes in sorted(samples.items()):
        if size < 1:
            raise ValueError("sizes must be at least 1")
        points = []
        for item in histogram(sizes, ratio=ratio):
            centre = sqrt(item.low * item.high)
            points.append((centre / size**dimension, item.density * centre ** (exponent - 1.0)))
        curves.append(Curve(size=size, points=tuple(points)))
    return tuple(curves)


@dataclass(frozen=True)
class CutoffFit:
    """A power law with an exponential cutoff: the exponent, the scale, and the distance."""

    alpha: float
    scale: float
    xmin: int
    tail: int
    distance: float

    def describe(self) -> str:
        return (
            f"alpha = {self.alpha:.3f} above xmin = {self.xmin}, cutoff scale {self.scale:.0f}, "
            f"tail {self.tail}, KS = {self.distance:.3f}"
        )


#: Terms summed exactly before the normaliser's tail is integrated.
WEIGHTED_TERMS = 64

#: A scale this short is summed term by term instead of integrated.
SHORT_SCALE = 120.0

#: Simpson steps on the log grid the normaliser's tail is integrated over.
QUADRATURE = 600


def weighted(alpha: float, scale: float, xmin: int) -> float:
    """``sum_{k >= xmin} k**-alpha exp(-k / scale)``, the discrete cutoff model's normaliser.

    A short scale is summed term by term, because the terms fall inside a few hundred integers.
    A long one is summed to ``xmin + 64`` and integrated past that on the log grid
    ``x = K exp(u)``, where the integrand is smooth at every scale and six hundred steps resolve
    it; the integral is closed by Euler-Maclaurin. Against a term-by-term sum continued until the
    terms vanish, this reproduces the normaliser to one part in 1e8 at 130, 1000, 5000 and 50000,
    so a likelihood difference between two fits is not the quadrature's.
    """
    if not alpha > 0.0:
        raise ValueError("alpha must be positive")
    if not scale > 0.0:
        raise ValueError("scale must be positive")
    if xmin < 1:
        raise ValueError("xmin must be at least 1")
    if scale <= SHORT_SCALE:
        total = 0.0
        k = xmin
        while True:
            term = k**-alpha * exp(-k / scale)
            total += term
            if term / total < 1e-16:
                break
            k += 1
        ratio = exp(-1.0 / scale)
        return total + term * ratio / (1.0 - ratio)

    split = xmin + WEIGHTED_TERMS
    head = fsum(k**-alpha * exp(-k / scale) for k in range(xmin, split))
    top = log(1.0 + 40.0 * scale / split)
    step = top / QUADRATURE

    def body(u: float) -> float:
        x = split * exp(u)
        return x ** (1.0 - alpha) * exp(-x / scale)

    part = body(0.0) + body(top)
    for index in range(1, QUADRATURE):
        part += (4.0 if index % 2 else 2.0) * body(index * step)
    edge = split**-alpha * exp(-split / scale)
    return head + part * step / 3.0 + 0.5 * edge + (alpha / split + 1.0 / scale) * edge / 12.0


def cutoff_distance(
    sizes: tuple[int, ...] | list[int], alpha: float, scale: float, xmin: int
) -> float:
    """The discrete KS distance between the sample above ``xmin`` and the cutoff model.

    The same walk as :func:`distance`, and for the same reason: both sides step at the integers, so
    the gap is read at the jumps rather than at the observations.
    """
    values = sorted(size for size in sizes if size >= xmin)
    if not values:
        raise ValueError("no size is at or above xmin")
    total = weighted(alpha, scale, xmin)
    count = len(values)
    seen = 0
    mass = 0.0
    previous = xmin - 1
    worst = 0.0
    for value in sorted(set(values)):
        while seen < count and values[seen] == value:
            seen += 1
        if value - previous <= WEIGHTED_TERMS:
            mass += fsum(k**-alpha * exp(-k / scale) for k in range(previous + 1, value + 1))
        else:
            # A wide gap is closed from the normaliser rather than walked: a sample can hold a
            # single draw an order of magnitude above its neighbours, and the walk would cost
            # every integer between them.
            mass = total - weighted(alpha, scale, value + 1)
        gap = abs(seen / count - mass / total)
        if gap > worst:
            worst = gap
        previous = value
    return worst


def _golden(function, low: float, high: float, *, tolerance: float) -> float:
    """Golden-section search for a maximum on ``[low, high]``; no derivative is taken."""
    ratio = (sqrt(5.0) - 1.0) / 2.0
    left = high - ratio * (high - low)
    right = low + ratio * (high - low)
    at_left, at_right = function(left), function(right)
    while high - low > tolerance:
        if at_left >= at_right:
            high, right, at_right = right, left, at_left
            left = high - ratio * (high - low)
            at_left = function(left)
        else:
            low, left, at_left = left, right, at_right
            right = low + ratio * (high - low)
            at_right = function(right)
    return left if at_left >= at_right else right


def cutoff_fit(
    sizes: tuple[int, ...] | list[int],
    *,
    xmin: int,
    low: float | None = None,
    high: float | None = None,
) -> CutoffFit:
    """Fit ``p(s) proportional to s**-alpha exp(-s / scale)`` above ``xmin`` by maximum likelihood.

    The exponent is maximised inside each scale, and the scale is then searched on a log grid, so
    the pair reported is the joint maximum to 1e-4 in the exponent and 0.2% in the scale. The grid
    runs from ``max / 1000`` to ``20 max``: the sandpile's scale sits near a fifth of its largest
    avalanche, and a grid that stopped at the maximum would report a boundary as a measurement.

    The family is not a claim that this is the distribution. It is how the cutoff gets a number:
    the scale is the thing a finite-size collapse is looking for, and :func:`cutoff_distance` says
    whether the family describes these counts at all, so neither the scale nor the collapse is
    asked to carry that on its own.

    The exponent is searched down to 0.2 as well as up, because a per-decade density that barely
    falls is a solution of this family: on the 64 lattice the counts want an exponent at the
    floor of one, and a fit that stopped there would report a boundary as a measurement.
    """
    values = [size for size in sizes if size >= xmin]
    if len(values) < MIN_TAIL:
        raise ValueError(f"a tail of {len(values)} sizes is below the {MIN_TAIL} needed")
    if xmin < 1:
        raise ValueError("xmin must be at least 1")
    logged = fsum(log(value) for value in values)
    total = float(fsum(values))
    count = len(values)
    top = float(max(values))
    floor = top / 1000.0 if low is None else low
    ceiling = top * 20.0 if high is None else high
    if not 0.0 < floor < ceiling:
        raise ValueError("the scale grid must be positive and increasing")

    def likelihood(candidate: float, scale: float) -> float:
        return -count * log(weighted(candidate, scale, xmin)) - candidate * logged - total / scale

    def profile(log_scale: float) -> tuple[float, float, float]:
        scale = exp(log_scale)
        exponent = _golden(lambda a: likelihood(a, scale), 0.2, 6.0, tolerance=1e-4)
        return exponent, scale, likelihood(exponent, scale)

    log_scale = _golden(lambda value: profile(value)[2], log(floor), log(ceiling), tolerance=2e-3)
    exponent, scale, _ = profile(log_scale)
    return CutoffFit(
        alpha=exponent,
        scale=scale,
        xmin=xmin,
        tail=count,
        distance=cutoff_distance(values, exponent, scale, xmin),
    )


#: Resamples of each lattice's counts behind the cutoff dimension's interval.
SCALE_RESAMPLES = 40


@dataclass(frozen=True)
class CutoffScaling:
    """Every lattice's cutoff fit, the slope of ``ln scale`` against ``ln L``, and its bound."""

    dimension: float
    xmin: int
    fits: tuple[tuple[int, CutoffFit], ...]
    interval: Interval
    resamples: int


def _scale_slope(points: list[tuple[int, float]]) -> float:
    """The slope of ``ln scale`` against ``ln L`` through (lattice, scale) points."""
    xs = [log(size) for size, _ in points]
    ys = [log(scale) for _, scale in points]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    numerator = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
    denominator = sum((x - mean_x) ** 2 for x in xs)
    if denominator == 0.0:
        raise ValueError("every lattice is the same size")
    return numerator / denominator


def cutoff_scaling(
    samples: dict[int, tuple[int, ...] | list[int]],
    *,
    xmin: int,
    resamples: int = SCALE_RESAMPLES,
    seed: int = 0,
    level: float = 0.95,
) -> CutoffScaling:
    """Fit the cutoff at every lattice and measure how its scale grows with ``L``.

    The slope estimates the cutoff dimension, ``s_c ~ L**D``, with no overlay and no fitted
    exponent: each lattice's scale is a maximum-likelihood estimate from that lattice's counts.
    Three lattices are two degrees of freedom, so the per-lattice fits are returned beside the
    slope rather than summarised into it.

    The interval is a percentile bootstrap over each lattice's counts at the stated threshold: the
    tail above ``xmin`` is resampled with replacement, both parameters are refitted, and the slope
    is recomputed, ``resamples`` times with one seed. That is the sampling error of ``D`` through
    the three scales. It is not the error of choosing the threshold, of choosing the family, or of
    treating three lattice sizes as a scaling law: those are arguments of the model, and a
    resample of a finite lattice cannot speak to them. The scale grid is held at the bounds the
    observed sample chose, so every draw is fitted over the same window; a draw whose scale lands
    on either bound carries no scale and is dropped rather than counted as a measurement.

    Coverage was measured on the family the fit assumes, at two tail sizes. Twelve seeded draws
    of 3,000 avalanches at each of 64², 128² and 256², with ``s_c = L**2 / 8`` and forty
    resamples, gave eleven intervals holding ``D = 2``, widths of 0.43 to 0.77 and point estimates
    from 1.67 to 2.17: at that ensemble size a band around a slope through three scales is a rough
    statement of sampling error rather than a 95% guarantee. At the product's own tail size --
    twelve draws of 11,700 avalanches per lattice, the 11,296 to 11,753 the heritage fits leave
    above ``xmin = 10`` -- all twelve held ``D = 2``, the widths ran 0.27 to 0.41 and the estimates
    1.91 to 2.11. Twelve draws cannot place a 95% rate closer than a few points, so that is a
    narrower band measured where the product is read, not a coverage guarantee. The product's own
    counts were not refitted. The draws come from the fitted family, so misspecification -- a
    sandpile whose cutoff is not exponential -- is outside the measurement entirely.
    """
    if len(samples) < 2:
        raise ValueError("at least two lattice sizes are needed")
    if resamples < 1:
        raise ValueError("resamples must be at least 1")
    if not 0.0 < level < 1.0:
        raise ValueError("level must be in (0, 1)")
    rows = []
    tails: dict[int, list[int]] = {}
    grids: dict[int, tuple[float, float]] = {}
    for size, sizes in sorted(samples.items()):
        if size < 1:
            raise ValueError("sizes must be at least 1")
        tail = [value for value in sizes if value >= xmin]
        rows.append((size, cutoff_fit(tail, xmin=xmin)))
        tails[size] = tail
        top = float(max(tail))
        grids[size] = (top / 1000.0, top * 20.0)
    dimension = _scale_slope([(size, fitted.scale) for size, fitted in rows])

    rng = random.Random(seed)
    drawn = []
    for _ in range(resamples):
        points = []
        for size, tail in tails.items():
            floor, ceiling = grids[size]
            draw = [tail[rng.randrange(len(tail))] for _ in range(len(tail))]
            fitted = cutoff_fit(draw, xmin=xmin, low=floor, high=ceiling)
            if fitted.scale <= floor * 1.01 or fitted.scale >= ceiling / 1.01:
                break  # a scale at the grid's bound is the grid's answer, not a draw's
            points.append((size, fitted.scale))
        else:
            drawn.append(_scale_slope(points))
    if not drawn:
        raise ValueError("no resample identified a cutoff dimension")
    drawn.sort()
    low = drawn[int((1.0 - level) / 2.0 * (len(drawn) - 1))]
    high = drawn[int((1.0 + level) / 2.0 * (len(drawn) - 1))]
    return CutoffScaling(
        dimension=dimension,
        xmin=xmin,
        fits=tuple(rows),
        interval=Interval(dimension, low, high),
        resamples=resamples,
    )


@dataclass(frozen=True)
class Cutoff:
    """The best cutoff dimension, the grid it was chosen from, and the curves it draws."""

    dimension: float
    residual: float
    scan: tuple[tuple[float, float], ...]
    curves: tuple[Curve, ...]


#: The grid the cutoff dimension is scanned over, and its step.
CUTOFF_LOW = 1.0
CUTOFF_HIGH = 3.5
CUTOFF_STEP = 0.05


def cutoff_scan(
    samples: dict[int, tuple[int, ...] | list[int]],
    *,
    exponent: float,
    ratio: float = 1.5,
    bins: int = 24,
    low: float = CUTOFF_LOW,
    high: float = CUTOFF_HIGH,
    step: float = CUTOFF_STEP,
) -> Cutoff:
    """Scan ``x = s / L**D`` over a stated grid and keep the dimension whose curves scatter least.

    The exponent stays an argument. Fitting it as well would let the collapse choose the shape it
    is meant to be checking. ``D`` is a fitted overlay parameter, so its scatter is optimistic by
    construction: it is reported beside the stated ``L**2`` collapse, never in place of it.
    """
    if not samples:
        raise ValueError("samples is empty")
    if not step > 0.0:
        raise ValueError("step must be positive")
    if not high > low:
        raise ValueError("high must exceed low")
    rows = []
    best: Cutoff | None = None
    for index in range(int((high - low) / step) + 1):
        dimension = low + index * step
        curves = _curves(samples, dimension=dimension, exponent=exponent, ratio=ratio)
        residual = _scatter(curves, bins=bins)
        rows.append((dimension, residual))
        if best is None or residual < best.residual:
            best = Cutoff(dimension=dimension, residual=residual, scan=(), curves=curves)
    if best is None:
        raise ValueError("the scan grid is empty")
    return Cutoff(
        dimension=best.dimension,
        residual=best.residual,
        scan=tuple(rows),
        curves=best.curves,
    )


@dataclass(frozen=True)
class QuantileScaling:
    """One quantile of each lattice's sizes, and how it grows with ``L``."""

    quantile: float
    values: tuple[tuple[int, float], ...]
    exponent: float


def quantile_scaling(
    samples: dict[int, tuple[int, ...] | list[int]],
    *,
    quantiles: tuple[float, ...] = (0.9, 0.95, 0.99),
) -> tuple[QuantileScaling, ...]:
    """Measure the cutoff scale directly: a fixed quantile's growth with ``L``.

    A power law with a cutoff ``s_c ~ L**D`` has its high quantiles growing as ``L**D`` as well,
    so the slope of ``ln s_q`` against ``ln L`` estimates ``D`` with no overlay and no fit to the
    picture.
    It measures the sampled scale, not ``s_c``: the quantile approaches the cutoff only as ``q``
    approaches one, and three lattices are two degrees of freedom, so the slope is reported with the
    quantiles it came from rather than as a bare number.
    """
    if len(samples) < 2:
        raise ValueError("at least two lattice sizes are needed")
    rows = []
    for quantile in quantiles:
        if not 0.0 < quantile < 1.0:
            raise ValueError("quantiles must be in (0, 1)")
        points = []
        for size, sizes in sorted(samples.items()):
            if not sizes:
                raise ValueError("sizes is empty")
            ordered = sorted(sizes)
            points.append((size, float(ordered[int(quantile * (len(ordered) - 1))])))
        xs = [log(size) for size, _ in points]
        ys = [log(value) for _, value in points]
        mean_x = sum(xs) / len(xs)
        mean_y = sum(ys) / len(ys)
        numerator = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
        denominator = sum((x - mean_x) ** 2 for x in xs)
        if denominator == 0.0:
            raise ValueError("every lattice is the same size")
        rows.append(
            QuantileScaling(
                quantile=quantile,
                values=tuple(points),
                exponent=numerator / denominator,
            )
        )
    return tuple(rows)


def _scatter(curves: tuple[Curve, ...], *, bins: int) -> float:
    """The across-curve spread of ``ln`` density in shared rescaled bins."""
    points = [(x, y) for curve in curves for x, y in curve.points if y > 0.0]
    if len(points) < 4:
        return 0.0
    low = min(x for x, _ in points)
    high = max(x for x, _ in points)
    if not high > low:
        return 0.0
    step = log(high / low)
    groups: list[list[float]] = [[] for _ in range(bins)]
    for x, y in points:
        index = min(int(log(x / low) / step * bins), bins - 1)
        groups[index].append(log(y))
    spreads = []
    for group in groups:
        if len(group) < 2:
            continue
        mean = sum(group) / len(group)
        spreads.append((sum((value - mean) ** 2 for value in group) / len(group)) ** 0.5)
    return sum(spreads) / len(spreads) if spreads else 0.0


def _bootstrap(
    tail: list[int], xmin: int, exponent: float, observed: float, resamples: int, seed: int
) -> float:
    """The parametric bootstrap: refit each draw and count the distances at least as large."""
    weights = [k**-exponent for k in range(xmin, xmin + SAMPLE_LIMIT)]
    cumulative = []
    running = 0.0
    for weight in weights:
        running += weight
        cumulative.append(running)
    total = zeta(exponent, xmin)
    rng = random.Random(seed)
    hits = 0
    count = len(tail)
    for _ in range(resamples):
        drawn = []
        for _ in range(count):
            target = rng.random() * total
            if target < cumulative[-1]:
                drawn.append(xmin + bisect_right(cumulative, target))
            else:
                share = (target - cumulative[-1]) / (total - cumulative[-1])
                drawn.append(
                    int(round((xmin + SAMPLE_LIMIT) / (1.0 - share) ** (1.0 / (exponent - 1.0))))
                )
        candidate = alpha(drawn, xmin)
        if candidate <= 1.0:
            hits += 1  # a draw no power law above xmin describes is not evidence against the fit
            continue
        if distance(drawn, candidate, xmin) >= observed:
            hits += 1
    return hits / resamples
