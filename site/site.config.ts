/**
 * The Theme Manifest — the one file that decides what this project looks like.
 *
 * The site is a Vite multi-page app rather than Astro + Starlight: its six routes are canvas
 * instruments with URL-restored state and measured LCP, transfer, frame and accessibility gates,
 * so the style guide's foundation is applied on top of the existing build instead of replacing it
 * (SITE_STYLE_GUIDE §2.1 and §15.3 permit this when the reason is written down). `DOCS_AUDIT.md`
 * records that reason.
 *
 * Character: a dark, precise scientific instrument. The preset is `aurora` because this is a
 * data-heavy platform rather than long-form editorial prose; the hue is the project's own teal,
 * carried over from the original page, and the secondary is a cool violet for structure.
 */

export type Archetype = 'precision' | 'luminous' | 'editorial' | 'themed';
export type Preset = 'aurora' | 'graphite' | 'paper' | 'terminal' | 'heritage' | 'neo' | 'legible';
export type StageKind = 'graph' | 'field' | 'surface' | 'object' | 'diagram3d' | 'none';

const theme = {
  site: {
    name: 'Computation Atlas',
    description:
      'A navigable map of the space of simple programs — where order ends, chaos begins, and computation lives in between.',
    url: 'https://joeyhammoth.github.io',
    base: '/chaotic-automata',
    repo: 'https://github.com/JoeyHammoth/chaotic-automata',
  },
  character: {
    archetype: 'luminous' as Archetype,
    preset: 'aurora' as Preset,
    modifiers: ['grain', 'glow'] as Array<'glass' | 'bento' | 'grain' | 'glow'>,
    mood: ['precise', 'curious', 'honest'],
    accentHue: 175,
    accent2Hue: 285,
    defaultTheme: 'dark' as 'dark' | 'light',
    fonts: {
      sans: 'Inter Variable',
      mono: 'JetBrains Mono Variable',
      display: null as string | null,
    },
    motifs: ['soft-glow', 'grain'],
  },
  stage: {
    // The Stage is the atlas canvas itself: one signature interactive idea, already built, with a
    // static screenshot as its poster. No second WebGL scene is added for decoration.
    kind: 'none' as StageKind,
    concept:
      'A 512 × 512 chart of every Life-like rule: position is the rule, colour is what it does, and clicking a cell runs it live beside the map.',
    interaction: 'param-slider',
    dataSource: 'products/atlas/manifest.json',
    fallback: 'docs/assets/atlas.png',
  },
  motion: {
    intensity: 'medium' as 'minimal' | 'medium' | 'expressive',
    smoothScroll: false,
    pageTransitions: false,
  },
  repoDocs: {
    banner: 'generated' as 'generated' | 'third-party' | 'logo-only' | 'none',
    badgeStyle: 'flat-square' as 'flat' | 'flat-square' | 'plastic' | 'for-the-badge' | 'social',
    badges: ['ci', 'pages', 'license', 'docs', 'python'],
    diagrams: 'mermaid' as 'mermaid' | 'mermaid+d2' | 'none',
    demo: 'screenshot' as 'none' | 'screenshot' | 'vhs-gif',
    wiki: 'synced' as 'none' | 'synced',
    agentsFile: true,
    changelog: 'manual' as 'release-please' | 'git-cliff' | 'manual',
    emoji: 'none' as 'none' | 'sparing' | 'playful',
    publishesToRegistry: false,
  },
} as const;

export default theme;
