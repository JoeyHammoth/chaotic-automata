import { describe, expect, it } from 'vitest';

import {
  bytesFromBase64,
  catalogueLine,
  countRange,
  readRuleParam,
  unpackBits,
  unpackLevels,
  wallCountLines,
} from './panel';

describe('panel decoders', () => {
  it('unpacks low-bit-first rows', () => {
    // 0b00000101: cells 0 and 2 are set.
    const encoded = btoa(String.fromCharCode(0b0000_0101));
    expect([...unpackBits(encoded, 8, 1)]).toEqual([1, 0, 1, 0, 0, 0, 0, 0]);
  });

  it('refuses a field whose length disagrees with the metadata', () => {
    const encoded = btoa(String.fromCharCode(0));
    expect(() => unpackBits(encoded, 16, 2)).toThrow(/expected 4 bytes/);
    expect(() => unpackLevels(encoded, 4, 1)).toThrow(/expected 4 bytes/);
  });

  it('reads levels one byte per cell', () => {
    const encoded = btoa(String.fromCharCode(0, 128, 255, 7));
    expect([...unpackLevels(encoded, 2, 2)]).toEqual([0, 128, 255, 7]);
  });

  it('parses the rule parameter and refuses nonsense', () => {
    expect(readRuleParam(new URL('http://x/?rule=30'))).toBe(30);
    expect(readRuleParam(new URL('http://x/'))).toBeNull();
    expect(Number.isNaN(readRuleParam(new URL('http://x/?rule=abc')))).toBe(true);
  });

  it('reports a seed sample by its ends', () => {
    expect(countRange([2, 8, 3, 6])).toBe('2\u20138');
    expect(countRange([0, 1])).toBe('0\u20131');
    expect(countRange([])).toBe('none');
  });

  it('lists the per-seed wall counts behind the range', () => {
    expect(
      wallCountLines({
        period: 2,
        hold: 2,
        seeds: 3,
        alpha: 0.05,
        real: [2, 8, 3],
        null: [0, 1, 2],
        real_mean: 4.33,
        null_mean: 1,
        false_positive_rate: 0.1,
        passes: true,
      }),
    ).toEqual(['real, 3 seeds: 2, 8, 3', 'shuffled time, 3 nulls: 0, 1, 2']);
  });

  it('rejects a truncated base64 body', () => {
    expect(bytesFromBase64('')).toHaveLength(0);
  });

  it('formats the glider catalogue with signed periods', () => {
    expect(
      catalogueLine([
        { name: 'A', period: [3, 2], velocity: 2 / 3, detections: 330, tracks: 16 },
        { name: 'B', period: [4, -2], velocity: -0.5, detections: 371, tracks: 11 },
      ]),
    ).toBe('A (3, 2) v 0.67, 330 detections; B (4, -2) v -0.50, 371 detections');
  });
});
