import assert from "node:assert/strict";
import { test } from "node:test";

import { buildGrid, cellLabel, degreesToMetres, metresToDegrees } from "../shared/geo";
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
  assert.equal(grid.collection.features[0].properties?.label, "A1");
  assert.equal(grid.collection.features[99].properties?.label, "J10");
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
