/** Raster sampling and comparison helpers built on `app.readRasterWindow`. */

import type {
  AppAPI,
  LngLatBounds,
  RasterWindowReading,
} from "./host-api";

export interface SampleResult {
  value: number | null;
  nodata: number | null;
  band: number;
}

export async function samplePixel(
  app: AppAPI,
  layerId: string,
  lng: number,
  lat: number,
  band = 1,
  delta = 0.0002,
): Promise<SampleResult | null> {
  if (!app.readRasterWindow) return null;
  const bounds: LngLatBounds = [lng - delta, lat - delta, lng + delta, lat + delta];
  // GeoLibre rejects windows smaller than 2×2. Read a 3×3 and keep the centre
  // cell, which is the pixel under the requested point.
  const width = 3;
  const height = 3;
  const reading = await app.readRasterWindow(layerId, { bounds, width, height, band });
  if (!reading || reading.values.length === 0) return null;
  const col = Math.min(Math.floor(width / 2), Math.max(0, reading.width - 1));
  const row = Math.min(Math.floor(height / 2), Math.max(0, reading.height - 1));
  const raw = reading.values[row * reading.width + col] ?? reading.values[0];
  const usable = Number.isFinite(raw) && raw !== reading.nodata;
  return { value: usable ? raw : null, nodata: reading.nodata, band: reading.band };
}

export interface WindowSummary {
  reading: RasterWindowReading;
  min: number | null;
  max: number | null;
  mean: number | null;
  usable: number;
  nodata: number;
  total: number;
}

export function summarize(reading: RasterWindowReading): WindowSummary {
  let min = Infinity;
  let max = -Infinity;
  let sum = 0;
  let usable = 0;
  let nodata = 0;
  for (const value of reading.values) {
    if (!Number.isFinite(value) || value === reading.nodata) {
      nodata += 1;
      continue;
    }
    usable += 1;
    sum += value;
    if (value < min) min = value;
    if (value > max) max = value;
  }
  return {
    reading,
    min: usable ? min : null,
    max: usable ? max : null,
    mean: usable ? sum / usable : null,
    usable,
    nodata,
    total: reading.values.length,
  };
}

export interface DiffSummary {
  compared: number;
  changed: number;
  unchanged: number;
  nodata: number;
  target: WindowSummary;
  source: WindowSummary;
}

export function diffReadings(
  target: RasterWindowReading,
  source: RasterWindowReading,
): DiffSummary {
  const targetSummary = summarize(target);
  const sourceSummary = summarize(source);
  const count = Math.min(target.values.length, source.values.length);
  let changed = 0;
  let unchanged = 0;
  let nodata = 0;
  for (let index = 0; index < count; index += 1) {
    const a = target.values[index];
    const b = source.values[index];
    if (
      !Number.isFinite(a) ||
      !Number.isFinite(b) ||
      a === target.nodata ||
      b === source.nodata
    ) {
      nodata += 1;
    } else if (a === b) {
      unchanged += 1;
    } else {
      changed += 1;
    }
  }
  return {
    compared: count,
    changed,
    unchanged,
    nodata,
    target: targetSummary,
    source: sourceSummary,
  };
}

export async function readViewWindow(
  app: AppAPI,
  layerId: string,
  band: number,
  size = 32,
): Promise<RasterWindowReading | null> {
  if (!app.readRasterWindow) return null;
  const bounds = app.getViewBounds?.();
  if (!bounds) return null;
  return app.readRasterWindow(layerId, { bounds, width: size, height: size, band });
}

export function formatValue(value: number | null, digits = 3): string {
  if (value === null || !Number.isFinite(value)) return "nodata";
  if (Number.isInteger(value)) return String(value);
  return value.toFixed(digits);
}
