"""The discrete fit: a known exponent must come back, and an exponential must not pass.

Both directions are checkable without an engine. The seeds are part of the tests, because these are
stochastic estimators and the failure this module replaces -- a threshold that drifts several times
the true one -- is not visible from a single exponent.
"""

from __future__ import annotations

import math
import random
import statistics
from bisect import bisect_right

import pytest

from computation_atlas.avalanches import (
    alpha,
    collapse,
    compare,
    cutoff_distance,
    cutoff_fit,
    cutoff_scaling,
    cutoff_scan,
    distance,
    fit,
    histogram,
    interval,
    least_squares,
    quantile_scaling,
    sample,
    weighted,
    zeta,
)


def geometric(probability: float, count: int, seed: int) -> tuple[int, ...]:
    """A discrete exponential (geometric) sample, built by inverse transform."""
    rng = random.Random(seed)
    return tuple(
        max(1, math.ceil(math.log(1.0 - rng.random()) / math.log(1.0 - probability)))
        for _ in range(count)
    )


def test_the_hurwitz_zeta_reproduces_known_values() -> None:
    assert zeta(1.5, 1) == pytest.approx(2.612375348685488, abs=1e-6)
    assert zeta(2.0, 1) == pytest.approx(math.pi**2 / 6, abs=1e-6)


def test_the_sampler_is_seeded_and_stays_above_the_threshold() -> None:
    first = sample(1.5, 4, 200, seed=3)
    assert first == sample(1.5, 4, 200, seed=3)
    assert min(first) >= 4
    assert first != sample(1.5, 4, 200, seed=4)


def test_a_seeded_power_law_comes_back_with_its_threshold_and_exponent() -> None:
    sizes = sample(1.5, 4, 600, seed=11)
    fitted = fit(sizes, resamples=50, seed=11)
    assert fitted.xmin in (4, 5), "the threshold is the whole claim"
    assert fitted.alpha == pytest.approx(1.5, abs=0.06)
    assert fitted.fraction >= 0.25
    assert fitted.distance < 0.05
    assert fitted.p > 0.05


def test_the_distance_ignores_ties_instead_of_counting_them_as_a_gap() -> None:
    # The continuous formula compares the CDF before each observation with the model at that
    # observation, so the point mass at xmin reads as a gap even when the data came from the model.
    # That artefact is what pushed the threshold scan to xmin = 13 in the probe; the discrete
    # statistic evaluates the jumps and reports the sampling distance instead.
    sizes = sample(1.5, 4, 600, seed=11)
    assert distance(sizes, 1.5, 4) < 0.05
    assert 4**-1.5 / zeta(1.5, 4) > 0.1, "the point mass that used to be misread as a gap"


def test_the_fit_is_deterministic_for_a_seed() -> None:
    sizes = sample(1.5, 4, 300, seed=9)
    assert fit(sizes, resamples=25, seed=9) == fit(sizes, resamples=25, seed=9)


def test_an_exponential_is_rejected_at_a_fixed_threshold() -> None:
    sizes = geometric(0.1, 600, seed=11)
    assert fit(sizes, xmin=1, resamples=50, seed=11).p <= 0.05


def test_a_short_far_tail_cannot_reject_and_is_refused_instead() -> None:
    sizes = geometric(0.1, 600, seed=13)
    # On this draw the only part of the control that resembles a power law is the far tail: the
    # scan lands at 19% of the data, where the p-value is uselessly large. The floor is what stops
    # that number from being reported as evidence. Seed 11, where the scan now stops at 41% and
    # rejects the control outright, is the case the tolerance rule fixed.
    with pytest.raises(ValueError, match="floor"):
        fit(sizes, resamples=50, seed=13)
    short = fit(sizes, min_tail_fraction=0.05, resamples=50, seed=13)
    assert short.fraction < 0.25
    assert short.p > 0.05


def test_a_tail_too_short_to_fit_is_an_error() -> None:
    with pytest.raises(ValueError, match="tail"):
        fit([4, 4, 4, 4, 9], xmin=9, min_tail=30)


def test_the_histogram_conserves_the_sample() -> None:
    sizes = sample(1.5, 4, 400, seed=5)
    bins = histogram(sizes, ratio=1.5)
    assert sum(item.count for item in bins) == len(sizes)
    assert all(item.high > item.low for item in bins)
    total = sum(item.density * math.log10(item.high / item.low) for item in bins)
    assert total == pytest.approx(1.0)


def test_the_least_squares_slope_of_an_exact_counting_line() -> None:
    # Counts 16, 8, 4, 2 at sizes 1, 2, 3, 4: the slope is pinned to the closed form, not to -1. The
    # line is fitted against log(size), and those sizes are not equally spaced in log size, which is
    # part of why the heritage slope is not an exponent.
    sizes = [1] * 16 + [2] * 8 + [3] * 4 + [4] * 2
    assert least_squares(sizes) == pytest.approx(-1.4590, abs=1e-3)


def test_both_fits_are_reported_side_by_side() -> None:
    sizes = sample(1.5, 4, 600, seed=11)
    result = compare(sizes, resamples=25, interval_resamples=25, seed=11)
    assert result.mle.xmin in (4, 5)
    assert result.bins
    assert result.gap == pytest.approx(result.slope + result.mle.alpha)
    # On a sparse sample most far sizes appear once, so the heritage line is fitted through a run of
    # count-1 points and comes out far shallower than the exponent. That is the bias, measured.
    assert result.slope > -1.0
    assert result.gap > 0.5


def test_the_collapse_overlays_a_scaled_copy_with_the_right_dimension() -> None:
    base = sample(1.5, 4, 800, seed=11)
    samples = {64: base, 128: tuple(2 * size for size in base)}
    # Doubling every size halves the ordinate, so alpha = 1 is the exponent that cancels it.
    right = collapse(samples, dimension=1.0, exponent=1.0)
    wrong = collapse(samples, dimension=0.0, exponent=1.0)
    assert right.residual < 0.1
    assert wrong.residual > 0.2
    assert len(right.curves) == 2
    assert all(curve.points for curve in right.curves)


def test_the_interval_brackets_the_exponent_and_is_seeded() -> None:
    """The criterion the p-value cannot meet: how well the exponent is known, not if it fits."""
    sizes = sample(1.5, 4, 600, seed=11)
    fitted = fit(sizes, resamples=25, seed=11)
    measured = interval(sizes, fitted.xmin, resamples=60, seed=7)
    assert measured.mean == pytest.approx(fitted.alpha, abs=1e-12), (
        "the interval must sit around the exponent the fit reported"
    )
    assert measured.low < measured.mean < measured.high
    width = measured.high - measured.low
    assert 0.02 < width < 0.40, "a width that is neither zero nor as wide as the exponent"
    assert measured == interval(sizes, fitted.xmin, resamples=60, seed=7)


def test_the_interval_holds_the_threshold_fixed() -> None:
    # Re-scanning the threshold inside each resample would report the scan's own variability as
    # sampling error. Passing the same sizes at a higher threshold must narrow the tail it draws
    # from, not move the point estimate away from the fit at that threshold.
    sizes = sample(1.5, 4, 600, seed=5)
    measured = interval(sizes, 8, resamples=40, seed=3)
    assert measured.mean == pytest.approx(
        fit(sizes, xmin=8, resamples=25, seed=3).alpha, abs=1e-12
    )


def test_the_interval_covers_the_exponent_it_was_drawn_from() -> None:
    """A 95% interval has to hold the truth about that often, not just bracket one sample.

    Twelve seeded samples per law, each intervaled at the threshold the law has. Both ways an
    interval can lie are checked together: one too narrow to cover the exponent claims precision it
    does not have, and one wide enough to cover anything claims nothing. At 200 resamples thirty
    seeds of alpha = 1.5 cover 29 and average 0.081; alpha = 2.0 covers 29 and averages 0.162, so
    each law gets its own width band. Sixty resamples keeps the test short.
    """
    for true, narrow, wide in ((1.5, 0.03, 0.15), (2.0, 0.08, 0.30)):
        covered = 0
        widths = []
        for seed in range(12):
            measured = interval(sample(true, 4, 600, seed=seed), 4, resamples=60, seed=seed)
            covered += measured.low <= true <= measured.high
            widths.append(measured.high - measured.low)
        assert covered >= 10, f"only {covered} of 12 alpha = {true} intervals held their exponent"
        width = sum(widths) / len(widths)
        assert narrow < width < wide, f"alpha = {true} averaged a width of {width:.3f}"


def test_the_short_tail_bias_is_a_fifth_of_a_standard_error() -> None:
    """At 150 sizes the estimate sits high, but by far too little to explain the coverage shortfall.

    Over thirty seeded samples the maximum likelihood is high by 0.006, 0.010 and 0.019 at 1.3, 1.5
    and 2.0, against spreads of 0.0279, 0.0464 and 0.0926 -- a fifth of a standard error, worth
    about half a point of coverage where five hundred seeds measure three (0.922). A bias-corrected
    interval and one shifted by the jackknife estimate both left that rate unchanged, so pinning the
    size here is what keeps the bias from being quoted as the explanation.
    """
    for true, bias in ((1.3, 0.006), (1.5, 0.010), (2.0, 0.019)):
        estimates = [alpha(sample(true, 4, 150, seed=seed), 4) for seed in range(30)]
        measured = sum(estimates) / len(estimates) - true
        assert measured == pytest.approx(bias, abs=0.005), (
            f"alpha = {true} sat at {true + measured:.4f}"
        )
        assert 0.15 < measured / statistics.stdev(estimates) < 0.30


def test_the_interval_narrows_with_the_sample_size() -> None:
    """A 95% interval reports sampling error, so four times the avalanches should halve it.

    Measured over twelve seeds at 200 resamples: mean widths 0.114, 0.080 and 0.055 at 300, 600 and
    1200 sizes -- a log-log slope of -0.52 against the -0.50 of a sampling interval, with
    width * sqrt(n) steady at 1.9 to 2.0. Four seeds at sixty resamples are enough to catch an
    interval that does not move with n at all; the band is wide because this is not the calibration.
    """
    widths = []
    for count in (300, 600, 1200):
        runs = [
            interval(sample(1.5, 4, count, seed=seed), 4, resamples=60, seed=seed)
            for seed in range(4)
        ]
        widths.append(sum(run.high - run.low for run in runs) / len(runs))
    assert widths[0] > widths[1] > widths[2]
    ratio = widths[2] / widths[0]
    assert 0.30 < ratio < 0.70, f"1200 sizes are {ratio:.2f} times as wide as 300, not near a half"


def test_the_tolerance_rule_recovers_the_threshold_the_strict_scan_missed() -> None:
    """Taking the smallest threshold within one standard error of the best puts xmin back at 4.

    With the strict minimum the same thirty seeds chose 4 thirteen times and drifted as far as 16,
    refusing one sample after the scan wandered to 85. The thresholds within one standard error of
    the minimum are indistinguishable at 600 points, and taking the smallest of them puts 29 of the
    30 fits at 4 (the thirtieth at 5), refuses none, and cuts the exponent's spread from 0.024 to
    0.019. Eight seeds here, because each automatic fit scans hundreds of thresholds.
    """
    chosen = []
    for seed in range(8):
        fitted = fit(sample(1.5, 4, 600, seed=seed), resamples=1, seed=seed)
        assert fitted.alpha == pytest.approx(1.5, abs=0.06)
        assert fitted.fraction >= 0.25
        chosen.append(fitted.xmin)
    assert chosen.count(4) >= 7, f"the scan chose {chosen}, not a recovered threshold"
    assert all(value in (4, 5) for value in chosen)


def test_a_tail_below_the_minimum_has_no_interval() -> None:
    with pytest.raises(ValueError, match="tail"):
        interval([4, 4, 4, 9], 9)


def test_the_comparison_carries_the_interval_of_the_fit_it_chose() -> None:
    sizes = sample(1.5, 4, 600, seed=11)
    result = compare(sizes, resamples=25, interval_resamples=40, seed=11)
    assert result.interval.low <= result.mle.alpha <= result.interval.high


def test_the_collapse_flattens_a_power_law_instead_of_climbing() -> None:
    # Counts per decade fall as s**(1 - alpha); scaling by s**(alpha - 1) must leave a flat line.
    # Scaling by s**alpha instead leaves a factor of s, which showed up as a three-decade climb.
    sizes = [value for value in sample(1.5, 4, 20_000, seed=5) if value <= 20_000]
    curve = collapse({1: sizes}, dimension=1.0, exponent=1.5).curves[0]
    ordinates = [y for _, y in curve.points if y > 0.0]
    assert max(ordinates) / min(ordinates) < 1.5


def test_the_quantile_slope_recovers_a_known_scaling() -> None:
    base = sample(1.5, 1, 500, seed=9)
    samples = {size: tuple(round(value * size**2) for value in base) for size in (64, 128, 256)}
    rows = quantile_scaling(samples)
    assert [row.quantile for row in rows] == [0.9, 0.95, 0.99]
    for row in rows:
        assert row.exponent == pytest.approx(2.0, abs=0.01)


def test_the_cutoff_scan_reports_its_grid_and_keeps_the_best_curve() -> None:
    samples = {size: sample(1.5, 4, 400, seed=size) for size in (16, 32, 64)}
    scan = cutoff_scan(samples, exponent=1.5, low=1.0, high=2.0, step=0.25)
    assert [round(dimension, 2) for dimension, _ in scan.scan] == [1.0, 1.25, 1.5, 1.75, 2.0]
    assert scan.residual == min(value for _, value in scan.scan)
    assert scan.curves == collapse(samples, dimension=scan.dimension, exponent=1.5).curves

def cutoff_sample(
    exponent: float, scale: float, xmin: int, count: int, seed: int
) -> tuple[int, ...]:
    """Seeded draws from the discrete exponential-cutoff model, by inverse transform."""
    top = xmin + int(30 * scale)
    cumulative = []
    running = 0.0
    for value in range(xmin, top):
        running += value**-exponent * math.exp(-value / scale)
        cumulative.append(running)
    rng = random.Random(seed)
    return tuple(
        xmin + bisect_right(cumulative, rng.random() * cumulative[-1]) for _ in range(count)
    )


def test_the_cutoff_normaliser_matches_a_term_by_term_sum() -> None:
    """The likelihood is only as good as the normaliser it subtracts, at every scale it sees.

    A long scale is summed and integrated rather than summed to infinity, which is fast only if
    the quadrature is right. 130, 1000 and 5000 straddle the branch (short scales are summed) and
    cover the range the sandpile's fits use; the check is one part in 1e7, three orders tighter
    than a likelihood difference needs.
    """

    def direct(exponent: float, scale: float, xmin: int) -> float:
        total = 0.0
        value = xmin
        while True:
            term = value**-exponent * math.exp(-value / scale)
            total += term
            if term / total < 1e-16:
                break
            value += 1
        ratio = math.exp(-1.0 / scale)
        return total + term * ratio / (1.0 - ratio)

    for exponent in (0.6, 1.5, 2.5):
        for scale in (130.0, 1000.0, 5000.0):
            assert weighted(exponent, scale, 10) == pytest.approx(
                direct(exponent, scale, 10), rel=1e-7
            ), f"the normaliser is off at alpha = {exponent}, scale = {scale}"


def test_a_seeded_cutoff_sample_comes_back_with_its_scale() -> None:
    sizes = cutoff_sample(1.5, 1500.0, 10, 6000, seed=7)
    fitted = cutoff_fit(sizes, xmin=10)
    assert fitted.scale == pytest.approx(1500.0, rel=0.10)
    assert fitted.alpha == pytest.approx(1.5, abs=0.05)
    assert fitted.tail == len(sizes)
    assert fitted.distance < 0.02
    assert cutoff_distance(sizes, fitted.alpha, fitted.scale, 10) == fitted.distance
    assert fitted == cutoff_fit(sizes, xmin=10), "the fit must be deterministic"


def test_the_cutoff_scaling_recovers_a_known_dimension() -> None:
    samples = {size: cutoff_sample(1.5, size**2 / 8.0, 10, 4000, seed=size) for size in (32, 64)}
    scaling = cutoff_scaling(samples, xmin=10, resamples=6, seed=3)
    assert scaling.dimension == pytest.approx(2.0, abs=0.2)
    assert scaling.xmin == 10
    assert scaling.resamples == 6
    assert scaling.interval.mean == scaling.dimension, (
        "the interval must sit around the slope the fits reported"
    )
    assert scaling.interval.low < scaling.dimension < scaling.interval.high
    assert 0.0 < scaling.interval.high - scaling.interval.low < 1.0
    assert scaling == cutoff_scaling(samples, xmin=10, resamples=6, seed=3)
    assert [size for size, _ in scaling.fits] == [32, 64]
    assert scaling.fits[0][1].scale < scaling.fits[1][1].scale
    with pytest.raises(ValueError, match="two lattice"):
        cutoff_scaling({32: samples[32]}, xmin=10)


def test_the_cutoff_dimension_interval_covers_the_dimension_it_was_drawn_from() -> None:
    """The dimension comes with a band; the band has to hold the dimension it was drawn from.

    Twelve seeded draws of 3,000 avalanches on each of 64², 128² and 256² at ``s_c = L**2 / 8``,
    forty resamples: eleven intervals held ``D = 2``, with widths of 0.43 to 0.77 and point
    estimates from 1.67 to 2.17. At the product's own tail size, twelve draws of 11,700 per
    lattice held ``D = 2`` twelve times, with widths of 0.27 to 0.41. That is the calibration the
    docstring records, and it is the
    family's own coverage -- a sandpile the family does not describe is outside it. The suite
    cannot afford twelve draws at that size, so this runs three at 600 avalanches on two lattices,
    where the slope is noisier than its own resamples suggest and the band is correspondingly wide:
    the floor is two of three, not a 95% guarantee.
    """
    covered = 0
    widths = []
    for seed in range(3):
        samples = {
            size: cutoff_sample(1.5, size**2 / 8.0, 10, 600, seed=200 + seed * 5 + size)
            for size in (16, 32)
        }
        scaling = cutoff_scaling(samples, xmin=10, resamples=6, seed=seed)
        covered += scaling.interval.low <= 2.0 <= scaling.interval.high
        widths.append(scaling.interval.high - scaling.interval.low)
    assert covered >= 2, f"only {covered} of 3 cutoff-dimension intervals held D = 2"
    assert all(0.2 < width < 2.0 for width in widths), (
        f"the widths were {[round(width, 3) for width in widths]}"
    )

