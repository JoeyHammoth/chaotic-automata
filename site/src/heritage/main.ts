import { drawCollapse, drawFits, drawScan } from './lib/chart';
import {
  collapseClaim,
  entryFor,
  fitRows,
  likelihoodClaim,
  provenance,
  thresholdClaim,
  thresholdRows,
  type HeritageDocument,
} from './lib/panel';

// The product is the source of every figure and every number. The page's only arithmetic is where a
// point goes on a canvas.

function required<T extends Element>(selector: string): T {
  const element = document.querySelector<T>(selector);
  if (!element) throw new Error(`page shell is missing ${selector}`);
  return element;
}

const fitCanvas = required<HTMLCanvasElement>('#fit-chart');
const collapseCanvas = required<HTMLCanvasElement>('#collapse-chart');
const scanCanvas = required<HTMLCanvasElement>('#scan-chart');
const latticeSelect = required<HTMLSelectElement>('#lattice');
const fitTable = required<HTMLTableSectionElement>('#fit-table');
const thresholdTable = required<HTMLTableSectionElement>('#threshold-table');
const thresholdNote = required<HTMLElement>('#threshold-claim');
const fitClaim = required<HTMLElement>('#fit-claim');
const collapseNote = required<HTMLElement>('#collapse-claim');
const cutoffNote = required<HTMLElement>('#cutoff-claim');
const provenanceNote = required<HTMLElement>('#provenance');
const errorBox = required<HTMLElement>('#error');

let loaded: HeritageDocument | null = null;

function showError(message: string): void {
  errorBox.hidden = false;
  errorBox.textContent = message;
  provenanceNote.textContent = 'product unavailable';
}

function claimFor(document: HeritageDocument): string {
  const rejected = document.lattices.every((entry) => entry.fit.p < 0.01);
  const threshold = `xmin = ${document.xmin}`;
  if (rejected) {
    return (
      `Every fit at ${threshold} is rejected by its own p-value. ` +
      'A finite sandpile has a cutoff in its avalanche sizes; the tail this fits is not a clean ' +
      'power law, and the least-squares slope is not the exponent\u2019s negative.'
    );
  }
  return (
    `At ${threshold} the fit is not rejected on every lattice. The least-squares slope is still ` +
    'a description of the histogram rather than an exponent, and the interval says how well the ' +
    'exponent is known, not whether the tail is a power law.'
  );
}

function render(lattice: number): void {
  if (!loaded) return;
  drawFits(fitCanvas, entryFor(loaded, lattice));
}

async function start(): Promise<void> {
  const base = `${import.meta.env.BASE_URL}products/heritage/`;
  try {
    const response = await fetch(`${base}avalanches.json`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    loaded = (await response.json()) as HeritageDocument;
  } catch (error) {
    showError(`Cannot load the heritage product: ${error instanceof Error ? error.message : error}`);
    return;
  }

  for (const entry of loaded.lattices) {
    const option = document.createElement('option');
    option.value = String(entry.lattice);
    option.textContent = `${entry.lattice}\u00b2`;
    latticeSelect.append(option);
  }
  const middle = loaded.lattices[Math.min(1, loaded.lattices.length - 1)];
  if (!middle) {
    showError('the heritage product carries no lattices');
    return;
  }
  latticeSelect.value = String(middle.lattice);
  latticeSelect.addEventListener('change', () => render(Number(latticeSelect.value)));

  for (const row of fitRows(loaded)) {
    const tr = document.createElement('tr');
    for (const cell of row) {
      const td = document.createElement('td');
      td.textContent = cell;
      tr.append(td);
    }
    fitTable.append(tr);
  }

  for (const row of thresholdRows(loaded)) {
    const tr = document.createElement('tr');
    for (const cell of row) {
      const td = document.createElement('td');
      td.textContent = cell;
      tr.append(td);
    }
    thresholdTable.append(tr);
  }

  fitClaim.textContent = claimFor(loaded);
  thresholdNote.textContent = thresholdClaim(loaded);
  collapseNote.textContent = collapseClaim(loaded);
  cutoffNote.textContent = likelihoodClaim(loaded);
  provenanceNote.textContent = `loaded · ${provenance(loaded)}`;
  render(Number(latticeSelect.value));
  drawCollapse(collapseCanvas, loaded.collapse);
  drawScan(scanCanvas, loaded.collapse);
}

void start();
