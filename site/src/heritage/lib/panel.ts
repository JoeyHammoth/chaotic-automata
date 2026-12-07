// The heritage product's shape and the words the page puts around it. Nothing here recomputes a
// fit: every number the page shows is read from `products/heritage/avalanches.json`, which the
// pipeline wrote with its seeds and commit.

export interface Fit {
  alpha: number;
  xmin: number;
  tail: number;
  fraction: number;
  distance: number;
  p: number;
  resamples: number;
}

export interface Interval {
  mean: number;
  low: number;
  high: number;
}

export interface LatticeEntry {
  lattice: number;
  avalanches: number;
  mean_size: number;
  max_size: number;
  fit: Fit;
  interval: Interval;
  least_squares: { slope: number; line: [number, number][] };
  points: [number, number][];
  model: [number, number][];
}

export interface CollapseCurve {
  lattice: number;
  points: [number, number][];
}

export interface QuantileScaling {
  quantile: number;
  exponent: number;
  values: [number, number][];
}

export interface HeritageDocument {
  version: number;
  generator: string;
  commit: string;
  seeds: number[];
  window: number;
  fill_height: number;
  xmin: number;
  dimension: number;
  lattices: LatticeEntry[];
  collapse: {
    dimension: number;
    exponent: number;
    residual: number;
    curves: CollapseCurve[];
    cutoff: {
      dimension: number;
      residual: number;
      scan: [number, number][];
      curves: CollapseCurve[];
      quantiles: QuantileScaling[];
    } | null;
  };
}

/** The exponent with the interval the product carries, to three places. */
export function formatInterval(entry: LatticeEntry): string {
  const { alpha } = entry.fit;
  return `${alpha.toFixed(3)} (${entry.interval.low.toFixed(3)}–${entry.interval.high.toFixed(3)})`;
}

/** The share of the sample above the fitted threshold. */
export function formatTail(entry: LatticeEntry): string {
  return `${Math.round(entry.fit.fraction * 100)}%`;
}

/** One row per lattice, in the order the product lists them. */
export function fitRows(document: HeritageDocument): string[][] {
  return document.lattices.map((entry) => [
    `${entry.lattice}²`,
    entry.avalanches.toLocaleString('en-US'),
    formatInterval(entry),
    formatTail(entry),
    entry.fit.distance.toFixed(3),
    entry.fit.p.toFixed(2),
    entry.least_squares.slope.toFixed(3),
  ]);
}

/** What produced the figures: seeds, window, threshold and commit, all from the product. */
export function provenance(document: HeritageDocument): string {
  const seeds = document.seeds.join(', ');
  const drops = document.window.toLocaleString('en-US');
  return (
    `seeds ${seeds} · ${drops} drops each after the fill · xmin = ${document.xmin} · ` +
    `commit ${document.commit}`
  );
}

/** The claim under the collapse, stated as an overlay check rather than a goodness of fit. */
export function collapseClaim(document: HeritageDocument): string {
  const { dimension, exponent, residual, curves, cutoff } = document.collapse;
  const sizes = curves.map((curve) => `${curve.lattice}²`).join(', ');
  const head =
    `Rescaled by L^${dimension} and s^${(exponent - 1).toFixed(3)} across ${sizes}. ` +
    `RMS scatter ${residual.toFixed(2)} in ln density — an overlay check, not a fit.`;
  if (!cutoff) return head;
  const spreads = cutoff.scan.map((row) => row[1]);
  const lowest = Math.min(...spreads);
  const highest = Math.max(...spreads);
  const q95 = cutoff.quantiles.find((row) => row.quantile === 0.95);
  const growth = q95 ? ` The 95th percentile grows as L^${q95.exponent.toFixed(2)}.` : '';
  return (
    `${head} ` +
    `Scanning the cutoff dimension moves it only between ${lowest.toFixed(2)} and ` +
    `${highest.toFixed(2)} (best ${cutoff.dimension.toFixed(2)} at ` +
    `${cutoff.residual.toFixed(2)}), so the three sizes do not identify one.` +
    growth
  );
}

/** The entry the fit chart draws, defaulting to the middle lattice the product carries. */
export function entryFor(document: HeritageDocument, lattice: number): LatticeEntry {
  const chosen = document.lattices.find((entry) => entry.lattice === lattice);
  const fallback = chosen ?? document.lattices[0];
  if (!fallback) throw new Error('the heritage product carries no lattices');
  return fallback;
}
