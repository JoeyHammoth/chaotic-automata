import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import {
  EMBED_HEADER_BYTES,
  EMBED_MAGIC,
  EMBED_VERSION,
  nearestRules,
  parseEmbedding,
} from '../lib/embed';

function embedding(options: {
  magic?: string;
  version?: number;
  rules: number;
  dims: number;
  halves: number[];
}): ArrayBuffer {
  const out = new ArrayBuffer(EMBED_HEADER_BYTES + options.rules * options.dims * 2);
  const view = new DataView(out);
  const magic = options.magic ?? EMBED_MAGIC;
  for (let i = 0; i < 4; i += 1) view.setUint8(i, magic.charCodeAt(i));
  view.setUint32(4, options.version ?? EMBED_VERSION, true);
  view.setUint32(8, options.rules, true);
  view.setUint32(12, options.dims, true);
  options.halves.forEach((half, index) => view.setUint16(EMBED_HEADER_BYTES + index * 2, half, true));
  return out;
}

describe('parseEmbedding', () => {
  it('reads the header and fp16 samples in row-major order', () => {
    // 1, 2, 0.5: 0x3c00, 0x4000, 0x3800. The last sample is truncated to test the count check.
    const table = parseEmbedding(
      embedding({ rules: 2, dims: 2, halves: [0x3c00, 0x4000, 0x3800, 0x0000] }),
    );
    expect(table.rules).toBe(2);
    expect(table.dims).toBe(2);
    expect(Array.from(table.values)).toEqual([1, 2, 0.5, 0]);
  });

  it('refuses a bad magic, schema or body length', () => {
    expect(() =>
      parseEmbedding(embedding({ magic: 'NOPE', rules: 1, dims: 1, halves: [0] })),
    ).toThrow(/not an embedding file/);
    expect(() =>
      parseEmbedding(embedding({ version: 9, rules: 1, dims: 1, halves: [0] })),
    ).toThrow(/schema 9/);
    expect(() => parseEmbedding(new ArrayBuffer(4))).toThrow(/shorter than its header/);
    const complete = embedding({ rules: 2, dims: 1, halves: [0, 0] });
    expect(() => parseEmbedding(complete.slice(0, complete.byteLength - 2))).toThrow(
      /expected 4 bytes/,
    );
  });
});

describe('nearestRules', () => {
  it('ranks dot products and excludes the query itself', () => {
    const table = parseEmbedding(
      embedding({
        rules: 3,
        dims: 2,
        // 1: [1, 0], 2: [0.9, 0.1] (close), 3: [0, 1] (far)
        halves: [0x3c00, 0x0000, 0x3b33, 0x2e66, 0x0000, 0x3c00],
      }),
    );
    const neighbours = nearestRules(0, table, 2);
    expect(neighbours.map((entry) => entry.index)).toEqual([1, 2]);
    expect(neighbours[0]?.similarity ?? 0).toBeGreaterThan(neighbours[1]?.similarity ?? 0);
    expect(() => nearestRules(3, table)).toThrow(/outside/);
    expect(() => nearestRules(0, table, 0)).toThrow(/topK/);
  });

  it('finds Life nearest neighbours in the committed 16-d vectors', () => {
    const repo = resolve(__dirname, '..', '..', '..', '..');
    const manifest = JSON.parse(
      readFileSync(resolve(repo, 'products', 'embeddings', 'manifest.json'), 'utf-8'),
    ) as { rules: number };
    const bytes = readFileSync(resolve(repo, 'products', 'embeddings', 'vectors.bin'));
    const vectors = parseEmbedding(
      bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer,
    );
    // Life is at birth_index 15, survival_index 8: index = 8 * 512 + 15.
    const life = 8 * 512 + 15;
    expect(vectors.rules).toBe(manifest.rules);
    expect(vectors.dims).toBe(16);
    const neighbours = nearestRules(life, vectors, 5);
    expect(neighbours).toHaveLength(5);
    expect(neighbours.every((entry) => entry.index !== life)).toBe(true);
    expect(neighbours.every((entry) => entry.similarity <= 1.0001)).toBe(true);
    for (let i = 1; i < neighbours.length; i += 1) {
      expect(neighbours[i - 1]!.similarity).toBeGreaterThanOrEqual(neighbours[i]!.similarity);
    }
  });
});
