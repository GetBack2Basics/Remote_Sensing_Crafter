import assert from "node:assert/strict";
import { test } from "node:test";

import {
  buildGrid,
  cellLabel,
  degreesToMetres,
  metresToDegrees,
  pointInFeature,
} from "../shared/geo";
import { diffReadings, summarize } from "../shared/raster";
import type { RasterWindowReading } from "../shared/host-api";

function reading(values: number[], nodata: number | null = -9999): RasterWindowReading {
  return { values, width: values.length, height: 1, band: 1, nodata, overviewLevel: 0 };
}

test("cellLabel produces alphanumeric, numeric, and row/col labels", () => {
  assert.equal(cellLabel(0, 0, "alphanumeric"), "A1");
  assert.equal(cellLabel(4, 26, "alphanumeric"), "AA5");
  assert.equal(cellLabel(1, 2, "numeric"), "2-3");
  assert.equal(cellLabel(1, 2, "rowcol"), "R2C3");
});

test("metres and degrees convert at the equator", () => {
  assert.equal(Math.round(degreesToMetres(metresToDegrees(111_320))), 111_320);
});

test("buildGrid covers the extent with labelled cells", () => {
  const grid = buildGrid({
    bounds: [0, 0, 10, 10],
    cellSize: 1,
    labelStyle: "alphanumeric",
  });
  assert.ok(grid);
  assert.equal(grid.rows, 10);
  assert.equal(grid.cols, 10);
  assert.equal(grid.collection.features.length, 100);
  const first = grid.collection.features[0];
  const last = grid.collection.features[99];
  assert.equal(first.properties?.label, "A1");
  assert.equal(first.properties?.reviewed, "");
  // A1 sits at the top-left (west=0, north=10); J10 sits at bottom-right (east=10, south=0).
  const firstRing = (first.geometry as { coordinates: number[][][] }).coordinates[0];
  const lastRing = (last.geometry as { coordinates: number[][][] }).coordinates[0];
  assert.equal(Math.min(...firstRing.map((p) => p[0])), 0);
  assert.equal(Math.max(...firstRing.map((p) => p[1])), 10);
  assert.equal(last.properties?.label, "J10");
  assert.equal(Math.max(...lastRing.map((p) => p[0])), 10);
  assert.equal(Math.min(...lastRing.map((p) => p[1])), 0);
});

test("pointInFeature matches clicked grid cells", () => {
  const grid = buildGrid({
    bounds: [0, 0, 2, 2],
    cellSize: 1,
    labelStyle: "alphanumeric",
  });
  assert.ok(grid);
  const a1 = grid.collection.features.find((f) => f.properties?.label === "A1")!;
  const b2 = grid.collection.features.find((f) => f.properties?.label === "B2")!;
  assert.equal(pointInFeature(0.5, 1.5, a1), true);
  assert.equal(pointInFeature(1.5, 0.5, a1), false);
  assert.equal(pointInFeature(1.5, 0.5, b2), true);
});

test("buildGrid refuses invalid sizes and oversized grids", () => {
  assert.equal(buildGrid({ bounds: [0, 0, 10, 10], cellSize: 0, labelStyle: "numeric" }), null);
  assert.equal(
    buildGrid({ bounds: [0, 0, 10, 10], cellSize: 0.01, labelStyle: "numeric", maxCells: 10 }),
    null,
  );
});

test("summarize ignores nodata sentinels", () => {
  const summary = summarize(reading([1, 2, -9999, 4]));
  assert.equal(summary.usable, 3);
  assert.equal(summary.nodata, 1);
  assert.equal(summary.min, 1);
  assert.equal(summary.max, 4);
  assert.equal(summary.mean, 7 / 3);
});

test("diffReadings counts changed, unchanged, and nodata cells", () => {
  const target = reading([1, 2, 3, -9999]);
  const source = reading([1, 5, 3, 4]);
  const diff = diffReadings(target, source);
  assert.equal(diff.compared, 4);
  assert.equal(diff.changed, 1);
  assert.equal(diff.unchanged, 2);
  assert.equal(diff.nodata, 1);
});
