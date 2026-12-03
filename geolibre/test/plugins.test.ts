import assert from "node:assert/strict";
import { test } from "node:test";

import pixelcraft from "../pixelcraft";
import gridcraft from "../gridcraft";
import flickercraft from "../flickercraft";
import markercraft from "../markercraft";
import projectcraft from "../projectcraft";

import pixelManifest from "../pixelcraft/plugin.json";
import gridManifest from "../gridcraft/plugin.json";
import flickerManifest from "../flickercraft/plugin.json";
import markerManifest from "../markercraft/plugin.json";
import projectManifest from "../projectcraft/plugin.json";

const plugins = [
  [pixelcraft, pixelManifest],
  [gridcraft, gridManifest],
  [flickercraft, flickerManifest],
  [markercraft, markerManifest],
  [projectcraft, projectManifest],
] as const;

test("all five plugins are v1.0.0 and match their manifests", () => {
  assert.equal(plugins.length, 5);
  for (const [plugin, manifest] of plugins) {
    assert.equal(plugin.id, manifest.id);
    assert.equal(plugin.name, manifest.name);
    assert.equal(plugin.version, "1.0.0");
    assert.equal(manifest.version, "1.0.0");
    assert.equal(manifest.entry, "dist/index.js");
    assert.equal(typeof plugin.activate, "function");
    assert.equal(typeof plugin.deactivate, "function");
  }
});

test("plugin ids are unique and Craft-branded", () => {
  const ids = plugins.map(([plugin]) => plugin.id);
  assert.equal(new Set(ids).size, ids.length);
  assert.deepEqual(ids, [
    "pixelcraft",
    "gridcraft",
    "flickercraft",
    "markercraft",
    "projectcraft",
  ]);
});
