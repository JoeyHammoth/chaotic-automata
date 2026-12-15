<!-- BANNER:START -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/banner-dark.svg">
    <img
      alt="Computation Atlas: a navigable map of the space of simple programs"
      src=".github/assets/banner-light.svg"
      width="100%"
    >
  </picture>
</p>
<!-- BANNER:END -->

# Computation Atlas

**A navigable map of the space of simple programs** — showing where order ends, chaos begins, and
computation lives in between. Every pixel is a different cellular automaton, coloured by what it
does, and any point can be run live.

<!-- BADGES:START -->
[![CI](https://github.com/JoeyHammoth/chaotic-automata/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/JoeyHammoth/chaotic-automata/actions/workflows/ci.yml)
[![Pages](https://github.com/JoeyHammoth/chaotic-automata/actions/workflows/pages.yml/badge.svg?branch=main)](https://github.com/JoeyHammoth/chaotic-automata/actions/workflows/pages.yml)
[![Licence: MIT](https://img.shields.io/github/license/JoeyHammoth/chaotic-automata?style=flat-square&labelColor=0b0f12)](LICENSE)
[![Docs](https://img.shields.io/badge/docs-methods-7bd1c0?style=flat-square&labelColor=0b0f12)](docs/methods.md)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&labelColor=0b0f12)](pyproject.toml)
<!-- BADGES:END -->

[Open the atlas](https://joeyhammoth.github.io/chaotic-automata/) ·
[Inspector](https://joeyhammoth.github.io/chaotic-automata/inspector.html) ·
[Stress Lab](https://joeyhammoth.github.io/chaotic-automata/stress.html) ·
[Verifier](https://joeyhammoth.github.io/chaotic-automata/verifier.html) ·
[HashLife](https://joeyhammoth.github.io/chaotic-automata/hashlife.html) ·
[Heritage](https://joeyhammoth.github.io/chaotic-automata/heritage.html) ·
[Methods](docs/methods.md)

<p align="center">
  <img
    alt="The atlas, colouring all 262,144 Life-like rules by behaviour class, with undecided rules hatched"
    src="docs/assets/atlas.png"
    width="720"
  >
</p>

*The deployed atlas: 512 × 512 rules, coloured by behaviour class, with hatching for the 75.8% that
are `undecided` at these budgets. The status line under the map carries the view's reproduce state.*

<p align="center">
  <img
    alt="Zooming from the whole rule-space map into the Life label, then clicking that cell to run Life in the live panel"
    src="docs/assets/demo.gif"
    width="720"
  >
</p>

## What it is

Every pixel of the 512×512 atlas is a different cellular automaton, coloured by what it *does* —
frozen, periodic, chaotic, or capable of computation — with visible coastlines where behaviour
changes character. Any point can be run live, and opened in instruments that look *inside* the rule:
domains and particles, a HashLife zoom where Life runs inside Life, and a noise lab where reliable
computation either survives or dies.

The same build serves six pages: the Atlas (`index.html`), the Inspector (`inspector.html`), the
Stress Lab (`stress.html`), the Verifier (`verifier.html`), the HashLife zoom (`hashlife.html`) and
the Heritage lab (`heritage.html`). No install, no account, no server.

Data comes from the full sweep: 24 warm steps, 300 observed steps, a 300-step period cap and six
seeds per rule — the same budgets as the 64x64 sample. 75.8% of rules stay undecided there, and the
map hatches them rather than calling them chaotic.

## Features

| | |
|---|---|
| **The chart is the interface** | A 262,144-rule map with class and metric colourings, a disagreement layer and click-to-run. |
| **Honesty as a feature** | `undecided` is a first-class outcome; competing metrics are shown side by side; every figure carries rule, seed and version. |
| **Two implementations, one truth** | Rust→WebAssembly and CPU tiers are checked bit-for-bit against an independent Python reference. |
| **Instruments, not screenshots** | Inspector, HashLife, Stress Lab, Verifier and Heritage run from committed products and recompute only the live view. |
| **Static and reproducible** | GitHub Pages only, no backend, and a URL that restores any view exactly. |

## Quick start

1. **Open the atlas** — <https://joeyhammoth.github.io/chaotic-automata/>. Nothing to install.
2. **Clone and install the site**:

   ```bash
   git clone https://github.com/JoeyHammoth/chaotic-automata.git
   cd chaotic-automata/site
   npm ci
   ```

3. **Run it**:

   ```bash
   npm run dev
   ```

   ```text
   ➜  Local:   http://127.0.0.1:5173/
   ```

`npm run dev` copies the committed products into `public/` and builds the RLE fixtures first. Without
`npm run build:wasm` the page uses the CPU reference; with it, the WASM engine is selected at runtime
and named in the status line. Both satisfy the same `Engine` interface.

The offline pipeline and the engines have their own toolchains:

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv/Scripts/activate
pip install -e ".[dev]"
pytest -q && ruff check .
cargo test --workspace
```

## How it works

```mermaid
flowchart LR
  doc[Design and methods] --> sweep[Python sweep]
  engine[Rust engines] --> sweep
  engine --> site[TypeScript site]
  sweep -->|committed products| site
  site -->|static build| pages[GitHub Pages]
```

The Python pipeline computes the data products and their golden files; the site reads published
classifications and simulates only the live view; the Rust engines are shared by both sides. The
short version is in [`docs/architecture.md`](docs/architecture.md), and the decisions are in
[`docs/adr/`](docs/adr/).

## What is built

| Tier | Module | One-liner |
|---|---|---|
| Core | **M1 Atlas** | Zoomable map of rule space with multiple colourings |
| Core | **M2 Inspector** | Domains, particles and local complexity for 1D CA |
| Core | **M3 HashLife Zoom** | Infinite zoom in space and time through Life |
| Core | **M4 Stress Lab** | Noise, Toom's rule, directed percolation, hierarchical error correction |
| Signature | **M5b Verifier** | Decide Turing machines with checkable certificates and an *unknown* class |
| Stretch | **M6 Compiler** | Compile a cyclic tag system into a Rule 110 initial condition |
| Stretch | **M7 Heritage** | The original sandpile lab rebuilt on the shared engine |

The spine is **M1 + M2 + M3 + M4 + Verifier**. The owner kept M6 (decoder), the Inspector's rule 110
panel and the GPU embedding job in scope; M7 is shipped as the Heritage lab.
[`docs/ROADMAP.md`](docs/ROADMAP.md) records the ordering and the remaining cut lines.

## Where it sits

- **Golly** is the mature, far faster tool for exploring Life patterns, and it is the right one for
  that job. This asks a different question: what all 262,144 Life-like rules do at once, as one map
  measured the same way at every pixel. Golly is GPL, so it appears here only as a black-box oracle
  in tests, never as linked code.
- **A notebook** is better for a one-off experiment. It is worse at what this project is for: a
  figure that carries its rule, seed and version, and a link that restores the view exactly.
- **CAX** is a better starting point if you want to train or search rules on a GPU. This is a
  read-only atlas of measured behaviour, not a differentiable simulator.

What it cannot show is stated plainly in [`docs/limitations.md`](docs/limitations.md).

## Compatibility

| Toolchain | Supported |
|---|---|
| Browsers | Current Chrome, Edge, Firefox and Safari; WebAssembly is used when available, with a CPU fallback |
| Python | 3.11+ (CI runs 3.12) |
| Node.js | 22 (the version CI and Pages use) |
| Rust | Stable, with the `wasm32-unknown-unknown` target for the browser engine |

## Repository map

<details>
<summary>Folders and what lives in them</summary>

```text
source/
  Computation_Atlas_v2_Design_Doc.md   # the design (sections 0–12 + appendices)
  python/                              # legacy sandpile lab — Heritage (M7), not migrated
src/computation_atlas/                 # offline data pipeline (Python)
tests/                                 # pipeline tests
crates/                                # Rust engine workspace: ca-core, ca-wasm (ADR 0004)
site/                                  # TypeScript app: Vite, canvas, URL state
docs/
  architecture.md                      # short architecture summary
  methods.md                           # scientific methods, constants and citations
  limitations.md                       # what this cannot show, and why
  ROADMAP.md                           # milestones, spine and cut lines
  adr/                                 # architecture decision records
  agents/                              # issue tracker, triage labels, domain doc rules
  wiki/                                # source for the GitHub wiki
scripts/                               # repository checks and the banner generator
products/                              # committed data products the site reads
.github/workflows/                     # CI, Pages and wiki sync
```

</details>

## Documentation

| Document | Use it for |
|---|---|
| [`docs/methods.md`](docs/methods.md) | Algorithms, verified constants, citations |
| [`docs/performance.md`](docs/performance.md) | Measured load and frame time on the deployed build |
| [`docs/limitations.md`](docs/limitations.md) | Honest scope and failure modes |
| [`docs/troubleshooting.md`](docs/troubleshooting.md) | What a surprising symptom means, and what to do |
| [`docs/how-to/regenerate-a-data-product.md`](docs/how-to/regenerate-a-data-product.md) | Rebuilding a committed product, and the test that proves it |
| [`docs/architecture.md`](docs/architecture.md) | System layout and data flow |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Milestones and ordering |
| [`docs/research/design-doc-review.md`](docs/research/design-doc-review.md) | Which claims check out, and what is missing |
| [Wiki](https://github.com/JoeyHammoth/chaotic-automata/wiki) | The readable tour; canonical pages live in `docs/` |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Branch, commit, issue and PR workflow |
| [`AGENTS.md`](AGENTS.md) | Instructions for coding agents |
| [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) | Expected behaviour, and the private reporting route |
| [`SECURITY.md`](SECURITY.md) | Supported versions and how to report a vulnerability |
| [`SUPPORT.md`](SUPPORT.md) | Where to ask a question, and where not to |
| [`CITATION.cff`](CITATION.cff) | How to cite the software and its data products |

## Contributing

Every change starts from an issue; [`CONTRIBUTING.md`](CONTRIBUTING.md) has the branch, commit and
pull-request workflow and the check each toolchain runs. Work that suits a first-time contributor is
labelled [`good first issue`](https://github.com/JoeyHammoth/chaotic-automata/issues?q=is%3Aopen+label%3A%22good+first+issue%22)
and [`help wanted`](https://github.com/JoeyHammoth/chaotic-automata/issues?q=is%3Aopen+label%3A%22help+wanted%22);
each one states the expected outcome, where the relevant code lives, and how to check the result.
There is no CLA to sign.

This is a single-maintainer project, so issues and pull requests are answered on a best-effort basis
with no service-level promise. If something has gone quiet, a polite ping is welcome.

## Support

Questions and bug reports go to [Issues](https://github.com/JoeyHammoth/chaotic-automata/issues);
[`SUPPORT.md`](SUPPORT.md) says which route fits. A suspected vulnerability goes through private
reporting, never a public issue — see [`SECURITY.md`](SECURITY.md).

## References

<details>
<summary>Primary sources the project builds on</summary>

- Kumar et al., *Automating the Search for Artificial Life with Foundation Models* —
  [arXiv:2412.17799](https://arxiv.org/abs/2412.17799)
- Miotti, Niklasson, Randazzo, Mordvintsev, *Differentiable Logic Cellular Automata* —
  [arXiv:2506.04912](https://arxiv.org/abs/2506.04912)
- bbchallenge Collaboration, *Determination of the fifth Busy Beaver value* —
  [arXiv:2509.12337](https://arxiv.org/abs/2509.12337)
- Rupe & Crutchfield, *Local Causal States and Discrete Coherent Structures* —
  [arXiv:1801.00515](https://arxiv.org/abs/1801.00515)
- Faldor & Cully, *CAX: Cellular Automata Accelerated in JAX* —
  [arXiv:2410.02651](https://arxiv.org/abs/2410.02651)
- Balasubramanian, Davydova, Lake, *A local automaton for the 2D toric code* —
  [arXiv:2412.19803](https://arxiv.org/abs/2412.19803), Quantum **10**, 2125 (2026)
- Dünnweber, Styliaris, Trivedi, *Quantum Memory and Autonomous Computation in Two Dimensions* —
  [arXiv:2601.20818](https://arxiv.org/abs/2601.20818)

</details>

## Licence

MIT — see [`LICENSE`](LICENSE).

The licence covers the source, the data products under `products/` and the figures generated from
them, so a figure can be reused with its reproduce link and no further permission.
