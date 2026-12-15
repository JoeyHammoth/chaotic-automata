# Architecture

**Status: current.** This page describes the system that is built and published, not the design
document's sketch. It stays subordinate to the design document and to the ADRs in `docs/adr/`;
where they disagree, the code and the ADRs win and this page is corrected.

## Shape

```text
                 offline, on a workstation / CI             static, in the browser
┌────────────────────────────────────────────┐   ┌────────────────────────────────────┐
│ pipeline/ (Python)                         │   │ site/ (TypeScript, Vite)           │
│  rules, metrics, sweeps, bootstrap CIs     │   │  atlas · inspector · hashlife ·    │
│  verifier, stress, noise, sandpile, tiles  │   │  stress · verifier · heritage      │
│  emits products/ + the golden files        │   │  tiers: WASM → TypeScript/CPU      │
└───────────────────┬────────────────────────┘   └───────────────┬────────────────────┘
                    │  data products (binary, versioned)          │
                    └──────────────► products/ ◄─────────────────┘
                                     ▲
                  engines: crates/ (Rust → WASM), shared by the pipeline and the site
```

Three layers, one truth:

1. **Engines.** Discrete simulation lives in Rust crates compiled to `wasm32`
   (`ca-core`, `ca-sweep`, `ca-wasm`, `ca-diff`, `ca-cryptid`, `ca-sandpile`), with a
   TypeScript reference in `site/src/engine` for environments where the module does not load.
   Every engine has an independent reference (ADR 0002); the site displays which tier ran.
2. **Pipeline.** `src/computation_atlas/` owns the offline sweep, the metrics, the uncertainty
   estimates, the verifier, the noise and sandpile products, and the tile renderer. It writes
   immutable data products in `products/` and the golden files that pin them.
3. **Site.** TypeScript owns interaction, rendering and export. It never computes a published
   classification at runtime; it reads the products and simulates only for live views.

## Data flow

```text
rule space ──► sweep ──► products/atlas/{activity,compression,damage_rate,spatial_entropy,classes}.bin
                    │       products/atlas/tiles/{layer}/{z}/{x}/{y}.*
                    ├─► products/sample/ (64×64 quadrant sample + rules)
                    ├─► products/inspector/panel.json (rules 18, 30, 36, 110)
                    ├─► products/embeddings/ (GPU CLIP filmstrip embeddings; atlas reads it on demand)
                    ├─► products/noise/ (survival anchors)
                    ├─► products/stress/panel.json
                    ├─► products/verifier/ (manifest + cryptid ladder)
                    └─► products/heritage/avalanches.json
                                        │
                         site loads products and tiles, renders the instrument
                                        │
                    click ──► engine runs the rule live (ms), shareable URL
```

The URL is the state: rule, seed, metric, zoom and selected instrument all live in the query string,
so any view can be linked and reproduced. That is the export story: a figure is a URL plus a version
hash, not a screenshot.

## Data products

Each folder under `products/` is a committed product with its own manifest where one is needed.
Sizes are the committed files.

| Folder | Contents | Size |
|---|---|---|
| `products/atlas` | 512×512 chart: four metric layers and `classes.bin`, plus six pre-rendered tile pyramids (including `disagreement`) | ~2.8 MB of binaries, 1.2 MB of tiles |
| `products/sample` | 64×64 sample in four landmark quadrants: `rules.json`, `metrics.bin`, `classes.bin` | <1 MB |
| `products/inspector` | `panel.json`: domains, particles and interactions for rules 18, 30, 36 and 110 | <1 MB |
| `products/embeddings` | CLIP ViT-B/32 filmstrip embeddings: `embed2d.bin` (2D PCA), `vectors.bin` (16-d fp16), `prompts.json` (12 prompts, top 20), `manifest.json` | 9.46 MB |
| `products/noise` | `survival-*.bin`: survival curves at four noise anchors, with hashes | 4 × 16 KB |
| `products/stress` | `panel.json`: Toom and Domany–Kinzel runs | <1 MB |
| `products/verifier` | `manifest.json`: exhaustive counts, champion, cryptids; `cryptid-ladder.json`: the 10^10 mirror | <1 MB |
| `products/heritage` | `avalanches.json`: sandpile statistics and the biased fit beside the MLE | <1 MB |

The atlas ships one colouring per metric as a separate pyramid; the page switches pyramids rather
than recolouring client-side, because the whole set costs 1.2 MB and fits the transfer budget.

Thumbnails of rollouts are not shipped; they are simulated on demand.

## Long sweeps

The preview profile is minutes; a profile with real budgets and several seeds is hours, longer than a
laptop stays awake. `python -m computation_atlas.sharded` cuts the chart into horizontal bands, runs
each band as its own `ca-sweep` process, and marks the band done only after its JSONL has been flushed
and renamed into place. The marker carries the plan fingerprint (budgets, seeds, salt, layout, band
size), the row count and the data hash, so restarting re-runs only the bands that fail that check. The
products are byte-identical whether the sweep ran as one process or two hundred, because a band always
holds whole rules and aggregation walks the bands in plan order.

Measured on 16 cores, `atlas-full` (262,144 rules, six seeds) took **149 minutes**: 64 bands at
100–130 s each, then about 45 minutes aggregating, where the per-rule percentile bootstrap dominates.
Its budgets are the sample's, so the map and the sample measure the same quantity. A sharded run
writes its band count, core count, total wall clock and each band's wall clock into the
product manifest's `run` block; the
manifest committed here predates that block, so the figures above rest on this one-off measurement
rather than on a stored product.

The fingerprint covers the plan, not the engine binary: after changing engine code, pass `--restart`
rather than trusting bands measured by the old build.

## Runtime tiers

| Tier | Provides | Fallback behaviour |
|---|---|---|
| WASM | all discrete rules, HashLife, deciders, sandpile | falls back to the TypeScript/CPU reference |
| CPU | correctness floor, reduced rates | still exact, slower |

There is no WebGPU tier in the built site. A tier may change performance only. Deterministic rules
must produce identical output on every tier; this is what the differential tests assert.

## Site routes

`site/index.html` (atlas), `inspector.html`, `hashlife.html`, `stress.html`, `verifier.html`,
`heritage.html`. They share `site/src/style.css`, a navigation, a skip link and a footer. The build is
Vite plus hand-written TypeScript, not a framework: the pages are canvas instruments whose state is
the URL, and the framework buys little (recorded in `DOCS_AUDIT.md`).

## Deployment

GitHub Pages, built and published by `.github/workflows/pages.yml` from `main` only. No server, no
runtime secrets, no analytics (ADR 0001). A pull request gets a CI build and the smoke/e2e checks, not
a preview deployment: Pages has no native PR previews, and none is configured. The first-load
measurements are recorded in `docs/performance.md`.

## Module boundaries

Each instrument is a module with a small interface and a large implementation:

- `atlas`: given screen coordinates and zoom, resolve to a rule; given a rule, return its metrics.
- `inspector`: given a 1D rule and a seed, return domains, particles and their interactions.
- `hashlife`: given a pattern and a generation count, return the pattern at that generation.
- `stress`: given a rule and a noise rate, return survival statistics with error bars.
- `verifier`: given a machine, return an outcome class plus an optional certificate.
- `heritage`: given a sandpile size and seed, return avalanche statistics and the fitted exponent.

The instruments do not read each other's internals; they compose through rule identity and the URL.

## Open questions

These are issues, not assumptions:

- ~~Which engine stack wins on measured startup and stepping cost~~ — decided: Rust→WASM
  bit-packed, with a TypeScript `u8` reference floor (ADR 0004).
- ~~Single colouring or streamed layers~~ — decided: one pre-rendered pyramid per metric.
- ~~Site framework~~ — decided: Vite plus hand-written TypeScript, not a framework.
- ~~PR previews~~ — not available on Pages and not configured; PRs are checked by CI.
- ~~How embeddings ship~~ — decided (#213) and shipped (#222): the full job runs on a GPU with no
  CPU subsample and writes `products/embeddings/`; the manifest names the model revision, seed, GPU
  and wall-clock cost. The atlas page reads the product only on demand: it draws the PCA layout,
  ranks similar rules from the 16-d vectors, and lists the precomputed prompt neighbours;
  `docs/performance.md` records the measured weight and fetch sizes against the transfer budget.
