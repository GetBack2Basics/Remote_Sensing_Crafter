/** Geometry helpers: extents, coordinate walks, and grid generation. */

import type {
  GeoLibreFeature,
  GeoLibreFeatureCollection,
  LngLatBounds,
} from "./host-api";

type Position = [number, number];

function isPosition(value: unknown): value is Position {
  return (
    Array.isArray(value) &&
    value.length >= 2 &&
    typeof value[0] === "number" &&
    typeof value[1] === "number"
  );
}

function walkCoordinates(value: unknown, visit: (position: Position) => void): void {
  if (isPosition(value)) {
    visit(value);
    return;
  }
  if (!Array.isArray(value)) return;
  for (const item of value) walkCoordinates(item, visit);
}

export function featureBounds(feature: GeoLibreFeature): LngLatBounds | null {
  if (!feature.geometry) return null;
  const coordinates = (feature.geometry as { coordinates?: unknown }).coordinates;
  let west = Infinity;
  let south = Infinity;
  let east = -Infinity;
  let north = -Infinity;
  walkCoordinates(coordinates, ([lng, lat]) => {
    if (lng < west) west = lng;
    if (lng > east) east = lng;
    if (lat < south) south = lat;
    if (lat > north) north = lat;
  });
  if (!Number.isFinite(west) || !Number.isFinite(south)) return null;
  return [west, south, east, north];
}

export function boundsOf(features: GeoLibreFeature[]): LngLatBounds | null {
  let result: LngLatBounds | null = null;
  for (const feature of features) {
    const bounds = featureBounds(feature);
    if (!bounds) continue;
    result = result
      ? [
          Math.min(result[0], bounds[0]),
          Math.min(result[1], bounds[1]),
          Math.max(result[2], bounds[2]),
          Math.max(result[3], bounds[3]),
        ]
      : bounds;
  }
  return result;
}

export function centerOf(bounds: LngLatBounds): [number, number] {
  return [(bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2];
}

export function expandBounds(bounds: LngLatBounds, factor: number): LngLatBounds {
  const [west, south, east, north] = bounds;
  const padX = (east - west) * factor;
  const padY = (north - south) * factor;
  return [west - padX, south - padY, east + padX, north + padY];
}

export function columnLabel(index: number): string {
  let label = "";
  let value = index;
  while (value >= 0) {
    label = String.fromCharCode(65 + (value % 26)) + label;
    value = Math.floor(value / 26) - 1;
  }
  return label;
}

export type LabelStyle = "alphanumeric" | "numeric" | "rowcol";

export function cellLabel(row: number, col: number, style: LabelStyle): string {
  if (style === "numeric") return `${row + 1}-${col + 1}`;
  if (style === "rowcol") return `R${row + 1}C${col + 1}`;
  return `${columnLabel(col)}${row + 1}`;
}

export interface GridSpec {
  bounds: LngLatBounds;
  cellSize: number;
  labelStyle: LabelStyle;
  maxCells?: number;
}

export interface GridResult {
  collection: GeoLibreFeatureCollection;
  rows: number;
  cols: number;
  cellSize: number;
}

/**
 * Build a rectangular grid of polygon cells covering `bounds`.
 * Returns null when the cell size is not positive or the grid would exceed
 * `maxCells` (default 5000).
 */
export function buildGrid(spec: GridSpec): GridResult | null {
  const { bounds, cellSize, labelStyle } = spec;
  const maxCells = spec.maxCells ?? 5000;
  if (!Number.isFinite(cellSize) || cellSize <= 0) return null;

  const west = Math.min(bounds[0], bounds[2]);
  const east = Math.max(bounds[0], bounds[2]);
  const south = Math.min(bounds[1], bounds[3]);
  const north = Math.max(bounds[1], bounds[3]);
  if (east <= west || north <= south) return null;

  const cols = Math.max(1, Math.ceil((east - west) / cellSize));
  const rows = Math.max(1, Math.ceil((north - south) / cellSize));
  if (rows * cols > maxCells) return null;

  const features: GeoLibreFeature[] = [];
  for (let row = 0; row < rows; row += 1) {
    for (let col = 0; col < cols; col += 1) {
      const x0 = west + col * cellSize;
      const x1 = Math.min(x0 + cellSize, east);
      const y1 = north - row * cellSize;
      const y0 = Math.max(y1 - cellSize, south);
      features.push({
        type: "Feature",
        id: `cell-${row}-${col}`,
        geometry: {
          type: "Polygon",
          coordinates: [
            [
              [x0, y0],
              [x1, y0],
              [x1, y1],
              [x0, y1],
              [x0, y0],
            ],
          ],
        },
        properties: {
          row: row + 1,
          col: col + 1,
          label: cellLabel(row, col, labelStyle),
          cell_size_deg: cellSize,
          reviewed: "",
        },
      });
    }
  }

  return {
    collection: { type: "FeatureCollection", features },
    rows,
    cols,
    cellSize,
  };
}

export function labelPoints(grid: GridResult): GeoLibreFeatureCollection {
  const features: GeoLibreFeature[] = [];
  for (const cell of grid.collection.features) {
    const ring = (cell.geometry as { coordinates: number[][][] }).coordinates[0];
    const xs = ring.map((position) => position[0]);
    const ys = ring.map((position) => position[1]);
    const x = (Math.min(...xs) + Math.max(...xs)) / 2;
    const y = (Math.min(...ys) + Math.max(...ys)) / 2;
    features.push({
      type: "Feature",
      geometry: { type: "Point", coordinates: [x, y] },
      properties: { label: cell.properties?.label ?? "" },
    });
  }
  return { type: "FeatureCollection", features };
}

/** Approximate metres per degree of latitude. */
export const METRES_PER_DEGREE = 111_320;

export function metresToDegrees(metres: number): number {
  return metres / METRES_PER_DEGREE;
}

export function degreesToMetres(degrees: number): number {
  return degrees * METRES_PER_DEGREE;
}

function pointInRing(lng: number, lat: number, ring: number[][]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i, i += 1) {
    const xi = ring[i][0];
    const yi = ring[i][1];
    const xj = ring[j][0];
    const yj = ring[j][1];
    const crosses = (yi > lat) !== (yj > lat);
    if (crosses && lng < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) {
      inside = !inside;
    }
  }
  return inside;
}

function pointInPolygonRings(lng: number, lat: number, rings: number[][][]): boolean {
  if (rings.length === 0 || !pointInRing(lng, lat, rings[0])) return false;
  for (let index = 1; index < rings.length; index += 1) {
    if (pointInRing(lng, lat, rings[index])) return false;
  }
  return true;
}

export function pointInFeature(lng: number, lat: number, feature: GeoLibreFeature): boolean {
  const bounds = featureBounds(feature);
  if (!bounds) return false;
  if (lng < bounds[0] || lng > bounds[2] || lat < bounds[1] || lat > bounds[3]) return false;
  const geom = feature.geometry as { type?: string; coordinates?: unknown } | null;
  if (!geom) return false;
  if (geom.type === "Polygon" && Array.isArray(geom.coordinates)) {
    return pointInPolygonRings(lng, lat, geom.coordinates as number[][][]);
  }
  if (geom.type === "MultiPolygon" && Array.isArray(geom.coordinates)) {
    return (geom.coordinates as number[][][][]).some((rings) =>
      pointInPolygonRings(lng, lat, rings),
    );
  }
  return false;
}
