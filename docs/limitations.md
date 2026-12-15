# Limitations

What this project does not claim, cannot show, or shows only approximately. This page is part of the
deliverable, not an apology.

## Scope

- **1D only in the Inspector.** Domain and particle decomposition is implemented for radius 1–2
  binary 1D rules. Local causal state inference in 2D is out of scope; anything 2D is shown as raw
  evolution, never as an inferred decomposition.
- **Two rule families are exhaustive; the rest are samples.** Life-like rules are enumerated
  completely (262,144). Lenia-lite is explored on a parameter plane, not exhaustively.
- **One signature module.** Forge or Verifier, chosen explicitly; the other remains a documented
  option. Neither is a new research result.
- **The hierarchical error-correction visualiser is a pedagogical analogue.** It is not Gács's
  construction, and it does not demonstrate a threshold.

## Measurement

- **Cap-hitting runs are undecided.** Cycle detection and machine simulation stop at a budget. The
  undecided fraction is displayed, not hidden.
- **Critical exponents are finite-size-sensitive.** The directed-percolation decay exponent is fitted
  with error bars and stated lattice sizes; a fit that misses `δ ≈ 0.1595` within tolerance is
  reported as a miss.
- **"Compression complexity" is a proxy, not Kolmogorov complexity.** It depends on the codec, and the
  codec is named wherever the number is shown.
- **Damage-spreading rates can be inflated by chance resynchronisation.** The fraction of runs where
  damage dies is reported alongside the rate.
- **The performance numbers come from headless Chrome, not a GPU laptop.** The deployed build is measured at 1080p with a 4× CPU throttle and a 4G profile; frame time is script and raster cost in software, so it is evidence about the render path rather than a promise about any particular integrated GPU. The largest-contentful-paint figure describes the header text, because a canvas is not an LCP candidate; the map's own readiness is timed separately.
- **Metric disagreement is the honest headline.** Where classifiers disagree, the map says so rather
  than choosing a winner.

## The 64×64 sample sweep

- **Small tori change the science.** On a 64×64 torus with 30% soup the landmarks measure
  0.07/0.07/0.42/0.03 activity
  (Life/HighLife/Seeds/Day & Night) and damage survives in most seeds
  (0.17/0.00/0.00/0.67 died). Those are finite-size
  numbers: the 512×512 sweep uses larger budgets and its values must not be read off the sample.
- **The sample is 3,296 unique rules, not 4,096.** The four landmark quadrants
  overlap, so 800 cells of the 64×64 tile repeat a rule measured elsewhere.
  The manifest states both numbers.
- **Budgets are modest on purpose.** 300 observed steps and a
  300-step period cap leave 2,606 of
  4,096 cells `undecided`. That is the honest answer to "did this run
  resolve?", not a claim that nothing is known about the rule.
- **The atlas product reports undecided mass.** `products/atlas` is 512×512 with 24 warm steps, 300
  observed steps, a 300-step period cap and six seeds per rule: the same budgets as the 64×64
  sample, so the map and the sample measure the same quantity and `damage_died_rate` is no longer
  sample-only. At these budgets **198,719 of the 262,144 rules (75.8%)** stay `undecided`: a longer
  budget moves the boundary, it does not reach a proof, and the manifest carries the fraction.
- **Three metrics are deferred, not approximated**: localised-structure score (needs M2 particles),
  Lyapunov profile (design stretch) and damage front speeds (only the growth rate is measured).
  Embeddings ship as a separate GPU product (#222), not as part of the sample sweep; `docs/methods.md`
  says so beside the metric table.

## Coverage and approximation

- **No rollouts are shipped.** Thumbnails are simulated on demand; the atlas is a map of measured
  behaviour, not of stored videos.
- **Embeddings are one filmstrip per rule, not multi-seed behaviour.** The product covers all
  262,144 rules with OpenAI CLIP ViT-B/32 on one seed (11) and one 8-frame 64 x 64 filmstrip per
  rule; no CPU subsample ships. The 2D layout is a PCA projection that keeps only the stated share
  of variance, and a CLIP similarity is not a classification claim. The atlas page reads the product
  only on demand (embedding layout, similar rules, prompt search); its measured weight and fetch
  sizes are in `docs/performance.md`.
- **Text-to-rule search is precomputed** for an enumerated list of 12 prompts (top 20 rules each),
  in `prompts.json`; the page shows that table on demand. Free-text prompts are not embedded in the
  browser, and no text model ships there.
- **Browser capability varies.** Tiers change speed only; deterministic output must be identical. If a
  tier disagrees, that is a bug, not a limitation.

## Knowledge

- **Open questions are shown as open.** Rule 30 has no known domain decomposition; the BB(5) pipeline's
  remaining cryptids reduce to open mathematics. The app does not manufacture structure for them.
- **Published values are quoted, not re-proved.** BB(5) = 47,176,870 is cited from the bbchallenge
  formalisation; the app demonstrates the *method* (deciders, certificates, checker) and does not
  re-verify the Coq proof.
- **No new theorems.** The contribution is faithful, well-instrumented reimplementation plus a
  comparison result about metric disagreement.
- **Cited constants are checked.** The Antihydra string `1RB1RA_0LC1LE_1LD1LC_1LA0LB_1LF1RE_---0RA`
  matches the bbchallenge Cryptids page and arXiv:2509.12337, and the OTCA metapixel is a 2058×2058
  bounding box with 64,691 cells on LifeWiki (Brice Due, 2006); both were checked on 2026-12-14.
  Rule 110's ether (14 cells by 7 steps) and glider periods A–F are reproduced in
  `tests/test_rule110.py`; G and H are not claimed.

- **Rule 18's domain is regional, and the product says so.** `(0Σ)*` is an invariant set of
  configurations, recovered as `(0Σ)*` and `(Σ0)*` regions separated by walls, not as one phase holding
  across a row. The global periodic finder still returns `None` for this rule, and that is a property
  of asking a global question, not a bug: the two-phase view is the one the panel must show.

- **A particle claim needs a null.** Tracks are reported only where the shuffled-time null
  separates from the real field on the same statistic; rule 36 produces plenty of tracks and no
  separation, so it gets no particle claim. Periods are searched to 32 rows and are `None` beyond
  that, which is undecided rather than a period of one.

- **The panel ships four rules, not 256.** `products/inspector/panel.json` covers 18, 30, 36 and
  110; the first three at one 128 x 96 window and rule 110 at 210 x 480. Anything else is refused
  in words. Producing the other 252 is a command, not a feature, and the page states its scope
  rather than implying the rest have been analysed. Rule 110's domain filter is the ether: cells
  in an exact ether run of at least 10 cells count as domain and the rest is residue. Its glider
  tracks link repeat-test detections across rows with gaps of up to three rows. The recorded
  meetings are end-to-start proximity events between different glider types, not a named
  collision rule, and G and H stay unclaimed.

## Data and privacy

No accounts, no analytics, no user data. Nothing a visitor does leaves the page.
