// Record the README's demo: one real interaction with the built atlas, encoded to
// docs/assets/demo.gif. Nothing is composited or mocked — every frame is the page.
//
//   cd site && npm run build && npm run preview   # in another shell
//   node scripts/record-demo.mjs                  # writes docs/assets/demo.gif
//
// The recording zooms into a landmark label, clicks that cell to run the rule it names, then
// scrolls to the live rule panel and holds while it draws. It needs a Playwright Chromium
// (`npx playwright install chromium`) and an ffmpeg: $FFMPEG, one on PATH, or the copy Playwright
// ships in its browser cache (which is stripped and cannot write a GIF, so a full build is best).

import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, rmSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '..', '..');
const rawDir = resolve(root, '.scratch', 'demo', 'raw');
const gif = resolve(root, 'docs', 'assets', 'demo.gif');
const url = process.env.DEMO_URL ?? 'http://127.0.0.1:4173/';
const size = { width: 1280, height: 860 };
// The page's own background, painted before the app loads: the video opens on the app's colour, not
// on white, and a README rendered on a dark theme does not get a flash of blank white.
const shelf = `data:text/html,<style>html{background:%230b0e14}</style>`;

function ffmpegPath() {
  const candidates = [process.env.FFMPEG, 'ffmpeg'];
  const cache = join(homedir(), 'AppData', 'Local', 'ms-playwright');
  if (existsSync(cache)) {
    for (const entry of readdirSync(cache).filter((name) => name.startsWith('ffmpeg-'))) {
      const base = join(cache, entry);
      for (const name of readdirSync(base)) {
        if (name.startsWith('ffmpeg')) candidates.push(join(base, name));
      }
    }
  }
  for (const candidate of candidates.filter(Boolean)) {
    try {
      execFileSync(candidate, ['-version'], { stdio: 'ignore' });
      return candidate;
    } catch {
      // try the next one
    }
  }
  throw new Error('no ffmpeg found: set FFMPEG=/path/to/ffmpeg');
}

rmSync(rawDir, { recursive: true, force: true });
mkdirSync(rawDir, { recursive: true });

const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: size,
  deviceScaleFactor: 2,
  colorScheme: 'dark',
  recordVideo: { dir: rawDir, size },
});
const page = await context.newPage();
await page.goto(shelf);
await page.goto(url, { waitUntil: 'load' });
await page.waitForFunction(() => document.body.dataset.state === 'ready', null, { timeout: 90_000 });
// The map section starts below the pitch; scroll it to the top so the frame is the map, not the
// header, and re-read the boxes because they move with the scroll.
await page.evaluate(() => window.scrollTo(0, 288));
await page.waitForTimeout(800);
const startedAt = Date.now();

// The landmark labels sit on the cells they name, so a wheel over one zooms into that rule and the
// label grows in place; the click that follows runs the rule under the pointer.
const label = await page.locator('#labels li').first().boundingBox();
const cell = { x: label.x + 1, y: label.y + 1 };
await page.mouse.move(cell.x, cell.y);
await page.waitForTimeout(300);
for (let notch = 0; notch < 3; notch += 1) {
  await page.mouse.wheel(0, -120);
  await page.waitForTimeout(260);
}
await page.waitForTimeout(400);
await page.mouse.click(cell.x, cell.y);
await page.waitForTimeout(1500);

// Scroll to the panel so the click's result is in the same clip, and hold while it draws.
await page.evaluate(() => window.scrollTo({ top: 1010, behavior: 'smooth' }));
await page.waitForTimeout(700);
await page.waitForTimeout(2200);

await page.close();
await context.close();
await browser.close();

const raw = join(rawDir, readdirSync(rawDir).find((name) => name.endsWith('.webm')));
// The video opens on the shelf page and the app's first paint; the interaction starts about a
// second in on this machine, and the clip keeps just over six seconds of it, which is what keeps
// the GIF under the 5 MB the README budget allows. A much slower machine wants a later start.
const trimStart = 0.9;
const trimLength = 6.9;
execFileSync(
  ffmpegPath(),
  [
    '-y',
    '-i',
    raw,
    // Seeking after the input decodes the whole video, so the cut lands on the frame asked for;
    // seeking before it lands on a keyframe, which loses the frames this clip wants to keep.
    '-ss',
    String(trimStart),
    '-t',
    String(trimLength),
    '-filter_complex',
    '[0:v]fps=9,scale=1200:-1,pad=1216:822:8:8:color=0x2b3140,' +
      'drawbox=x=0:y=0:w=iw:h=ih:color=0x4a5568:t=2,split[a][b];' +
      '[a]palettegen=max_colors=48:stats_mode=full[p];' +
      '[b][p]paletteuse=dither=none:diff_mode=rectangle',
    '-loop',
    '0',
    gif,
  ],
  { stdio: 'inherit' },
);
console.log(`wrote ${gif} (${trimLength} s from ${raw})`);
