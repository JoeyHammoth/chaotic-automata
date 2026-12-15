# Validation and limitations

Canonical reference:
[`docs/limitations.md`](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/limitations.md).
The tests that enforce these claims live in `tests/` and `crates/`; a claim with no test or citation
is a placeholder, not a result.

## Validation targets

| Module | Target | Source |
|---|---|---|
| Atlas | Life still lifes, gliders and periods reproduce | standard Life results |
| Atlas | HighLife, Seeds and Day & Night land in their expected regions | qualitative, stated in the design |
| Atlas | metric pipeline deterministic given seeds | golden file |
| Inspector | rule 90 reproduces Pascal's triangle mod 2 | binomial parity |
| Inspector | rule 18 recovers `(0Σ)*` | Hanson & Crutchfield |
| Inspector | rule 110 ether and glider periods | Cook (2004) |
| Inspector | shuffled-time nulls produce no spurious particles | stated false-positive rate |
| HashLife | bit-exact against the naive stepper | differential test |
| HashLife | known patterns at fixed generations | Golly as a black-box oracle |
| Stress Lab | Toom lifetime grows with `L` below threshold, collapses above | Toom (1974) |
| Stress Lab | DK boundary plus `δ = 0.159464(6)` within tolerance | directed percolation values |
| Verifier | `S(2)=6`, `S(3)=21`, `S(4)=107` | exhaustive search |
| Verifier | BB(5) champion halts after 47,176,870 steps | bbchallenge |
| Verifier | certificates pass the checker, mutations fail | mutation testing |
| Heritage | least-squares and maximum-likelihood fits on the same counts | Hurwitz-zeta MLE, bootstrap |

## What is quoted rather than proved

- BB(5) is cited from the bbchallenge formalisation. The app demonstrates the *method* — deciders,
  certificates, a separate checker — not the Coq proof.
- Toom's threshold result is quoted; the app measures finite-lattice behaviour.
- The hierarchical error-correction visualiser is a pedagogical analogue of Gács's construction, not
  the construction.
- Critical exponents are quoted values; the fits are this project's measurements and can miss.

## Known limitations

**Scope.** The Inspector is 1D radius 1–2 only. One signature module, not both. Two rule families are
exhaustive; the rest are sampled. Its panel ships rules 18, 30, 36 and 110 at fixed windows;
rule 110's glider tracks and meetings are proximity events, not a collision classification.

**Measurement.** Cap-hitting runs are undecided. Critical exponents are finite-size-sensitive.
Compression complexity is a codec-dependent proxy. Damage rates can be inflated by chance
resynchronisation. All of these are displayed, not buried.

**Coverage.** No rollout videos are shipped. Embeddings ship as a GPU product (#222) for all
262,144 rules, with no CPU subsample; the atlas does not read it yet and its weight is in
`docs/performance.md`. They are one filmstrip and one seed per rule, and a PCA layout keeps only
the stated share of variance. Tiers change speed only, never output.

**Knowledge.** Open problems are shown as open: rule 30's missing decomposition, the BB(5) cryptids
that reduce to open mathematics. Published constants are quoted and sourced. The Antihydra machine string and the OTCA metapixel
dimensions were checked on 2026-12-14, and `docs/methods.md` names the source beside each.

**Performance.** The load and frame numbers are headless Chrome on software rasterisation, not a GPU
laptop. LCP describes the header text, because a canvas is not an LCP candidate; the map's own
readiness is timed separately. See
[`docs/performance.md`](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/performance.md).

**Data.** No accounts, no analytics, no user data.
