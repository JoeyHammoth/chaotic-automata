"""M7's seeded avalanche runs: the kernel's toppling counts, fitted by the toolkit.

The lab measured avalanche sizes by counting the cells a drop toppled; the kernel reports the same
walk as a whole number of topplings per drop, so the sizes here are the kernel's own deltas and
not a second simulation. Runs are recorded with their seeds, the drop counts and the commit, and
the fits come from :mod:`computation_atlas.avalanches` rather than from page code.

The threshold is stated rather than scanned. On this pile the automatic scan walks up to
``xmin = 1634`` and a 6% tail at 64², which the toolkit's quarter-of-the-data floor refuses --- the
right refusal, because a far tail cannot reject anything. The fits below are therefore at
``xmin = 10``, and every one of them is rejected by its own p-value: an abelian sandpile on a finite
grid has a cutoff, and this module reports that rather than a clean exponent. What the page compares
is the two ways of fitting the *same* counts, not a claim that either is the distribution.

``git rev-parse --short HEAD`` travels in the document, as every other product's manifest does.
"""

from __future__ import annotations

import json
import subprocess
from collections import Counter
from math import exp, log, log10, sqrt
from pathlib import Path

from . import avalanches as toolkit

PRODUCT_VERSION = 1
GENERATOR = "python -m computation_atlas.heritage"

#: The three lattice sizes the finite-size collapse needs.
LATTICES = (64, 128, 256)

#: Two recorded seeds per size; the product pools them, and every run keeps its own.
SEEDS = (11, 23)

#: Drops timed in the steady state, per run.
WINDOW = 20_000

#: The fill stops here, as the kernel's own timing mode does.
FILL_HEIGHT = 2.05

#: The fitted threshold. Stated, not scanned: see the module docstring.
XMIN = 10

#: The thresholds the page compares: a rejection at one says nothing about another.
THRESHOLDS = (4, 10, 20)

#: The collapse's exponents are arguments, not estimates; the dimension is the lattice's.
DIMENSION = 2.0

#: The fit's bootstrap sizes. The p-value refits the tail every draw, which is the expensive half.
RESAMPLES = 40
INTERVAL_RESAMPLES = 60

#: Resamples behind the cutoff dimension's interval. Each one refits both cutoff parameters.
SCALE_RESAMPLES = 40


def find_binary(explicit: str | Path | None = None) -> Path:
    """The kernel, built. ``CA_SANDPILE_BIN`` wins so CI can point at its own build."""
    if explicit is not None:
        path = Path(explicit)
        if not path.exists():
            raise FileNotFoundError(f"{path} does not exist")
        return path
    root = Path(__file__).resolve().parents[2]
    for profile in ("release", "debug"):
        for name in ("ca-sandpile.exe", "ca-sandpile"):
            candidate = root / "target" / profile / name
            if candidate.exists():
                return candidate
    raise FileNotFoundError("cargo build -p ca-sandpile --release")


def sample(
    binary: Path,
    lattice: int,
    seed: int,
    *,
    drops: int = WINDOW,
    height: float = FILL_HEIGHT,
) -> dict:
    """One seeded run's per-drop toppling counts, as the kernel reports them."""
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
            "--height",
            str(height),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def _points(bins: tuple[toolkit.Bin, ...]) -> list[list[float]]:
    """``(log10 size, log10 counts per decade)`` at each bin's geometric centre."""
    return [
        [log10(sqrt(item.low * item.high)), log10(item.density)]
        for item in bins
        if item.count > 0
    ]


def _model(alpha: float, xmin: int, bins: tuple[toolkit.Bin, ...]) -> list[list[float]]:
    """The fitted power law's counts per decade at the same centres, for the page to draw.

    Computed here rather than in the browser so the drawn model and the reported exponent cannot
    disagree; a rebuild of this module is what moves either.
    """
    total = toolkit.zeta(alpha, xmin)
    points = []
    for item in bins:
        centre = sqrt(item.low * item.high)
        if centre < xmin or item.count == 0:
            continue
        # counts per decade: p(centre) * ln(10) * centre
        density = centre**-alpha / total * log(10.0) * centre
        points.append([log10(centre), log10(density)])
    return points


def _cutoff_model(
    alpha: float, scale: float, xmin: int, bins: tuple[toolkit.Bin, ...]
) -> list[list[float]]:
    """The fitted cutoff law's counts per decade at the same centres, for the page to draw.

    The normaliser is the :func:`computation_atlas.avalanches.weighted` the fit maximised, so the
    drawn curve cannot disagree with the reported scale and distance. It is drawn over the bins
    the counts have and stops with them: past a few cutoff scales the curve leaves the histogram
    rather than inventing a tail nothing was observed in.
    """
    total = toolkit.weighted(alpha, scale, xmin)
    points = []
    for item in bins:
        centre = sqrt(item.low * item.high)
        if centre < xmin or item.count == 0:
            continue
        # counts per decade: p(centre) * ln(10) * centre
        density = centre**-alpha * exp(-centre / scale) / total * log(10.0) * centre
        points.append([log10(centre), log10(density)])
    return points


def _line(sizes: list[int], slope: float) -> list[list[float]]:
    """The least-squares line's two endpoints, through the means of the log sizes and counts."""
    counts = Counter(sizes)
    xs = [log10(value) for value in counts]
    ys = [log10(count) for count in counts.values()]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    low, high = min(xs), max(xs)
    return [
        [low, mean_y + slope * (low - mean_x)],
        [high, mean_y + slope * (high - mean_x)],
    ]


def _commit() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return result.stdout.strip() or "unknown"


def build(
    *,
    binary: str | Path | None = None,
    sampler=sample,
    lattices: tuple[int, ...] = LATTICES,
    seeds: tuple[int, ...] = SEEDS,
    window: int = WINDOW,
    cutoff_resamples: int = SCALE_RESAMPLES,
    commit: str | None = None,
) -> dict:
    """Run every (size, seed), pool each size's avalanches, and fit both ways."""
    kernel = None if sampler is not sample else find_binary(binary)
    entries = []
    pooled: dict[int, list[int]] = {}
    for lattice in lattices:
        sizes: list[int] = []
        runs = []
        for seed in seeds:
            data = sampler(kernel, lattice, seed, drops=window)
            avalanches = [size for size in data["sizes"] if size > 0]
            runs.append(
                {
                    "seed": seed,
                    "fill_drops": data["fill_drops"],
                    "mean_height": data["mean_height"],
                    "drops": data["drops"],
                    "avalanches": len(avalanches),
                }
            )
            sizes.extend(avalanches)
        if len(sizes) < toolkit.MIN_TAIL:
            raise ValueError(f"lattice {lattice} produced only {len(sizes)} avalanches")
        comparison = toolkit.compare(
            sizes,
            xmin=XMIN,
            resamples=RESAMPLES,
            interval_resamples=INTERVAL_RESAMPLES,
            seed=seeds[0],
        )
        thresholds = []
        for threshold in THRESHOLDS:
            # The stated threshold is fitted above; the others are fitted for the comparison.
            chosen = comparison if threshold == XMIN else toolkit.compare(
                sizes,
                xmin=threshold,
                resamples=RESAMPLES,
                interval_resamples=INTERVAL_RESAMPLES,
                seed=seeds[0],
            )
            thresholds.append(
                {
                    "xmin": threshold,
                    "alpha": chosen.mle.alpha,
                    "interval": {
                        "mean": chosen.interval.mean,
                        "low": chosen.interval.low,
                        "high": chosen.interval.high,
                    },
                    "tail": chosen.mle.tail,
                    "fraction": chosen.mle.fraction,
                    "distance": chosen.mle.distance,
                    "p": chosen.mle.p,
                }
            )
        pooled[lattice] = sizes
        # Fitted here as well as in `cutoff_scaling`, so a single-lattice build still has a curve
        # to draw; the fits are deterministic and the same tails give the same parameters.
        law = toolkit.cutoff_fit(sizes, xmin=XMIN)
        entries.append(
            {
                "lattice": lattice,
                "runs": runs,
                "avalanches": len(sizes),
                "mean_size": sum(sizes) / len(sizes),
                "max_size": max(sizes),
                "fit": {
                    "alpha": comparison.mle.alpha,
                    "xmin": comparison.mle.xmin,
                    "tail": comparison.mle.tail,
                    "fraction": comparison.mle.fraction,
                    "distance": comparison.mle.distance,
                    "p": comparison.mle.p,
                    "resamples": comparison.mle.resamples,
                },
                "interval": {
                    "mean": comparison.interval.mean,
                    "low": comparison.interval.low,
                    "high": comparison.interval.high,
                },
                "least_squares": {
                    "slope": comparison.slope,
                    "line": _line(sizes, comparison.slope),
                },
                "points": _points(comparison.bins),
                "model": _model(comparison.mle.alpha, comparison.mle.xmin, comparison.bins),
                "cutoff_model": _cutoff_model(law.alpha, law.scale, XMIN, comparison.bins),
                "thresholds": thresholds,
            }
        )

    exponent = sum(entry["fit"]["alpha"] for entry in entries) / len(entries)
    collapsed = toolkit.collapse(pooled, dimension=DIMENSION, exponent=exponent)
    # A cutoff dimension needs at least two lattices to be a scan rather than a single point.
    cutoff = toolkit.cutoff_scan(pooled, exponent=exponent) if len(pooled) > 1 else None
    scaling = (
        toolkit.cutoff_scaling(
            pooled, xmin=XMIN, resamples=cutoff_resamples, seed=seeds[0]
        )
        if len(pooled) > 1
        else None
    )
    quantiles = toolkit.quantile_scaling(pooled) if len(pooled) > 1 else ()
    return {
        "version": PRODUCT_VERSION,
        "generator": GENERATOR,
        "commit": commit if commit is not None else _commit(),
        "seeds": list(seeds),
        "window": window,
        "fill_height": FILL_HEIGHT,
        "xmin": XMIN,
        "dimension": DIMENSION,
        "lattices": entries,
        "collapse": {
            "dimension": collapsed.dimension,
            "exponent": collapsed.exponent,
            "residual": collapsed.residual,
            "curves": [
                {"lattice": curve.size, "points": [list(point) for point in curve.points]}
                for curve in collapsed.curves
            ],
            "cutoff": None
            if cutoff is None
            else {
                "dimension": cutoff.dimension,
                "residual": cutoff.residual,
                "scan": [[dimension, value] for dimension, value in cutoff.scan],
                "curves": [
                    {"lattice": curve.size, "points": [list(point) for point in curve.points]}
                    for curve in cutoff.curves
                ],
                "likelihood": None
                if scaling is None
                else {
                    "dimension": scaling.dimension,
                    "xmin": scaling.xmin,
                    "resamples": scaling.resamples,
                    "interval": {
                        "mean": scaling.interval.mean,
                        "low": scaling.interval.low,
                        "high": scaling.interval.high,
                    },
                    "fits": [
                        {
                            "lattice": size,
                            "alpha": fitted.alpha,
                            "scale": fitted.scale,
                            "tail": fitted.tail,
                            "distance": fitted.distance,
                        }
                        for size, fitted in scaling.fits
                    ],
                },
                "quantiles": [
                    {
                        "quantile": row.quantile,
                        "exponent": row.exponent,
                        "values": [[size, value] for size, value in row.values],
                    }
                    for row in quantiles
                ],
            },
        },
    }


def render(document: dict) -> str:
    """The product's bytes: sorted keys and one-space indent, as the other documents are."""
    return json.dumps(document, sort_keys=True, indent=1) + "\n"


def write_product(path: str | Path = "products/heritage/avalanches.json") -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(build()), encoding="utf-8")
    return target


if __name__ == "__main__":
    written = write_product()
    print(f"wrote {written}")
