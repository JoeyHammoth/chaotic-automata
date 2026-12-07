import { describe, expect, it } from 'vitest';

import {
  collapseClaim,
  entryFor,
  fitRows,
  formatInterval,
  formatTail,
  provenance,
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
    },
  ],
  collapse: {
    dimension: 2,
    exponent: 1.337,
    residual: 1.148,
    curves: [
      { lattice: 64, points: [[0, 1]] },
      { lattice: 128, points: [[0, 1]] },
    ],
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

  it('states the seeds, window and commit the figures came from', () => {
    expect(provenance(document)).toContain('seeds 11, 23');
    expect(provenance(document)).toContain('20,000 drops each');
    expect(provenance(document)).toContain('commit abc1234');
  });

  it('calls the collapse an overlay check, with its scatter', () => {
    expect(collapseClaim(document)).toContain('RMS scatter 1.15');
    expect(collapseClaim(document)).toContain('not a fit');
    expect(collapseClaim(document)).toContain('64², 128²');
  });

  it('falls back to the first lattice when the chosen one is absent', () => {
    expect(entryFor(document, 256).lattice).toBe(64);
    expect(entryFor(document, 128).lattice).toBe(128);
  });
});
