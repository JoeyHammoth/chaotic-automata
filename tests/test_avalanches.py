"""The discrete fit: a known exponent must come back, and an exponential must not pass.

Both directions are checkable without an engine. The seeds are part of the tests, because these are
stochastic estimators and the failure this module replaces -- a threshold that drifts several times
the true one -- is not visible from a single exponent.
"""

from __future__ import annotations

import math
import random

import pytest

from computation_atlas.avalanches import (
    collapse,
    compare,
    distance,
    fit,
    histogram,
    interval,
    least_squares,
    sample,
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
    sizes = geometric(0.1, 600, seed=11)
    # At the threshold the scan would pick, the tail is a few dozen points and the p-value is
    # uselessly large. The floor is what stops that number from being reported as evidence.
    with pytest.raises(ValueError, match="floor"):
        fit(sizes, resamples=50, seed=11)
    short = fit(sizes, min_tail_fraction=0.05, resamples=50, seed=11)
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
    right = collapse(samples, dimension=1.0, exponent=0.0)
    wrong = collapse(samples, dimension=0.0, exponent=0.0)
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

    Twelve seeded samples of the same law, each intervaled at the threshold the law has. Both ways
    an interval can lie are checked together: one too narrow to cover the exponent claims precision
    it does not have, and one wide enough to cover anything claims nothing. At 200 resamples the
    same run over thirty seeds covers 29 and averages a width of 0.081; sixty keeps the test short.
    """
    covered = 0
    widths = []
    for seed in range(12):
        measured = interval(sample(1.5, 4, 600, seed=seed), 4, resamples=60, seed=seed)
        covered += measured.low <= 1.5 <= measured.high
        widths.append(measured.high - measured.low)
    assert covered >= 10, f"only {covered} of 12 intervals held the exponent they came from"
    width = sum(widths) / len(widths)
    assert 0.03 < width < 0.15, (
        f"a mean width of {width:.3f} is not the 0.04 a 600-point sample earns"
    )


def test_a_tail_below_the_minimum_has_no_interval() -> None:
    with pytest.raises(ValueError, match="tail"):
        interval([4, 4, 4, 9], 9)


def test_the_comparison_carries_the_interval_of_the_fit_it_chose() -> None:
    sizes = sample(1.5, 4, 600, seed=11)
    result = compare(sizes, resamples=25, interval_resamples=40, seed=11)
    assert result.interval.low <= result.mle.alpha <= result.interval.high
