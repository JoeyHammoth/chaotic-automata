import { existsSync, readFileSync } from 'node:fs';

import { describe, expect, it } from 'vitest';

import { parseRule } from '../../engine';
import { ruleMask } from '../../engine/lib/rule';
import { parseRle, population, spread, type Pattern } from '../lib/rle';

// Both arrays are measured through the built module on a fresh instance per pattern, because wasm
// memory never shrinks and a shared instance would report the peak of whatever pattern ran first.
// The methods page quotes both costs: edge to edge no subtree is shared, and the 4096-spaced array
// the page actually ships shares most of them. Run `npm run build:wasm` first; the site's CI job
// does, so the pins run there.
const WASM = new URL('../../../public/engine.wasm', import.meta.url);
const FIXTURE = new URL('../../../public/fixtures/otcametapixel.rle', import.meta.url);

function edgeToEdge(pattern: Pattern, columns: number, rows: number): Pattern {
  const width = columns * pattern.width;
  const height = rows * pattern.height;
  const cells = new Uint8Array(width * height);
  for (let row = 0; row < rows; row++) {
    for (let column = 0; column < columns; column++) {
      for (let y = 0; y < pattern.height; y++) {
        const from = y * pattern.width;
        const to = (row * pattern.height + y) * width + column * pattern.width;
        cells.set(pattern.cells.subarray(from, from + pattern.width), to);
      }
    }
  }
  return { ...pattern, width, height, cells };
}

interface Exports {
  memory: WebAssembly.Memory;
  hl_input(len: number): number;
  hl_load(mask: number, width: number, height: number): number;
  hl_node_count(): number;
  hl_cap(): number;
}

/** Load a pattern into a fresh instance and return that instance's exports. */
async function load(pattern: Pattern): Promise<Exports> {
  const { instance } = await WebAssembly.instantiate(readFileSync(WASM), {});
  const engine = instance.exports as unknown as Exports;
  const pointer = engine.hl_input(pattern.cells.length);
  new Uint8Array(engine.memory.buffer, pointer, pattern.cells.length).set(pattern.cells);
  expect(engine.hl_load(ruleMask(parseRule('B3/S23')), pattern.width, pattern.height)).toBe(1);
  return engine;
}

function megabytes(engine: Exports): number {
  return engine.memory.buffer.byteLength / 1024 ** 2;
}

describe('the metapixel array', () => {
  it.skipIf(!existsSync(WASM))(
    'costs 2,307,268 nodes and about 274 MB edge to edge',
    async () => {
      const array = edgeToEdge(parseRle(readFileSync(FIXTURE, 'utf8')), 2, 2);
      expect([array.width, array.height]).toEqual([4116, 4116]);
      expect(population(array)).toBe(258_764);
      const engine = await load(array);
      expect(engine.hl_cap()).toBe(4_194_304);
      expect(engine.hl_node_count()).toBe(2_307_268);
      expect(megabytes(engine)).toBeGreaterThan(272);
      expect(megabytes(engine)).toBeLessThan(276);
    },
  );

  it.skipIf(!existsSync(WASM))(
    'costs 987,560 nodes and about 102 MB at the spacing the page ships',
    async () => {
      // 102 MB is the grid loader's cost, which is how the same tree was measured before the
      // macrocell reader; the reader's own ~69 MB is on the performance page and is not pinned
      // here, because the two figures are not each other's remainder.
      const array = spread(parseRle(readFileSync(FIXTURE, 'utf8')), 2, 2);
      expect([array.width, array.height]).toEqual([6154, 6154]);
      expect(population(array)).toBe(258_764);
      const engine = await load(array);
      expect(engine.hl_node_count()).toBe(987_560);
      expect(megabytes(engine)).toBeGreaterThan(100);
      expect(megabytes(engine)).toBeLessThan(104);
    },
  );
});
