# The project

*A navigable map of the space of simple programs, showing where order ends, chaos begins, and
computation — noise-robust or not — lives in between.*

## The story in six chapters

1. **The map.** Every pixel is a different rule. Colour is what it does.
2. **The coastline.** Zoom to the boundary between "dies out" and "chaos". It stays intricate at every
   scale.
3. **Inside a rule.** Domains, particles, collisions — computation as moving structure.
4. **Life inside Life.** HashLife zoom through a self-simulating pattern.
5. **Noise.** Switch on errors: most computation dies, some constructions survive. The map's colours
   change.
6. **The edge of what can be known.** Learn rules by gradient descent, or decide machines where
   "unknown" is the correct answer.

Chapters 1–4 are in the atlas, Inspector, HashLife and Stress Lab. Chapter 5 is the Stress Lab's
noise plane and the atlas's noise overlay. Chapter 6 is the Verifier.

## Modules

| Tier | Module | One-liner | Where it is |
|---|---|---|---|
| Core | M1 Atlas | Zoomable map of rule space with multiple colourings | Atlas page |
| Core | M2 Inspector | Domains, particles and local complexity for 1D CA | Inspector page |
| Core | M3 HashLife Zoom | Infinite zoom in space and time through Life | HashLife page |
| Core | M4 Stress Lab | Noise, Toom's rule, directed percolation, hierarchical error correction | Stress Lab page |
| Signature | M5b Verifier | Decide Turing machines with certificates and an honest unknown | Verifier page |
| Stretch | M6 Compiler | Compile a cyclic tag system into a Rule 110 initial condition | Phase 1 cyclic-tag interpreter built; phase 2 is the Inspector rule 110 panel; phase 3 encoder open in #223 |
| Stretch | M7 Heritage | The original sandpile lab, rebuilt with honest statistics | Heritage page |

The embedding product (#222) ships all 262,144 Life-like rules through CLIP ViT-B/32 on a GPU;
the atlas reads it on demand for the embedding layout, similar rules and prompt search.

**Spine:** M1 + M2 + M3 + M4 + Verifier. Eight modules is a vision, not a build plan. The owner
kept M6 in scope to build the decoder (#214); M7 and Lenia-lite stay cut lines in
[`docs/ROADMAP.md`](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/ROADMAP.md).

## What makes it portfolio-grade

- Frontier methods used for real: ASAL-style illumination, DiffLogic CA, bbchallenge certificates,
  hierarchical fault-tolerant CA, local causal states.
- Scientific honesty as a feature: metrics shown side by side, an explicit *undecided* class, seed and
  version on every figure.
- Serious engineering: WASM engines, a CPU fallback, differential testing, CI deployment.
- The chart is the interface.

## Targets it is measured against

- Atlas interactive within 2.5 s LCP on a throttled mid-range profile; 60 fps pan and zoom at 1080p
- All validation targets pass in CI at the CPU tier
- Engine tiers agree bit-for-bit on deterministic rules
- Every figure exports with a reproduce URL
- Lighthouse accessibility at least 95, keyboard-complete, reduced motion honoured
- README, Methods page, Limitations page and a demo

The measured numbers, and what they do not cover, are in
[`docs/performance.md`](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/performance.md).
The targets are budgets; they are not a claim that every one is met on every device.

## What it is not

No new theorems. No large-model training in the browser. No backend, accounts, analytics or user
data. No promise that every browser gets every feature — tiers degrade capability, never correctness.
