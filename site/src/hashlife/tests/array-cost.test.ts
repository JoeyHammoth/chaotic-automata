import { existsSync, readFileSync } from 'node:fs';

import { describe, expect, it } from 'vitest';

import { parseRule } from '../../engine';
import { ruleMask } from '../../engine/lib/rule';
import { writeMacrocell } from '../lib/macrocell';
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
  hl_load_macrocell(mask: number, len: number): number;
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

/** Load a macrocell into a fresh instance the way the page does, and return its exports. */
async function loadMacrocell(text: string): Promise<Exports> {
  const { instance } = await WebAssembly.instantiate(readFileSync(WASM), {});
  const engine = instance.exports as unknown as Exports;
  const bytes = new TextEncoder().encode(text);
  const pointer = engine.hl_input(bytes.length);
  new Uint8Array(engine.memory.buffer, pointer, bytes.length).set(bytes);
  expect(engine.hl_load_macrocell(ruleMask(parseRule('B3/S23')), bytes.length)).toBe(1);
  return engine;
}

function megabytes(engine: Exports): number {
  return engine.memory.buffer.byteLength / 1024 ** 2;
}

async function timed(work: () => Promise<Exports>): Promise<{ engine: Exports; ms: number }> {
  const began = performance.now();
  const engine = await work();
  return { engine, ms: performance.now() - began };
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
      // macrocell reader; the reader's own ~69 MB is pinned in the next case, because the two
      // figures are not each other's remainder.
      const array = spread(parseRle(readFileSync(FIXTURE, 'utf8')), 2, 2);
      expect([array.width, array.height]).toEqual([6154, 6154]);
      expect(population(array)).toBe(258_764);
      const engine = await load(array);
      expect(engine.hl_node_count()).toBe(987_560);
      expect(megabytes(engine)).toBeGreaterThan(100);
      expect(megabytes(engine)).toBeLessThan(104);
    },
  );

  it.skipIf(!existsSync(WASM))(
    'costs 987,560 nodes and about 69 MB read as a macrocell',
    async () => {
      // What the page loads: the reader parses the file inside the module, so the 38 MB byte grid
      // the grid path needs is never built. Same tree, one fresh instance, so the peak is its own.
      const array = spread(parseRle(readFileSync(FIXTURE, 'utf8')), 2, 2);
      expect([array.width, array.height]).toEqual([6154, 6154]);
      const engine = await loadMacrocell(writeMacrocell(array, 0));
      expect(engine.hl_node_count()).toBe(987_560);
      expect(megabytes(engine)).toBeGreaterThan(67);
      expect(megabytes(engine)).toBeLessThan(71);
    },
    30_000,
  );

  it.skipIf(!existsSync(WASM))(
    'builds the same tree within twice the grid loader time',
    async () => {
      // The performance page's 3,005 ms and 2,517 ms are one machine's medians; what travels is
      // that the reader pays a small multiple for the same tree, not an order of magnitude. The
      // inputs the table quotes are pinned here too: 1,740,165 bytes of M2 text, a 36 MB grid.
      const array = spread(parseRle(readFileSync(FIXTURE, 'utf8')), 2, 2);
      const text = writeMacrocell(array, 0);
      expect(new TextEncoder().encode(text)).toHaveLength(1_740_165);
      expect(array.cells).toHaveLength(6154 ** 2);
      const grid = await timed(() => load(array));
      const reader = await timed(() => loadMacrocell(text));
      expect(reader.engine.hl_node_count()).toBe(grid.engine.hl_node_count());
      expect(reader.ms).toBeLessThan(grid.ms * 2.5);
      expect(reader.ms).toBeLessThan(20_000);
    },
    60_000,
  );
});
