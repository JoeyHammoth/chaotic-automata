"""The sandpile kernel against its Python reference (ADR 0002), run with ``pytest -m differential``.

Needs ``cargo build -p ca-sandpile --release`` first, or ``CA_SANDPILE_BIN`` pointing at the binary.
The Python job runs ``-m "not differential"`` so a Python-only contributor is not blocked by Rust;
the differential job builds the binary and runs this file.

The comparison is the whole stable grid, cell for cell, and the toppling count --- not a checksum
and not a mean. The reference relaxes by scanning the grid in index order and the kernel relaxes a
worklist, so agreement is the abelian property doing its job as much as the code being right.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from computation_atlas.sandpile import Sandpile

pytestmark = pytest.mark.differential

# 24² on 400 drops, seed 13 is the gate #131's measurements were checked at; the odd lattice and the
# long run put the boundary code and the worklist under more topplings.
CASES = [
    (3, 4, 0),
    (24, 400, 13),
    (31, 700, 11),
]


def find_binary() -> Path:
    override = os.environ.get("CA_SANDPILE_BIN")
    if override:
        path = Path(override)
        if path.exists():
            return path
        raise FileNotFoundError(f"CA_SANDPILE_BIN points at {path}, which does not exist")
    root = Path(__file__).resolve().parents[1]
    for profile in ("release", "debug"):
        for name in ("ca-sandpile.exe", "ca-sandpile"):
            candidate = root / "target" / profile / name
            if candidate.exists():
                return candidate
    raise FileNotFoundError("cargo build -p ca-sandpile --release")


@pytest.fixture(scope="module")
def binary() -> Path:
    try:
        return find_binary()
    except FileNotFoundError as error:
        pytest.skip(str(error))


def dump(binary: Path, lattice: int, drops: int, seed: int) -> dict:
    result = subprocess.run(
        [
            str(binary),
            "--lattice",
            str(lattice),
            "--drops",
            str(drops),
            "--seed",
            str(seed),
            "--dump",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


@pytest.mark.parametrize(("lattice", "drops", "seed"), CASES)
def test_the_kernel_matches_the_reference_cell_for_cell(
    binary: Path, lattice: int, drops: int, seed: int
) -> None:
    pile = Sandpile(lattice, seed=seed)
    pile.drop_random(drops)
    kernel = dump(binary, lattice, drops, seed)
    assert kernel["topplings"] == pile.topplings
    assert kernel["rows"] == pile.rows()
    assert kernel["mean_height"] == pytest.approx(pile.mean_height(), abs=1e-6)


def test_the_kernel_reports_the_topplings_each_drop_causes(binary: Path) -> None:
    """The avalanche sizes M7 fits are the kernel's own deltas, checked drop for drop."""
    lattice, drops, seed = 12, 200, 5
    pile = Sandpile(lattice, seed=seed)
    filled = pile.fill_to(2.05, 3 * lattice * lattice)
    sizes = []
    for _ in range(drops):
        before = pile.topplings
        pile.drop_random()
        sizes.append(pile.topplings - before)
    result = subprocess.run(
        [
            str(binary),
            "--lattice",
            str(lattice),
            "--window",
            str(drops),
            "--sizes",
            "--seed",
            str(seed),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    kernel = json.loads(result.stdout)
    assert kernel["fill_drops"] == filled
    assert kernel["drops"] == drops
    assert kernel["sizes"] == sizes


def test_the_same_request_repeats(binary: Path) -> None:
    first = dump(binary, 24, 400, 13)
    second = dump(binary, 24, 400, 13)
    assert first == second


def test_the_kernel_refuses_an_impossible_lattice(binary: Path) -> None:
    result = subprocess.run(
        [str(binary), "--lattice", "0", "--dump"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "at least 1" in result.stderr
