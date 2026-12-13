# FAQ

Short answers, with the canonical page for each.

## Why are 75.8% of the rules "undecided"?

Because the measurement hit its budget, not because the rule is chaotic. The atlas runs 24 warm
steps, 300 observed steps, a 300-step period cap and six seeds per rule; a run that has not resolved
by then is recorded as `undecided` and hatched on the map. Treating the cap as a verdict would turn
"we did not look long enough" into a false scientific claim. See
[ADR 3](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/adr/0003-undecided-first-class-outcome.md).

## Why is the map hatched instead of coloured?

Hatching is the second channel: undecided cells (and, in the noise overlay, collapsed cells) carry a
pattern as well as a colour, so the meaning survives greyscale and colour-blindness. The legend names
each pattern.

## Where do the numbers on a page come from?

From a committed product under
[`products/`](https://github.com/JoeyHammoth/chaotic-automata/tree/main/products), built by the
offline pipeline. A page reads the product and recomputes only the live view; it never quietly
computes a published classification in the browser. `docs/methods.md` says how each metric is
measured, and `tests/` pins products to the figures that quote them.

## How do I reproduce a view?

Copy the link, or use **Copy link** / **Export PNG** on the atlas. The URL carries rule, seed,
metric, camera and layer; an exported PNG embeds the same reproduce link in its metadata. A figure
without that link is a bug.

## A page is blank, or the map never finishes loading.

Start with
[`docs/troubleshooting.md`](https://github.com/JoeyHammoth/chaotic-automata/blob/main/docs/troubleshooting.md).
The common causes are a malformed URL (the page shows a message rather than a blank canvas), a
blocked `products/` request, or an unsupported browser feature falling back to the CPU tier.

## Can I use the figures?

Yes. The licence is MIT and covers the source, the data products and the figures generated from
them; reuse a figure with its reproduce link and no further permission.
