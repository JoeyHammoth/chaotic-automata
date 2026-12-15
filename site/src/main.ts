import {
  clampCamera,
  classLegend,
  createAtlasRenderer,
  cssColour,
  disagreementLegend,
  fitZoom,
  hatchCss,
  indexOf,
  loadManifest,
  panBy,
  rampLegend,
  ruleAt,
  screenToChart,
  zoomAt,
  type AtlasManifest,
  type Camera,
  type Frame,
  type LegendItem,
} from './atlas';
import { createEngine, parseRule, type Engine } from './engine';
import { readView, writeView, type View } from './state';
import { withPngText } from './atlas/lib/png';
import { drawOverlay, loadNoise, paintOverlay, type NoiseProduct } from './atlas/lib/overlay';
import { epsFromStep, formatEpsilon, overlayLegend, overlayNote } from './atlas/lib/noise';
import {
  nearestRules,
  paintEmbeddingLayout,
  parseEmbedding,
  type EmbeddingManifest,
  type EmbeddingTable,
} from './atlas/lib/embed';

const STEP_INTERVAL_MS = 100;

function required<T extends Element>(selector: string): T {
  const element = document.querySelector<T>(selector);
  if (!element) throw new Error(`page shell is missing ${selector}`);
  return element;
}

const mapCanvas = required<HTMLCanvasElement>('#atlas');
const status = required<HTMLElement>('#status');
const errorBox = required<HTMLElement>('#error');
const layerSelect = required<HTMLSelectElement>('#layer');
const disagreementInput = required<HTMLInputElement>('#disagreement');
const legendBox = required<HTMLElement>('#legend');
const labelsBox = required<HTMLElement>('#labels');
const ruleCanvas = required<HTMLCanvasElement>('#rule-canvas');
const ruleStatus = required<HTMLElement>('#rule-status');
const ruleHeading = required<HTMLElement>('#rule-heading');
const noiseToggle = required<HTMLInputElement>('#noise-overlay');
const epsInput = required<HTMLInputElement>('#eps');
const epsValue = required<HTMLOutputElement>('#eps-value');
const noiseNote = required<HTMLElement>('#noise-note');
const similarButton = required<HTMLButtonElement>('#similar');
const similarStatus = required<HTMLElement>('#similar-status');
const similarList = required<HTMLUListElement>('#similar-list');
const embeddingLoad = required<HTMLButtonElement>('#embedding-load');
const embeddingFigure = required<HTMLElement>('#embedding-figure');
const embeddingCanvas = required<HTMLCanvasElement>('#embedding-canvas');
const embeddingStatus = required<HTMLElement>('#embedding-status');
const promptLoad = required<HTMLButtonElement>('#prompt-load');
const promptSelect = required<HTMLSelectElement>('#prompt-select');
const promptStatus = required<HTMLElement>('#prompt-status');
const promptList = required<HTMLUListElement>('#prompt-list');

// A URL that names a zoom is a figure someone wants to see again; one that does not gets the map
// fitted to whatever frame the browser gave it.
const zoomPinned = new URL(location.href).searchParams.has('z');
const result = readView(new URL(location.href));
if (!result.ok) {
  showError(result.message);
} else {
  void start(result.view);
}

function showError(message: string): void {
  errorBox.hidden = false;
  errorBox.textContent = message;
  mapCanvas.hidden = true;
  status.textContent = 'atlas unavailable';
  document.body.dataset.state = 'error';
}

async function start(view: View): Promise<void> {
  const base = `${import.meta.env.BASE_URL}products/atlas/`;
  let manifest: AtlasManifest;
  try {
    manifest = await loadManifest(base);
  } catch (error) {
    showError(
      `Cannot load the atlas data: ${error instanceof Error ? error.message : String(error)}`,
    );
    return;
  }

  const chart = { width: manifest.space.tile[0], height: manifest.space.tile[1] };
  for (const layer of manifest.layers) {
    const option = document.createElement('option');
    option.value = layer.metric;
    option.textContent = layer.metric.replaceAll('_', ' ');
    layerSelect.append(option);
  }
  const known = new Set(['class', ...manifest.layers.map((layer) => layer.metric)]);
  layerSelect.value = known.has(view.metric) ? view.metric : 'class';
  disagreementInput.checked = view.disagreement;

  /** The canvas in camera pixels and the chart in cells: what the clamps need to know. */
  const frame = (): Frame => ({
    width: mapCanvas.width,
    height: mapCanvas.height,
    chartWidth: chart.width,
    chartHeight: chart.height,
  });

  const embeddingBase = `${import.meta.env.BASE_URL}products/embeddings/`;
  let selectedIndex = indexOf(view.rule.survival) * chart.width + indexOf(view.rule.birth);
  let selectedText = view.canonical;
  let vectorTable: EmbeddingTable | null = null;
  let vectorsLoading = false;

  let camera: Camera = clampCamera(view.camera, frame());
  // True while the map is showing the whole chart at the current frame size; a resize then re-fits
  // instead of leaving the map short of the frame it was fitted to.
  let fitted = !zoomPinned;
  // The renderer keeps this object by reference: mutating it is what makes a layer switch repaint.
  const atlasView = {
    layer: layerSelect.value,
    disagreement: disagreementInput.checked,
  };
  const renderer = createAtlasRenderer(mapCanvas, {
    base,
    chart,
    pyramid: manifest.tiles,
    view: atlasView,
    onPaint: () => draw(),
  });

  // The overlay is a second layer over the same chart: measured offline per rule sample,
  // interpolated in epsilon between the stored levels, drawn with the map's own camera.
  const overlayCanvas = document.createElement('canvas');
  overlayCanvas.width = chart.width;
  overlayCanvas.height = chart.height;
  let noiseProduct: NoiseProduct | null = null;
  let noiseOn = false;
  let epsilon = 0;

  function paint(): void {
    if (!noiseProduct) return;
    paintOverlay(overlayCanvas, noiseProduct, epsilon, {
      light: manifest.palette.hatch.light,
      dark: manifest.palette.hatch.dark,
    });
    noiseNote.textContent = overlayNote(noiseProduct.manifest);
  }

  async function loadOverlay(): Promise<void> {
    try {
      noiseProduct = await loadNoise(`${import.meta.env.BASE_URL}products/noise/`);
      const data = noiseProduct.manifest;
      const first = data.anchors[0];
      const last = data.anchors[data.anchors.length - 1];
      epsilon = first?.eps ?? 0;
      epsInput.max = String(Math.round((last?.eps ?? 0) * data.slider_unit));
      epsInput.value = String(Math.round(epsilon * data.slider_unit));
      epsValue.textContent = formatEpsilon(epsilon);
      paint();
      if (noiseOn) {
        updateLegend();
        draw();
      }
    } catch (error) {
      noiseToggle.disabled = true;
      noiseNote.textContent = `Noise overlay unavailable: ${error instanceof Error ? error.message : String(error)}`;
    }
  }

  function applyEpsilon(): void {
    if (!noiseProduct) return;
    epsilon = epsFromStep(Number(epsInput.value), noiseProduct.manifest.slider_unit);
    epsValue.textContent = formatEpsilon(epsilon);
    paint();
    draw();
  }

  function sizeCanvas(): void {
    const rect = mapCanvas.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    mapCanvas.width = Math.max(1, Math.round(rect.width * dpr));
    mapCanvas.height = Math.max(1, Math.round(rect.height * dpr));
  }

  function currentUrl(): URL {
    return writeView(new URL(location.href), {
      ...view,
      metric: layerSelect.value,
      disagreement: disagreementInput.checked,
      camera,
    });
  }

  function updateLegend(): void {
    const metric = layerSelect.value;
    let items: LegendItem[];
    if (disagreementInput.checked) {
      items = disagreementLegend(manifest.palette);
    } else if (metric === 'class') {
      items = classLegend(manifest.palette, manifest.classes.names);
    } else {
      const layer = manifest.layers.find((entry) => entry.metric === metric);
      items = rampLegend(manifest.palette, layer?.min ?? 0, layer?.max ?? 1);
    }
    if (noiseOn && noiseProduct) items = [...items, ...overlayLegend(noiseProduct.manifest)];
    legendBox.replaceChildren(
      ...items.map((item) => {
        const row = document.createElement('li');
        const swatch = document.createElement('span');
        swatch.className = item.hatched ? 'swatch hatched' : 'swatch';
        if (item.hatched) swatch.style.background = hatchCss(manifest.palette);
        else if (item.colour) swatch.style.background = cssColour(item.colour);
        const label = document.createElement('span');
        label.textContent = item.label;
        row.append(swatch, label);
        return row;
      }),
    );
  }

  function updateLabels(): void {
    // The camera works in canvas pixels, the labels are laid out in CSS pixels; on a high-density
    // display those differ, and a label placed with the camera's own units lands in the wrong place.
    const density = mapCanvas.width / mapCanvas.clientWidth;
    const items = manifest.space.landmarks.map((landmark) => {
      const item = document.createElement('li');
      item.textContent = `${landmark.name} · ${landmark.rule}`;
      const sx = ((landmark.birth_index - camera.x) * camera.zoom) / density;
      const sy = ((landmark.survival_index - camera.y) * camera.zoom) / density;
      return { item, sx, sy };
    });
    labelsBox.replaceChildren(...items.map(({ item }) => item));
    // A landmark near the right edge would otherwise paint past the map and widen the document on a
    // phone. Measure once it is in the DOM, then keep the whole label inside the frame.
    for (const { item, sx, sy } of items) {
      const x = Math.max(0, Math.min(sx, mapCanvas.clientWidth - item.offsetWidth));
      item.style.transform = `translate(${x}px, ${sy}px)`;
      item.hidden =
        sy < -20 || sy > mapCanvas.clientHeight || mapCanvas.clientWidth <= 0;
    }
  }

  function draw(): void {
    renderer.draw(camera);
    if (noiseOn && noiseProduct) {
      drawOverlay(mapCanvas.getContext('2d'), overlayCanvas, camera, chart);
    }
    const span = (1 / camera.zoom).toFixed(1);
    const metric = disagreementInput.checked ? 'classifier disagreement' : layerSelect.value;
    const noiseLabel = noiseOn ? ` · ε ${formatEpsilon(epsilon)}` : '';
    const streaming = renderer.pending > 0 ? ` · streaming ${renderer.pending}` : '';
    status.textContent =
      `${chart.width}×${chart.height} rules · ${metric}${noiseLabel} · x ${camera.x.toFixed(0)} y ${camera.y.toFixed(0)} · ` +
      `zoom ${camera.zoom.toFixed(2)}× (${span} cells/px) · ${renderer.loaded} tiles${streaming} · ` +
      `${manifest.profile} data`;
    document.body.dataset.zoom = String(camera.zoom);
    document.body.dataset.layer = layerSelect.value;
    document.body.dataset.tiles = String(renderer.loaded);
    document.body.dataset.pending = String(renderer.pending);
    document.body.dataset.overlay = noiseOn ? 'on' : 'off';
    document.body.dataset.eps = String(epsilon);
    document.body.dataset.state = 'ready';
    updateLabels();
  }

  function syncUrl(): void {
    const next = currentUrl();
    if (next.href !== location.href) history.replaceState(null, '', next);
  }

  function fitCamera(): Camera {
    return { x: 0, y: 0, zoom: fitZoom(mapCanvas.width, mapCanvas.height, chart.width, chart.height) };
  }

  function markSelected(text: string, index: number, clear = true): void {
    selectedIndex = index;
    selectedText = text;
    similarButton.disabled = false;
    if (clear) {
      similarStatus.textContent = `Selected ${text}: nearest rules are computed in the 16-d CLIP vector space when you ask.`;
      similarList.replaceChildren();
    }
  }

  async function findSimilar(): Promise<void> {
    if (vectorsLoading) return;
    vectorsLoading = true;
    similarButton.disabled = true;
    const query = selectedIndex;
    const label = selectedText;
    similarStatus.textContent =
      'Loading the 16-d vectors (8.39 MB); this fetch happens only for a similarity search.';
    similarList.replaceChildren();
    try {
      if (!vectorTable) {
        const response = await fetch(`${embeddingBase}vectors.bin`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        vectorTable = parseEmbedding(await response.arrayBuffer());
      }
      const neighbours = nearestRules(query, vectorTable, 10);
      similarList.replaceChildren(
        ...neighbours.map((entry) => {
          const x = entry.index % chart.width;
          const y = Math.floor(entry.index / chart.width);
          const name = ruleAt(x, y);
          const item = document.createElement('li');
          const button = document.createElement('button');
          button.type = 'button';
          button.textContent = `${name} · similarity ${entry.similarity.toFixed(4)}`;
          button.addEventListener('click', () => {
            void runRule(name, x, y, true);
          });
          item.append(button);
          return item;
        }),
      );
      similarStatus.textContent =
        `Nearest rules to ${label}: cosine similarity in the 16-d CLIP vector space, highest first.`;
      document.body.dataset.similar = String(neighbours.length);
    } catch (error) {
      similarStatus.textContent = `Cannot load similar rules: ${
        error instanceof Error ? error.message : String(error)
      }`;
    } finally {
      vectorsLoading = false;
      similarButton.disabled = false;
    }
  }

  interface PromptResult {
    text: string;
    results: { index: number; rule: string; similarity: number }[];
  }

  let promptTable: PromptResult[] | null = null;

  function renderPrompt(entry: PromptResult): void {
    promptList.replaceChildren(
      ...entry.results.map((result) => {
        const x = result.index % chart.width;
        const y = Math.floor(result.index / chart.width);
        const item = document.createElement('li');
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = `${result.rule} · similarity ${result.similarity.toFixed(4)}`;
        button.addEventListener('click', () => {
          void runRule(result.rule, x, y, true);
        });
        item.append(button);
        return item;
      }),
    );
    promptStatus.textContent = `Prompt “${entry.text}”: top ${entry.results.length} rules by cosine similarity.`;
  }

  async function loadPrompts(): Promise<void> {
    promptLoad.disabled = true;
    promptStatus.textContent = 'Loading the prompt table…';
    try {
      const response = await fetch(`${embeddingBase}prompts.json`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const payload = (await response.json()) as {
        model: string;
        top_k: number;
        prompts: PromptResult[];
      };
      promptTable = payload.prompts;
      promptSelect.replaceChildren(
        ...payload.prompts.map((entry) => {
          const option = document.createElement('option');
          option.value = entry.text;
          option.textContent = entry.text;
          return option;
        }),
      );
      promptSelect.disabled = false;
      promptLoad.textContent = 'Prompt search loaded';
      const first = promptTable[0];
      if (first) {
        promptSelect.value = first.text;
        renderPrompt(first);
      }
      document.body.dataset.prompts = String(promptTable.length);
    } catch (error) {
      promptLoad.disabled = false;
      promptStatus.textContent = `Cannot load the prompt table: ${
        error instanceof Error ? error.message : String(error)
      }`;
    }
  }

  async function loadEmbeddingLayout(): Promise<void> {
    embeddingLoad.disabled = true;
    embeddingStatus.textContent = 'Loading the 2D layout and its manifest…';
    try {
      const [manifestResponse, layoutResponse] = await Promise.all([
        fetch(`${embeddingBase}manifest.json`),
        fetch(`${embeddingBase}embed2d.bin`),
      ]);
      if (!manifestResponse.ok) throw new Error(`manifest HTTP ${manifestResponse.status}`);
      if (!layoutResponse.ok) throw new Error(`embed2d HTTP ${layoutResponse.status}`);
      const manifest = (await manifestResponse.json()) as EmbeddingManifest;
      const table = parseEmbedding(await layoutResponse.arrayBuffer());
      if (table.rules !== manifest.rules || table.dims !== 2) {
        throw new Error(
          `embed2d has ${table.rules} rules and ${table.dims} dimensions; the manifest says ${manifest.rules} and 2`,
        );
      }
      paintEmbeddingLayout(
        embeddingCanvas,
        table,
        manifest.files.embed2d.min ?? [-1, -1],
        manifest.files.embed2d.max ?? [1, 1],
      );
      embeddingFigure.hidden = false;
      embeddingLoad.setAttribute('aria-expanded', 'true');
      embeddingLoad.textContent = 'Embedding layout loaded';
      const kept =
        manifest.reduction.explained_variance_ratio
          .slice(0, 2)
          .reduce((total, value) => total + value, 0) * 100;
      embeddingStatus.textContent =
        `${manifest.rules.toLocaleString('en-US')} rules · ${manifest.model.name} · ` +
        `PCA axes 1–2 keep ${kept.toFixed(2)}% of the variance · seed ${manifest.seed}`;
      document.body.dataset.embedding = 'ready';
    } catch (error) {
      embeddingLoad.disabled = false;
      embeddingStatus.textContent = `Cannot load the embedding layout: ${
        error instanceof Error ? error.message : String(error)
      }`;
    }
  }

  function move(next: Camera): void {
    fitted = false;
    camera = clampCamera(next, frame());
    draw();
    syncUrl();
  }

  function resetView(): void {
    camera = clampCamera(fitCamera(), frame());
    fitted = true;
    draw();
    syncUrl();
  }

  function zoom(factor: number): void {
    const px = mapCanvas.width / 2;
    const py = mapCanvas.height / 2;
    move(zoomAt(camera, factor, px, py, frame()));
  }

  required<HTMLButtonElement>('#zoom-in').addEventListener('click', () => zoom(1.5));
  required<HTMLButtonElement>('#zoom-out').addEventListener('click', () => zoom(1 / 1.5));
  required<HTMLButtonElement>('#zoom-reset').addEventListener('click', () => resetView());

  layerSelect.addEventListener('change', () => {
    atlasView.layer = layerSelect.value;
    updateLegend();
    draw();
    syncUrl();
  });
  disagreementInput.addEventListener('change', () => {
    atlasView.disagreement = disagreementInput.checked;
    updateLegend();
    draw();
    syncUrl();
  });
  noiseToggle.addEventListener('change', () => {
    noiseOn = noiseToggle.checked;
    updateLegend();
    draw();
  });
  epsInput.addEventListener('input', () => applyEpsilon());
  similarButton.addEventListener('click', () => {
    void findSimilar();
  });
  embeddingLoad.addEventListener('click', () => {
    void loadEmbeddingLayout();
  });
  promptLoad.addEventListener('click', () => {
    void loadPrompts();
  });
  promptSelect.addEventListener('change', () => {
    const chosen = promptTable?.find((entry) => entry.text === promptSelect.value);
    if (chosen) renderPrompt(chosen);
  });

  mapCanvas.addEventListener(
    'wheel',
    (event) => {
      event.preventDefault();
      const rect = mapCanvas.getBoundingClientRect();
      const scale = mapCanvas.width / rect.width;
      const px = (event.clientX - rect.left) * scale;
      const py = (event.clientY - rect.top) * scale;
      move(zoomAt(camera, event.deltaY < 0 ? 1.2 : 1 / 1.2, px, py, frame()));
    },
    { passive: false },
  );

  // A tap runs the rule, a drag only pans. The page decides that from the pointer rather than from
  // a click: a browser suppresses the click that follows a touch drag, so the first tap after a
  // pan would otherwise do nothing, and a mouse drag that ends on the map would run a rule.
  let dragging: { x: number; y: number; moved: boolean } | null = null;
  mapCanvas.addEventListener('pointerdown', (event) => {
    dragging = { x: event.clientX, y: event.clientY, moved: false };
    mapCanvas.setPointerCapture(event.pointerId);
  });
  mapCanvas.addEventListener('pointermove', (event) => {
    if (!dragging) return;
    const scale = mapCanvas.width / mapCanvas.getBoundingClientRect().width;
    const dx = (event.clientX - dragging.x) * scale;
    const dy = (event.clientY - dragging.y) * scale;
    if (Math.hypot(dx, dy) >= 3 * scale) dragging.moved = true;
    dragging.x = event.clientX;
    dragging.y = event.clientY;
    move(panBy(camera, dx, dy, frame()));
  });
  mapCanvas.addEventListener('pointerup', (event) => {
    if (dragging && !dragging.moved) runRuleAt(event);
    dragging = null;
  });
  mapCanvas.addEventListener('pointercancel', () => {
    dragging = null;
  });
  mapCanvas.addEventListener('click', (event) => {
    // A screen reader or a script clicks without a pointer; pointer users are handled above.
    if (event.detail === 0) runRuleAt(event);
  });

  function runRuleAt(event: PointerEvent): void {
    const rect = mapCanvas.getBoundingClientRect();
    const scale = mapCanvas.width / rect.width;
    const point = screenToChart(
      camera,
      (event.clientX - rect.left) * scale,
      (event.clientY - rect.top) * scale,
    );
    const x = Math.floor(point.x);
    const y = Math.floor(point.y);
    if (x < 0 || y < 0 || x >= chart.width || y >= chart.height) return;
    void runRule(ruleAt(x, y), x, y);
  }

  mapCanvas.addEventListener('keydown', (event) => {
    const step = 40;
    const keys: Record<string, () => void> = {
      ArrowLeft: () => move(panBy(camera, step, 0, frame())),
      ArrowRight: () => move(panBy(camera, -step, 0, frame())),
      ArrowUp: () => move(panBy(camera, 0, step, frame())),
      ArrowDown: () => move(panBy(camera, 0, -step, frame())),
      '+': () => zoom(1.5),
      '=': () => zoom(1.5),
      '-': () => zoom(1 / 1.5),
      '0': () => resetView(),
    };
    const action = keys[event.key];
    if (action) {
      event.preventDefault();
      action();
    }
  });

  required<HTMLButtonElement>('#export').addEventListener('click', () => {
    const url = currentUrl().href;
    void exportFigure(url);
  });
  required<HTMLButtonElement>('#copy-link').addEventListener('click', () => {
    void copyLink(currentUrl().href);
  });

  async function exportFigure(url: string): Promise<void> {
    const blob = await new Promise<Blob | null>((resolve) => mapCanvas.toBlob(resolve, 'image/png'));
    if (!blob) {
      showError('The browser could not produce a PNG from the map.');
      return;
    }
    const bytes = new Uint8Array(await blob.arrayBuffer());
    const withText = withPngText(bytes, {
      Software: 'Computation Atlas',
      Comment: `Reproduce: ${url}`,
      Source: url,
    });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(
      new Blob([withText as unknown as BlobPart], { type: 'image/png' }),
    );
    link.download = 'computation-atlas.png';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 4000);
    setRuleStatus('exported a PNG with its reproduce link', ruleStatus.dataset.rule ?? '');
  }

  async function copyLink(url: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(url);
      setRuleStatus('reproduce link copied to the clipboard', ruleStatus.dataset.rule ?? '');
    } catch {
      setRuleStatus(`reproduce link: ${url}`, ruleStatus.dataset.rule ?? '');
    }
  }

  let engine: Engine | null = null;
  let animation = 0;

  function setRuleStatus(text: string, rule: string): void {
    ruleStatus.dataset.rule = rule;
    ruleStatus.textContent = text;
  }

  async function runRule(
    ruleText: string,
    x: number,
    y: number,
    keepSimilar = false,
  ): Promise<void> {
    markSelected(ruleText, y * chart.width + x, !keepSimilar);
    let rule;
    try {
      rule = parseRule(ruleText);
    } catch (error) {
      showError(`Cannot run ${ruleText}: ${error instanceof Error ? error.message : String(error)}`);
      return;
    }
    cancelAnimationFrame(animation);
    engine = await createEngine({ rule, width: view.size, height: view.size, seed: view.seed });
    const context = ruleCanvas.getContext('2d');
    if (!context) return;
    ruleCanvas.width = engine.width;
    ruleCanvas.height = engine.height;
    const image = context.createImageData(engine.width, engine.height);
    let generation = 0;
    let frames = 0;

    const drawRule = (): void => {
      const cells = engine?.cells() ?? new Uint8Array(0);
      const data = image.data;
      for (let i = 0; i < cells.length; i += 1) {
        const alive = cells[i] === 1;
        const offset = i * 4;
        data[offset] = alive ? 123 : 8;
        data[offset + 1] = alive ? 209 : 11;
        data[offset + 2] = alive ? 192 : 15;
        data[offset + 3] = 255;
      }
      context?.putImageData(image, 0, 0);
      frames += 1;
      document.body.dataset.ruleFrames = String(frames);
      ruleHeading.textContent = `${ruleText} · chart (${x}, ${y})`;
      setRuleStatus(
        `seed ${view.seed} · ${engine?.width ?? 0}×${engine?.height ?? 0} · ${engine?.tier ?? 'cpu'} · generation ${generation}`,
        ruleText,
      );
    };

    let last = performance.now();
    const frame = (now: number): void => {
      const paused = view.steps !== null && generation >= view.steps;
      if (!paused && now - last >= STEP_INTERVAL_MS) {
        engine?.step(1);
        generation += 1;
        last = now;
        drawRule();
      }
      animation = requestAnimationFrame(frame);
    };

    drawRule();
    animation = requestAnimationFrame(frame);
  }

  sizeCanvas();
  if (fitted) camera = clampCamera(fitCamera(), frame());
  draw();
  updateLegend();
  syncUrl();
  setRuleStatus('click the map to run a rule', view.canonical);
  similarStatus.textContent = `Selected ${view.canonical} from the URL: nearest rules are computed in the 16-d CLIP vector space when you ask.`;
  // The overlay is optional: its manifest and four survival grids must not hold back the first
  // map draw, which is what requests the tiles.
  void loadOverlay();
  window.addEventListener('resize', () => {
    sizeCanvas();
    if (fitted) resetView();
    else draw();
  });
}
