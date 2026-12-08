import { describe, expect, it } from 'vitest';

import {
  collapseClaim,
  entryFor,
  fitRows,
  formatInterval,
  formatTail,
  likelihoodClaim,
  provenance,
  scanIntervalLabel,
  thresholdClaim,
  thresholdRows,
  type HeritageDocument,
  type LatticeEntry,
} from './panel';

const document: HeritageDocument = {
  version: 1,
  generator: 'python -m computation_atlas.heritage',
  commit: 'abc1234',
  seeds: [11, 23],
  window: 20000,
  fill_height: 2.05,
  xmin: 10,
  dimension: 2,
  lattices: [
    {
      lattice: 64,
      avalanches: 17547,
      mean_size: 348.4,
      max_size: 14750,
      fit: { alpha: 1.369, xmin: 10, tail: 11231, fraction: 0.64, distance: 0.135, p: 0, resamples: 40 },
      interval: { mean: 1.369, low: 1.365, high: 1.373 },
      least_squares: { slope: -0.785, line: [[0, 3], [4, 0]] },
      points: [[0, 3]],
      model: [[0, 3]],
      cutoff_model: [[0, 3]],
      thresholds: [
        { xmin: 4, alpha: 1.316, interval: { mean: 1.316, low: 1.313, high: 1.319 }, tail: 13500, fraction: 0.77, distance: 0.136, p: 0 },
        { xmin: 10, alpha: 1.369, interval: { mean: 1.369, low: 1.365, high: 1.373 }, tail: 11231, fraction: 0.64, distance: 0.135, p: 0 },
      ],
    },
    {
      lattice: 128,
      avalanches: 17735,
      mean_size: 1282.2,
      max_size: 109284,
      fit: { alpha: 1.305, xmin: 10, tail: 11705, fraction: 0.66, distance: 0.118, p: 0, resamples: 40 },
      interval: { mean: 1.305, low: 1.302, high: 1.308 },
      least_squares: { slope: -0.472, line: [[0, 3], [5, 0]] },
      points: [[0, 3]],
      model: [[0, 3]],
      cutoff_model: [[0, 3]],
      thresholds: [
        { xmin: 4, alpha: 1.271, interval: { mean: 1.271, low: 1.269, high: 1.273 }, tail: 13800, fraction: 0.78, distance: 0.124, p: 0 },
        { xmin: 10, alpha: 1.305, interval: { mean: 1.305, low: 1.302, high: 1.308 }, tail: 11705, fraction: 0.66, distance: 0.118, p: 0 },
      ],
    },
  ],
  collapse: {
    dimension: 2,
    exponent: 1.337,
    residual: 0.286,
    curves: [
      { lattice: 64, points: [[0, 1]] },
      { lattice: 128, points: [[0, 1]] },
    ],
    cutoff: {
      dimension: 2.55,
      residual: 0.219,
      scan: [
        [1.0, 0.35],
        [2.55, 0.219],
        [3.5, 0.41],
      ],
      curves: [
        { lattice: 64, points: [[0, 1]] },
        { lattice: 128, points: [[0, 1]] },
      ],
      quantiles: [
        { quantile: 0.9, exponent: 1.436, values: [[64, 1035]] },
        { quantile: 0.95, exponent: 1.793, values: [[64, 1822]] },
        { quantile: 0.99, exponent: 2.141, values: [[64, 4399]] },
      ],
      likelihood: {
        dimension: 2.55,
        xmin: 10,
        resamples: 40,
        interval: { mean: 2.55, low: 2.49, high: 2.61 },
        fits: [
          { lattice: 64, alpha: 0.996, scale: 2723, tail: 11296, distance: 0.0105 },
          { lattice: 128, alpha: 1.06, scale: 16337, tail: 11753, distance: 0.0075 },
        ],
      },
    },
  },
};

function entryAt(index: number): LatticeEntry {
  const entry = document.lattices[index];
  if (!entry) throw new Error(`missing lattice ${index}`);
  return entry;
}

describe('the heritage panel', () => {
  it('formats the exponent with the interval the product carries', () => {
    expect(formatInterval(entryAt(0))).toBe('1.369 (1.365–1.373)');
    expect(formatTail(entryAt(0))).toBe('64%');
  });

  it('gives one row per lattice, in product order', () => {
    const rows = fitRows(document);
    expect(rows).toHaveLength(2);
    const row = rows[1];
    if (!row) throw new Error('the second row is missing');
    expect(row[0]).toBe('128²');
    expect(row[1]).toBe('17,735');
    expect(row[6]).toBe('-0.472');
  });

  it('gives one row per lattice and threshold, and says the rejection survives', () => {
    const rows = thresholdRows(document);
    expect(rows).toHaveLength(4);
    expect(rows[0]).toEqual(['64²', '4', '1.316 (1.313–1.319)', '77%', '0.136', '0.00']);
    expect(thresholdClaim(document)).toContain('Every fit at xmin = 4, 10 is rejected');
  });

  it('states the seeds, window and commit the figures came from', () => {
    expect(provenance(document)).toContain('seeds 11, 23');
    expect(provenance(document)).toContain('20,000 drops each');
    expect(provenance(document)).toContain('commit abc1234');
  });

  it('calls the collapse an overlay check, with its scatter and the scan', () => {
    const claim = collapseClaim(document);
    expect(claim).toContain('RMS scatter 0.29');
    expect(claim).toContain('not a fit');
    expect(claim).toContain('64², 128²');
    expect(claim).toContain('between 0.22 and 0.41');
    expect(claim).toContain('do not identify one');
    expect(claim).toContain('L^1.79');
  });

  it('states the scatter alone when the product has no cutoff scan', () => {
    const without = { ...document, collapse: { ...document.collapse, cutoff: null } };
    expect(collapseClaim(without)).toContain('RMS scatter 0.29');
    expect(collapseClaim(without)).not.toContain('Scanning the cutoff dimension');
  });

  it('states the cutoff the likelihood identifies, with its distance', () => {
    const claim = likelihoodClaim(document);
    expect(claim).toContain('2,723, 16,337');
    expect(claim).toContain('L^2.55 (2.49–2.61');
    expect(claim).toContain('a band 0.12 wide');
    expect(claim).toContain('40 resamples');
    expect(claim).toContain('sampling error');
    expect(claim).toContain('0.007–0.011');
    expect(claim).toContain('0.118–0.135');
  });

  it('says only that the cutoff was scanned when no likelihood fit exists', () => {
    const cutoff = document.collapse.cutoff;
    if (!cutoff) throw new Error('the fixture carries a cutoff');
    const without = {
      ...document,
      collapse: { ...document.collapse, cutoff: { ...cutoff, likelihood: null } },
    };
    expect(likelihoodClaim(without)).toContain('scanned');
    expect(likelihoodClaim(without)).not.toContain('L^');
    const none = { ...document, collapse: { ...document.collapse, cutoff: null } };
    expect(likelihoodClaim(none)).toBe('');
  });

  it('names the band the scan chart draws around the likelihood dimension', () => {
    expect(scanIntervalLabel({ mean: 2.55, low: 2.49, high: 2.61 })).toBe(
      'likelihood 2.49–2.61',
    );
    expect(scanIntervalLabel({ mean: 2.55, low: 2.4, high: 2.7 })).toBe('likelihood 2.40–2.70');
  });

  it('falls back to the first lattice when the chosen one is absent', () => {
    expect(entryFor(document, 256).lattice).toBe(64);
    expect(entryFor(document, 128).lattice).toBe(128);
  });
});
