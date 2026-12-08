"""The heritage product's assembly, built from injected samples rather than the kernel."""

from __future__ import annotations

import json

import pytest

from computation_atlas import avalanches, heritage


def sample(binary, lattice, seed, *, drops=2000, height=2.05):
    """A seeded power law standing in for the kernel's avalanche sizes."""
    return {
        "lattice": lattice,
        "seed": seed,
        "fill_drops": 100,
        "mean_height": height,
        "drops": drops,
        "sizes": list(avalanches.sample(1.5, 4, drops, seed=seed)),
    }


def test_each_lattice_carries_its_runs_fit_and_both_drawings() -> None:
    document = heritage.build(
        sampler=sample, lattices=(16, 32), seeds=(11,), window=2000, cutoff_resamples=3
    )
    assert [entry["lattice"] for entry in document["lattices"]] == [16, 32]
    for entry in document["lattices"]:
        assert entry["fit"]["xmin"] == heritage.XMIN
        assert entry["fit"]["alpha"] == pytest.approx(1.5, abs=0.2)
        assert entry["fit"]["p"] <= 1.0
        assert entry["runs"][0]["seed"] == 11
        assert entry["least_squares"]["slope"] < 0.0
        assert entry["points"], "the page needs the binned counts"
        assert entry["model"], "the page needs the fitted model"
        assert entry["cutoff_model"], "the page needs the fitted cutoff model"
        assert len(entry["cutoff_model"]) == len(entry["model"]), (
            "both models are drawn over the same bins"
        )
        assert entry["interval"]["low"] < entry["interval"]["high"]
        thresholds = entry["thresholds"]
        assert [row["xmin"] for row in thresholds] == list(heritage.THRESHOLDS)
        stated = next(row for row in thresholds if row["xmin"] == heritage.XMIN)
        assert stated["alpha"] == entry["fit"]["alpha"]
        for row in thresholds:
            assert row["interval"]["low"] <= row["alpha"] <= row["interval"]["high"]
            assert row["fraction"] > 0.0


def test_a_drop_that_topples_nothing_is_not_an_avalanche() -> None:
    def zeros(binary, lattice, seed, *, drops=140, height=2.05):
        return {
            "lattice": lattice,
            "seed": seed,
            "fill_drops": 0,
            "mean_height": height,
            "drops": drops,
            "sizes": [0] * 20 + [10 + index % 40 for index in range(120)],
        }

    document = heritage.build(sampler=zeros, lattices=(8,), seeds=(1,), window=140)
    entry = document["lattices"][0]
    assert entry["avalanches"] == 120
    assert entry["max_size"] == 49


def test_the_collapse_names_every_size_and_a_single_exponent() -> None:
    document = heritage.build(
        sampler=sample, lattices=(16, 32), seeds=(11,), window=2000, cutoff_resamples=3
    )
    collapse = document["collapse"]
    assert [curve["lattice"] for curve in collapse["curves"]] == [16, 32]
    assert collapse["dimension"] == heritage.DIMENSION
    assert collapse["exponent"] == pytest.approx(
        sum(entry["fit"]["alpha"] for entry in document["lattices"]) / 2
    )
    assert collapse["residual"] >= 0.0
    cutoff = collapse["cutoff"]
    assert cutoff["dimension"] >= 1.0
    assert cutoff["residual"] == min(value for _, value in cutoff["scan"])
    assert len(cutoff["curves"]) == 2
    assert [row["quantile"] for row in cutoff["quantiles"]] == [0.9, 0.95, 0.99]
    for row in cutoff["quantiles"]:
        assert [size for size, _ in row["values"]] == [16, 32]
        assert all(value > 0.0 for _, value in row["values"])
    likelihood = cutoff["likelihood"]
    assert likelihood["xmin"] == heritage.XMIN
    assert [row["lattice"] for row in likelihood["fits"]] == [16, 32]
    assert all(row["scale"] > 0.0 for row in likelihood["fits"])
    assert all("tail" in row and "distance" in row for row in likelihood["fits"])
    assert likelihood["resamples"] == 3
    assert likelihood["interval"]["mean"] == likelihood["dimension"]
    # Both lattices draw the same law here, so the slope itself is near zero and a three-draw
    # percentile need not straddle it; that the interval brackets a known dimension is measured
    # on samples with a real scaling in tests/test_avalanches.py.
    assert likelihood["interval"]["low"] <= likelihood["interval"]["high"]


def test_the_same_sample_renders_the_same_bytes() -> None:
    first = heritage.build(sampler=sample, lattices=(16,), seeds=(11,), window=2000, commit="abc")
    second = heritage.build(sampler=sample, lattices=(16,), seeds=(11,), window=2000, commit="abc")
    assert heritage.render(first) == heritage.render(second)
    assert json.loads(heritage.render(first))["commit"] == "abc"


def test_the_committed_product_carries_its_provenance() -> None:
    from pathlib import Path

    document = json.loads(Path("products/heritage/avalanches.json").read_text(encoding="utf-8"))
    assert document["commit"]
    assert document["seeds"] == list(heritage.SEEDS)
    assert document["window"] == heritage.WINDOW
    assert [entry["lattice"] for entry in document["lattices"]] == list(heritage.LATTICES)
    for entry in document["lattices"]:
        assert 1.0 < entry["fit"]["alpha"] < 2.5
        assert entry["fit"]["xmin"] == heritage.XMIN
        assert entry["interval"]["low"] <= entry["interval"]["high"]
        assert entry["points"] and entry["model"] and entry["cutoff_model"]
        assert entry["cutoff_model"][-1][1] < entry["cutoff_model"][0][1], (
            "a cutoff law falls across the histogram it is drawn on"
        )
        assert [row["xmin"] for row in entry["thresholds"]] == list(heritage.THRESHOLDS)
        for row in entry["thresholds"]:
            assert 1.0 < row["alpha"] < 2.5
            assert row["p"] <= 1.0
    assert len(document["collapse"]["curves"]) == len(heritage.LATTICES)
    cutoff = document["collapse"]["cutoff"]
    assert 1.0 <= cutoff["dimension"] <= 3.5
    assert len(cutoff["scan"]) == 51
    assert len(cutoff["curves"]) == len(heritage.LATTICES)
    assert cutoff["residual"] <= document["collapse"]["residual"]
    assert [row["quantile"] for row in cutoff["quantiles"]] == [0.9, 0.95, 0.99]
    for row in cutoff["quantiles"]:
        assert 1.0 < row["exponent"] < 3.5
        assert [size for size, _ in row["values"]] == list(heritage.LATTICES)
    likelihood = cutoff["likelihood"]
    assert likelihood["xmin"] == heritage.XMIN
    assert likelihood["resamples"] == heritage.SCALE_RESAMPLES
    assert 2.0 < likelihood["dimension"] < 3.0
    assert likelihood["interval"]["mean"] == likelihood["dimension"]
    assert (
        likelihood["interval"]["low"]
        < likelihood["dimension"]
        < likelihood["interval"]["high"]
    )
    assert [row["lattice"] for row in likelihood["fits"]] == list(heritage.LATTICES)
    scales = [row["scale"] for row in likelihood["fits"]]
    assert scales[0] < scales[1] < scales[2]
    assert all(row["distance"] < 0.05 for row in likelihood["fits"])
    assert all(0.5 < row["alpha"] < 1.5 for row in likelihood["fits"])
