"""The sandpile reference's own behaviour, with no Rust build needed.

The differential half --- the kernel against this reference --- is
``tests/test_sandpile_differential.py`` and needs ``cargo build -p ca-sandpile --release``.
"""

from __future__ import annotations

import pytest

from computation_atlas.sandpile import Sandpile


def test_a_centre_topple_sends_one_grain_to_each_neighbour() -> None:
    pile = Sandpile(3)
    for _ in range(4):
        pile.drop(1, 1)
    assert pile.topplings == 1
    assert pile.grid == [0, 1, 0, 1, 0, 1, 0, 1, 0]
    assert pile.mean_height() == pytest.approx(4 / 9)


def test_a_corner_topple_loses_what_it_sends_outside() -> None:
    pile = Sandpile(3)
    for _ in range(4):
        pile.drop(0, 0)
    assert pile.topplings == 1
    assert pile.grid == [0, 1, 0, 1, 0, 0, 0, 0, 0]


def test_the_same_seed_drops_on_the_same_cells() -> None:
    first = Sandpile(12, seed=7)
    second = Sandpile(12, seed=7)
    first.drop_random(200)
    second.drop_random(200)
    assert first.grid == second.grid
    assert first.topplings == second.topplings


def test_the_reference_refuses_an_impossible_request() -> None:
    with pytest.raises(ValueError):
        Sandpile(0)
    with pytest.raises(ValueError):
        Sandpile(3).drop(3, 0)
