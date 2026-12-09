import { existsSync, readFileSync } from 'node:fs';

import { describe, expect, it } from 'vitest';

import { parseRule } from '../../engine';
import { ruleMask } from '../../engine/lib/rule';
import { parseRle, population, type Pattern } from '../lib/rle';

// The methods page quotes the edge-to-edge array, not the 4096-spaced one the page ships: four
// copies of the 2058-cell unit cell with no gap are 4116x4116, and 2058 is not a power of two, so
// every copy sits at a different phase of the quadtree and no subtree is shared. It is measured
// through the built module on a fresh instance, because wasm memory never shrinks and a shared
// instance would report the peak of whatever pattern ran first. Run `npm run build:wasm` first;
// the site's CI job does, so the pin runs there.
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

describe('the edge-to-edge metapixel array', () => {
  it.skipIf(!existsSync(WASM))(
    'costs 2,307,268 nodes and about 274 MB of module memory',
    async () => {
      const metapixel = parseRle(readFileSync(FIXTURE, 'utf8'));
      const array = edgeToEdge(metapixel, 2, 2);
      expect([array.width, array.height]).toEqual([4116, 4116]);
      expect(population(array)).toBe(258_764);

      const { instance } = await WebAssembly.instantiate(readFileSync(WASM), {});
      const engine = instance.exports as unknown as Exports;
      const pointer = engine.hl_input(array.cells.length);
      new Uint8Array(engine.memory.buffer, pointer, array.cells.length).set(array.cells);
      expect(engine.hl_load(ruleMask(parseRule('B3/S23')), array.width, array.height)).toBe(1);
      expect(engine.hl_cap()).toBe(4_194_304);
      expect(engine.hl_node_count()).toBe(2_307_268);
      const memoryMB = engine.memory.buffer.byteLength / 1024 ** 2;
      expect(memoryMB).toBeGreaterThan(272);
      expect(memoryMB).toBeLessThan(276);
    },
  );
});
