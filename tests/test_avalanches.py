"""The discrete fit: a known exponent must come back, and an exponential must not pass.

Both directions are checkable without an engine. The seeds are part of the tests, because these are
stochastic estimators and the failure this module replaces -- a threshold that drifts several times
the true one -- is not visible from a single exponent.
"""

from __future__ import annotations

import math
import random

import pytest

from computation_atlas.avalanches import distance, fit, sample, zeta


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
