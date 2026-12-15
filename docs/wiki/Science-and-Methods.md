# Science and methods

The point of this project is not to show pretty patterns. It is to show the machinery that tells
patterns apart, and to be straight about where that machinery disagrees.

Canonical reference:
[`docs/methods.md`](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/methods.md) — every
constant, tolerance and citation the code relies on.

## The map: life-like rule space

A life-like rule is a birth set plus a survival set: `B3/S23` is Conway Life. The family has
`2^9 × 2^9 = 262,144` rules, which tile a 512×512 chart exactly.

Both axes are Gray-coded, so neighbouring pixels differ by exactly one birth or survival condition.
That is what makes a "coastline" a real boundary between behaviours rather than an artefact of how we
chose to order the chart.

Rules that birth into an empty neighbourhood (`B0`) flicker the empty universe. The evaluation
convention is a documented implementation choice, not a hidden one.

## Metrics, and why several

| Metric | What it measures | Known weakness |
|---|---|---|
| Damage spreading | sensitivity to a single-cell perturbation | replicas can resynchronise by chance |
| Transient / period | whether the rule settles on a finite torus | a cap produces *undecided*, not chaos |
| Activity | fraction of cells changing | crude order/chaos proxy |
| Block entropy | disorder in 3×3 and k-step blocks | blind to structure with low entropy |
| Compression | compressed/raw size of spacetime | a proxy, and codec-dependent |
| Localised structures | gliders and other persistent components | misses transient computation |
| Langton lambda | fraction of non-quiescent entries | the edge-of-chaos reading did not survive 1993 re-examination |

Because the metrics disagree, the disagreement is shown as a layer. Where one says chaotic and another
says structured, the map says so instead of picking a winner.

## Inside a rule

Domains are regular backgrounds; particles are localised periodic structures on domain walls;
collisions are their interactions. In rule 18 every other site is zero — the single domain `(0Σ)*` —
and the particles perform a random walk. Rule 110 has an ether background with gliders. Rule 30 has
no known domain decomposition, and the project says exactly that.

The Inspector's rule 110 panel measures the ether domain (14 cells by 7 steps, drifting 4 cells per
step), tests the A–F glider periods by repeat on a 16-cell window, links same-type detections into
tracks, and records end-to-start meetings between different glider types. It names no collision
outcome and leaves G and H unclaimed.

The embedding product (#222) renders an 8-frame 64×64 filmstrip per Life-like rule, embeds it
with OpenAI CLIP ViT-B/32 on a GPU, reduces the 512-d vector to 2D with PCA and to a 16-d vector
for similarity search, and precomputes top-20 rules for 12 text prompts. The manifest names the
model revision, seed, GPU and wall-clock cost; the atlas reads it on demand for the PCA layout,
similar rules and curated prompt search.

The M6 compiler begins from a cyclic tag system: each step reads and deletes the first dataword bit,
appends the production under a cursor on a 1 and nothing on a 0, and advances the cursor every step.
Its empty dataword is halting; a run stopped at a step cap is undecided. That reference trace is
what a Rule 110 decoder will be checked against. Phase 2, the annotated Rule 110 viewer, ships as
the Inspector's rule 110 panel; phase 3, the encoder checked by decoding, remains open in #223.

Local causal states find the same structure without being told the domains: cluster cells whose past
light cones induce the same distribution over futures, then read local statistical complexity as the
surprise of that state. Low inside domains, high at particles.

## Life inside Life

HashLife stores the universe as a canonical quadtree and caches each node's future. Identical
subpatterns are computed once, so repetitive patterns advance astronomically far per second. Chaotic
soups do not, and that asymmetry is part of the exhibit. The committed bench record and its node
counts are in
[`docs/performance.md`](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/performance.md#hashlife-m3).

## Noise

Toom's rule (majority of self, north and east) stores a bit reliably under small noise; symmetric
majority does not. The Domany–Kinzel automaton gives the directed-percolation phase diagram, whose
critical density decay is

```text
ρ(t) ~ t^(-δ),  δ = 0.159464(6)   in 1+1 dimensions
β = 0.276486(8),  ν∥ = 1.733847(6)
```

The fit is reported with error bars and lattice sizes; a miss is displayed as a miss.

## Frontier methods, cited

- ASAL, foundation-model illumination of ALife substrates — [arXiv:2412.17799](https://arxiv.org/abs/2412.17799)
- DiffLogic CA, gradients through logic gates, hardened at inference — [arXiv:2506.04912](https://arxiv.org/abs/2506.04912)
- CAX, JAX cellular automata — [arXiv:2410.02651](https://arxiv.org/abs/2410.02651)
- Local causal states — [arXiv:1801.00515](https://arxiv.org/abs/1801.00515)
- BB(5) = 47,176,870, formally verified — [arXiv:2509.12337](https://arxiv.org/abs/2509.12337)
- Local automaton for the 2D toric code — [arXiv:2412.19803](https://arxiv.org/abs/2412.19803)
- Passive quantum error correction in 2D — [arXiv:2601.20818](https://arxiv.org/abs/2601.20818)

Each is used for what it does, and each is cited where it is used. Nothing is implemented that the
project cannot explain.
