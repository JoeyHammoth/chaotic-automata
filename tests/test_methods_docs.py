"""The numbers in docs/methods.md are the products': read from them, not trusted.

The methods page is prose, and its numbers were transcribed by hand. Each test reads a committed
product and checks the section against it, so a rebuild that moves a figure moves the page with it
or fails here. A section is checked where its product carries the number: M7 row by row from the
heritage document, M1 from the atlas manifest and the tile pyramid on disk, M2 from the inspector
panel. No kernel and no rebuild is needed.
"""

from __future__ import annotations

import json
from pathlib import Path

PRODUCT = Path("products/heritage/avalanches.json")
METHODS = Path("docs/methods.md")
ATLAS = Path("products/atlas/manifest.json")
TILES = Path("products/atlas/tiles")
PANEL = Path("products/inspector/panel.json")

#: The threshold rows quoted in the sentence beside the M7 table.
QUOTED_THRESHOLDS = (4, 20)

#: The small counts the page spells out rather than writing as digits.
NUMBER_WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight"}


def section(heading: str) -> str:
    """One module's text, up to the next module heading."""
    lines = METHODS.read_text(encoding="utf-8").splitlines()
    start = next(index for index, line in enumerate(lines) if line.startswith(heading))
    end = next(
        (index for index in range(start + 1, len(lines)) if lines[index].startswith("## ")),
        len(lines),
    )
    return "\n".join(lines[start:end])


def prose(heading: str) -> str:
    """A section with its line wrapping collapsed, so a sentence can be found whole."""
    return " ".join(section(heading).split())


def product(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def quoted(text: str, value: str, what: str) -> None:
    """The section quotes the product's number, and names it when it does not."""
    assert value in text, f"{what}: the product says {value}, which the page does not quote"


def test_the_m7_table_is_the_products_numbers() -> None:
    entries = product(PRODUCT)["lattices"]
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in section("## M7").splitlines()
        if line.startswith("| ") and "²" in line
    ]
    assert len(rows) == len(entries), (
        f"M7's table has {len(rows)} lattice rows for {len(entries)} lattices"
    )
    for entry, row in zip(entries, rows, strict=True):
        lattice = entry["lattice"]
        assert row[0] == f"{lattice}²", f"M7's table rows are out of order at {lattice}²"
        expected = [
            f"{entry['avalanches']:,}",
            f"{entry['mean_size']:,.1f}",
            f"{entry['max_size']:,}",
            f"{entry['fit']['alpha']:.3f}",
            f"{round(entry['fit']['fraction'] * 100)}%",
            f"{entry['fit']['distance']:.3f}",
            f"{entry['fit']['p']:.2f}",
            f"{entry['interval']['low']:.3f}-{entry['interval']['high']:.3f}",
        ]
        assert row[1:] == expected, f"M7's {lattice}² row has drifted from the product"


def test_the_m7_sentences_quote_the_product() -> None:
    text = section("## M7")
    product_ = product(PRODUCT)
    collapse = product_["collapse"]
    cutoff = collapse["cutoff"]
    likelihood = cutoff["likelihood"]
    quoted_numbers: dict[str, str] = {
        "mean exponent": f"{collapse['exponent']:.3f}",
        "collapse residual": f"{collapse['residual']:.2f}",
        "lowest scan scatter": f"{min(value for _, value in cutoff['scan']):.2f}",
        "highest scan scatter": f"{max(value for _, value in cutoff['scan']):.2f}",
        "likelihood dimension": f"L^{likelihood['dimension']:.2f}",
        "the cutoff dimension's interval": (
            f"L^{likelihood['dimension']:.2f} "
            f"({likelihood['interval']['low']:.2f}-{likelihood['interval']['high']:.2f}"
        ),
        "the cutoff interval's resamples": f"{likelihood['resamples']} resamples",
    }
    for row in cutoff["quantiles"]:
        percentile = round(row["quantile"] * 100)
        quoted_numbers[f"the {percentile}th percentile's growth"] = f"L^{row['exponent']:.2f}"
    for entry in product_["lattices"]:
        lattice = entry["lattice"]
        quoted_numbers[f"the {lattice}² least-squares slope"] = (
            f"{entry['least_squares']['slope']:.3f}"
        )
        quoted_numbers[f"the {lattice}² KS without a cutoff"] = f"{entry['fit']['distance']:.3f}"
    for fitted in likelihood["fits"]:
        lattice = fitted["lattice"]
        quoted_numbers[f"the {lattice}² cutoff scale"] = f"{fitted['scale']:,.0f}"
        quoted_numbers[f"the {lattice}² cutoff KS"] = f"{fitted['distance']:.3f}"
    for threshold in QUOTED_THRESHOLDS:
        alphas = [
            next(row["alpha"] for row in entry["thresholds"] if row["xmin"] == threshold)
            for entry in product_["lattices"]
        ]
        quoted_numbers[f"the exponents at xmin = {threshold}"] = (
            f"{alphas[0]:.3f}, {alphas[1]:.3f} and {alphas[2]:.3f}"
        )
    for what, number in quoted_numbers.items():
        assert number in text, f"the product's {what} is {number}, which M7 does not quote"


def test_the_m1_atlas_numbers_are_the_manifests() -> None:
    text = prose("## M1")
    manifest = product(ATLAS)
    space = manifest["space"]
    quoted(text, f"{space['unique_rules']:,}", "M1's rule count")
    width, height = space["tile"]
    quoted(text, f"{width}×{height}", "M1's chart shape")

    metrics = [layer["metric"] for layer in manifest["layers"]]
    assert metrics == ["activity", "spatial_entropy", "compression", "damage_rate"], metrics
    for metric in ("activity", "spatial entropy", "compression", "damage rate"):
        quoted(text, metric, "M1's list of metric layers")
    channels = manifest["classes"]["channels"]
    assert channels == ["class", "undecided", "disagreement"], channels
    quoted(text, "u8 `classes.bin`", "M1's class layer")

    # The page's 2.8 MB is every layer the page would have fetched: the four metrics and the class
    # channels, in mebibytes as a browser reports them.
    layers = sum(layer["bytes"] for layer in manifest["layers"]) + manifest["classes"]["bytes"]
    quoted(text, f"{layers / 1024**2:.1f} MB", "M1's layer footprint")

    tiles = manifest["tiles"]
    levels = NUMBER_WORDS.get(tiles["levels"], str(tiles["levels"]))
    quoted(text, f"{levels} levels of {tiles['size']} px tiles", "M1's tile geometry")
    colourings = len(tiles["colourings"])
    quoted(
        text,
        f"{NUMBER_WORDS.get(colourings, str(colourings))} colourings",
        "M1's colouring count",
    )
    on_disk = len(list(TILES.glob("*/*/*.png")))
    assert on_disk == tiles["count"], (
        f"the manifest counts {tiles['count']} tiles and the pyramid holds {on_disk}"
    )


def test_the_m2_panel_numbers_are_the_products() -> None:
    text = prose("## M2")
    panel = product(PANEL)
    rules = {entry["rule"]: entry for entry in panel["rules"]}
    assert sorted(rules) == [18, 30, 36], sorted(rules)
    quoted(text, "`python -m computation_atlas.panel`", "M2's generator")
    quoted(
        text,
        f"{panel['width']} x {panel['steps']} with the seed inside the document",
        "M2's panel window",
    )
    assert panel["seed"], "the panel must carry its seed"

    kinks = rules[18]["kinks"]
    quoted(
        text,
        f"{kinks['real_mean']:.2f} events per window against {kinks['null_mean']:.2f}",
        "M2's wall-event means",
    )
    assert len(kinks["real"]) == len(kinks["null"]) == kinks["seeds"] == 20, kinks
    quoted(text, "its twenty real counts, its twenty null counts", "M2's null counts")
    quoted(text, f"alpha = {kinks['alpha']:.2f}", "M2's false-positive rate")
    reaching = sum(1 for value in kinks["null"] if value >= kinks["real_mean"])
    assert reaching == 0, f"{reaching} null counts reach rule 18's real mean"
    quoted(text, "no null of twenty reaching the real mean", "M2's null result")
    quoted(
        text,
        f"({min(kinks['real'])} to {max(kinks['real'])} against "
        f"{min(kinks['null'])} to {max(kinks['null'])})",
        "M2's per-seed ranges",
    )

    walls = rules[36]["kinks"]
    assert walls["real_mean"] == 0.0 and not any(walls["null"]), walls
    assert walls["passes"] is False, "a rule with no events must not pass"
    quoted(text, "zero events and every null matching", "M2's rule 36 sentence")

    assert rules[30]["fields"]["filtered"] is None, "rule 30 ships no filtered field"
    quoted(
        text,
        "rule 30 shows an empty pane and no particle list rather than an invented one",
        "M2's rule 30 sentence",
    )
