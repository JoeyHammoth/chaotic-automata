"""The numbers in docs/methods.md are the products': read from them, not trusted.

The methods page is prose, and its numbers were transcribed by hand. Each test reads a committed
product and checks the section against it, so a rebuild that moves a figure moves the page with it
or fails here. A section is checked where its product carries the number: M7 row by row from the
heritage document, M1 from the atlas manifest and the tile pyramid on disk, M2 from the inspector
panel, M4 from the stress panel and the noise overlay, M5b from the verifier manifest and the
committed ladder. No kernel and no rebuild is needed.

M3 is checked against docs/performance.md rather than a product: its HashLife figures are that
page's tables, and the test parses them. The edge-to-edge array's 2,307,268 nodes and 274 MB,
which M3 measures only in its own section, are pinned through the built module by
site/src/hashlife/tests/array-cost.test.ts; the 279 MB that preceded the packing is not checked,
because no build reproduces it. The Golly fixtures are pinned by the Rust tests that read them.
M7's per-drop costs are ADR 0006's kernel table and M1's budget table is the sweep's profiles, so
neither page can drift from the code it describes. M5a is not checked because it is a design
section with no implementation.
"""

from __future__ import annotations

import json
import re
from fractions import Fraction
from pathlib import Path

from computation_atlas import sweep

PRODUCT = Path("products/heritage/avalanches.json")
METHODS = Path("docs/methods.md")
ATLAS = Path("products/atlas/manifest.json")
TILES = Path("products/atlas/tiles")
PANEL = Path("products/inspector/panel.json")
STRESS = Path("products/stress/panel.json")
NOISE = Path("products/noise/manifest.json")
VERIFIER = Path("products/verifier/manifest.json")
LADDER = Path("products/verifier/cryptid-ladder.json")
PERFORMANCE = Path("docs/performance.md")
BENCH_RECORD = Path("crates/ca-core/tests/golden/hashlife_bench.txt")
E2E_ATLAS = Path("site/e2e/atlas.spec.ts")
E2E_HASHLIFE = Path("site/e2e/hashlife.spec.ts")
A11Y_GATE = Path("site/scripts/check-a11y.mjs")
ADR_SANDPILE = Path("docs/adr/0006-sandpile-engine.md")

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


def page_between(page: str, start: str, end: str) -> str:
    """One block of a page, from a marker up to the next marker after it."""
    begin = page.index(start)
    return page[begin : page.index(end, begin)]


def markdown_rows(block: str) -> dict[str, list[str]]:
    """A Markdown table's rows, keyed by their first cell; headers stay as rows."""
    rows: dict[str, list[str]] = {}
    for line in block.splitlines():
        if not line.startswith("| "):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        rows[cells[0]] = cells
    return rows


def quoted(text: str, value: str, what: str) -> None:
    """The section quotes the product's number, and names it when it does not."""
    assert value in text, f"{what}: the product says {value}, which the page does not quote"


def spelled(values: list[str]) -> str:
    """``a, b and c``: the page's list style, so a built list matches the sentence."""
    return f"{', '.join(values[:-1])} and {values[-1]}" if len(values) > 1 else values[0]


def small(value: float) -> str:
    """``1.6e-5``: one significant figure, as the page writes a tail probability."""
    return f"{value:.1e}".replace("e-0", "e-").replace("e+0", "e+")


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
    text = prose("## M7")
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
            f"({likelihood['interval']['low']:.2f}-{likelihood['interval']['high']:.2f})`, "
            f"a band {likelihood['interval']['high'] - likelihood['interval']['low']:.2f} wide"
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


def test_the_m7_drop_costs_are_the_adrs_table() -> None:
    """M7 quotes ADR 0006's kernel probe, so the page and the ADR must still agree.

    The per-drop cost is the ADR's own measurement, not a product's, so the committed table is the
    only record of it. The protocol is checked beside the numbers: a change to the window, the
    repeat count or the seed makes the page's parenthetical a stale description of the figures.
    """
    text = prose("## M7")
    page = ADR_SANDPILE.read_text(encoding="utf-8")
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in page.splitlines()
        if re.match(r"^\| (?:64|128|256)² \|", line)
    ]
    sizes = [row[0] for row in rows]
    assert sizes == ["64²", "128²", "256²"], f"ADR 0006's kernel table is {sizes}"
    costs = [row[1].split()[0] for row in rows]
    quoted(text, f"{' / '.join(costs)} µs per drop at {'/'.join(sizes)}", "M7's per-drop costs")
    for protocol in ("five repeats", "2,000-drop window", "seed 13"):
        assert protocol in page, f"ADR 0006 no longer records {protocol}"
    quoted(text, "five repeats of a 2,000-drop window, seed 13", "M7's cost protocol")
    quoted(text, "[the ADR](adr/0006-sandpile-engine.md)", "M7's link to the table")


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


def test_the_m1_budget_table_is_the_sweep_profiles() -> None:
    """The table the page says holds the budgets is the profiles the code runs.

    ``atlas-full`` is deliberately absent: it is the sample's budgets over the whole chart, which
    ``tests/test_sweep.py`` pins, so one row covers that budget set rather than two rows with
    identical numbers.
    """
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in section("## M1").splitlines()
        if line.startswith("| `")
    ]
    names = [row[0].strip("`") for row in rows]
    assert names == ["golden", "sample", "atlas"], f"M1's budget table lists {names}"
    assert set(names) == set(sweep.PROFILES) - {"atlas-full"}, (
        "a sweep profile is missing from M1's budget table"
    )
    windows = {"landmarks": "four windows", "chart": "whole chart"}
    for cells, name in zip(rows, names, strict=True):
        profile = sweep.PROFILES[name]
        expected = [
            f"{profile.quadrant}×{profile.quadrant}, {windows[profile.layout]}",
            str(profile.warm),
            str(profile.max_steps),
            str(profile.period_cap),
            ", ".join(str(seed) for seed in profile.seeds),
        ]
        assert cells[1:] == expected, f"M1's {name} row has drifted from its profile"


def test_the_m2_panel_numbers_are_the_products() -> None:
    text = prose("## M2")
    panel = product(PANEL)
    rules = {entry["rule"]: entry for entry in panel["rules"]}
    assert sorted(rules) == [18, 30, 36, 110], sorted(rules)
    assert (rules[110]["width"], rules[110]["steps"]) == (210, 480)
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


def test_the_m4_lifetime_table_is_the_products_medians() -> None:
    panel = product(STRESS)
    toom = panel["toom"]
    rows = [
        line
        for line in section("## M4").splitlines()
        if line.startswith("| ") and "/" in line.split("|")[1]
    ]
    nec = {(row["noise"], row["lattice"]): row for row in toom["nec"]}
    symmetric = {(row["noise"], row["lattice"]): row for row in toom["symmetric"]}
    noises = sorted({noise for noise, _ in nec})
    assert len(rows) == len(noises), (
        f"M4's lifetime table has {len(rows)} noise rows for {len(noises)} measured"
    )
    for noise, line in zip(noises, rows, strict=True):
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        label = cells[0].split("=")[0].strip()
        assert Fraction(label) == Fraction(noise), f"M4's row for {noise} is labelled {label}"
        expected = []
        for table in (nec, symmetric):
            for lattice in toom["lattices"]:
                entry = table[(noise, lattice)]
                mark = ">=" if entry["lower_bound"] else ""
                expected.append(f"{mark}{entry['median']}")
        assert cells[1:] == expected, f"M4's lifetime row at {noise} has drifted from the product"


def test_the_m4_sentences_quote_the_product() -> None:
    text = prose("## M4")
    panel = product(STRESS)
    toom = panel["toom"]
    quoted(text, f"cap {toom['cap']:,}", "M4's cap")
    quoted(text, f"seeds {spelled([str(seed) for seed in toom['seeds']])}", "M4's Toom seeds")

    decay = panel["dk"]["decay"]
    numerator, denominator = decay["bond_pc_grid"]
    quoted(
        text,
        f"p = {numerator}/{denominator} = {decay['bond_pc_used']:.7f}",
        "M4's bond threshold",
    )
    for row in decay["fits"]:
        low, high = row["interval"]
        quoted(
            text,
            f"| {row['lattice']} | {row['delta']:.3f} | {low:.3f} - {high:.3f} | "
            f"{row['verdict']['state']} |",
            f"M4's decay row at L = {row['lattice']}",
        )
    first, second = decay["lattices"]
    quoted(
        text,
        f"{len(decay['seeds'])} seeds per lattice, `L = {first}` and {second}",
        "M4's decay ensemble",
    )

    tower = panel["tower"]
    quoted(
        text,
        f"leaf error rates {spelled([str(rate) for rate in tower['rates']])}, "
        f"{tower['trials']} trials, seed {tower['seed']}",
        "M4's tower ensemble",
    )
    curve = next(row for row in tower["curves"] if row["eps"] == 0.1)
    quoted(
        text,
        f"{curve['analytic'][0]:.4f} against {curve['measured'][0]:.4f} at level 1, "
        f"{small(curve['analytic'][2])} against {small(curve['measured'][2])} at level 3",
        "M4's tower against its recursion",
    )

    noise = product(NOISE)
    quoted(
        text,
        f"{noise['grid']} x {noise['grid']} samples over the {noise['chart']} x "
        f"{noise['chart']} chart",
        "M4's overlay resolution",
    )
    quoted(
        text,
        f"{noise['lattice']} x {noise['lattice']} torus for {noise['steps']} steps",
        "M4's overlay lattice",
    )
    quoted(text, f"seed {noise['soup_seed']}", "M4's overlay soup seed")
    quoted(text, f"seed {noise['noise_seed']}", "M4's overlay noise seed")
    quoted(text, f"1/{noise['slider_unit']}", "M4's slider unit")
    anchors = {anchor["eps"]: anchor for anchor in noise["anchors"]}
    collapsed = (
        f"At ε = 0 that is {round(anchors[0.0]['collapsed_fraction'] * 100)}% of rules, at "
        f"{Fraction(0.125)} it is {round(anchors[0.125]['collapsed_fraction'] * 100)}%"
    )
    quoted(text, collapsed, "M4's collapsed share")


def test_the_m3_benchmarks_are_the_performance_pages() -> None:
    """M3's HashLife figures are the ones on the performance page, read from its tables.

    M3 has no product: its numbers come from a benchmark run and a Golly capture, so the only
    committed record is docs/performance.md. The checks parse that page's two HashLife tables
    rather than search its prose, and compare the figures M3 repeats. The edge-to-edge array's
    2,307,268 nodes and 274 MB, measured only in M3's own section, are pinned through the built
    module by the site's array-cost test; the 279 MB it replaced is not checked, because no build
    reproduces it. The Golly fixtures are pinned by the Rust tests. The load table's wall times are
    one machine's medians, so they are held to the page's own prose -- the reader is the slower
    row, by about the fifth it claims -- rather than to a re-run; the site suite bounds the same
    ratio on the built module, where it can be measured.
    """
    text = prose("## M3")
    page = PERFORMANCE.read_text(encoding="utf-8")
    table = {
        row[0]: row
        for row in (
            [cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in page.splitlines()
            if line.startswith("| ")
        )
    }

    glider = table["Glider, 3×3"]
    generations = int(glider[1].replace(",", ""))
    assert generations == 2**20, f"the benchmark covers {generations} generations"
    quoted(text, "`2^20` generations", "M3's glider ensemble")
    milliseconds = float(glider[2].split()[0])
    assert 0.5 <= milliseconds <= 1.5, f"the glider takes {milliseconds} ms"
    quoted(text, "about a millisecond", "M3's glider time")

    soups = sorted(
        int(name.split()[1].split("×")[0]) for name in table if name.startswith("Soup ")
    )
    assert soups == [64, 128, 256], soups
    quoted(text, "chaotic soups at 64, 128 and 256 cells", "M3's soup sizes")

    assert table["Macrocell"][3] == table["Grid"][3] == "987,560", table["Macrocell"]
    quoted(text, "987,560 of them", "M3's spaced array")
    assert "node cap of 4,194,304" in page, "the performance page must state the cap it measured"
    quoted(text, "4,194,304", "M3's node cap")

    assert "6154×6154" in page and "258,764 live cells" in page, "the fixture's geometry"
    quoted(text, "6154×6154 with 258,764 cells", "M3's array")
    size = re.search(r"\(([\d,]+) bytes\)", page)
    assert size, "the performance page must state the fixture's size"
    fixtures = int(size.group(1).replace(",", ""))
    quoted(text, f"{fixtures / 1e6:.1f} MB as an M2 file", "M3's macrocell size")
    quoted(text, f"{6154**2 / 1e6:.0f} MB as a byte grid", "M3's grid size")

    wall = {
        name: float(table[name][2].split()[0].replace(",", ""))
        for name in ("Macrocell", "Grid")
    }
    assert wall["Macrocell"] > wall["Grid"], wall
    overhead = wall["Macrocell"] / wall["Grid"] - 1
    assert 0.1 <= overhead <= 0.3, f"the reader is {overhead:.0%} slower than the grid loader"
    assert "by about a fifth" in page, "the reader-cost sentence moved"
    assert table["Macrocell"][1] == "1,699 KB of M2 text", table["Macrocell"]
    assert table["Grid"][1] == "36 MB of cells", table["Grid"]
    assert fixtures // 1024 == 1699, f"{fixtures} bytes is {fixtures / 1024:.1f} KB"
    assert 6154**2 // 1024**2 == 36, f"{6154**2} bytes is {6154**2 / 1024**2:.1f} MB"

    memory = re.search(r"\*\*(\d+) MB\*\* for the macrocell path against \*\*(\d+) MB\*\*", page)
    assert memory, "the performance page must state both module-memory figures"
    macrocell, grid = memory.groups()
    quoted(text, f"{macrocell} MB of module memory", "M3's macrocell memory")
    quoted(text, f"the {grid} MB", "M3's grid memory")
    assert "12th Gen Intel Core i7-12650H" in page, "the machine the table was taken on"
    quoted(text, "the machine it was taken on, are in `docs/performance.md`", "M3's link")
    quoted(text, "measured in `docs/performance.md`", "M3's reader-cost link")


def test_the_performance_budget_table_is_the_ci_gates() -> None:
    """Every budget the page records is a bound the committed suite asserts.

    The suite runs a local server on a shared runner, so it cannot reproduce the deployed numbers:
    it gates the ones it can -- a first paint, a transfer, a frame interval and the accessibility
    score -- and the page states where its bound is deliberately looser than the budget (34 ms,
    two frames, against 16.7). The readiness row is not a budget, and no test turns it into one.
    """
    page = PERFORMANCE.read_text(encoding="utf-8")
    rows = markdown_rows(page_between(page, "| Budget (design doc", "\n\n"))
    spec = E2E_ATLAS.read_text(encoding="utf-8")
    gate = A11Y_GATE.read_text(encoding="utf-8")

    assert rows["Largest contentful paint"][1] == "≤ 2.5 s"
    assert "toBeLessThan(2500)" in spec, "the e2e suite no longer gates the LCP budget"
    assert rows["First-load transfer, compressed"][1] == "≤ 2 MB"
    assert "toBeLessThan(2 * 1024 * 1024)" in spec, "the e2e suite no longer gates the transfer"
    assert rows["Pan frame time, 95th percentile"][1] == "≤ 16.7 ms"
    assert "toBeLessThan(34)" in spec, "the e2e suite no longer gates the frame budget"
    prose = " ".join(page.split())
    assert "34 ms" in prose and "two frames at 60 Hz" in prose, (
        "the page must name the looser frame gate the suite asserts"
    )
    assert rows["Lighthouse accessibility"][1] == "≥ 95"
    assert "const THRESHOLD = 0.95" in gate, "the a11y job no longer gates the 95 score"
    assert rows["Map painted, no tiles pending"][1] == "not budgeted"


def test_the_in_browser_loads_are_their_runs_and_the_e2e_journeys() -> None:
    """The browser table's medians are the medians of the runs printed beside them.

    These seconds belong to one machine, so no assertion can re-derive them. What a test can check
    is that each median is the middle of its own three runs, that the sharing claim is the numbers'
    (a fifth off 1.87 s to 1.48 s), and that `hashlife.spec.ts` walks the same three journeys with a
    timeout wide enough for the recorded second and a half.
    """
    page = PERFORMANCE.read_text(encoding="utf-8")
    rows = markdown_rows(page_between(page, "| Path | Runs | Median", "\n\n"))
    rows.pop("Path", None)
    assert list(rows) == [
        "Worker, one per load",
        "Worker, shared by every load",
        "Page's own thread",
    ], list(rows)

    medians: dict[str, float] = {}
    for label, cells in rows.items():
        runs = [float(value) for value in re.findall(r"\d+\.\d+", cells[1])]
        median = float(cells[2].replace("*", "").split()[0])
        assert len(runs) == 3, f"{label} lists {len(runs)} runs"
        assert median == sorted(runs)[1], f"{label}'s median is not its middle run"
        medians[label] = median

    fresh = medians["Worker, one per load"]
    shared = medians["Worker, shared by every load"]
    assert shared < fresh and medians["Page's own thread"] < fresh
    drop = 1 - shared / fresh
    assert 0.15 <= drop <= 0.30, f"sharing the worker takes {drop:.0%} off the load"
    prose = " ".join(page.split())
    assert "takes a fifth off the load" in prose
    assert f"{fresh:.2f} s to {shared:.2f} s" in prose, "the page no longer quotes the shared run"

    spec = E2E_HASHLIFE.read_text(encoding="utf-8")
    for journey in (
        "a breeder and a metapixel array load from their published pattern files",
        "a browser that cannot start the worker still draws the array on its own thread",
        "a second load of the array reuses the macrocell it already fetched",
    ):
        assert journey in spec, f"the e2e suite no longer walks {journey!r}"
    assert spec.count("timeout: 40_000") >= 3, "the array loads lost their wide timeout"
    assert fresh * 1000 < 40_000, "the recorded load would not fit the suite's timeout"
    assert "toBeLessThan(1000)" in spec, "the responsiveness check during a load moved"
    assert "inside a second" in prose


def test_the_hashlife_table_is_the_bench_record() -> None:
    """Every row of the HashLife table is the committed bench output, row for row.

    The wall clock is one run's and cannot be re-derived; this comparison is the page's
    transcription check, and `tests/hashlife_tests.rs` re-runs the record's cases so the
    generations, node counts and populations are the engine's rather than a table's.
    """
    page = PERFORMANCE.read_text(encoding="utf-8")
    record = BENCH_RECORD.read_text(encoding="utf-8")
    assert "rule B3/S23" in record and "node cap 5000000" in record
    recorded = markdown_rows(record)
    recorded.pop("case", None)
    assert set(recorded) == {
        "glider, 3x3",
        "soup 64x64, seed 12345, 30%",
        "soup 128x128, seed 12345, 30%",
        "soup 256x256, seed 12345, 30%",
    }, set(recorded)

    rows = markdown_rows(page_between(page, "| Case | Generations", "\n\n"))
    rows.pop("Case", None)
    pairs = {
        "Glider, 3×3": "glider, 3x3",
        "Soup 64×64": "soup 64x64, seed 12345, 30%",
        "Soup 128×128": "soup 128x128, seed 12345, 30%",
        "Soup 256×256": "soup 256x256, seed 12345, 30%",
    }
    assert set(rows) == set(pairs), set(rows)
    for label, key in pairs.items():
        row, source = rows[label], recorded[key]
        assert row[1] == f"{int(source[1]):,}", f"{label}'s generations"
        assert row[2] == source[2], f"{label}'s wall time"
        micros = (
            f"{float(source[3]):.3f}"
            if key.startswith("glider")
            else f"{float(source[3]):,.0f}"
        )
        assert row[3] == micros, f"{label}'s µs per generation"
        assert row[4] == f"{int(source[4]):,}", f"{label}'s nodes"
        assert row[5] == f"{int(source[6]):,}", f"{label}'s population"

    prose = " ".join(page.split())
    assert "crates/ca-core/tests/golden/hashlife_bench.txt" in prose
    assert f"{rows['Soup 64×64'][3]} µs per generation" in prose
    assert "2026-12-14" in prose


def test_the_m5b_class_counts_are_the_products() -> None:
    manifest = product(VERIFIER)
    text = prose("## M5b")
    runs = {run["states"]: run for run in manifest["runs"]}
    assert sorted(runs) == [2, 3, 4], sorted(runs)
    for states, run in runs.items():
        classes = (run["halting"], run["certified"], run["heuristic"], run["undecided"])
        assert sum(classes) == run["machines"], (
            f"the {states}-state classes do not sum to its search"
        )
    four, three, two = runs[4], runs[3], runs[2]
    quoted(
        text,
        f"{four['halting']:,} halt, {four['certified']:,} are certified, "
        f"{four['heuristic']:,} are heuristic and {four['undecided']:,} are undecided",
        "M5b's four-state classes",
    )
    quoted(
        text,
        f"At two: {two['halting']} / {two['certified']} / {two['heuristic']} / "
        f"{two['undecided']}, at three: {three['halting']:,} / {three['certified']:,} / "
        f"{three['heuristic']:,} / {three['undecided']:,}",
        "M5b's two- and three-state classes",
    )
    quoted(
        text,
        f"{two['machines']} two-state, {three['machines']:,} three-state and "
        f"{four['machines']:,} four-state machines",
        "M5b's search sizes",
    )
    champion = manifest["champion"]
    assert champion["steps"] == champion["quoted"], "the product's champion must be the quoted run"
    quoted(text, f"{champion['steps']:,} steps", "M5b's champion")


def test_the_m5b_cryptids_and_ladder_are_the_products() -> None:
    manifest = product(VERIFIER)
    ladder = product(LADDER)
    text = prose("## M5b")
    cryptids = manifest["cryptids"]
    names = [cryptid["name"] for cryptid in cryptids]
    spans = [cryptid["trace"]["samples"][-1]["span"] for cryptid in cryptids]
    gains = [
        max(cryptid["trace"]["samples"], key=lambda row: row["delta"])["delta"]
        for cryptid in cryptids
    ]
    quoted(
        text,
        f"{spelled([f'{span:,}' for span in spans])} cells at the last sample",
        "M5b's cryptid spans",
    )
    quoted(
        text,
        f"{spelled([f'+{gain:,}' for gain in gains])} cells",
        "M5b's fastest decades",
    )
    for cryptid in cryptids:
        samples = cryptid["trace"]["samples"]
        assert max(samples, key=lambda row: row["delta"]) == samples[-1], (
            f"{cryptid['name']}'s fastest decade is not its last, which the page states"
        )

    assert ladder["steps"] == 10**10 and manifest["cryptid_steps"] == 10**9, (
        "the ladder and the product must keep their separate budgets"
    )
    quoted(text, "carried to 10^10", "M5b's ladder budget")
    quoted(text, "stays at 10^9", "M5b's product budget")
    machines = ladder["machines"]
    assert [machine["name"] for machine in machines] == names, (
        "the ladder's machines must be the product's, in the same order"
    )
    ten = [machine["samples"][-1] for machine in machines]
    nine = [
        next(row for row in machine["samples"] if row["steps"] == 10**9)
        for machine in machines
    ]
    written = [
        f"{row['span']:,} ({machine['name']})"
        for row, machine in zip(ten, machines, strict=True)
    ]
    quoted(text, f"written span is {spelled(written)}", "M5b's 10^10 spans")
    gains_10 = [f"{row['delta']:,}" for row in ten]
    ratios = [
        f"{row['delta'] / before['delta']:.1f}×"
        for row, before in zip(ten, nine, strict=True)
    ]
    quoted(
        text,
        f"gains {spelled(gains_10)} cells — {spelled(ratios)}",
        "M5b's 10^10 gains",
    )
    drift = [f"{row['drift']:,}" for row in ten]
    quoted(text, f"drift at the top of {spelled(drift)}", "M5b's 10^10 drift")
    for machine in machines:
        sample = next(row for row in machine["samples"] if row["steps"] == 10**9)
        recorded = next(c for c in cryptids if c["name"] == machine["name"])
        assert sample == recorded["trace"]["samples"][-1], (
            f"{machine['name']}'s ladder disagrees with the product at 10^9"
        )
