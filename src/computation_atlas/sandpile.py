"""The independent Python reference for the sandpile kernel in ``crates/ca-sandpile``.

ADR 0006 chose a Rust kernel for module M7; ADR 0002 requires an optimised engine to be paired with
an implementation that can disagree with it. This is that implementation, and it is deliberately the
slow shape: a plain list of heights and a whole pass over the grid for every relaxation round. It
shares no data layout and no worklist with the kernel.

The one thing the two must share is the drop order, because a differential run replays the same
seed. ``tests/test_sandpile_differential.py`` compares the stable grid and the toppling
count cell for cell; if they ever disagree, the kernel is wrong until proven otherwise.
"""

from __future__ import annotations

MASK = (1 << 64) - 1
GAMMA = 0x9E3779B97F4A7C15
MULTIPLIER = 0x2545F4914F6CDD1D


class Rng:
    """splitmix64, the kernel's stream: the same seed drops on the same cells."""

    def __init__(self, seed: int) -> None:
        self.state = (seed * MULTIPLIER) & MASK

    def next(self) -> int:
        self.state = (self.state + GAMMA) & MASK
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
        return z ^ (z >> 31)

    def below(self, n: int) -> int:
        return self.next() % n


class Sandpile:
    """An open-boundary abelian sandpile: one integer per cell, relaxed by full scans."""

    def __init__(self, lattice: int, seed: int = 0) -> None:
        if lattice <= 0:
            raise ValueError("lattice must be at least 1")
        self.lattice = lattice
        self.grid = [0] * (lattice * lattice)
        self.rng = Rng(seed)
        self.topplings = 0

    def drop(self, x: int, y: int) -> None:
        if not (0 <= x < self.lattice and 0 <= y < self.lattice):
            raise ValueError(f"({x}, {y}) is outside a {self.lattice}x{self.lattice} lattice")
        index = y * self.lattice + x
        self.grid[index] += 1
        self.topplings += self._relax()

    def drop_random(self, count: int = 1) -> None:
        for _ in range(count):
            x = self.rng.below(self.lattice)
            y = self.rng.below(self.lattice)
            self.drop(x, y)

    def _relax(self) -> int:
        """Topple every unstable site, in whole passes, until none is left."""
        lattice = self.lattice
        grid = self.grid
        topplings = 0
        while True:
            changed = False
            for index, height in enumerate(grid):
                if height < 4:
                    continue
                changed = True
                topples = height // 4
                grid[index] = height - 4 * topples
                topplings += topples
                x = index % lattice
                if x > 0:
                    grid[index - 1] += topples
                if x + 1 < lattice:
                    grid[index + 1] += topples
                if index >= lattice:
                    grid[index - lattice] += topples
                if index + lattice < lattice * lattice:
                    grid[index + lattice] += topples
            if not changed:
                return topplings

    def fill_to(self, target: float, cap: int) -> int:
        """Drop until the mean height reaches ``target``, checking every thousand drops.

        The kernel's own fill, step for step: a differential run on avalanche sizes has to start
        from the same pile, not merely the same seed.
        """
        dropped = 0
        while dropped < cap:
            self.drop_random()
            dropped += 1
            if dropped % 1000 == 0 and self.mean_height() >= target:
                break
        return dropped

    def mean_height(self) -> float:
        return sum(self.grid) / len(self.grid)

    def rows(self) -> list[list[int]]:
        lattice = self.lattice
        return [self.grid[y * lattice : (y + 1) * lattice] for y in range(lattice)]
