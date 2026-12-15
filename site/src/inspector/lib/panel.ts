// The panel product is base64 of packed bytes; decode it here, in one place, so the page never has
// to guess an encoding. The layouts are stated in the product itself (panel.json `encodings`).

export interface PanelClaim {
  text: string;
  source: string;
  verified: boolean;
}

export interface PanelDomain {
  description: string;
  pattern: (number | null)[];
  coverage: number;
  period: number;
}

export interface PanelRegion {
  description: string;
  walls_mean: number;
  wall_fraction: number;
  rows: number;
}

export interface PanelTrack {
  id: number;
  glider?: string;
  start: number;
  end: number;
  lifetime: number;
  velocity: number;
  period: [number, number] | null;
  cells: number;
  rows: [number, number][];
}

export interface PanelCollision {
  time: number;
  kind: string;
  inputs: number[];
  outputs: number[];
}

export interface PanelKink {
  period: number;
  hold: number;
  seeds: number;
  alpha: number;
  real: number[];
  null: number[];
  real_mean: number;
  null_mean: number;
  false_positive_rate: number;
  passes: boolean;
}

export interface PanelEther {
  description: string;
  pattern: number[];
  spatial_period: number;
  time_period: number;
  drift: number;
  rows: number;
  coverage: number;
}

export interface PanelGlider {
  name: string;
  period: [number, number];
  velocity: number;
  detections: number;
  tracks: number;
}

export interface PanelRule {
  version: number;
  rule: number;
  width: number;
  steps: number;
  seed: number;
  settle: number;
  radius: number;
  support: { dimension: string; radius: number; note: string };
  claim: PanelClaim | null;
  periodic: PanelDomain | null;
  region: PanelRegion | null;
  traveling: PanelEther | null;
  catalogue: PanelGlider[];
  kinks: PanelKink | null;
  encodings: Record<string, string>;
  fields: { raw: string; filtered: string | null; complexity: string; damage: string };
  tracks: PanelTrack[];
  collisions: PanelCollision[];
  states: { count: number; past: number; future: number; undecided: number };
}

export interface PanelDocument {
  version: number;
  generator: string;
  seed: number;
  width: number;
  steps: number;
  settle: number;
  rules: PanelRule[];
}

/** The individual per-seed wall counts behind a range: the real field first, then its nulls. */
export function wallCountLines(kinks: PanelKink): string[] {
  return [
    `real, ${kinks.real.length} seeds: ${kinks.real.join(', ')}`,
    `shuffled time, ${kinks.null.length} nulls: ${kinks.null.join(', ')}`,
  ];
}

/** The smallest and largest count in a seed sample, for showing the spread beside a mean. */
export function countRange(values: number[]): string {
  if (values.length === 0) return 'none';
  return `${Math.min(...values)}\u2013${Math.max(...values)}`;
}

/** One line per primitive glider: signed period, velocity and detections in the recorded window. */
export function catalogueLine(catalogue: PanelGlider[]): string {
  return catalogue
    .map(
      (entry) =>
        `${entry.name} (${entry.period[0]}, ${entry.period[1]}) v ${entry.velocity.toFixed(2)}, ` +
        `${entry.detections} detections`,
    )
    .join('; ');
}

export function bytesFromBase64(encoded: string): Uint8Array {
  const binary = atob(encoded);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  return bytes;
}

export function unpackBits(encoded: string, width: number, height: number): Uint8Array {
  const bytes = bytesFromBase64(encoded);
  const stride = Math.ceil(width / 8);
  if (bytes.length !== stride * height) {
    throw new Error(`expected ${stride * height} bytes, found ${bytes.length}`);
  }
  const cells = new Uint8Array(width * height);
  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const byte = bytes[y * stride + (x >> 3)] ?? 0;
      cells[y * width + x] = (byte >> (x & 7)) & 1;
    }
  }
  return cells;
}

export function unpackLevels(encoded: string, width: number, height: number): Uint8Array {
  const bytes = bytesFromBase64(encoded);
  if (bytes.length !== width * height) {
    throw new Error(`expected ${width * height} bytes, found ${bytes.length}`);
  }
  return bytes;
}

export function readRuleParam(url: URL): number | null {
  const raw = url.searchParams.get('rule');
  if (raw === null) return null;
  const value = Number(raw);
  return Number.isInteger(value) ? value : Number.NaN;
}

export function readTrackParam(url: URL): number | null {
  const raw = url.searchParams.get('track');
  if (raw === null) return null;
  const value = Number(raw);
  return Number.isInteger(value) ? value : null;
}
