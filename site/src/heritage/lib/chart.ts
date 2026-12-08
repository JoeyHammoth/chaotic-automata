// Two canvases, drawn from the product's own arrays. The page computes no fit: every point here was
// written by `src/computation_atlas/heritage.py`, including the model line and the collapse curves.

import type { CollapseCurve, HeritageDocument, LatticeEntry } from './panel';

const BACKGROUND = '#05070a';
const GRID = '#1b2129';
const TEXT = '#9aa4b2';
const BIN = '#7bd1c0';
const MODEL = '#ff8f7a';
const LEAST = '#e0c98a';
const CUTOFF = '#8fb3d9';
const CURVES = ['#7bd1c0', '#ff8f7a', '#e0c98a', '#9aa4b2'];

type Point = [number, number];

function colourAt(index: number): string {
  return CURVES[index % CURVES.length] ?? TEXT;
}

interface Bounds {
  minX: number;
  maxX: number;
  minY: number;
  maxY: number;
}

interface View {
  bounds: Bounds;
  map(point: Point): [number, number];
}

const MARGIN = { left: 70, right: 20, top: 44, bottom: 48 };

function boundsOf(points: Point[]): Bounds {
  const xs = points.map((point) => point[0]);
  const ys = points.map((point) => point[1]);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  const padX = Math.max(0.2, (maxX - minX) * 0.06);
  const padY = Math.max(0.25, (maxY - minY) * 0.08);
  return { minX: minX - padX, maxX: maxX + padX, minY: minY - padY, maxY: maxY + padY };
}

function viewOf(canvas: HTMLCanvasElement, bounds: Bounds): View {
  const width = canvas.width - MARGIN.left - MARGIN.right;
  const height = canvas.height - MARGIN.top - MARGIN.bottom;
  return {
    bounds,
    map([x, y]: Point): [number, number] {
      const px = MARGIN.left + ((x - bounds.minX) / (bounds.maxX - bounds.minX)) * width;
      const py = MARGIN.top + (1 - (y - bounds.minY) / (bounds.maxY - bounds.minY)) * height;
      return [px, py];
    },
  };
}

function axes(
  context: CanvasRenderingContext2D,
  canvas: HTMLCanvasElement,
  view: View,
  xLabel: string,
  yLabel: string,
): void {
  context.fillStyle = BACKGROUND;
  context.fillRect(0, 0, canvas.width, canvas.height);
  const { bounds } = view;
  const [left, top] = view.map([bounds.minX, bounds.maxY]);
  const [right, bottom] = view.map([bounds.maxX, bounds.minY]);
  context.strokeStyle = GRID;
  context.lineWidth = 1;
  context.strokeRect(left, top, right - left, bottom - top);
  context.font = '12px system-ui, sans-serif';
  context.fillStyle = TEXT;
  context.textAlign = 'center';
  context.textBaseline = 'top';
  for (let exponent = Math.ceil(bounds.minX); exponent <= Math.floor(bounds.maxX); exponent += 1) {
    const [x] = view.map([exponent, bounds.minY]);
    context.strokeStyle = GRID;
    context.beginPath();
    context.moveTo(x, top);
    context.lineTo(x, bottom);
    context.stroke();
    context.fillText(exponent === 0 ? '1' : `10^${exponent}`, x, bottom + 8);
  }
  context.textAlign = 'right';
  context.textBaseline = 'middle';
  for (let exponent = Math.ceil(bounds.minY); exponent <= Math.floor(bounds.maxY); exponent += 1) {
    const [, y] = view.map([bounds.minX, exponent]);
    context.strokeStyle = GRID;
    context.beginPath();
    context.moveTo(left, y);
    context.lineTo(right, y);
    context.stroke();
    context.fillText(`10^${exponent}`, left - 8, y);
  }
  context.textAlign = 'center';
  context.textBaseline = 'alphabetic';
  context.fillText(xLabel, (left + right) / 2, canvas.height - 12);
  context.save();
  context.translate(16, (top + bottom) / 2);
  context.rotate(-Math.PI / 2);
  context.fillText(yLabel, 0, 0);
  context.restore();
}

function polyline(
  context: CanvasRenderingContext2D,
  view: View,
  points: Point[],
  colour: string,
  dash: number[] = [],
): void {
  if (points.length < 2) return;
  context.beginPath();
  points.forEach((point, index) => {
    const [x, y] = view.map(point);
    if (index === 0) context.moveTo(x, y);
    else context.lineTo(x, y);
  });
  context.strokeStyle = colour;
  context.lineWidth = 2;
  context.setLineDash(dash);
  context.stroke();
  context.setLineDash([]);
}

function dots(
  context: CanvasRenderingContext2D,
  view: View,
  points: Point[],
  colour: string,
): void {
  context.fillStyle = colour;
  for (const point of points) {
    const [x, y] = view.map(point);
    context.beginPath();
    context.arc(x, y, 3, 0, Math.PI * 2);
    context.fill();
  }
}

function legend(
  context: CanvasRenderingContext2D,
  entries: [string, string][],
  x: number,
  y: number,
): void {
  context.font = '12px system-ui, sans-serif';
  context.textAlign = 'left';
  context.textBaseline = 'middle';
  entries.forEach(([label, colour], index) => {
    const row = y + index * 18;
    context.fillStyle = colour;
    context.fillRect(x, row - 4, 12, 8);
    context.fillStyle = TEXT;
    context.fillText(label, x + 20, row);
  });
}

export function drawFits(canvas: HTMLCanvasElement, entry: LatticeEntry): void {
  const context = canvas.getContext('2d');
  if (!context) return;
  const all: Point[] = [
    ...entry.points,
    ...entry.model,
    ...entry.cutoff_model,
    ...entry.least_squares.line,
  ];
  const view = viewOf(canvas, boundsOf(all));
  axes(context, canvas, view, 'avalanche size (topplings)', 'counts per decade');
  polyline(context, view, entry.least_squares.line, LEAST, [6, 4]);
  polyline(context, view, entry.cutoff_model, CUTOFF, [2, 3]);
  polyline(context, view, entry.model, MODEL);
  dots(context, view, entry.points, BIN);
  legend(
    context,
    [
      ['binned counts', BIN],
      ['MLE power law', MODEL],
      ['with a cutoff', CUTOFF],
      ['least squares', LEAST],
    ],
    MARGIN.left + 12,
    MARGIN.top + 8,
  );
}

export function drawCollapse(canvas: HTMLCanvasElement, collapse: HeritageDocument['collapse']): void {
  const context = canvas.getContext('2d');
  if (!context) return;
  const curves = collapse.cutoff?.curves ?? collapse.curves;
  const all: Point[] = curves.flatMap((curve: CollapseCurve) => curve.points);
  if (all.length === 0) return;
  const view = viewOf(canvas, boundsOf(all));
  const label = collapse.cutoff
    ? `size / L^${collapse.cutoff.dimension.toFixed(2)}`
    : 'size / L^2';
  axes(context, canvas, view, label, 'density × s^(alpha-1)');
  curves.forEach((curve, index) => {
    polyline(context, view, curve.points, colourAt(index));
  });
  legend(
    context,
    curves.map((curve, index) => [
      `L = ${curve.lattice}\u00b2`,
      colourAt(index),
    ]),
    MARGIN.left + 12,
    MARGIN.top + 8,
  );
}

function linearAxes(
  context: CanvasRenderingContext2D,
  canvas: HTMLCanvasElement,
  view: View,
  xLabel: string,
  yLabel: string,
): void {
  context.fillStyle = BACKGROUND;
  context.fillRect(0, 0, canvas.width, canvas.height);
  const { bounds } = view;
  const [left, top] = view.map([bounds.minX, bounds.maxY]);
  const [right, bottom] = view.map([bounds.maxX, bounds.minY]);
  context.strokeStyle = GRID;
  context.lineWidth = 1;
  context.strokeRect(left, top, right - left, bottom - top);
  context.font = '12px system-ui, sans-serif';
  context.fillStyle = TEXT;
  context.textAlign = 'center';
  context.textBaseline = 'top';
  for (let tick = 0; tick <= 4; tick += 1) {
    const value = bounds.minX + (tick / 4) * (bounds.maxX - bounds.minX);
    const [x] = view.map([value, bounds.minY]);
    context.strokeStyle = GRID;
    context.beginPath();
    context.moveTo(x, top);
    context.lineTo(x, bottom);
    context.stroke();
    context.fillText(value.toFixed(2), x, bottom + 8);
  }
  context.textAlign = 'right';
  context.textBaseline = 'middle';
  for (let tick = 0; tick <= 3; tick += 1) {
    const value = bounds.minY + (tick / 3) * (bounds.maxY - bounds.minY);
    const [, y] = view.map([bounds.minX, value]);
    context.strokeStyle = GRID;
    context.beginPath();
    context.moveTo(left, y);
    context.lineTo(right, y);
    context.stroke();
    context.fillText(value.toFixed(2), left - 8, y);
  }
  context.textAlign = 'center';
  context.textBaseline = 'alphabetic';
  context.fillText(xLabel, (left + right) / 2, canvas.height - 12);
  context.save();
  context.translate(16, (top + bottom) / 2);
  context.rotate(-Math.PI / 2);
  context.fillText(yLabel, 0, 0);
  context.restore();
}

export function drawScan(canvas: HTMLCanvasElement, collapse: HeritageDocument['collapse']): void {
  const context = canvas.getContext('2d');
  const cutoff = collapse.cutoff;
  if (!context || !cutoff || cutoff.scan.length < 2) return;
  const marker = cutoff.likelihood?.dimension ?? null;
  const points: Point[] = cutoff.scan.map(([dimension, residual]) => [dimension, residual]);
  if (marker !== null) points.push([marker, cutoff.residual]);
  const view = viewOf(canvas, boundsOf(points));
  linearAxes(context, canvas, view, 'cutoff dimension D', 'RMS scatter of ln density');
  polyline(context, view, cutoff.scan.map(([dimension, residual]) => [dimension, residual]), BIN);
  dots(context, view, [[cutoff.dimension, cutoff.residual]], MODEL);
  const entries: [string, string][] = [['scan', BIN], ['best overlay', MODEL]];
  if (marker !== null) {
    const [x, top] = view.map([marker, view.bounds.maxY]);
    const [, bottom] = view.map([marker, view.bounds.minY]);
    context.strokeStyle = LEAST;
    context.lineWidth = 2;
    context.setLineDash([6, 4]);
    context.beginPath();
    context.moveTo(x, top);
    context.lineTo(x, bottom);
    context.stroke();
    context.setLineDash([]);
    entries.push([`likelihood L^${marker.toFixed(2)}`, LEAST]);
  }
  legend(context, entries, MARGIN.left + 12, MARGIN.top + 8);
}
