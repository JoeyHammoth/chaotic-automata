# ADR 0006: Run the sandpile kernel in its own crate, with the numpy lab as the reference

| | |
|---|---|
| **Status** | Accepted 2026-12-07 — implemented in `crates/ca-sandpile` and [#131](https://github.com/JoeyHammoth/chaotic-automata/issues/131) |
| **Deciders** | Project owner |
| **Relates to** | [ADR 0002](0002-two-implementations-differential-testing.md) — the crate is paired with a Python reference, not shipped alone |
| **Supersedes** | Nothing; the engine stack in [ADR 0004](0004-engine-stack.md) is unchanged |

## Context

Module M7 rebuilds the original sandpile lab on the shared engine and uses it to publish the statistics
toolkit ([#26](https://github.com/JoeyHammoth/chaotic-automata/issues/26)). An abelian sandpile is not a
Life-like rule: a cell holds an unbounded integer, a relaxation moves four grains to its four
neighbours, and an open boundary can lose grains. `ca-core` is bit-packed `u8` cells with birth/survive
masks, so #131 asked where the sandpile should run before any of M7's page exists.

Three options were on the table:

1. a new crate, `ca-sandpile`, with a Python reference and a differential test;
2. a widened `Engine` trait in `ca-core`;
3. numpy only, inside the lab.

The toolkit slice of M7 (`src/computation_atlas/avalanches.py`) needs no engine and is already built;
what depends on this decision is the seeded run, the finite-size collapse over at least three lattice
sizes, and the page.

## What was measured

Machine: 12th Gen Intel Core i7-12650H, 16 GB RAM, Windows 10.0.26200, Python 3.11.15, numpy 2.4.6,
Rust stable. Units are microseconds per drop in the steady state (filled until the mean height reaches
about 2.05–2.10), a 2,000-drop window, five repeats, seed 13. One seeded run per size.

| Implementation | 64² µs/drop | 128² µs/drop | 256² µs/drop | 10⁶ drops at 64² / 128² / 256² |
|---|---:|---:|---:|---|
| numpy, full-grid wave per round | 3,224 | 26,093 | 12,243 | 54 min / 7.3 h / 3.4 h |
| numpy, worklist over unstable sites | 8,586 (5,341–10,031) | — | — | not run; slower at 64², so not pursued |
| **Rust, worklist over unstable sites** | **12 (11–47)** | **34 (27–54)** | **8 (6–16)** | **12 s / 34 s / 8 s** |

Both numpy shapes were checked against a scalar reference before they were timed: the same stable grid,
cell for cell, at 24² on 400 drops, seed 13. The worklist kernel reports the same stable grid and the
same toppling count as the wave kernel, so the comparison is the same relaxation walked two ways.

Two things in the table are not accidents. The Rust 256² row is faster than its 128² row because the
work is the topplings a drop actually causes (228 against 378 in that window), not the grid; the numpy
wave paid for the grid instead, which is why it grew with size. And the numpy worklist, the shape the
issue itself names, is 2.7× *slower* than the wave: a drop takes tens of relaxation rounds, each round
is roughly fifteen small array operations, and at about a microsecond per numpy call the call count is
the cost. A second index relaxer (`.scratch/sandpile_steady.py`, re-scanning each round) measured
12,473 µs/drop at 64², so this is the shape and not one implementation's accident.

## Decision

**Option 1: `crates/ca-sandpile`, a Rust kernel over `u32` cells invoked as a CLI the way `ca-diff` and
`ca-cryptid` are, paired with a Python reference over a list grid and compared under ADR 0002.**

The reason is no longer runtime at 10⁶ drops — a worklist makes option 3 affordable for one exhibit —
but what the ensemble costs. M7's claims are ensemble claims: the threshold scan, the interval's
coverage and the finite-size collapse each need tens of seeded runs. At 8,586 µs/drop the numpy
worklist costs 1,717 s per 200,000-drop seed at 64², so thirty seeds are 14 hours; the wave kernel at
128² costs 5,219 s per seed, and thirty are 43 hours. In the kernel it is minutes, and the numpy lab
stays as the fallback the page can name.

The crate also keeps `ca-core` untouched, which matters because its packed Life path (0.35 ns/cell,
ADR 0004) is load-bearing in `docs/methods.md` and would have to be either specialised back to Life or
generalised away behind a trait the sandpile does not use. A third small engine is the cost this
decision knowingly accepts.

## The committed kernel

`crates/ca-sandpile` implements the choice, and `src/computation_atlas/sandpile.py` is its Python
reference over a plain list grid. The kernel's steady state is the probe's: the same seeded fill, the
same 2,000-drop window at seed 13, five repeats, release build, on the machine above.

| Size | µs/drop (median, min–max) | Topplings/drop | 10⁶ drops |
|---|---:|---:|---:|
| 64² | 13.7 (11.1–24.7) | 169 | 14 s |
| 128² | 40.8 (29.4–50.1) | 378 | 41 s |
| 256² | 16.0 (9.6–19.9) | 228 | 16 s |

The toppling counts are the probe's own (169 / 378 / 228 per drop), which is what makes these rows the
same walk and not a new one. The 128² row costing more than 256² is the same effect as before: a drop
costs the topplings it causes, not the grid.

The differential gate is `tests/test_sandpile_differential.py`: 3², 24² and 31², seeds 0 / 13 / 11,
4 to 700 drops, the whole stable grid and the toppling count compared cell for cell with the
reference, in the CI differential job beside `ca-diff` and `ca-cryptid`. The kernel relaxes a worklist
over unstable sites and the reference rescans the grid, so agreement is the abelian property doing its
job as well as the code being right.

## Consequences

- `ca-core` is unchanged; no measured Life number moves.
- The sandpile gets two implementations, as ADR 0002 requires: the Rust kernel and a Python reference
  over a plain list grid, agreeing cell for cell on fixed seeds and toppling counts.
- M7's slices can be opened: a seeded runner, the collapse over 64²/128²/256², and the page.
- Build time grows by one crate; the CLI is a few hundred lines, not a second architecture.
- The numpy lab remains the fallback and the place where a reader can see the algorithm without Rust.

## Rejected alternatives

| Alternative | Why rejected |
|---|---|
| **Option 2, a widened `Engine` trait in `ca-core`** | The packed Life path is what `ca-core` is for and what ADR 0004 measured; a generic trait either specialises back to Life internally or gives up that path, and the sandpile shares none of its data layout. It changes a crate whose numbers are quoted in `docs/methods.md`. |
| **Option 3, numpy only** | The worklist is 2.7× slower than the wave at 64², and even the wave is hours per 10⁶ drops. One exhibit is affordable; the ensemble M7's statistics need is not. The lab can still be kept as the fallback without being the engine. |
| **A crate without a Python reference** | Breaks ADR 0002, which exists so an optimised kernel's correctness is checkable. The reference costs ~40 lines over a list grid. |
| **Vendoring an existing sandpile implementation** | GPL contamination and no demonstration that the relaxation was understood, the same reason ADR 0002 forbids borrowed engines. |

## What is not measured

- One machine and five repeats per size, not a cross-machine calibration. The kernel and the
  reference are committed, and the gate above is what holds them together.
- The numpy worklist at 128² and 256²: each would cost hours at its measured rate, and 64² settled the
  ordering.
- Whether a batching variant narrows the numpy gap. The per-round call count is structural, but a tuned
  batching kernel has not been written.

## Revisit triggers

1. A numpy kernel measures under an hour per 10⁶ drops at 64² on the reference machine.
2. The Rust kernel cannot be kept bit-exact with the Python reference within a milestone.
3. M7 is cut at #26's remaining rows, in which case the crate is not extended past the page.

## Reproduction

The kernel and its reference are committed:

    cargo build -p ca-sandpile --release
    ./target/release/ca-sandpile --lattice 64 --window 2000 --repeats 5 --seed 13
    pytest -m differential tests/test_sandpile_differential.py

The probes behind the table in "What was measured" are throwaway and not committed:
`.scratch/sandpile_rust_probe.rs` (wave and worklist kernels), `.scratch/sandpile_numpy_worklist.py`,
`.scratch/sandpile_steady.py`, and the reference they were all checked against. Those measurements are
quoted from the comments on #131, which carry the per-size ranges and the toppling counts.
