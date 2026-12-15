# Methods

Algorithms, constants and sources. A number without a citation is a placeholder and is marked as
such. Verification of the design document's claims is recorded in
[`research/design-doc-review.md`](research/design-doc-review.md).

## M1 · Atlas

### Rule families

**Life-like totalistic.** Rule = birth set `B ⊆ {0..8}` × survival set `S ⊆ {0..8}`, giving
`2^9 × 2^9 = 262,144` rules, which tile a 512×512 chart. Axes are Gray-coded, so adjacent columns
(birth mask) and rows (survival mask) differ by exactly one condition — this is what makes coastlines
geometrically meaningful rather than a display artefact.

`B0` rules (birth on zero neighbours) flicker the empty universe. The evaluation convention must be
fixed in implementation and documented here; the two-step transform is the default candidate.

**Lenia-lite.** Single-channel continuous CA on an `N×N` torus:

```text
U    = K * A                                   # normalised ring kernel, radius R
G(u) = 2·exp(-(u-μ)² / (2σ²)) - 1
A   ← clip(A + dt·G(U), 0, 1)
```

Chart axes are `(μ, σ)`; each pixel is a short run from a fixed seeded blob. Viable behaviour forms a
thin band — the continuous coastline.

**Probabilistic plane.** Domany–Kinzel `(p1, p2)` phase diagram, shown as an overlay.

### Metrics

| Metric | Definition | Note |
|---|---|---|
| Damage-spreading rate | twin replicas differing in one cell; fit growth rate of Hamming distance and front speeds | report the fraction of runs where damage died — chance resynchronisation inflates the rate |
| Lyapunov profile *(stretch)* | spatially resolved defect growth | unifies competing CA Lyapunov definitions |
| Transient length / period | Brent cycle detection on hashed states, cap `T_max` | hitting the cap yields **undecided** |
| Activity | fraction of cells changing over the last `W` steps | cheap order/chaos proxy |
| Block entropy | normalised Shannon entropy of 3×3 spatial and k-step temporal blocks | |
| Compression complexity | compressed/raw size of the spacetime diagram | algorithmic-complexity *proxy*; the codec is part of the definition |
| Localised-structure score | count and lifetime of components persisting after transient | detects gliders |
| Langton lambda | fraction of non-quiescent table entries | deliberately shown as the cautionary metric: the original edge-of-chaos reading did not survive re-examination |
| Embedding | CLIP ViT-B/32 embedding of a rollout filmstrip | GPU product (#222); powers an alternative layout and similarity search |
| Undecided mass | fraction of runs hitting the budget cap | rendered as hatching |

Every metric carries a bootstrap interval over seeds. The **metric disagreement map** — pixels where
metric-derived classifications disagree — is a first-class layer, because it shows where "chaos" is a
definition-dependent label.

### The sample sweep, as implemented

`crates/ca-sweep` runs the §5.2 protocol per (rule, seed) and emits one JSON line;
`src/computation_atlas/sweep.py` aggregates across seeds (percentile bootstrap, 200 resamples),
classifies, and writes the binary products plus a manifest.

Budgets live in the profile, never in code that hides them:

| Profile | Region | Warm | Max steps | Period cap | Seeds |
|---|---|---|---|---|---|
| `golden` | 4×4, four windows | 8 | 40 | 120 | 11, 23 |
| `sample` | 32×32, four windows | 24 | 300 | 300 | 11, 23, 37, 53, 71, 97 |
| `atlas` | 512×512, whole chart | 4 | 40 | 40 | 11 |

The sample is four quadrants around the landmarks — Life `(15, 8)`, HighLife `(112, 8)`, Seeds
`(7, 0)`, Day & Night `(index_of(456), index_of(472))` in Gray-coded chart coordinates — because no
single 64×64 region contains all four. The product is a 64×64 tile with one quadrant per landmark, so
the output is itself a coarse chart of the same two axes.

What is actually computed:

- **Activity** — mean fraction of cells changing per observed step.
- **Block entropy** — normalised Shannon entropy of 3×3 spatial blocks over up to 8 sampled frames.
- **Temporal entropy** — normalised entropy of each cell's four-frame history over the same frames.
- **Compression complexity** — deflated size over raw size of the bit-packed spacetime diagram
  (deflate at the fast level; the codec is part of the definition, as the table warns).
- **Damage spreading** — twin replicas differing in one cell; growth over the first 16 observed steps,
  plus the fraction of seeds where the damage died.
- **Transient / period** — first repeat of a 64-bit state fingerprint; no repeat within
  `max_steps + period_cap` is `undecided`.
- **Langton lambda** — fraction of non-quiescent rule-table entries, kept as the cautionary metric.

Deferred, with reasons rather than silence: the localised-structure score (needs M2's particle
machinery, #19), the Lyapunov profile (marked stretch in the design), and embeddings (shipped as a
separate GPU product in #222, §5.6; not part of the sample).

Classification order, implemented once in `computation_atlas.metrics.classify`: cap hit → `undecided`;
period 1 with no activity → `static`; short period and low activity → `periodic`; damage dies in a
sparse field → `ordered`; high activity or entropy → `chaotic`; surviving damage in a moderately
entropic field → `complex`; otherwise `ordered`. The cap check is first, so a capped run is never
coloured chaotic (ADR 0003).

Per-seed generators are derived, not sampled from time: FNV-1a over the rule's chart position, a sweep
salt and the seed base, then folded to 32 bits.

### What the atlas ships

The map is drawn from `products/atlas/`: one fp16 layer per colouring (activity, spatial entropy,
compression, damage rate) plus a u8 `classes.bin` whose channels are the class code, the undecided flag
and a disagreement score. Class colouring uses the same tree as the sample, so the map and the published
numbers cannot disagree.

The disagreement score is the fraction of indicator pairs that differ across three cheap, independent
readings — damage survival (≥ 0.5 of seeds died → *ordered*), entropy level (≥ 0.5 → *chaotic*), and
whether the run resolved to a period ≤ 8 (*periodic*). Zero means all three agree; one means every pair
disagrees. It is a disagreement rate, not a confidence.

Undecided cells are hatched in every colouring, so "the cap was hit" never reads as a colour.

### The tile pyramid

The map is also pre-rendered: `src/computation_atlas/tiles.py` writes
`products/atlas/tiles/<colouring>/<level>/<x>_<y>.png` — six colourings (class, the four metrics and
disagreement) over three levels of 128 px tiles. Level 2 is one pixel per cell; each level above it is
the half-resolution parent, box-filtered from the level below, so undecided hatching averages into a
texture rather than disappearing.

The page therefore fetches the tiles for the window it is showing — 17 of them at 1:1, a handful when
zoomed in, a coarse parent first — instead of 2.8 MB of layers, and switching colouring fetches only
that colouring's tiles. The palette is written into the manifest by the pipeline and read back by the
page, so a legend cannot drift from the pixels it labels. `tests/test_tiles.py` rebuilds the committed
pyramid from the committed layers and fails if a single pixel differs (the version hashes pixels,
not deflate output), and a sweep writes its tiles in
the same run as its layers.

### Illumination

The owner chose the full GPU job (#213), so no stratified CPU subsample is shipped. The product is
`products/embeddings/`, written by `python -m computation_atlas.embed` on a CUDA GPU. Method
reference: ASAL, [arXiv:2412.17799](https://arxiv.org/abs/2412.17799) (Artificial Life 31(3),
2025).

**Model and inputs.** `openai/clip-vit-base-patch32` (OpenAI CLIP ViT-B/32), revision
`3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`, licence MIT (OpenAI CLIP repository). Every rule in the
262,144-rule atlas chart gets an 8-frame rollout filmstrip from a 64 x 64 torus, seed 11, 30% soup,
24 warm steps and cadence 8: frames are captured at steps 24, 32, 40, 48, 56, 64, 72 and 80. Each
frame is a binary grid (1 live cell, 0 dead); the eight frames are tiled 4 across and 2 down into
one 256 x 128 image, bilinearly resized to 224 x 224 and normalised with CLIP's image mean and
standard deviation. The 512-d output embedding is L2-normalised.

**Reduction and search.** PCA on the centred 512-d embeddings gives the 2D coordinates in
`embed2d.bin` for an alternative layout and the 16-d compact vectors in `vectors.bin`
(L2-normalised, float16) for nearest-neighbour search. The top two components keep 59.50% of the
variance and the top 16 keep 87.97%. For text-to-rule search, the same CLIP text encoder embeds 12
curated prompts and the job stores the top 20 rules per prompt in `prompts.json`; no text model
ships to the browser. The prompts are `gliders`, `spaceships and moving patterns`, `still lifes`,
`periodic oscillators`, `stripes`, `cell-like blobs`, `chaotic noise`, `explosive growth`,
`ordered crystals`, `traveling waves`, `sparse dots` and `empty space`.

**Product format and cost.** Each binary file has a 16-byte little-endian header `<4sIII` (magic
`CAEM`, version 1, rule count, dimensions) followed by row-major float16 values in atlas chart
order `index = survival_index * 512 + birth_index`. The product directory is 9.46 MB raw (8.46 MB
gzip level 6). The job took 244.5 s wall-clock on NVIDIA GeForce RTX 4060 Laptop GPU (8187.5 MiB,
CUDA 12.8) with Python 3.14.7, torch 2.11.0+cu128 and transformers 5.2.0: model load 7.2 s,
simulation 140.5 s, embedding and filmstrip rendering 78.0 s, PCA 2.5 s, prompts 0.6 s, write
0.1 s. The manifest records the model revision, seed, GPU, timings, file hashes and lengths. The
atlas page reads the product only on demand: the embedding layout button fetches `manifest.json`
and `embed2d.bin` and draws the PCA scatter, the similarity button fetches `vectors.bin` and ranks
the 16-d cosine neighbours of the selected rule, and the prompt button fetches `prompts.json` and
lists the precomputed top 20 for each curated prompt. No request touches `products/embeddings/` on
first load; `docs/performance.md` records the weights and the on-demand fetch sizes.

## M2 · Inspector

Scope: 1D binary CA of radius 1–2. 2D reconstruction is explicitly out of scope.

1. **Domains via epsilon-machine inference.** Causal states over spatial strings with bounded history
   `L = 3..8`, using CSSR or history clustering with a significance test.
2. **Domain filtering.** Run the inferred transducer over the field; mask domain-consistent cells,
   leaving particles and collisions.
3. **Local causal states.** For each cell, take past light cone depth `h` and future depth `f`; cluster
   cells whose future distributions are statistically equivalent. Local statistical complexity is the
   surprise of the inferred state: low in domains, high at particles. Method reference: Rupe &
   Crutchfield, [arXiv:1801.00515](https://arxiv.org/abs/1801.00515), Chaos **28**, 075312 (2018).
4. **Particle tracking.** Connected components → world-lines → velocity, period, collision table.
5. **Damage overlay.** Twin-replica difference field beside the spacetime diagram.

**Verified anchors.**

- Rule 90 reproduces Pascal's triangle mod 2 exactly — unit test against the binomial-coefficient
  parity.
- Rule 18 has a single regular domain `(0Σ)*`: every other site is zero, the rest free. It is a
  *domain* in the literature's sense — an invariant set of configurations, recovered as regions
  separated by walls — not a pattern that holds at one phase across a whole row. Reproduced; the
  measurement is under "As implemented". Sources: Wolfram, *Rev. Mod. Phys.* **55**, 601 (1983);
  Hanson & Crutchfield, *Physica D* **103**, 169 (1997); Cenek, dissertation (2011).
- Rule 110: the ether is `00010011011111`, 14 cells wide, and returns every 7 steps. Both are
  asserted against the ring of 14 in `tests/test_rule110.py`, and a random row reaches the ether
  inside the recorded window. Cook's Figure 5 periods are reproduced for the six common primitive
  gliders: A `(3, 2)`, B `(4, -2)`, C `(7, 0)`, D `(10, 2)`, E `(15, -4)` and F `(36, -4)` as
  signed `(time, displacement)` pairs, measured from a 210-cell, 480-step run (seed 11) and checked
  to be minimal. The table prints displacements as magnitudes; the signed value follows from its
  `(A, B)` column, whose units are `(3, 2)` and `(4, -2)`. B-bar is three B units and E-bar two E
  units, so those rows are not independent tests. G and H are too rare to settle in these runs and
  are not claimed. Source: Cook, *Complex Systems* **15** (2004) 1–40, §3.1 and Figure 5.
- Rule 30: labelled "no known domain decomposition". Do not invent one.

### As implemented

`src/computation_atlas/inspector.py` ships the analytic half only: no UI, no product. Its scope is
narrower than the list above, and it says so at every entry point.

**Domain inference is a periodic-background finder, not CSSR.** A candidate is a period `p` (up to 8)
and a pattern whose fixed offsets hold one value in every row of the observed window, after an 8-row
settle. At least 1/8 of each period must be fixed and at least 1/8 of the window observed. The
invariant is then re-checked independently by `domain_violations`, which re-reads every fixed cell of
every observed row; a nonzero count is a bug, not a tolerance. A rule that does not satisfy it
exactly gets `None`, never a best guess.

Measured on a 128-cell torus over 96 observed rows, from a seeded 50% row (seed 11):

| Rules | Result |
|---|---|
| 0, 8, 32, 40, 64, 96, 128, 136, 160, 192 | `(0)*`, coverage 1.0: the field resolves to the quiescent state |
| 36, 164 | `(0 Sigma Sigma 0)*`, coverage 0.5, zero violations |
| 18 | `None` |
| 30 | `None`, and the report says "no known domain decomposition" |

**Rule 18's `(0 Sigma)*` is a domain, and it is reproduced once it is read as one.** An earlier
version of this section reported a contradiction: the periodic finder returns `None` for rule 18, so
the anchor looked wrong. It was the instrument. In the literature the phrase describes an *invariant
set* of spatial configurations — cells where every other site is zero, the remainder free — and a
rule-18 row is a concatenation of such regions in either phase, separated by walls that move,
annihilate in pairs and perform a random walk [Wolfram, *Rev. Mod. Phys.* **55**, 601 (1983);
Hanson & Crutchfield, *Physica D* **103**, 169 (1997); Cenek, dissertation (2011)]. A detector that
demands one phase at every offset of every row asks for something the literature never claimed.

`infer_phase_domain` tiles each row with both phases, minimising violations first and walls second,
and carries each row's phase frame into the next so a kink's wall does not jump between rows. The
carry is shifted by the phase change the rule itself makes — rule 18's domain flips phase every
step, so comparing rows directly would spend the criterion on a global flip — and it only chooses
among tilings with the same violation and wall counts. It accepts a window only when no forced cell
is broken and the worst row spends at most 1/8 of its width on walls. Measured over 249 observed
rows (seed 11, 8-row settle):

| Rule | Walls/row at 128 / 256 | Worst row | Violations | Read as |
|---|---|---|---|---|
| 18 | 3.08 / 6.12 | 7.8% | 0 | `(0 Sigma)*` regions around a wall gas |
| 36, 164 | 4.00 / 8.00 | 3.1% | 0 | domain agreed by both detectors |
| 30 | 42.00 / 86.21 | 45.3% | 0 | no domain: a third of the row is wall |
| 54, 22 | 37.46 / 73.97, 32.80 / 66.06 | 43.0% | 0 | no domain |
| 0 | 0.00 / 0.00 | 0.0% | 0 | quiescent |

Zero violations is not a decomposition on its own: the tiling can wall off everything, which is
exactly what rule 30 does. The wall budget is what separates a domain with particles in it from no
domain at all — rules 18, 36 and 164 need 1.8-7.8% of a row, while rules 30, 54 and 22 need 26-45%.

The walls thin with time, as an annihilating gas should: over ten seeds at 256 cells, 14.8 walls per
row at `t = 16`, 8.8 at 64, 6.6 at 128, 4.2 at 256.

**The spatial epsilon-machine learns the mixture, not the domain.** `spatial_machine` clusters
spatial histories of bounded length by the distribution of the next symbol, merging with a G-test at
`alpha = 0.01` and leaving histories seen fewer than 64 times undecided. On rule 18's whole attractor
at `L = 4` it reports 5 states, which is the right answer for a field that is two phases plus walls;
on rule 30 it reports 2. On a row drawn from an exact `(0 1)*` language the same code reports 2
states and a 2-symbol cycle, which is the check that the inference works when the field really is a
single deterministic domain. Counts are reported per seed rather than once: rule 18 gives
5,5,5,5,5,5,7,7,5,5 over ten seeds (interval 5.0-5.8), the finite-data spread a single run hides.

**The panel ships a product, not a live inference.** `python -m computation_atlas.panel` writes
`products/inspector/panel.json` for rules 18, 30, 36 and 110 at 128 x 96 with the seed inside the
document (rule 110's entry uses its own 210 x 480 window); the page decodes it and nothing else. Bits travel as base64 of packed rows (low bit first,
padded per row) and complexities as one byte per cell, both stated in the file's own `encodings`
block. The fourth pane is the twin-replica difference: the same rule from the same row with one cell
flipped, differenced row by row. The residue pane is the domain's *unexplained* part — for a periodic
domain the cells the pattern does not explain, for a region domain the wall columns — and it is
`null`, with a sentence saying so, when there is no domain: rule 30 shows an empty pane and no
particle list rather than an invented one.

**Rule 110 ships the ether domain, its glider catalogue and its meetings.** Its panel entry uses
the reference window (210 cells, 480 steps, seed 11) so the slow F glider can repeat three
times. The ether `00010011011111` (14 cells by 7 steps, drifting 4 cells per step) is recovered
by exact ether runs of at least 10 cells at some phase; cells outside every such run form the
residue pane. Glider periods are measured by a repeat test on a 16-cell window: A (3, 2),
B (4, -2), C (7, 0), D (10, 2), E (15, -4) and F (36, -4), with velocities as displacement over
time. Tracks link same-type detections across rows, allowing short gaps. The interaction table
records end-to-start meetings between different glider types in the recorded window and names
no collision outcome. With seed 11 the ether covers about 73% of cells, all six primitive types
appear, and the tracker reports 45 tracks and 2 meetings; G and H stay unclaimed.

The document also carries the wall statistic and the shuffled-time null it is judged against, at
the window and period it was measured at: rule 18 ships its twenty real counts, its twenty null
counts and the rate they imply -- 4.75 events per window against 0.45, no null of twenty
reaching the real mean at `alpha = 0.05`, and the page prints the per-seed range beside the
mean (2 to 8 against 0 to 2) so twenty seeds are not summarised into one number. The page
prints that rate because the criterion is
"no spurious particles above the stated false-positive rate", and a rate kept in a document
cannot be checked against the picture beside it. A rule whose walls never hold and then move
ships the payload too, with zero events and every null matching: that is how rule 36's page says
no wall does, instead of saying nothing. The calibration is forty tilings of the window, so the
product now takes 60 s to rebuild where the fields alone took 1.5 s; the byte comparison is
unchanged and still runs on every test.

**Particles need a domain to exist first.** Connected components of an unfiltered field are the
chaotic sea: rule 30's raw field is one component 256 rows tall. A `Report` therefore reports tracks
(lifetime and drift) only when it also has a domain to filter with, and reports none otherwise. Both
detectors count: a periodic domain removes its fixed cells, a region domain leaves its wall columns
and any broken forced cell, and `filtered_field` is the one function either half calls — a page that
filtered differently from the headless report would be two answers to the same question.

The tracks a region domain leaves are kinks. Tiling every row independently gives 294 tracks over
the 249 observed rows at 256 cells, seed 11, but only 40% of a row's walls land within one cell of
the row above: the optimiser picks a different frame above and below a kink, so the mask jumps even
where the pattern does not. Carrying the frame raises that continuity to 99.5% without changing the
wall count (6.12 per row, worst 7.8%), and the residue becomes 28 tracks, 18 of which last at least
eight rows and several span the whole window. The kinks are persistent objects, not tiling noise.

Most of them are not periodic: the walls perform a random walk, so only 4 tracks measure a period
and 2 of those are long-lived. `particle_count` therefore reads zero on rule 18, and it should: it
wants one drift for a whole track, and a wall that stands still and then jumps has none. At the
panel's 128 x 96 window the same filter leaves 12 tracks, 7 of them long-lived; the one-side mask
leaves 25 at 256 cells against the page's 28, so the two readings no longer differ by an order of
magnitude. Spatial periods and the collision table are #50.

**Rule 18's particles are walls that hold still and then move.** `wall_events` counts the transition
`particle_count` cannot express: a wall whose displacement is zero for eight consecutive rows and
nonzero on the next, matched to the nearest wall within three cells on the ring. Every seed carries
them -- twenty seeds at 96 x 64 give a mean of 2.75 events (min 1), at 128 x 96 a mean of 4.75 (min
2) -- and a shuffled-time null can actually be evaluated here, unlike on the panel's residue: the
tiling needs only the period, which the null keeps, so the same statistic on shuffled rows falls to
0.35 and 0.45 and no null of twenty reaches the real mean at either size. So the claim rule 18 was
missing is not a periodic particle but a wall that holds and then moves, which is what its kinks do.
`particle_count` is unchanged: the two statistics answer different questions, and the panel
reports both -- the periodic tracks it always drew, and the wall count with its null.

**The wall statistic is not rule 18's signature.** Sweeping every elementary rule at 96 x 64 with
twenty seeds, 64 tile as two-phase regions and 17 of those separate from shuffled time at
`alpha = 0.05`; ten do so with a mean of at least one event per seed -- rules 2, 16, 24, 66, 130,
144, 146, 152 and 194 beside 18, at 1.4 to 3.7 events per window against nulls of 0.0 to 0.35. The
other seven pass on counts below one per seed, which is one or two seeds carrying every event, and
are not evidence of anything. So `wall_events` finds persistent kinks wherever a region domain
exists, which is what it is for; it does not pick rule 18 out of the family, and the page's
sentence is a statement about the panel's window rather than about the rule alone.

**The Rule 90 oracle fixes its own geometry.** One cell on a 65-cell torus for 32 steps: cell `d` at
time `t` is `C(t, (t+d)/2) mod 2` when `t+d` is even, and zero otherwise. A random row would test
nothing: from 50% soup on a 256-cell torus, rule 90's density reaches zero within 128 steps.

**Local causal states** cluster each cell's past lightcone (depth 2) by the distribution it induces
over the next row, merging classes with a G-test at `alpha = 0.01`. Cells observed fewer than 8
times get state `-1` and are counted as `undecided`, never assigned to a state.

**The heatmap marks particles, and the measurement says by how much.** `state_separation` compares
mean local complexity on the kink mask — each tiling wall and its neighbours — with the mean
everywhere else, then compares that ratio with the same mask rotated against the complexity field.
This measurement tiles each row on its own; the residue above uses the carried frame.
The rotation keeps each row's wall count and spacing and breaks only the alignment, and `separates`
is `ratio > null_ratio`: a ratio the best rotation matches is not a separation. Over 249 observed rows
at 256 cells, seed 11: rule 18 gives 2.14 bits on the mask against 1.62 elsewhere (ratio 1.32, best
rotation 1.22), and rule 36 gives 3.50 against 0.85 (ratio 4.14, best rotation 2.94). Both hold
across six seeds — rule 18 by 5-9%, rule 36 by 30-100%.

The mask has to be wider than the wall index, and that is a limitation of the heatmap rather than of
the tiling. With the wall cell alone rule 18's ratio is 1.24 against a rotation null of 1.38, so it
fails on all six seeds (0.88-0.91 of the null): a phase flip is a boundary between cells, and the
defect sits on both sides of it. `tests/test_inspector.py` pins the one-cell failure so it cannot be
quietly repaired by widening the mask further. Rule 30 gets `None`, because its tiling walls off a
third of every row and a ratio over that would measure the absence of a decomposition.

**Particles are chained per-row blobs, not connected components.** A component merges everything that
ever touches, which erases exactly the collisions this module exists to report. Each row's maximal
runs are linked to the next row by mutual nearest centre within 1.5 cells; a 1:1 link continues a
track, two or more sources merging into one blob is recorded as a merge, and one blob producing two
or more continuations is a split. Periods are measured, not assumed: the smallest `(time, space)` for
which the track's cell set repeats exactly, searched up to 32 rows. No repetition within the cap is
`period = None` — undecided, never a period of one.

**Null calibration, with the statistic named.** The statistic is `particle_count`: tracks of lifetime
at least 8 rows whose period was measured. Over 20 seeds, at 96 cells by 64 rows:

| Rule | Real mean | Null mean | Nulls reaching the real mean | Verdict |
|---|---|---|---|---|
| 18 | 22.85 | 3.40 | 0 of 20 | separates, passes at `alpha = 0.05` |
| 30 | 3.95 | 0.95 | 0 of 20 | separates, passes — informational only, rule 30 has no particle claim |
| 36 | 3.70 | 4.55 | 15 of 20 | **does not separate**, reported as no particle claim |

The false-positive rate is a permutation test on counts. "Any track at all" was tried first and
rejected: on a field with real density, shuffled rows still contain blobs, so it scored 20 of 20 and
meant nothing. Rule 36 is the useful negative control — it has a domain and plenty of tracks, and
still earns no particle claim, which is the behaviour ADR 0003 asks for.

**Complexity-state counts carry a bootstrap interval over seeds** (percentile, 200 resamples, the
same routine the atlas uses), so a state count is quoted with its spread rather than as a bare
integer.

## M3 · HashLife

A level-`k` node covers `2^k × 2^k` cells, stores four children, a population count and a cached
`result`: the centre `2^(k-1)` square advanced `2^(k-2)` generations. Canonical hash-consing means
each distinct subpattern is computed once.

- Variable time step: advance `2^j` generations at once, with the step size shown.
- Level-of-detail rendering: a node smaller than a pixel renders as population density.
- Tree view: sharing ratio (nodes vs nominal cells).
- Rule-agnostic leaf table (4×4) so other Life-like rules run, and the atlas can launch a rule here.
- Import RLE and macrocell; curated library of gun, breeder and metapixel array.

**Validation.** Differential against the naive stepper on random soups and standard patterns; golden
generations from Golly captured as fixtures (Golly is GPL-2.0-or-later and is used only as a
black-box oracle); property tests for canonicalisation, population conservation and glider
translation. The OTCA metapixel is a 2058×2058 pattern emulating one cell — a 2048×2048 cell with 64,691 live
cells and period 35,328, built by Brice Due in 2006; LifeWiki was checked on 2026-12-14.

**Memory.** Arena allocation with generation-based GC, a hard node cap, and a visible memory gauge.
Chaotic soups are the honest benchmark: HashLife degrades to near-naive speed there.

**As implemented (engine only).** `crates/ca-core/src/hashlife.rs` holds the canonical quadtree, the
memoised step and the rule-agnostic 4×4 leaf case, transcribed from Rokicki's `nextGeneration`
(Tomas G. Rokicki, "An Algorithm for Compressing Space and Time", *Dr. Dobb's Journal*, April 2006).

The differential tests pad the reference torus by the number of generations being compared, so the
wrap cannot reach the compared window inside those generations: on a 24×24 soup at 30% density
(seed 12345) over 16 generations the two engines agree cell for cell, and the populations agree with
them. Still lifes keep their population exactly over 32 generations; a glider returns to its own
shape after four generations and not after two; equal subtrees canonicalise to one node id; a step
that would pass the node cap returns an error naming the cap and the number of hits rather than
silently exceeding it.

**Glider translation is measured against a still life, not against the root.** A compressed step
returns the centre half of its root and the engine rebuilds that root before every step, so a
cell's coordinates are not comparable between calls. `tests/hashlife_tests.rs` puts a block beside
the glider and treats the block's own shift as the frame's shift: what survives subtracting it is
one cell diagonally per four generations, two per eight. The block is out of reach in both cases,
so it cannot be perturbed within the generations measured.

**The benchmark names the slow case.** `crates/ca-core/examples/hashlife_bench.rs` measures a glider
(`2^20` generations in about a millisecond) and chaotic soups at 64, 128 and 256 cells; the table,
and the machine it was taken on, are in `docs/performance.md`. The soups are near-naive, and the
reason is the tree rather than the rule: a compressed step is only usable when the whole pattern
fits inside the centre half of its root, and a 128-wide chaotic soup fits nothing above a single
generation, so `step` falls back to the sparse sweep.

**Golly's golden generations pass.** Three fixtures in `crates/ca-core/tests/golden/` are Golly's
own output, committed as it wrote them: a glider at generation 4, the R-pentomino at 1103 and acorn
at 4096. They were captured on 2026-11-28 with Golly 4.3's batch binary,
`bgolly -h -m <generation> -o <file>.mc <pattern>` — hashing on, macrocell out — and the glider and
R-pentomino pattern files are the three lines the test spells out. Each fixture is read back through
the engine's own macrocell reader and compared with the engine's own run, cell for cell after
translation, at the generation the file records. The populations are checked against the counts
Golly printed while capturing rather than against the engine's own: 5, 116 and 744. Golly is
GPL-2.0-or-later and is used only as a black-box oracle — no Golly code is linked, vendored or
translated, and a fixture is text the test reads, not code it runs. Regenerating one is a deliberate
commit that records the command above. Acorn stops at 4096 because past it its spreading gliders
outgrow every step its remaining generations allow, and the fallback is a sparse sweep of a million
cells per generation: correct, and minutes of it in a debug build.

**A compressed step needs room for the pattern to grow.** `next_generation` returns the centre half
of the root, so a live cell that ends up outside that half is dropped. The first version of the
step only asked whether the pattern was somewhere inside the half, which leaves no margin at all;
the Golly goldens caught it. Acorn at generation 4608 is about a thousand cells wide, it was stepped
512 generations inside a 2048 root, four escaping gliders crossed the edge of the centre half and
were lost, and the population stayed twenty cells short from generation 5120 on. A step is now taken
only when the pattern is no wider than the step itself, and `rebuild` centres the pattern inside the
centre half rather than the whole root, which gives `(half - width) / 2` cells of slack per side.
That covers a frontier moving at Life's c/2 speed limit for the whole step. The R-pentomino at two
generations is the same bug in miniature — five cells where the reference has seven — and is pinned
by its own differential test. The cost is honest and visible: a pattern too large for the step that
remains falls back to the dense one-generation sweep, which is why the acorn golden stops at 4096.

**The zoom UI.** `crates/ca-wasm` exposes the tree itself: `hl_input` and `hl_load` for a pattern,
`hl_load_macrocell` for a Golly file, `hl_step` for the variable time step, `hl_view` for a
level-of-detail window in which each byte is the population of the node that pixel covers, and the
node count, cap and cap hits for the gauge. The page renders at level `floor(log2(cells per pixel))`,
so a node smaller than a pixel draws as its density and a metapixel-sized pattern stays legible when
zoomed out. The module's node cap is 4,194,304; the 2×2 metapixel array uses 987,560 of them. Read as
a macrocell it costs about 69 MB of module memory, against the 102 MB measured when the same tree
was loaded from a cell grid — the grid alone is 38 MB of bytes the tree does not need. The gauge
shows the fraction used, so the heaviest exhibit states its cost instead of hiding it. The module
runs in a worker, so the array's load blocks that thread rather than the page: the
readout, each step and each window are messages, and the tree never leaves the worker's memory. A
browser that cannot start a module worker falls back to the module on the page's own thread — loaded
lazily, so nothing pays for it otherwise — and the status line says so, because the freeze then does
reach the page. The reader's own cost against the grid loader is measured in `docs/performance.md`.

Spacing the four copies one 4096-square apart is what halves that. Edge to edge, copies of a
2058-cell unit cell sit at different phases of the quadtree — 2058 is not a power of two — so no
subtree is ever equal and the array costs 2,307,268 nodes and about 274 MB. At a power-of-two
spacing the quadrants do match, but only partly: the engine centres every pattern in its root, so
two copies still share a quadrant and the saving is 2.7× rather than the 4× a perfect alignment
would give. Both numbers are measured against the built module, one fresh instance per pattern,
because wasm memory never shrinks and a shared instance would report the peak of whatever ran first.

**The arena and the index were packed after that.** A node is 32 bytes rather than 40: the level is a
`u8` and the memoised result is a bare id with a sentinel, where `Option<NodeId>` spends eight bytes
for four. The index is an open-addressed table of ids whose key is the node's own four children — 4
bytes a slot against a `HashMap` entry's 24, about 8 MB on the array instead of 50. Four children fix
a node's level, so dropping the level from the key is sound, and
`the_index_finds_every_interned_node` is the check: it walks every node after sixteen generations and
demands each one back from the index, which fails if two nodes ever shared a key. The array went from
279 MB to 102 MB with the node count unchanged at 987,560. `memory_bytes` reports what the arena and
the index hold, and `a_node_and_its_index_slot_cost_at_most_forty_bytes` pins it at forty bytes a node
or fewer — thirty-two for the node, the rest index slots — over a 64×64 soup stepped 32 generations,
so a field added to `Node` or a key put back into the index fails a test rather than a paragraph.

**The writer.** `writeMacrocell` emits the same M2 format the reader accepts, and the tests
round-trip the whole 2058-square metapixel through it cell for cell (2.4 s, 30k nodes). The leaf
format is not guessed: the tests carry Golly's own 57-byte export of a glider, committed unmodified
by the IOCCC 2019 entry *dogon* (`ioccc-src/winner`, `2019/dogon/glider.mc`) — the only
Golly-written `.mc` reachable from here — and assert that our writer produces that leaf byte for
byte, and that our reader turns Golly's file back into the glider it drew. Golly's file differs from
ours only in its `#C` comment and the extra root node it pads the pattern into, which records where
the pattern sat in its universe and not a difference in the format. The writer canonicalises the
rule string, because the published metapixel RLE spells it `b3/s23` and a macrocell is read by
programs that expect `B3/S23`; the engine's reader refuses a `#R` that disagrees with the rule it was
opened with, rather than drawing the pattern under a rule the file did not name. The step control offers
powers of two because a compressed step is one, the tree view reports nodes against `4^level`
nominal cells, and the URL carries the pattern, generation, scale and origin, so a view is
shareable.

RLE is parsed in the page and written straight into the module's memory; a macrocell is not
flattened at all. The reader lives beside the tree in `crates/ca-core/src/hashlife.rs` and
`hl_load_macrocell` takes the text, so the file's own quadtree becomes the engine's — the array is
38 MB as a byte grid and 1.7 MB as an M2 file. Two pattern files ship as fixtures and are asserted
cell for cell by the tests: the Gosper glider gun (36 cells) and Riley's breeder (38 cells in 135×41,
quadratic growth), with the OTCA metapixel — Brice Due's 2058×2058 unit cell of 64,691 live cells,
quoted from the LifeWiki pattern collection — tiled into the 2×2 array the nested-structure zoom is
about. The array is 6154×6154 with 258,764 cells, one copy per 4096-square; at 640 pixels across
6154 cells a pixel covers a node, so four metapixels read as four densities and zooming in resolves
each one into its own structure. The array's macrocell is generated at build time from the published
RLE (`npm run build:fixtures`), which keeps the published pattern the source of truth and keeps
derived text out of the repository. The reader is pinned to the grid loader rather than trusted: a
Golly glider through both paths builds the same arena node for node, and the page's own test pins the
array at the 987,560 nodes the grid path built.

## M4 · Stress Lab

**Toom's rule (NEC majority).** A cell takes the majority of itself, its north and east neighbours;
perturb each cell with probability ε. Toom's 1974 result: the stored bit survives for a
thermodynamically long time below a threshold. Contrast with symmetric majority, which loses it.
Confirmed formulation in Gács's exposition and Toom's own review
([arXiv:2306.13226](https://arxiv.org/abs/2306.13226)).

**Domany–Kinzel.** 1D probabilistic CA on `(p1, p2)`; the critical line separates active from
absorbing phases. At the `(1+1)`-dimensional directed-percolation point the density decays as
`ρ(t) ~ t^(-δ)` with `δ = 0.159464(6)`, alongside `β = 0.276486(8)` and `ν∥ = 1.733847(6)`. The design
document's "about 0.16" is correct to two significant figures. Fit with finite-size tolerance and
publish the system sizes.

**Bond and site directed percolation sit at named points.** Bond DP is the line `p2 = p1(2 - p1)`,
critical at `p1 = p_c = 0.644700185(5)`, which is `(p1, p2) = (0.644700185, 0.873762040)`; site DP
is `p1 = p2 = 0.70548522(4)`. `p_c` is non-universal, and these are the `(1+1)`-dimensional
square-lattice values from Jensen's low-density series, J. Phys. A **32**, 5233 (1999),
[arXiv:cond-mat/9906036](https://arxiv.org/cond-mat/9906036); the mapping onto `(p1, p2)` is
Hinrichsen, Adv. Phys. **49**, 815 (2000). The bond point is easy to mis-state as `(0.5, 0.75)`,
which is below the transition: a probe that ran there returned an absorbing lattice rather than a
decay.

### As implemented

`src/computation_atlas/stress.py` writes `products/stress/panel.json`; `site/stress.html` decodes it
and draws three panels. Nothing is computed in the browser, so a figure and the committed bytes
cannot disagree.

**A lattice is one integer.** One bit per cell, so an update is a handful of shifts and masks on an
`L^2`-bit integer instead of a Python loop over cells, and the cost per step does not depend on the
lattice area. That is what makes a pure-Python sweep affordable: the whole product takes about 40
seconds, which is also what the staleness test costs.

**Noise is exact, and the grid says so.** A mask whose bits are independently one with probability
`m/2^k` is built by bit-slicing `k` random words and comparing the sliced value against `m`, so the
noise grid is dyadic — `1/64, 1/32, 1/16, 3/32, 1/8, 1/4` — and every value is exactly
representable. A decimal grid would have forced either per-cell sampling or a probability the
document would have had to round while claiming not to.

**The stored bit is lost when fewer than half the cells still hold it.** A run that reaches the cap
is a lower bound: the document carries `capped` and the page draws it on the cap line, never as a
lifetime. Measured at 8, 16, 32 and 64 cells, cap 5,000, seeds 11, 23 and 37 (medians; `>=` marks a
run that reached the cap):

| ε | NEC 8 | 16 | 32 | 64 | 4-neighbour 8 | 16 | 32 | 64 |
|---|---|---|---|---|---|---|---|---|
| 1/64 = 0.0156 | >=5000 | >=5000 | >=5000 | >=5000 | >=5000 | >=5000 | >=5000 | >=5000 |
| 1/32 = 0.0313 | >=5000 | >=5000 | >=5000 | >=5000 | >=5000 | >=5000 | >=5000 | >=5000 |
| 1/16 = 0.0625 | >=5000 | >=5000 | >=5000 | >=5000 | 807 | >=5000 | >=5000 | >=5000 |
| 3/32 = 0.0938 | 544 | 445 | 561 | 2388 | 110 | 409 | 471 | 370 |
| 1/8 = 0.125 | 16 | 56 | 121 | 103 | 49 | 51 | 84 | 82 |
| 1/4 = 0.25 | 6 | 11 | 14 | 18 | 12 | 9 | 10 | 13 |

What the table supports, and what it does not:

- At 1/16 the NEC runs reach the cap at every lattice while the four-neighbour rule loses the bit at
  8 cells after 807 steps: same noise, same page.
- At 3/32 the NEC lifetime climbs with lattice size (544, 445, 561, 2388 — the 16-cell dip is one
  seed) while the four-neighbour rule is flat (110, 409, 471, 370). That is the scaling difference
  the theorem is about, not a speed difference.
- At 1/8 and 1/4 both rules collapse, and NEC is the faster loser (16-121 against 49-82 at 1/8).
  Toom's result is a survival statement, not a speed statement, and the panel says so rather than
  hiding the regime.
- A finite lattice cannot prove a threshold. The table shows where lifetimes stop growing with `L`;
  what makes that a threshold is the quoted theorem, and the page labels it as quoted.

**The contrast rule is the four-neighbour majority, not the five-cell one.** Including the cell's own
value gives a different rule, one with a threshold of its own, and it outlasts NEC at 1/8. The design
document's "plain majority of neighbours" is the symmetric rule without self, with a 2-2 tie broken
by a fair coin: a full row of ones is all ties, so the interface wanders and the bit is lost.
`tests/test_stress.py` pins that tie-break, because removing it would quietly change the rule.

**The phase diagram is a measurement at one size.** Active fraction over the 17 x 17 `(p1, p2)` grid
at `L = 256` for 400 steps with seeds 11 and 23. The boundary is the contour where the active
fraction crosses one half. It passes within one grid step of the bond point (0.625, 0.8125 against
0.6447, 0.8738) and through the site point's row (0.6875, 0.6875 against 0.7055, 0.7055). The two
literature points are ringed on the page, and the page says they are quoted, not proved by a
256-cell lattice.

**The decay is measured in the equivalent bond process.** `(p1, p2)` on the 1/16 diagram grid would
round `p_c` by 0.02, which is far off criticality; the bond process takes `p` as a single
probability, so `p = 2641/4096 = 0.6447754` is within 7.5e-5 of the quoted value. 32 seeds per
lattice, `L = 512` and 1024, 4,000 steps from a 50% row; the fit is the log-log slope of the density
**averaged over seeds**, not the average of per-seed slopes, because one ring is a single correlated
sample and its own slope is nearly meaningless. The interval is a percentile bootstrap over seeds
(200 resamples).

| L | δ̂ | 95% interval | verdict |
|---|---|---|---|
| 512 | 0.180 | 0.139 - 0.216 | consistent |
| 1024 | 0.136 | 0.115 - 0.155 | consistent |

The two lattices straddle the quoted `δ = 0.159464(6)`, which is what a finite-size estimate at this
ensemble size looks like; neither is a claim to the quoted precision. The tolerance is stated as
`±0.05` because 4,000 steps cannot resolve six decimal places — the band is set by what the run
resolves, not by the precision of the value it is compared with. A run that absorbed inside the
window yields no fit and is reported as undecided.

**Noise overlay: what the statistic is.** `src/computation_atlas/noise.py` writes `products/noise/`,
a manifest plus four 16,384-byte survival grids; the atlas page interpolates them and never
simulates. A rule's survival is measured on a 16 x 16 torus for 24 steps from a soup, each cell's
state flipped independently with probability ε. The statistic is the density-normalised excess
neighbour agreement

`C_n = (agree - baseline) / (1 - baseline)`, with `baseline = ρ² + (1 - ρ)²`,

where `agree` is the fraction of four-neighbour pairs in the same state and `ρ` the final density.
A uniform field and a random field at any density both read 0 by construction, and a perfect sparse
still life reads 1. Raw excess agreement was rejected because density dominates it: the same still
life scored 0.03.

**How much of the chart is measured.** 128 x 128 samples over the 512 x 512 chart — every fourth
index, each sample drawn over the 4 x 4 cells it stands for. Four stored levels,
ε ∈ {0, 1/64, 1/32, 1/8}; the slider interpolates linearly between them and counts in 1/1024, so
every position is an exact dyadic rate. One soup (seed 11) and one noise realisation per step (seed
23) are shared by every rule: common random numbers, so a difference between two rules is not a
difference between two random draws. The full 512 x 512 chart was rejected as unaffordable — the
nibble kernel costs about 60 µs per step, which is half an hour of sweep against 2.5 minutes.

**Collapsed means below 0.10 excess agreement.** At ε = 0 that is 66% of rules, at 1/8 it is 88%.
The page states both numbers rather than implying that most rules have structure to lose: most
Life-like rules are already uniform or noise-dominated with no noise at all. Collapsed cells are
hatched as well as darkened, so the distinction does not depend on colour.

**Hierarchical error correction (pedagogical).** Concatenated-majority tower: a block of three cells
encodes one cell at the next level, and blocks of those encode the next again. Five levels, leaf
error rates 0.01, 0.05, 0.1, 0.25 and 0.4, 1000 trials, seed 41. The recursion is `p' = 3p² - 2p³`,
the probability that at least two of three inputs are wrong; the page also measures the built tower
by counting wrong nodes at every level, and the two agree within sampling error (at ε = 0.1:
0.0280 against 0.0274 at level 1, 1.6e-5 against 2.2e-4 at level 3). Below 1/2 the recursion has a
stable fixed point at 0, above it one at 1: the gate is its own threshold.

**No threshold is claimed for the tower.** 1/2 is the fixed point of `3p² - 2p³`, not a noise
tolerance for any automaton, and the page says so in the panel and again in the caption. The analogue
assumes independent leaf errors and a shallow tree; Gács's 1D construction has to survive errors that
arrive correlated inside a cellular neighbourhood, which is why it is far more intricate and why
nothing here is a claim about it.

**Frontier context (cited, not implemented).** Gács (1986, 1989) built reliable 1D computation from
hierarchical self-simulation. A local automaton for the 2D toric code
([arXiv:2412.19803](https://arxiv.org/abs/2412.19803), Quantum **10**, 2125, 2026) applies the
Tsirelson/Gács lineage to quantum error correction, and a 2026 dissipative QCA
([arXiv:2601.20818](https://arxiv.org/abs/2601.20818)) gives passive quantum error correction and
computation in two dimensions. The app explains how the classical idea scales; it implements neither.

## M5a · Forge

Reference: Miotti, Niklasson, Randazzo, Mordvintsev,
[arXiv:2506.04912](https://arxiv.org/abs/2506.04912) (ISAL 2025, doi:10.1162/ISAL.a.882). Each gate
holds a distribution over the 16 two-input Boolean functions during training, is relaxed for
gradients, and is hardened to a pure Boolean circuit at inference.

Offline training with JAX/CAX ([arXiv:2410.02651](https://arxiv.org/abs/2410.02651), ICLR 2025; MIT
licensed, speed-ups up to 2,000×) or PyTorch. Export hardened circuits as JSON: gate list, wiring,
channel layout. In the browser: circuit DAG viewer, bit-sliced execution, damage/asynchrony controls,
gate-pruning view.

**Validation.** Hardened output matches the training-time hard forward pass exactly; the Life-recovery
circuit matches `B3/S23` on all 512 neighbourhood configurations.

## M5b · Verifier

Reference: the bbchallenge Collaboration, *Determination of the fifth Busy Beaver value*,
[arXiv:2509.12337](https://arxiv.org/abs/2509.12337) — `S(5) = 47,176,870` proved in Coq (now Rocq),
enumerating 181,385,789 machines; STOC 2026, doi:10.1145/3798129.3806376.

Pipeline: untrusted deciders (cycler, translated cycler, bouncer) emit certificates; a minimal
checker validates by independent replay and shares no code with the deciders. Outcome classes:
`halts (n steps)`, `certified non-halting`, `heuristically non-halting`, `undecided` — the last two
are never collapsed.

**Validation.** `S(2)=6`, `S(3)=21`, `S(4)=107` by exhaustive search; the BB(5) champion halts after
47,176,870 steps; certificates pass the checker on a labelled set and fail on mutated certificates.
Machine strings are taken from the bbchallenge wiki and checked there before use. The Antihydra
string quoted in the design document did not match the wiki and has been replaced by the wiki's
`1RB1RA_0LC1LE_1LD1LC_1LA0LB_1LF1RE_---0RA`; every string in the product now round-trips through the
parser to exactly the text the wiki publishes.

**As implemented.** The champion's 47-million-step replay is a differential test rather than a
default one: it costs about half a minute of CPython, and the mirror walks the same machine in under
a second, so the two step counts are compared where the mirror is built and the default suite still
runs in one pass. The product's committed `champion` record is the producer's own run, and the
default suite checks that record against the quoted value.

`src/computation_atlas/verifier.py` holds the deciders and the search,
`src/computation_atlas/checker.py` the checker: its own parser and its own stepper, no import from
the decider module, so a bug in one cannot hide in the other. The search enumerates machines in
define-on-visit tree normal form — the first transition is fixed to `1RB` and every state is
introduced the first time it is reached — which is 121 two-state, 16,549 three-state and
2,943,669 four-state machines, each yielded once. Over those it reproduces `S(2)=6`, `S(3)=21` and
`S(4)=107`; the champion `1RB1LC_1RC1RB_1RD0LE_1LA1LD_---0LA` halts after 47,176,870 steps. The
search space was overstated until #129: the halting branch was emitted once for each symbol and
direction and ignored both, so a machine that halts on the first undefined transition was enumerated
four times and counted four times. The repetitions were a smaller share of each larger tree — 166 to
121 at two states, 20,686 to 16,549 at three, 3,495,618 to 2,943,669 at four — while the halting
count was exactly four times too large in all three: 60 to 15, 5,516 to 1,379, 735,932 to 183,983.
Every other class is unchanged, because a duplicate was decided the same way twice.

Every machine lands in exactly one class, and the product records the counts. At four states:
183,983 halt, 513,705 are certified, 1,162,121 are heuristic and 1,083,860 are undecided. At two:
15 / 31 / 13 / 62, at three: 1,379 / 3,533 / 4,640 / 6,997. A verdict is *certified* only when the
checker accepted the certificate; a *heuristic* guess carries no certificate and is never promoted
to one, so it stays visibly weaker. *Undecided* means the 256-step cap was reached with a written
span wider than 64 — it is a limit of this search, never a claim that the machine runs forever. A
bouncer is counted as the confined subset of the cycler (span at most 8) rather than as a fourth
verdict, because every exact cycle in this space is narrow.

Two things the checker caught in the deciders, both fixed rather than suppressed: a `start` recorded
at the wrong step, so the two configurations compared were one transition apart, and a bounded
certificate for a machine marching right forever. It also forced a third correction: a cycle
certificate must name the *smallest* period, since a multiple of the true period replays just as
well and would certify nothing. The labelled set (seed 97, fifteen machines spanning all three
kinds) has every certificate accepted and every mutation refused — a step count off by one, a
shift off by one, a period off by one, and a kind relabelled as a translation. A shifted start is
not among the mutations: a true cycle is true from any phase, so that mutation would have been a
test of nothing.

**Cryptids.** Four quoted machines whose halting problem is tied to an open problem — Bigfoot
(BB(7)), Antihydra, Lucy's Moonlight and Space Needle (BB(6)) — are run for the same 256 steps and
reported as what that run is: a guess with no certificate, next to the wiki's own words about each
one. The page says in the same row that the run proves nothing about halting, because a cryptid is
quoted precisely because nobody knows. This is an exhibit of the classification, not a search: the
six-state space is not enumerable here, and nothing in the product counts a cryptid as decided.

**The growth is measured, and drawn.** Each cryptid also runs for a billion transitions on the array
tape, sampling the written span at each decade from 10³ to 10⁹: 48,827, 44,298, 105,360 and 3,248
cells at the last sample, and none of them halted. Each sample also records the span it gained since
the one before, so the row can say where the growth is and not only that there is some: the fastest
decade is the last for all four (+33,373, +30,150, +79,604 and +1,585 cells). The gain is about three
times the previous decade's for the first three and nearly twice for Space Needle, so nothing has
levelled off inside the budget — which is a statement about a billion steps and not about halting.
The row draws the span against a log step axis and carries the same numbers in its `aria-label`,
including that fastest decade, so the chart adds a picture to the sentence rather than replacing it —
a reader without the chart still gets every number. A second small chart draws the span gained in
each decade as bars, with the mirror's last decade hollow like its point, so the growth rate is a
picture too and the numbers are again in its `aria-label`; a decade that gained nothing is a bar of
zero height, never a bar omitted. Growth is the shape of the walk and not a proof:
the sentence beside the chart still says a billion steps decide nothing. The budget is written into
the product (`cryptid_steps`, `cryptid_samples`) so the figure cannot outlive the run that produced
it, and a machine that halts inside the budget is recorded as halted rather than as growth.

**The ladder has been carried to 10^10.** `crates/ca-cryptid` is the same walk without the
interpreter's per-transition cost, kept as a mirror rather than as a second definition: every sample
it reports is compared against `cryptid_trace`'s own at 10^6 in `tests/test_cryptid.py`, on each
differential run, and the figures below were taken only after it had reproduced the product's 10^9
samples exactly for all four machines. At 10^10 the written span is 154,330 (Bigfoot), 130,407
(Antihydra), 280,927 (Lucy's Moonlight) and 6,264 (Space Needle), and none of them halted. The
decade from 10^9 to 10^10 gains 105,503, 86,109, 175,567 and 3,016 cells — 3.2×, 2.9×, 2.2× and 1.9×
the decade before, with drift at the top of 101,286, 77,911, 231,703 and 819. The first two hold the
roughly threefold growth the 10^9 run showed; the last two grow a little more slowly than the decade
before. It is the same statement about the walk at a larger budget, and still not one about halting.

    cargo run -p ca-cryptid --release -- --machine <string> --steps 10000000000

**The product's budget stays at 10^9, and that is a decision rather than an accident of which
producer is fast.** [Issue #86](https://github.com/JoeyHammoth/chaotic-automata/issues/86) asked
whether the ladder's 10^10 should become the product's own; the answer recorded here is no, and the
page shows why the distinction is visible rather than silent: the solid points are the producer's
own 10^9 samples and the mirror's decade is hollow, with each row naming which run is which. The
alternatives were rejected for now rather than unconsidered. Raising the product to 10^10 costs eight
hours of CPython per regeneration, which is a run nobody will repeat to check a page; a per-machine
budget would put a number in the page that the producer does not write; and dropping the ladder
would lose the only view of the walk past the product's budget. The decision reverses if the
producer gains an accelerated path — the design document's compressed simulator is the candidate —
at which point the product's budget and the ladder's become one number and the ladder artefact
retires.

The producer walks its 10^9 samples in about sixteen seconds on the mirror and about twelve
minutes in CPython, which is the fallback; the ladder's 10^10 decade is about three minutes on the
mirror and eight hours in CPython. The 10^10 figures are the mirror's measurement and are labelled
as such. They are also a committed artefact —
`products/verifier/cryptid-ladder.json`, written by `python -m computation_atlas.cryptid_ladder` from
the machine strings in `verifier.CRYPTIDS` — so the page draws the producer's own 10^9 walk with the
mirror's decade hollow at the end of it and says in each row which run is which. Three comparisons
keep the two from drifting: the mirror against the Python walk at 10^6 in every differential run, the
mirror against the product's recorded 10^9 samples, and the committed ladder against the committed
product through 10^9. What CI gates is that agreement, not that the ladder is long.

What is not claimed: the checker is a second implementation, not a proof, and it says only "this
certificate replays". BB(5) is quoted from the paper, not re-proved here; the four-state sweep is
this project's own, and its undecided residue is reported as it stands.

## M6 · Compiler

**Phase 1: cyclic-tag interpreter and reference trace.** `src/computation_atlas/cts.py`
defines a cyclic tag system as a cyclic tuple of binary productions and a binary dataword.
Each step reads the first bit of the dataword and deletes it; a read of `1` appends the
production under the cursor, a read of `0` appends nothing, and the cursor advances every step
and wraps at the end of the list. The dataclass permits an empty production; the two-line text
form parsed by `parse_program` does not express one. `run` stops when the dataword becomes
empty and records `stop_reason = "halted"`. A run that reaches its step cap with a non-empty
word records `stop_reason = "cap"`, so it is undecided and never reported as halting. Each
`TagStep` records the step, the word before, the read bit, the production index, the appended
string and the word after, which makes the trace the reference a decoder must match.
`tests/test_cts.py` checks the step semantics, refusals, halt and cap cases, and compares a
battery of small programs with an independent loop. Cook's construction (Cook, 2004) embeds a
CTS in Rule 110 through gliders on the ether. Phase 2, the annotated Rule 110 viewer, ships as the
Inspector's rule 110 panel (#224, PR #230): it uses the ether domain filter, lists the A–F glider
catalogue, and draws glider tracks and meetings. Phase 3, the encoder using Cook's glider data and
spacings checked by decoding, remains open in #223; no encoder and no decoder claim are made.

## M7 · Heritage

The original sandpile lab's least-squares fit on raw counts is biased by the tail floor at count 1
(the flat line at `10^0`). Replace it with log-binned histograms, maximum-likelihood power-law fits
with goodness-of-fit, finite-size-scaling collapse and bootstrap intervals, and show the two fits
side by side.

### The engine

`crates/ca-sandpile` is the kernel ADR 0006 chose: an open-boundary abelian sandpile over `u32`
cells, relaxed by a worklist over unstable sites, with `src/computation_atlas/sandpile.py` as the
independent Python reference. On the reference machine it costs 13.7 / 40.8 / 16.0 µs per drop at
64²/128²/256² (five repeats of a 2,000-drop window, seed 13), and the differential test compares the
whole stable grid and the toppling count at 3², 24² and 31². The measurement table and the rejected
alternatives live in [the ADR](adr/0006-sandpile-engine.md) rather than being repeated here.

### The seeded runs

`src/computation_atlas/heritage.py` runs the kernel at 64², 128² and 256², two recorded seeds
each (11 and 23), and fits the topplings each drop causes. Every run fills to a mean height of
2.05 and times 20,000 drops; a drop that topples nothing is not an avalanche and is not in the
sample. The product is `products/heritage/avalanches.json` (34 KB), rebuilt in 4 min, and it
carries its seeds, window, threshold and commit. Most of that is the cutoff dimension's interval,
which refits both parameters on 120 resampled tails; the fit and the fields alone take 25 s.

| Lattice | Avalanches | Mean size | Max | alpha at `xmin = 10` | Tail | KS | p | Interval |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 64² | 17,547 | 348.4 | 14,750 | 1.369 | 64% | 0.135 | 0.00 | 1.365-1.373 |
| 128² | 17,735 | 1,282.2 | 109,284 | 1.305 | 66% | 0.118 | 0.00 | 1.302-1.308 |
| 256² | 17,610 | 4,421.5 | 669,567 | 1.272 | 67% | 0.104 | 0.00 | 1.269-1.276 |

The threshold is stated, not scanned. On this pile the automatic scan walks to `xmin = 1634`
with a 6% tail at 64², which the quarter-of-the-data floor refuses --- correctly, since a far
tail cannot reject anything. At `xmin = 10` every fit is rejected (p = 0.00 at 40 resamples,
KS 0.10-0.14): an abelian sandpile on a finite grid has a cutoff in its avalanche sizes, and
the tail is not a clean power law over the range fitted. What the page compares is the two
ways of fitting the same counts, not a claim that either is the distribution.

The least-squares slope is far from the exponent on the same counts --- -0.785, -0.472 and
-0.309 against 1.369, 1.305 and 1.272 --- because the raw-count line is pulled by the
small-size bulk. The threshold moves the exponent without moving the answer: at `xmin = 4` the
pooled fits give 1.316, 1.271 and 1.247, and at `xmin = 20` 1.420, 1.338 and 1.293, with every fit
still rejected at p = 0.00. The page shows all nine rows, because one threshold's rejection is not
a statement about every threshold. The collapse uses the mean of the three exponents, 1.315, with the lattice dimension 2, and
leaves an rms scatter of 0.29 in `ln` density: an overlay check, not a fit. Scanning the cutoff
dimension over 1.0--3.5 moves that scatter only between 0.22 and 0.41, so the overlay does not
identify one. Fitting `p(s) proportional to s^-alpha exp(-s/s_c)` by maximum likelihood does: the
scale is 2,723, 16,337 and 93,307 topplings at 64², 128² and 256², which is `L^2.55 (2.47-2.65)`,
a band 0.18 wide, and the fit's KS distance is 0.010, 0.008 and 0.008 against 0.135, 0.118 and 0.104 for the same counts
without a cutoff (the 5% point at these tail sizes is 0.012 to 0.013). The page draws that law
over each lattice's histogram beside the pure power law, so the two distances are a shape and not
only a number: where the counts bend away from the line, the drawn cutoff follows. The scale does not depend
on where the fit starts: at `xmin = 100` it is 2,472 / 16,185 / 96,796 and at `xmin = 1000`
2,815 / 17,799 / 100,678, giving 2.65 and 2.58 -- the same answer to a tenth, with the 64² scale
the one that moves. The 2.47-2.65 is a percentile bootstrap of the slope over 40 resamples of
each lattice's counts: the tail above `xmin` is drawn with replacement, both cutoff parameters are
refitted on every draw, and the scale grid is held at the bounds the observed sample chose. It is
the sampling error of `D` at the stated threshold, not the error of choosing the threshold or the
family, and it is a slope through three points. Its coverage was measured on the family the fit
assumes, at two tail sizes: twelve seeded draws of 3,000 avalanches per lattice at 64², 128² and
256², forty resamples, where eleven intervals held `D = 2` and the widths ran 0.43 to 0.77; and
twelve draws of 11,700 per lattice -- the product's own tail size, 11,296 to 11,753 above
`xmin = 10` -- where all twelve held `D = 2`, the widths ran 0.27 to 0.41 and the estimates 1.91
to 2.11. At 3,000 the band is a rough statement of sampling error rather than a 95% guarantee;
at the product's size it is narrower, and twelve draws cannot place a 95% rate closer than a few
points, so that is a measured band and not a coverage guarantee. What it does show is that the
threshold's own movement, 2.58 to 2.65, sits inside it. The exponent does move as well (0.996 to
1.109) and is reported beside the scale rather than instead of it. The 90th, 95th and 99th
percentiles grow as `L^1.44`, `L^1.79` and `L^2.14`. Counts per decade fall as `s^(1 - alpha)`, so
the ordinate is `density × s^(alpha - 1)`: scaling by `s^alpha` leaves a factor of `s` and the
curves climb three decades instead of flattening. The earlier scatter of 1.15 was that climb, and
`tests/test_avalanches.py` now pins the flat ordinate a pure power law must give.

### The avalanche fit, as implemented

`src/computation_atlas/avalanches.py` replaces the least-squares fit with the estimator Clauset,
Shalizi and Newman (2009) give for integer data, and has no dependencies. Five pieces:
- **Cutoff.** `cutoff_fit` maximises `L(alpha, s_c) = -n ln Z(alpha, s_c) - alpha sum ln x
  - sum x / s_c` over the discrete normaliser `Z = sum k^-alpha exp(-k/s_c)`, which is summed
  term by term near the threshold and integrated past it, so the cost does not grow with the
  scale. The exponent is profiled inside each scale and the scale searched from `max / 1000` to
  `20 max`; the exponent is allowed below 1, because a per-decade density that barely falls is a
  solution of this family and a floor at 1 would report a boundary as a measurement. The fit is
  not rejected on these counts -- KS 0.010, 0.008 and 0.008 against a 5% point of 0.012 to 0.013
  -- where the same counts without a cutoff are at 0.135, 0.118 and 0.104. The normaliser is
  checked against a term-by-term sum to one part in 1e7, and a sample drawn from the family comes
  back with its scale inside 2% at 1,500.

- **Exponent.** The discrete maximum likelihood, `L(alpha) = -n ln zeta(alpha, xmin) - alpha sum
  ln x`, maximised over the Hurwitz zeta by golden-section search. The zeta is summed to 100 terms
  and closed by Euler-Maclaurin; it reproduces `zeta(1.5, 1)` to `1e-11`.
- **Threshold.** With `xmin = None` the fit scans every size that leaves at least 30 points and keeps
  the smallest threshold whose distance is within one standard error of the smallest -- `0.2603 /
  sqrt(n)`, the asymptotic spread of the KS statistic. Thresholds that close are indistinguishable at
  that tail size, and taking the strict minimum let the noise choose (measured below).
- **Distance.** The discrete Kolmogorov-Smirnov statistic, evaluated at the jumps of the empirical
  and model step functions. Evaluating the continuous formula on integer data instead inflates the
  gap where ties are dense, at small `xmin`, and pushes the threshold upwards even with the correct
  likelihood: on a seeded sample it chose `xmin = 13` for a threshold of 4.
- **p-value.** A parametric bootstrap that refits every resample, so the value tests the whole fit
  rather than one exponent.

The p-value is conditional on the threshold. `fit` refuses a tail below `min_tail_fraction` (a quarter
of the data by default) rather than report a p-value computed on a tail too short to reject anything.
Measured on seeded samples of 600 sizes:

| Sample | Fit | Result |
|---|---|---|
| discrete power law, `alpha = 1.5` above `xmin = 4` | automatic | `xmin = 4`, `alpha = 1.47`, KS 0.019, p 0.82 |
| geometric, mean 10 | `xmin = 1` | p 0.00 — rejected |
| geometric, mean 10 | automatic | seed 11: `xmin = 10`, tail 41%, p 0.00 — rejected; seeds 13-15: tail 10-20% — refused by the floor |

The last row is why the floor still exists. The tolerance rule rejects the control on the draw where
the scan stops early, but on others the only part of a geometric that resembles a power law is its far
tail, and there the tail is too short to reject anything: seed 13 refuses at 19%, and with the floor
lowered it reports p = 0.76. A large p-value on a short tail is a statement about the tail's length,
not about the distribution.

**The interval is over avalanches, and the p-value is not one.** `interval` resamples the tail with
replacement and refits the exponent at the threshold the fit chose, then reports the percentile
interval around the point estimate. On the seeded sample above it gives `alpha = 1.467` as
1.426-1.506 at 95% over 500 resamples: the exponent is known to about 0.04, which is a different
statement from `p = 0.82` and the one a reader needs before quoting a number. The threshold is held
fixed inside the resamples; re-selecting it in each draw would report the scan's own variability as
sampling error in the exponent. `compare` attaches this interval to the fit it returns, so the page
can draw it beside the heritage line without recomputing anything.

**The interval is calibrated, not merely plausible.** Over thirty seeded samples of the same law
(`alpha = 1.5` above `xmin = 4`, 600 sizes, 200 resamples) twenty-nine of the thirty 95% intervals
contained 1.5. The mean width was 0.081, a bootstrap standard error of 0.021, against the 0.019
the thirty point estimates actually scatter by: the interval reports the sampling error of this
exponent rather than an arbitrary band. The test runs twelve of those seeds at sixty resamples and
requires both that at least ten intervals cover and that the mean width stay between 0.03 and 0.15,
so an interval too narrow to cover and one too wide to say anything both fail. The test also runs
`alpha = 2.0` at 600 sizes with a band of 0.08 to 0.30, a steeper tail being wider at the same length.

**The interval narrows as the square root of the sample.** Twelve seeds at 200 resamples, `alpha = 1.5`
above `xmin = 4`:

| sizes | mean width | sd | width x sqrt(n) |
|---|---|---|---|
| 300 | 0.114 | 0.011 | 1.97 |
| 600 | 0.080 | 0.006 | 1.95 |
| 1200 | 0.055 | 0.004 | 1.90 |

That is a log-log slope of -0.52 against the -0.50 a sampling interval has, with `width x sqrt(n)`
flat across a fourfold range of sample sizes: the interval reports error that shrinks the way error
should, rather than a number that merely looks narrow. The test takes four of those seeds at sixty
resamples and requires the twelve-hundred-size width to fall between 0.3 and 0.7 of the
three-hundred-size one, so an interval that ignores the sample size fails.

**The threshold scan recovers the threshold once near-ties are resolved.** Taking the strict minimum,
the same thirty seeds chose 4 thirteen times, 5 six times and 6 to 16 ten times, refused one sample
after the scan wandered to 85, and left the exponent with a spread of 0.024. The minimum is set by
sampling noise: on every seed inspected `D(4)` was within 0.012 of the smallest distance anywhere
(seed 6: 0.0297 at 4 against 0.0209 at 7), about the standard error at 600 points, so the scan was
choosing among thresholds the data cannot tell apart. Taking instead the smallest threshold whose
distance is within one standard error of the minimum -- `0.2603 / sqrt(n)`, the asymptotic spread of
the KS statistic -- the scan chose 4 on 29 of the 30 seeds and 5 on the other, refused none, and the
exponent's spread fell to 0.019 with its mean unchanged at 1.499. So the scan is a recovery again,
and both halves are pinned: the rule in `fit`, the result in a test over eight seeds.

**Coverage holds away from the calibrated point, except at a short tail.** Thirty seeds each, 200
resamples, `xmin = 4`:

| exponent | sizes | coverage | mean width |
|---|---|---|---|
| 1.3 | 150 | 27/30 | 0.103 |
| 1.3 | 600 | 29/30 | 0.048 |
| 1.5 | 150 | 27/30 | 0.172 |
| 1.5 | 600 | 29/30 | 0.081 |
| 2.0 | 150 | 26/30 | 0.343 |
| 2.0 | 600 | 29/30 | 0.162 |

At 600 sizes the interval covers 29 of 30 at all three exponents, so the calibration is not a
property of 1.5 alone. At 150 -- a short tail, though still well above the 30-point floor -- thirty
seeds gave 26 or 27 of 30, and the width grows with the exponent because a steeper tail carries fewer
distinct sizes per decade. The test covers 1.5 and 2.0 at 600 sizes, since one exponent could not tell
a correct interval from one tuned to 1.5.

**Thirty seeds cannot tell 90% from 95%, so both rates were measured again with five hundred.** At
`alpha` = 1.3, 1.5 and 2.0, 150 sizes and 200 resamples, **461 of 500 intervals covered at each
exponent -- 0.922 +/- 0.012**, with widths 0.097, 0.161 and 0.323; at 600 sizes, `alpha` = 1.5,
**473 of 500 -- 0.946 +/- 0.010**, width 0.080. The short tail is therefore about three points below
nominal -- real, and smaller than the five the thirty-seed draw suggested -- and the long tail is
nominal. The three exponents returning the same count is not a typo: the sampler draws every exponent
from the same uniform sequence for a seed, so an atypical seed is atypical for all three and the
coverage outcomes move together.

**The estimate's bias does not account for the three points.** At 150 sizes the maximum likelihood sits
high by 0.006, 0.010 and 0.019, a fifth of its own standard error (0.0279, 0.0464, 0.0926); a shift of
a fifth of a standard error costs about half a point of coverage at 95%, not three. Two corrections
aimed at that class of error were built and measured over the same thirty seeds, and neither moved the
rate: a bias-corrected (BCa) interval, which corrects skew and median bias, gave 27 of 30 at both 1.3
and 1.5 where the percentile gave 27; shifting the interval by the jackknife estimate of the bias also
gave 27 (and 27 at 2.0 against 26), with an estimate of +0.002, +0.004 and +0.008 -- a third to two
fifths of the bias the estimates themselves show. At 600 sizes BCa moved 29 of 30 to 30 of 30, one
interval in thirty, for a leave-one-out refit on every call and a normal quantile to carry.

So the percentile interval stands: the short tail's three points are reported rather than corrected,
the module has no correction that pays for itself, and the cause is not established. `interval`'s
docstring says what a reader should take from it -- a 150-point interval is an interval on the
estimate -- and a test pins the bias's size against the standard error, so the number cannot quietly
become the explanation.

**A likelihood-based interval accounts for half of what is left.** The same five hundred seeds with an
interval read off the log-likelihood instead of the resampled tails -- Wald from the observed
information, and the profile interval where twice the drop reaches chi-square -- give:

| exponent | sizes | percentile | Wald | profile |
|---|---|---|---|---|
| 1.3 | 150 | 461 | 468 | 468 |
| 1.5 | 150 | 461 | 468 | 468 |
| 2.0 | 150 | 461 | 469 | 468 |
| 1.3 | 600 | 473 | 475 | 476 |
| 1.5 | 600 | 473 | 476 | 476 |
| 2.0 | 600 | 473 | 475 | 474 |

At 150 sizes the likelihood interval covers 0.936 to 0.938 +/- 0.011, one to one and a half standard
errors from nominal and 1.4 to 1.6 points above the percentile interval; the widths agree to three
decimals, and Wald and the profile interval agree with each other, so the difference is where the
interval sits, not how wide it is. So the percentile's asymmetry -- it is not centred on the estimate
-- is about half of the three-point deficit, and the rest is not distinguishable from nominal at this
sample size. It was not adopted: seven or eight seeds in five hundred separate the two, which is
inside their own noise, and the module's interval is already described as one on the estimate. The
number is recorded so the choice is a measurement rather than a preference.

**The thirty-point floor covers as well as the short tail.** `interval` refuses a tail below
`MIN_TAIL = 30`, and that floor was the one size never measured. Two hundred seeded tails, 200
resamples, give 186, 186 and 187 of 200 -- 0.930 +/- 0.018 at 1.3 and 1.5, 0.935 +/- 0.017 at 2.0 --
with widths 0.223, 0.372 and 0.750; Wald on the same tails covers 193 of 200 at each. So the floor is
not where the percentile interval collapses: it is 0.8 points below the 150-point rate and
indistinguishable from it (0.008 +/- 0.022). A tail this thin still has to be reported with its
width, which reaches 0.75 at exponent 2.0, but its nominal rate is no worse than a longer tail's.

The same module carries the lab's plotting pieces. `histogram` bins sizes geometrically and reports a
density per decade, so bins can be compared; `least_squares` reproduces the old log-count line, and
`compare` returns it beside the maximum-likelihood fit with the gap between them, so the page can show
both rather than assert one. `collapse` rescales each lattice size's histogram by `size**dimension`
and `size**exponent`; both exponents are arguments, not estimates, because a collapse that fits its
own exponents can always be made to overlay. What it reports is the across-size scatter at the
exponents it was given — an overlay check, not a goodness-of-fit test.
