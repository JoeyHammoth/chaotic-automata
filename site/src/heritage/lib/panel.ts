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

export interface ThresholdFit {
  xmin: number;
  alpha: number;
  interval: Interval;
  tail: number;
  fraction: number;
  distance: number;
  p: number;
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
  cutoff_model: [number, number][];
  thresholds: ThresholdFit[];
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

export interface CutoffFitEntry {
  lattice: number;
  alpha: number;
  scale: number;
  tail: number;
  distance: number;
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
      likelihood: {
        dimension: number;
        xmin: number;
        resamples: number;
        interval: Interval;
        fits: CutoffFitEntry[];
      } | null;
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

/** One row per lattice and threshold, in product order. */
export function thresholdRows(document: HeritageDocument): string[][] {
  return document.lattices.flatMap((entry) =>
    entry.thresholds.map((row) => [
      `${entry.lattice}²`,
      String(row.xmin),
      `${row.alpha.toFixed(3)} (${row.interval.low.toFixed(3)}–${row.interval.high.toFixed(3)})`,
      `${Math.round(row.fraction * 100)}%`,
      row.distance.toFixed(3),
      row.p.toFixed(2),
    ]),
  );
}

/** Whether the rejection survives the threshold being moved, said once rather than left to the eye. */
export function thresholdClaim(document: HeritageDocument): string {
  const rows = document.lattices.flatMap((entry) => entry.thresholds);
  const rejected = rows.filter((row) => row.p < 0.01).length;
  const thresholds = [...new Set(rows.map((row) => row.xmin))].join(', ');
  if (rejected === rows.length) {
    return (
      `Every fit at xmin = ${thresholds} is rejected (p < 0.01). The cutoff is not an artefact of ` +
      'one threshold: moving it moves the exponent, not the answer.'
    );
  }
  return (
    `${rejected} of ${rows.length} fits are not rejected at xmin = ${thresholds}. A threshold where ` +
    'the fit survives is a different statement about where the tail begins, not a better fit.'
  );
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

/** The cutoff the likelihood identifies, beside the scan that cannot. */
export function likelihoodClaim(document: HeritageDocument): string {
  const cutoff = document.collapse.cutoff;
  if (!cutoff) return '';
  const { likelihood } = cutoff;
  if (!likelihood) return 'The cutoff was scanned as an overlay parameter only.';
  const scales = likelihood.fits.map((fit) => Math.round(fit.scale).toLocaleString('en-US'));
  const plain = document.lattices.map((entry) => entry.fit.distance);
  const fitted = likelihood.fits.map((fit) => fit.distance);
  const interval = likelihood.interval;
  const width = interval.high - interval.low;
  return (
    `A power law with an exponential cutoff, fitted by maximum likelihood at xmin = ` +
    `${likelihood.xmin}, puts the scale at ${scales.join(', ')} topplings, which is ` +
    `L^${likelihood.dimension.toFixed(2)} (${interval.low.toFixed(2)}–${interval.high.toFixed(2)}, ` +
    `a band ${width.toFixed(2)} wide over ${likelihood.resamples} resamples of each lattice's ` +
    'counts, the sampling error of the three scales at that threshold rather than of the ' +
    'threshold itself). ' +
    'Its KS distance is ' +
    `${Math.min(...fitted).toFixed(3)}–${Math.max(...fitted).toFixed(3)} against ` +
    `${Math.min(...plain).toFixed(3)}–${Math.max(...plain).toFixed(3)} for the same counts ` +
    'without a cutoff.'
  );
}

/** The band the scan chart draws around the likelihood's dimension, named in its legend. */
export function scanIntervalLabel(interval: Interval): string {
  return `likelihood ${interval.low.toFixed(2)}–${interval.high.toFixed(2)}`;
}

/** The entry the fit chart draws, defaulting to the middle lattice the product carries. */
export function entryFor(document: HeritageDocument, lattice: number): LatticeEntry {
  const chosen = document.lattices.find((entry) => entry.lattice === lattice);
  const fallback = chosen ?? document.lattices[0];
  if (!fallback) throw new Error('the heritage product carries no lattices');
  return fallback;
}
