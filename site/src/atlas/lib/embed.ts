// The `CAEM` reader from products/embeddings (#222). Both binary files carry a 16-byte little-endian
// header `<4sIII`: magic, version, rule count and dimensions, followed by row-major float16 values in
// atlas chart order (index = survival_index * 512 + birth_index). The page refuses an unknown
// version or a short body instead of guessing.

export const EMBED_MAGIC = 'CAEM';
export const EMBED_VERSION = 1;
export const EMBED_HEADER_BYTES = 16;

export interface EmbeddingTable {
  rules: number;
  dims: number;
  values: Float32Array;
}

export interface EmbeddingFileRecord {
  path: string;
  shape: [number, number];
  min?: [number, number];
  max?: [number, number];
}

export interface EmbeddingManifest {
  schema: number;
  kind: string;
  version: number;
  rules: number;
  seed: number;
  model: { name: string; revision: string; license: string };
  reduction: { explained_variance_ratio: number[]; compact_dims: number };
  files: { embed2d: EmbeddingFileRecord; vectors: EmbeddingFileRecord };
}

export interface Neighbour {
  index: number;
  similarity: number;
}

function halfToFloat(bits: number): number {
  const sign = (bits & 0x8000) === 0 ? 1 : -1;
  const exponent = (bits >> 10) & 0x1f;
  const fraction = bits & 0x3ff;
  if (exponent === 0) return sign * fraction * 2 ** -24;
  if (exponent === 0x1f) return fraction === 0 ? sign * Infinity : NaN;
  return sign * (1 + fraction / 1024) * 2 ** (exponent - 15);
}

export function parseEmbedding(buffer: ArrayBuffer): EmbeddingTable {
  if (buffer.byteLength < EMBED_HEADER_BYTES) {
    throw new Error('embedding file is shorter than its header');
  }
  const view = new DataView(buffer);
  const magic = String.fromCharCode(
    view.getUint8(0),
    view.getUint8(1),
    view.getUint8(2),
    view.getUint8(3),
  );
  if (magic !== EMBED_MAGIC) throw new Error(`not an embedding file: magic is '${magic}'`);
  const version = view.getUint32(4, true);
  if (version !== EMBED_VERSION) {
    throw new Error(`embedding schema ${version} is not supported; expected ${EMBED_VERSION}`);
  }
  const rules = view.getUint32(8, true);
  const dims = view.getUint32(12, true);
  const expected = rules * dims * 2;
  const body = buffer.slice(EMBED_HEADER_BYTES);
  if (body.byteLength !== expected) {
    throw new Error(`embedding expected ${expected} bytes of samples, found ${body.byteLength}`);
  }
  const raw = new Uint16Array(body);
  const values = new Float32Array(rules * dims);
  for (let index = 0; index < values.length; index += 1) {
    values[index] = halfToFloat(raw[index] ?? 0);
  }
  return { rules, dims, values };
}

/** Cosine neighbours of one rule. The stored vectors are L2-normalised, so similarity is a dot product. */
export function nearestRules(
  queryIndex: number,
  table: EmbeddingTable,
  topK = 10,
): Neighbour[] {
  if (!Number.isInteger(queryIndex) || queryIndex < 0 || queryIndex >= table.rules) {
    throw new Error(`rule index ${queryIndex} is outside 0..${table.rules - 1}`);
  }
  if (topK < 1) throw new Error('topK must be at least 1');
  const { dims, values } = table;
  const query = values.subarray(queryIndex * dims, (queryIndex + 1) * dims);
  const best: Neighbour[] = [];
  for (let index = 0; index < table.rules; index += 1) {
    if (index === queryIndex) continue;
    let dot = 0;
    const offset = index * dims;
    for (let d = 0; d < dims; d += 1) dot += query[d]! * values[offset + d]!;
    if (best.length < topK) {
      best.push({ index, similarity: dot });
      best.sort((a, b) => b.similarity - a.similarity || a.index - b.index);
    } else {
      const last = best[best.length - 1];
      if (last && (dot > last.similarity || (dot === last.similarity && index < last.index))) {
        best[best.length - 1] = { index, similarity: dot };
        best.sort((a, b) => b.similarity - a.similarity || a.index - b.index);
      }
    }
  }
  return best;
}

/** Chart pixel counts for the 2D PCA layout, scaled from the manifest's recorded min and max. */
export function paintEmbeddingLayout(
  canvas: HTMLCanvasElement,
  table: EmbeddingTable,
  min: [number, number],
  max: [number, number],
): void {
  if (table.dims !== 2) throw new Error(`embed2d has ${table.dims} dimensions, expected 2`);
  const context = canvas.getContext('2d');
  if (!context) return;
  const width = canvas.width;
  const height = canvas.height;
  const margin = 10;
  const spanX = max[0] - min[0] || 1;
  const spanY = max[1] - min[1] || 1;
  const counts = new Uint32Array(width * height);
  let peak = 0;
  for (let index = 0; index < table.rules; index += 1) {
    const px = table.values[index * 2] ?? 0;
    const py = table.values[index * 2 + 1] ?? 0;
    const x = Math.min(
      width - 1 - margin,
      Math.max(margin, Math.round(margin + ((px - min[0]) / spanX) * (width - 1 - 2 * margin))),
    );
    const y = Math.min(
      height - 1 - margin,
      Math.max(
        margin,
        Math.round(height - 1 - margin - ((py - min[1]) / spanY) * (height - 1 - 2 * margin)),
      ),
    );
    const cell = y * width + x;
    const next = (counts[cell] ?? 0) + 1;
    counts[cell] = next;
    if (next > peak) peak = next;
  }
  const image = context.createImageData(width, height);
  const data = image.data;
  const scale = Math.log1p(peak) || 1;
  for (let cell = 0; cell < counts.length; cell += 1) {
    const count = counts[cell] ?? 0;
    const offset = cell * 4;
    if (count === 0) {
      data[offset] = 5;
      data[offset + 1] = 7;
      data[offset + 2] = 10;
      data[offset + 3] = 255;
      continue;
    }
    const t = Math.min(1, Math.log1p(count) / scale);
    data[offset] = Math.round(24 + 99 * t);
    data[offset + 1] = Math.round(70 + 139 * t);
    data[offset + 2] = Math.round(82 + 110 * t);
    data[offset + 3] = 255;
  }
  context.putImageData(image, 0, 0);
}
