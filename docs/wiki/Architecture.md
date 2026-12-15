# Architecture

The short canonical summary is
[`docs/architecture.md`](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/architecture.md);
the decisions are the
[ADRs](https://github.com/JoeyHammoth/chaotic-automata/tree/main/docs/adr). This page is the tour.

## Three layers, one truth

```text
pipeline (Python)            committed products            site (TypeScript)
rules, metrics, sweeps  ──►  products/{atlas,noise,...} ──►  atlas · inspector ·
bootstrap CIs, fits          (versioned)                     hashlife · stress ·
        ▲                                                    verifier · heritage
        └────────────── engines (Rust → WASM) ◄───────────────┘
                        shared by both sides
```

**Engines.** Discrete simulation lives in Rust crates compiled to `wasm32`, with a pure-CPU
TypeScript fallback for environments without WASM. Every engine has an independent reference
(ADR 2). A tier may change speed only; deterministic rules must agree bit-for-bit.

**Pipeline.** Python owns the offline sweep, metrics, uncertainty estimates and the heritage fits. It
writes immutable data products plus the golden files that pin them. `python -m
computation_atlas.sharded` cuts a long sweep into bands and resumes only bands that fail their
fingerprint.

**Site.** TypeScript owns interaction, rendering and export. It reads published classifications
rather than computing them, and simulates only for live views. The site framework is hand-written
TypeScript plus Vite: the pages are canvas-first, and a framework would buy little (ADR 1 records
the static, serverless constraint).

## Committed products

The site reads exactly what is in `products/`; it never transforms a product, so a page and the
committed bytes agree.

| Folder | Contents | Read by |
|---|---|---|
| `atlas/` | class and metric layers, tile pyramid, landmark space, manifest | Atlas |
| `sample/` | 64×64 sample metrics, classes, rules and manifest | limitations and tests |
| `inspector/` | `panel.json`: domains, particles and per-rule claims | Inspector |
| `noise/` | four survival levels and their manifest | Atlas noise overlay |
| `stress/` | `panel.json`: Toom, Domany–Kinzel and the tower | Stress Lab |
| `verifier/` | manifest plus the cryptid decade-ladder | Verifier |
| `heritage/` | avalanche counts and both fits | Heritage |
| `embeddings/` | CLIP ViT-B/32 filmstrip embeddings: 2D PCA, 16-d vectors, prompt neighbours, manifest | Atlas, on demand (layout, similarity, prompt search) |

## The URL is the state

Rule, seed, metric, zoom and the open instrument live in the query string. That is why export is a
link plus a version hash rather than a screenshot, and why a figure can be reproduced later. A
malformed URL produces a visible message, never a blank canvas.

## Runtime tiers

| Tier | Provides | Fallback |
|---|---|---|
| WASM | discrete rules, HashLife, deciders | TypeScript CPU |
| CPU | correctness floor, slower | — |

A WebGPU tier is part of the design for continuous rules; the shipped instruments are discrete and
run on WASM or the CPU floor.

## Deployment

GitHub Pages, built and published by CI from `main`. No server, no runtime secrets, no analytics
(ADR 1). The Pages workflow builds exactly what CI tests, under the project sub-path.

## Decisions on record

- [ADR 1](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/adr/0001-static-serverless-client-side.md):
  static, serverless, client-side compute.
- [ADR 2](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/adr/0002-two-implementations-differential-testing.md):
  two implementations, differential testing, no borrowed engines.
- [ADR 3](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/adr/0003-undecided-first-class-outcome.md):
  undecided is a first-class outcome.
- [ADR 4](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/adr/0004-engine-stack.md):
  Rust compiled to WASM, stepping bit-packed grids.
- [ADR 5](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/adr/0005-signature-module-verifier.md):
  the signature module is the Verifier.
- [ADR 6](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/adr/0006-sandpile-engine.md):
  the sandpile kernel in its own crate, with the numpy lab as the reference.
