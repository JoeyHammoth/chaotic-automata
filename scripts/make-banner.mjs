// Generate the repository banner pair and social-preview artwork from the site's own palette.
//
// Run with `node scripts/make-banner.mjs` from the repository root. The output is committed, so the
// README has no runtime dependency on an image host; re-run this when the name, tagline or palette
// changes. The script fails if any text pair drops below WCAG AA contrast.

import { mkdirSync, writeFileSync } from 'node:fs';

const OUT = '.github/assets';
const NAME = 'Computation Atlas';
const TAGLINE = 'A navigable map of the space of simple programs';
const STATS = '262,144 Life-like rules · 512 × 512 · every figure carries its seed';

// Aurora preset, teal character. Hex because SVG renderers do not parse oklch().
const palettes = {
  dark: { bg: '#0b0f12', fg: '#f2f7f7', muted: '#a7b6b6', accent: '#7bd1c0', accent2: '#b39ddb' },
  light: { bg: '#fbfdfd', fg: '#0d1a1a', muted: '#4d5f5f', accent: '#0f766e', accent2: '#5b3fa8' },
};

const esc = (s) => s.replace(/[<>&"']/g, (c) => `&#${c.charCodeAt(0)};`);

const lin = (v) => ((v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
const lum = (hex) => {
  const n = parseInt(hex.slice(1), 16);
  return 0.2126 * lin((n >> 16) & 255) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255);
};
const contrast = (a, b) => {
  const [hi, lo] = [lum(a), lum(b)].sort((m, n) => n - m);
  return (hi + 0.05) / (lo + 0.05);
};

function assertContrast(scheme, p) {
  const checks = [
    ['fg/bg', contrast(p.fg, p.bg), 4.5],
    ['muted/bg', contrast(p.muted, p.bg), 4.5],
    ['accent/bg', contrast(p.accent, p.bg), 3],
  ];
  for (const [name, got, min] of checks) {
    if (got < min) throw new Error(`${scheme}: ${name} contrast ${got.toFixed(2)} < ${min}`);
  }
}

// Deterministic so a regenerated banner does not churn in git.
const rng = (seed) => () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 2 ** 32;

const SANS =
  "ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif";
const MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace";

function artwork(p, w, h) {
  const r = rng(208);
  const dots = Array.from({ length: 90 }, () => {
    const x = w * 0.52 + r() * w * 0.47;
    const y = r() * h;
    return `<circle cx="${x.toFixed(0)}" cy="${y.toFixed(0)}" r="${(0.7 + r() * 1.7).toFixed(1)}" fill="${r() > 0.62 ? p.accent : p.accent2}" opacity="${(0.18 + r() * 0.55).toFixed(2)}"/>`;
  }).join('');

  return `<defs>
    <radialGradient id="glow" cx="78%" cy="18%" r="72%">
      <stop offset="0" stop-color="${p.accent}" stop-opacity=".30"/>
      <stop offset="1" stop-color="${p.accent}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="rule" x1="0" x2="1">
      <stop offset="0" stop-color="${p.accent}" stop-opacity=".8"/>
      <stop offset="1" stop-color="${p.accent2}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect width="${w}" height="${h}" fill="${p.bg}"/>
  <rect width="${w}" height="${h}" fill="url(#glow)"/>
  ${dots}
  <path d="M0 ${h - 1}H${w}" stroke="url(#rule)" stroke-width="1.5"/>`;
}

function banner(scheme, w = 1280, h = 320) {
  const p = palettes[scheme];
  assertContrast(scheme, p);
  const title = 64;
  const tagline = 22;
  const stats = 17;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(NAME)}: ${esc(TAGLINE)}">
  ${artwork(p, w, h)}
  <text x="80" y="${h * 0.5}" font-family="${SANS}" font-size="${title}" font-weight="700" fill="${p.fg}" letter-spacing="-1.5">${esc(NAME)}</text>
  <text x="80" y="${h * 0.5 + tagline * 2}" font-family="${SANS}" font-size="${tagline}" fill="${p.muted}">${esc(TAGLINE)}</text>
  <text x="80" y="${h * 0.5 + tagline * 2 + stats * 1.9}" font-family="${MONO}" font-size="${stats}" fill="${p.accent}">${esc(STATS)}</text>
</svg>
`;
}

function social() {
  const p = palettes.dark;
  assertContrast('dark', p);
  const w = 1280;
  const h = 640;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(NAME)}: ${esc(TAGLINE)}">
  ${artwork(p, w, h)}
  <text x="88" y="286" font-family="${SANS}" font-size="88" font-weight="700" fill="${p.fg}" letter-spacing="-2.5">${esc(NAME)}</text>
  <text x="88" y="352" font-family="${SANS}" font-size="30" fill="${p.muted}">${esc(TAGLINE)}</text>
  <text x="88" y="420" font-family="${MONO}" font-size="20" fill="${p.accent}">${esc(STATS)}</text>
</svg>
`;
}

mkdirSync(OUT, { recursive: true });
for (const scheme of ['dark', 'light']) {
  writeFileSync(`${OUT}/banner-${scheme}.svg`, banner(scheme));
}
writeFileSync(`${OUT}/social-preview.svg`, social());
console.log('Banner pair and social-preview.svg written.');
