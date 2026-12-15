# Regenerate a data product

`products/` is committed data, not build output. The site copies it verbatim, and tests compare a
rebuild against what is committed, so a change to a metric is only finished when the product and the
page agree again. This page is that workflow: which product to rebuild, the command
that rebuilds it, the output it prints, and the check that proves it.

Every command here was run in this checkout before it was written down, except the one the table
marks as unfinished; the times are that machine, so yours will differ.

## What lives in `products/`

| Product | Committed files | Producer | Cost in this checkout |
|---|---|---|---|
| `inspector/` | `panel.json`, 109 KB | `python -m computation_atlas.panel` | 60 s |
| `stress/` | `panel.json`, 64 KB | `python -m computation_atlas.stress` | 38 s |
| `noise/` | `manifest.json`, `survival-0.bin` … `survival-3.bin`, 72 KB | `python -m computation_atlas.noise` | 78 s |
| `verifier/` | `manifest.json`, `cryptid-ladder.json`, 32 KB | `python -m computation_atlas.verifier` | 6 min 10 s on 16 cores: 2.9 million machines decided in 16 processes, four 10^9-step walks on the mirror |
| `sample/` | `manifest.json`, `rules.json`, `metrics.bin`, `classes.bin`, 932 KB | `python -m computation_atlas.sweep --profile sample` | 8 min 44 s, with the release `ca-sweep` |
| `atlas/` | `manifest.json`, five layer `.bin` files, 3.9 MB | `python -m computation_atlas.sweep --profile atlas` | not run here: the whole 512 × 512 chart |
| `heritage/` | `avalanches.json`, 20 KB | `python -m computation_atlas.heritage` | 25 s, with the release `ca-sandpile` |

A product is generated and committed. Never hand-edit one: the file is the output of a run, and a
hand edit leaves it claiming a run that did not happen.

## What a product carries

Four products ship a `manifest.json` beside their data:

- `atlas/` and `sample/` carry `pipeline_version`, the `git_sha` they were built from, their
  profile, the toolchain and the budgets and windows the sweep used.
- `noise/` carries the `sha256` and size of every anchor it ships.
- `verifier/` carries its seed, its cap, its cryptid sample ladder and the budgets behind each count.

The two single-document products, `inspector/` and `stress/`, have no manifest: the document itself
carries its `version`, `seed` and budgets. Either way, a product without provenance is wrong, not
untidy: it would claim a run that nobody can repeat.

## Regenerate the Inspector panel, end to end

The panel is the worked example: it is one small document, it has a staleness gate, and it is the
product a change to the Inspector is most likely to touch.

```bash
python -m computation_atlas.panel
```

It rebuilds rules 18, 30 and 36 at 128 × 96 and rule 110 at 210 × 480 with seed 11, settles 8
rows, and writes `products/inspector/panel.json`, printing the path it wrote:

```text
products/inspector/panel.json
```

(On Windows the printed path uses backslashes.) The same arguments produce the same bytes, which is
what makes the committed file comparable with a rebuild at all. The arguments are documented by the
module itself — `python -m computation_atlas.panel --help` — so this page does not restate them.

## Prove it

```bash
pytest tests/test_panel.py -k committed_panel
```

```text
1 passed, 8 deselected
```

That test is the staleness gate. It reads the committed document's own `rules`, `width`, `steps`,
`seed` and `settle`, rebuilds through the same function the writer uses, serializes with the same
`serialize`, and compares the text. What it protects is the page: every frame the Inspector draws
comes from this file, so a committed file the current code no longer produces would ship a figure
nobody can reproduce.

When it fails, the committed product is stale — regenerate it and commit the result. The test is
not the thing to change. [`troubleshooting.md`](../troubleshooting.md) states the same diagnosis
from the symptom's side.

One line-ending trap, since the generator writes `\n` and a Windows checkout is `\r\n`: after
regenerating, `git diff` is empty and `git status` may still list the file as modified. The test
reads with universal newlines, so it passes either way, and `git diff` — not the status line — is
what says whether there is anything to commit.

## Which product fits on a laptop, and which does not

- **Small enough to regenerate per change:** `inspector/` (seconds), `stress/` and `noise/` (under
  two minutes). They are pure Python over the pipeline package, with no Rust build behind them.
- **Minutes once the mirror is built:** `verifier/` searches every tree-normal-form machine of 2,
  3 and 4 states (2,943,669 of them at 4 states, each counted once), then walks four cryptids for
  10^9 steps each and
  replays the champion for 47 million. Both halves are parallel, and in different ways: the search is
  split into disjoint subtrees that 16 processes decide and merge in the walk's order, and the four
  cryptid walks are separate machines run at once. The champion's replay is one machine, so it is
  not parallel. On 16 cores a regeneration here took 7 min 28 s. Without `CA_CRYPTID_BIN` or a
  built `target/release/ca-cryptid` the walks fall back to the Python `cryptid_trace`, which is
  about eighteen minutes per cryptid, so build the mirror first
  (`cargo build -p ca-cryptid --release`). The slices are merged in the order the walk visits
  them, so a regeneration writes the same bytes: into a scratch directory, `cmp` against the
  committed `manifest.json` is the check. Regenerate it when the verifier's own numbers change, not
  to prove a docs edit.
- **Needs the engine, and a release:** `sample/` and `atlas/` run through the release `ca-sweep`
  binary (`cargo build -p ca-sweep --release`), and their manifests record the commit they were
  built from. A `sample/` rebuild here differed from the committed manifest in `git_sha` and nothing
  else — that is the provenance working, not a stale product. Those two are refreshed as part of a
  release, not to prove an unrelated change.

The atlas's tiles are a second step over the same layers:

```bash
python -m computation_atlas.tiles
```

```text
wrote 126 tiles over 3 levels for 6 colourings; version fa0a3d8512c5
```

That version is the one already recorded in `products/atlas/manifest.json`, so a rerun is a check as
well as a rebuild. The tiles are not committed in this checkout, so `tests/test_tiles.py` skips its
comparison until they exist.

## Where the product is consumed

`site/scripts/copy-products.mjs` copies `products/` into `site/public/products/` during the site's
`predev` and `prebuild` steps. Nothing transforms it on the way in, which is why a figure and the
committed bytes cannot disagree. The pages then fetch under the site's base path — the Inspector
reads `products/inspector/` — so after regenerating a product, rebuild the site (`npm run build` in
`site/`) rather than editing anything under `site/public/`, which is generated and gitignored.
