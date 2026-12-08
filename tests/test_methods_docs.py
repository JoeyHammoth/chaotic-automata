"""The M7 numbers in docs/methods.md are the product's: read from it, not trusted.

The methods page is prose, and the numbers in it were transcribed by hand. This reads the committed
product and checks the table row by row and the sentences number by number, so a rebuild that moves
a figure moves the page with it or fails here. It needs no kernel and no rebuild.
"""

from __future__ import annotations

import json
from pathlib import Path

PRODUCT = Path("products/heritage/avalanches.json")
METHODS = Path("docs/methods.md")

#: The threshold rows quoted in the sentence beside the table.
QUOTED_THRESHOLDS = (4, 20)


def section() -> str:
    """M7's text, up to the next section heading."""
    lines = METHODS.read_text(encoding="utf-8").splitlines()
    start = next(index for index, line in enumerate(lines) if line.startswith("## M7"))
    end = next(
        (index for index in range(start + 1, len(lines)) if lines[index].startswith("## ")),
        len(lines),
    )
    return "\n".join(lines[start:end])


def document() -> dict:
    return json.loads(PRODUCT.read_text(encoding="utf-8"))


def test_the_m7_table_is_the_products_numbers() -> None:
    entries = document()["lattices"]
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in section().splitlines()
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
    text = section()
    product = document()
    collapse = product["collapse"]
    cutoff = collapse["cutoff"]
    likelihood = cutoff["likelihood"]
    quoted: dict[str, str] = {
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
        quoted[f"the {percentile}th percentile's growth"] = f"L^{row['exponent']:.2f}"
    for entry in product["lattices"]:
        lattice = entry["lattice"]
        quoted[f"the {lattice}² least-squares slope"] = f"{entry['least_squares']['slope']:.3f}"
        quoted[f"the {lattice}² KS without a cutoff"] = f"{entry['fit']['distance']:.3f}"
    for fitted in likelihood["fits"]:
        lattice = fitted["lattice"]
        quoted[f"the {lattice}² cutoff scale"] = f"{fitted['scale']:,.0f}"
        quoted[f"the {lattice}² cutoff KS"] = f"{fitted['distance']:.3f}"
    for threshold in QUOTED_THRESHOLDS:
        alphas = [
            next(row["alpha"] for row in entry["thresholds"] if row["xmin"] == threshold)
            for entry in product["lattices"]
        ]
        quoted[f"the exponents at xmin = {threshold}"] = (
            f"{alphas[0]:.3f}, {alphas[1]:.3f} and {alphas[2]:.3f}"
        )
    for what, number in quoted.items():
        assert number in text, f"the product's {what} is {number}, which M7 does not quote"
