"""The figures the entry pages quote are the committed products': read from them, not trusted.

README.md, docs/architecture.md and docs/limitations.md are what a reader meets first. Each number
a product can answer is checked here: the rule count, the map's shape, the undecided share and the
budgets from products/atlas/manifest.json; the sample's unique, repeated and undecided cells from
products/sample/manifest.json; the page count from the HTML the build serves; the full sweep's band
count from sharded.plan_shards. The architecture page's 149 minutes, its 100-130 s per band and its
45 minutes of aggregation are a one-off measurement with no committed record: a sharded run now
writes its bands, cores and wall clock to the manifest's ``run`` block, but the atlas manifest
committed here predates that block, so they stay unchecked and are named as such rather than
silently trusted.
"""

from __future__ import annotations

import json
from pathlib import Path

from computation_atlas import sharded, sweep
from computation_atlas.product import read_product

REPO_ROOT = Path(__file__).resolve().parents[1]
ATLAS = REPO_ROOT / "products" / "atlas" / "manifest.json"
README = REPO_ROOT / "README.md"
ARCHITECTURE = REPO_ROOT / "docs" / "architecture.md"
LIMITATIONS = REPO_ROOT / "docs" / "limitations.md"
SAMPLE = REPO_ROOT / "products" / "sample" / "manifest.json"
SITE = REPO_ROOT / "site"


def manifest() -> dict:
    return json.loads(ATLAS.read_text(encoding="utf-8"))


def prose(path: Path) -> str:
    """The page with its line wrapping collapsed, so a sentence can be found whole."""
    return " ".join(path.read_text(encoding="utf-8").split())


def quoted(text: str, value: str, what: str) -> None:
    assert value in text, f"{what}: the product says {value}, which the page does not quote"


def test_the_readme_status_is_the_atlas_manifest() -> None:
    page = prose(README)
    product = manifest()
    space = product["space"]
    quoted(page, f"{space['unique_rules']:,}", "the README's rule count")
    width, height = space["tile"]
    quoted(page, f"{width}×{height}", "the README's map shape")
    quoted(page, f"{width} × {height}", "the README's caption")

    counts = product["classes"]["counts"]
    assert sum(counts.values()) == width * height, "the class counts do not cover the chart"
    share = counts["undecided"] / (width * height) * 100
    quoted(page, f"{share:.1f}%", "the README's undecided share")

    budgets = product["budgets"]
    quoted(
        page,
        f"{budgets['warm']} warm steps, {budgets['max_steps']} observed steps, "
        f"a {budgets['period_cap']}-step period cap and six seeds per rule",
        "the README's budgets",
    )
    quoted(page, "Data comes from the full sweep", "the README's sweep profile")
    assert product["profile"] == "atlas-full", product["profile"]

    sample = sweep.PROFILES["sample"]
    assert len(product["seeds"]) == 6, product["seeds"]
    assert budgets == sample.budgets(), "the manifest no longer carries the sample's budgets"
    assert tuple(product["seeds"]) == sample.seeds, "the manifest's seeds are not the sample's"
    quoted(page, "the same budgets as the 64x64 sample", "the README's budget comparison")


def test_the_readme_lists_every_page_the_build_ships() -> None:
    page = prose(README)
    entries = sorted(path.name for path in SITE.glob("*.html"))
    assert entries, "site/ must hold the pages the build serves"
    words = {5: "five", 6: "six", 7: "seven", 8: "eight"}
    count = words.get(len(entries), str(len(entries)))
    quoted(page, f"serves {count} pages", "the README's page count")
    for entry in entries:
        if entry == "index.html":
            continue
        quoted(page, entry, f"the README's link to {entry}")


def test_the_limitations_landmark_figures_are_the_sample_product() -> None:
    page = prose(LIMITATIONS)
    sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
    meta, values = read_product(SAMPLE.parent / "metrics.bin")
    channels = {name: index for index, name in enumerate(sample["channels"])}
    activity: list[str] = []
    died: list[str] = []
    for landmark in sample["space"]["landmarks"]:
        cell = sample["space"]["landmark_cells"][landmark["name"]]
        row = values[cell["y"] * meta.width + cell["x"]]
        activity.append(f"{row[channels['activity:mean']]:.2f}")
        died.append(f"{row[channels['damage_died_rate:mean']]:.2f}")
    quoted(page, "/".join(activity), "the limitations page's landmark activities")
    quoted(page, "/".join(died), "the limitations page's damage-death rates")


def test_the_limitations_sample_and_atlas_figures_are_the_manifests() -> None:
    page = prose(LIMITATIONS)
    sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
    atlas = manifest()

    space = sample["space"]
    quoted(
        page,
        f"{space['unique_rules']:,} unique rules",
        "the limitations page's sample rule count",
    )
    quoted(
        page,
        f"{space['duplicate_cells']} cells of the {space['tile'][0]}×{space['tile'][1]} tile",
        "the limitations page's repeated cells",
    )
    cells = space["tile"][0] * space["tile"][1]
    quoted(
        page,
        f"{sample['class_counts']['undecided']:,} of {cells:,} cells",
        "the limitations page's sample undecided count",
    )

    counts = atlas["classes"]["counts"]
    width, height = atlas["space"]["tile"]
    quoted(page, f"{width}×{height} with", "the limitations page's map shape")
    share = counts["undecided"] / (width * height) * 100
    quoted(
        page,
        f"{counts['undecided']:,} of the {width * height:,} rules ({share:.1f}%)",
        "the limitations page's atlas undecided share",
    )

    budgets = atlas["budgets"]
    quoted(
        page,
        f"{budgets['warm']} warm steps, {budgets['max_steps']} observed steps, "
        f"a {budgets['period_cap']}-step period cap and six seeds per rule",
        "the limitations page's atlas budgets",
    )
    assert len(atlas["seeds"]) == 6, atlas["seeds"]


def test_the_architecture_atlas_full_claims_are_the_plan() -> None:
    page = prose(ARCHITECTURE)
    product = manifest()
    rules = product["space"]["unique_rules"]
    assert product["profile"] == "atlas-full", product["profile"]
    quoted(page, f"`atlas-full` ({rules:,} rules, six seeds)", "the architecture page's profile")

    bands = len(sharded.plan_shards(sweep.PROFILES["atlas-full"]))
    quoted(page, f"{bands} bands", "the architecture page's band count")

    sample = sweep.PROFILES["sample"]
    assert product["budgets"] == sample.budgets(), "the map no longer carries the sample's budgets"
    assert tuple(product["seeds"]) == sample.seeds, "the map no longer carries the sample's seeds"
    quoted(page, "Its budgets are the sample's", "the architecture page's budget claim")
