<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/JoeyHammoth/chaotic-automata/main/.github/assets/banner-dark.svg">
    <img
      alt="Computation Atlas: a navigable map of the space of simple programs"
      src="https://raw.githubusercontent.com/JoeyHammoth/chaotic-automata/main/.github/assets/banner-light.svg"
      width="100%"
    >
  </picture>
</p>

# Computation Atlas

A navigable map of the space of simple programs — showing where order ends, chaos begins, and
computation lives in between.

The instruments are live at
[joeyhammoth.github.io/chaotic-automata](https://joeyhammoth.github.io/chaotic-automata/). This
wiki is the readable tour. The canonical, versioned documentation is the
[`docs/` folder](https://github.com/JoeyHammoth/chaotic-automata/tree/main/docs) in the repository;
where the two disagree, `docs/` wins.

## Start here

| Page | What it answers |
|---|---|
| [The project](https://github.com/JoeyHammoth/chaotic-automata/wiki/The-Project) | What the atlas is, the six-chapter story, which modules are in scope |
| [Science and methods](https://github.com/JoeyHammoth/chaotic-automata/wiki/Science-and-Methods) | The algorithms, the verified constants, and where each number comes from |
| [Validation and limitations](https://github.com/JoeyHammoth/chaotic-automata/wiki/Validation-and-Limitations) | What is tested, what is quoted from the literature, and what is not claimed |
| [Architecture](https://github.com/JoeyHammoth/chaotic-automata/wiki/Architecture) | Engines, committed products, the tier ladder and deployment |
| [Development workflow](https://github.com/JoeyHammoth/chaotic-automata/wiki/Development-Workflow) | Branches, issues, labels and the definition of done |
| [FAQ](https://github.com/JoeyHammoth/chaotic-automata/wiki/FAQ) | The questions a first visit usually raises |

## The one-paragraph version

Every pixel of the atlas is a different cellular automaton, coloured by what it does: frozen,
periodic, chaotic, or capable of computation. Zooming into a coastline shows the boundary stays
intricate at every scale. Clicking a point runs that rule live. The Inspector decomposes the
resulting spacetime into domains and particles; the HashLife view zooms through a pattern that
simulates Life inside Life; the Stress Lab turns on noise and shows computation as a phase diagram.
The Verifier decides Turing machines with checkable certificates and an honest *unknown*.

## Status

Live. The deployed build serves six pages: the atlas, Inspector, Stress Lab, Verifier, HashLife and
Heritage. The atlas is a 512×512 map of all 262,144 Life-like rules, coloured by behaviour class and
by metric, with undecided rules hatched. Data comes from the full sweep: 24 warm steps, 300 observed
steps, a 300-step period cap and six seeds per rule; 75.8% of rules stay undecided at those budgets.
The measured load, frame and accessibility numbers are in
[`docs/performance.md`](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/performance.md).
The live queue is the [issue tracker](https://github.com/JoeyHammoth/chaotic-automata/issues).

## Scope in one line

Spine: **M1 Atlas + M2 Inspector + M3 HashLife + M4 Stress Lab + Verifier**. M6 (Rule 110 compiler)
is kept in scope to build the decoder (#214). M7 (the heritage sandpile lab) ships as the Heritage
page. The Inspector includes rule 110 (#215): its panel shows the ether domain, the A–F glider
catalogue and glider tracks. Embeddings ship as a GPU product (#222): CLIP ViT-B/32 filmstrip
embeddings for all 262,144 rules, reduced to 2D PCA and 16-d vectors, with a 12-prompt search
table; the atlas reads it on demand for the layout, similar rules and prompt search.

## Honesty rules

Three rules are not negotiable, and they are recorded as decisions:

1. Undecided is a result. A budget cap never becomes "chaotic" or "non-halting"
   (ADR 3).
2. Every optimised engine is checked against an independent implementation (ADR 2).
3. A figure without a reproduce link — rule, seed, version — is a bug.
