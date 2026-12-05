#!/usr/bin/env node
/**
 * Load the built bundles in a DOM and drive their panels against a mock host.
 *
 * This runs the same artifacts that ship in the zips: `dist/<id>/dist/index.js`
 * is imported as an ES module, activated with a host object shaped like
 * GeoLibre's `GeoLibreAppAPI`, and its registered right panel is rendered.
 * Each plugin then has its primary action clicked and the host calls checked.
 */

import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { pathToFileURL } from "node:url";
import { fileURLToPath } from "node:url";
import { JSDOM } from "jsdom";

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const EXPECTED_VERSION = "1.0.0";

const dom = new JSDOM("<!doctype html><html><head></head><body></body></html>", {
  url: "https://geolibre.test/",
  pretendToBeVisual: true,
});
globalThis.window = dom.window;
globalThis.document = dom.window.document;
globalThis.HTMLElement = dom.window.HTMLElement;
globalThis.HTMLButtonElement = dom.window.HTMLButtonElement;
globalThis.Event = dom.window.Event;
globalThis.MouseEvent = dom.window.MouseEvent;
globalThis.KeyboardEvent = dom.window.KeyboardEvent;
globalThis.Node = dom.window.Node;

const tick = (ms = 25) => new Promise((resolve) => setTimeout(resolve, ms));

function feature(id, properties, x0 = 0, y0 = 0, x1 = 1, y1 = 1) {
  return {
    type: "Feature",
    id,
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
    properties,
  };
}

function createHost() {
  const firstFeature = feature("p1", { name: "Alpha", label: "A1", reviewed: "" }, 0, 0, 1, 1);
  const secondFeature = feature("p2", { name: "Beta", label: "B1", reviewed: "" }, 1, 0, 2, 1);
  const state = {
    layers: [
      { id: "vec", name: "Places", type: "geojson", visible: true, opacity: 1 },
      { id: "dem", name: "DEM", type: "cog", visible: true, opacity: 1 },
    ],
    features: new Map([["vec", [firstFeature, secondFeature]]]),
    selection: [firstFeature],
    selectedLayerId: "vec",
    panels: new Map(),
    exported: [],
    visibility: [],
    styles: [],
    groups: [],
    fitted: [],
    cog: [],
    tiles: [],
    wms: [],
    nextId: 1,
    mapHandlers: [],
    rasterReads: 0,
  };

  const host = {
    addGeoJsonLayer(name, data, sourcePath) {
      const id = `layer-${state.nextId++}`;
      state.layers.push({ id, name, type: "geojson", visible: true, opacity: 1, sourcePath });
      state.features.set(id, data.features);
      return id;
    },
    updateGeoJsonLayer(layerId, data) {
      if (!state.features.has(layerId)) return false;
      state.features.set(layerId, data.features);
      return true;
    },
    removeLayer(layerId) {
      state.layers = state.layers.filter((layer) => layer.id !== layerId);
      state.features.delete(layerId);
    },
    listLayers: () => state.layers.map((layer) => ({ ...layer })),
    getLayerFeatures: (layerId) => state.features.get(layerId) ?? [],
    setLayerVisibility(layerId, visible) {
      state.visibility.push([layerId, visible]);
      const layer = state.layers.find((entry) => entry.id === layerId);
      if (layer) layer.visible = visible;
    },
    getSelectedFeatures: () => state.selection,
    getSelectedLayerId: () => state.selectedLayerId,
    async readRasterWindow(_layerId, options) {
      state.rasterReads += 1;
      const width = options.width ?? 2;
      const height = options.height ?? 2;
      // Match the host: 1×1 windows throw, so a plugin that asks for one fails here.
      if (!Number.isInteger(width) || width < 2 || width > 1024) {
        throw new RangeError(`readRasterWindow: width must be an integer between 2 and 1024, got ${width}`);
      }
      if (!Number.isInteger(height) || height < 2 || height > 1024) {
        throw new RangeError(`readRasterWindow: height must be an integer between 2 and 1024, got ${height}`);
      }
      return {
        values: Array.from({ length: width * height }, (_, index) => (index === 1 ? -9999 : 42 + index)),
        width,
        height,
        band: options.band ?? 1,
        nodata: -9999,
        overviewLevel: 0,
      };
    },
    getViewBounds: () => [-0.1, -0.1, 0.1, 0.1],
    fitBounds: (bounds) => state.fitted.push(["bounds", bounds]),
    fitLayer: (layerId) => {
      state.fitted.push(["layer", layerId]);
      return true;
    },
    getMap: () => ({
      on(_type, handler) {
        state.mapHandlers.push(handler);
      },
      off() {
        state.mapHandlers = [];
      },
      getCanvas: () => null,
    }),
    addLayerGroup(name = "Group", layerIds = []) {
      const id = `group-${state.nextId++}`;
      state.groups.push({ id, name, layerIds, parentId: null });
      return id;
    },
    moveLayersToGroup(layerIds, groupId) {
      const group = state.groups.find((entry) => entry.id === groupId);
      if (group) group.layerIds.push(...layerIds);
    },
    moveLayerGroupToGroup(id, parentId) {
      const group = state.groups.find((entry) => entry.id === id);
      if (group) group.parentId = parentId;
    },
    registerRightPanel(panel) {
      state.panels.set(panel.id, panel);
      return () => state.panels.delete(panel.id);
    },
    unregisterRightPanel(id) {
      state.panels.delete(id);
    },
    openRightPanel(id) {
      return state.panels.has(id);
    },
    exportTextFile(filename, content) {
      state.exported.push({ filename, content });
    },
    importLayerStyle(layerId, text) {
      state.styles.push({ layerId, text });
      return { ok: true };
    },
    async addCogLayer(name, url) {
      const id = `layer-${state.nextId++}`;
      state.cog.push({ name, url });
      state.layers.push({ id, name, type: "cog", visible: true, opacity: 1 });
      return id;
    },
    addTileLayer(name, url) {
      const id = `layer-${state.nextId++}`;
      state.tiles.push({ name, url });
      state.layers.push({ id, name, type: "xyz", visible: true, opacity: 1 });
      return id;
    },
    addWmsLayer(name, options) {
      const id = `layer-${state.nextId++}`;
      state.wms.push({ name, options });
      state.layers.push({ id, name, type: "wms", visible: true, opacity: 1 });
      return id;
    },
  };

  return { host, state };
}

function button(rootNode, label) {
  const found = [...rootNode.querySelectorAll("button")].find(
    (node) => node.textContent.trim() === label,
  );
  assert.ok(found, `button "${label}" not found`);
  return found;
}

function hasText(rootNode, text) {
  return (rootNode.textContent ?? "").includes(text);
}

async function loadBundle(id) {
  const modulePath = join(root, "dist", id, "dist", "index.js");
  const manifest = JSON.parse(
    await readFile(join(root, "dist", id, "plugin.json"), "utf8"),
  );
  const module = await import(`${pathToFileURL(modulePath).href}?load=${Date.now()}`);
  const plugin = module.default ?? module.plugin;
  assert.equal(typeof plugin?.activate, "function", `${id}: activate exported`);
  assert.equal(plugin.id, manifest.id, `${id}: exported id matches manifest`);
  assert.equal(plugin.name, manifest.name, `${id}: exported name matches manifest`);
  assert.equal(plugin.version, EXPECTED_VERSION, `${id}: version`);
  return { plugin, manifest };
}

async function activate(bundle) {
  const { host, state } = createHost();
  const { plugin, manifest } = bundle;
  const container = document.createElement("div");
  document.body.append(container);

  const result = await plugin.activate(host);
  assert.notEqual(result, false, `${plugin.id}: activate must not refuse`);
  const panel = [...state.panels.values()][0];
  assert.ok(panel, `${plugin.id}: registered a right panel`);
  assert.equal(panel.title, manifest.name, `${plugin.id}: panel title`);
  panel.render(container);
  assert.ok(container.querySelector(".craft-panel"), `${plugin.id}: panel rendered`);

  return { host, state, plugin, container, panel };
}

const results = [];

// --- GridCraft -------------------------------------------------------------
{
  const bundle = await loadBundle("gridcraft");
  const { host, state, plugin, container } = await activate(bundle);
  button(container, "Create grid").click();
  const gridLayer = state.layers.find((layer) => layer.name.startsWith("GridCraft "));
  assert.ok(gridLayer, "gridcraft: added a grid layer");
  assert.ok((state.features.get(gridLayer.id) ?? []).length > 0, "gridcraft: grid has cells");
  assert.ok(hasText(container, "Cells"), "gridcraft: result summary rendered");
  assert.ok(
    state.styles.some((entry) => entry.text.includes('"fill-opacity":0')),
    "gridcraft: cells are unfilled outlines",
  );
  assert.ok(
    state.styles.some((entry) => entry.text.includes('"text-field"')),
    "gridcraft: labels are configured",
  );
  plugin.deactivate(host);
  assert.equal(state.panels.size, 0, "gridcraft: panel unregistered on deactivate");
  results.push(`gridcraft: ${state.features.get(gridLayer.id).length} cells`);
}

// --- MarkerCraft -----------------------------------------------------------
{
  const bundle = await loadBundle("markercraft");
  const { host, state, plugin, container } = await activate(bundle);
  const settingsDrawer = container.querySelector("[data-craft-settings]");
  const settingsBtn = container.querySelector('button[aria-label="Settings"]');
  assert.ok(settingsDrawer && settingsDrawer.hidden === true, "markercraft: settings hidden by default");
  assert.ok(settingsBtn, "markercraft: settings gear button present");
  settingsBtn.click();
  assert.equal(settingsDrawer.hidden, false, "markercraft: settings opens on gear click");
  assert.equal(state.mapHandlers.length, 1, "markercraft: attached map click handler");
  const fittedBeforeClick = state.fitted.length;
  state.mapHandlers[0]({ lngLat: { lng: 0.5, lat: 0.5 }, point: { x: 0, y: 0 } });
  assert.ok(hasText(container, "Selected A1"), "markercraft: map click selects feature");
  assert.ok(state.fitted.length > fittedBeforeClick, "markercraft: zooms to clicked cell extent");
  const highlightLayer = state.layers.find((layer) => layer.name === "MarkerCraft Active");
  assert.ok(highlightLayer, "markercraft: creates active highlight layer");
  assert.ok(
    state.styles.some((entry) => entry.layerId === highlightLayer.id && entry.text.includes("#facc15")),
    "markercraft: styles active highlight with yellow border",
  );
  assert.equal(
    state.features.get(highlightLayer.id)?.[0]?.properties?.label,
    "A1",
    "markercraft: active highlight tracks A1",
  );
  const fieldSelect = [...container.querySelectorAll("select")].find((node) =>
    [...node.options].some((option) => option.value === "reviewed"),
  );
  assert.ok(fieldSelect, "markercraft: field select lists the attribute");
  fieldSelect.value = "reviewed";
  fieldSelect.dispatchEvent(new Event("change", { bubbles: true }));
  const fittedBeforeMark = state.fitted.length;
  button(container, "Mark & next").click();
  const updated = state.features.get("vec") ?? [];
  const changed = updated.find((entry) => entry.id === "p1");
  assert.ok(changed, "markercraft: feature still present");
  assert.equal(changed.properties.reviewed, "checked", "markercraft: wrote the attribute");
  const reviewedLayer = state.layers.find((layer) => layer.name === "MarkerCraft Reviewed");
  assert.ok(reviewedLayer, "markercraft: creates reviewed green overlay layer");
  assert.ok(
    state.styles.some((entry) => entry.layerId === reviewedLayer.id && entry.text.includes("#22c55e")),
    "markercraft: styles reviewed overlay green",
  );
  assert.equal(
    state.features.get(reviewedLayer.id)?.[0]?.properties?.label,
    "A1",
    "markercraft: reviewed overlay includes A1",
  );
  assert.ok(hasText(container, "1/2 reviewed"), "markercraft: progress updated");
  assert.ok(hasText(container, "Active: B1"), "markercraft: advanced from A1 to B1");
  const activeAfterMark = state.layers.find((layer) => layer.name === "MarkerCraft Active");
  assert.ok(activeAfterMark, "markercraft: keeps active highlight layer on B1");
  assert.equal(
    state.features.get(activeAfterMark.id)?.[0]?.properties?.label,
    "B1",
    "markercraft: yellow highlight moved to B1",
  );
  assert.ok(state.fitted.length > fittedBeforeMark, "markercraft: zoomed to B1 extent");
  plugin.deactivate(host);
  assert.ok(
    !state.layers.some(
      (layer) => layer.name === "MarkerCraft Active" || layer.name === "MarkerCraft Reviewed",
    ),
    "markercraft: removes highlight and reviewed overlays on deactivate",
  );
  results.push("markercraft: wrote reviewed=checked, green style, A1 -> B1");
}

// --- FlickerCraft ----------------------------------------------------------
{
  const bundle = await loadBundle("flickercraft");
  const { host, state, plugin, container } = await activate(bundle);
  button(container, "Start").click();
  await tick(40);
  assert.ok(state.visibility.length > 0, "flickercraft: changed visibility");
  button(container, "Stop").click();
  const restored = state.visibility.at(-1);
  assert.ok(restored, "flickercraft: restored visibility");
  // Space is the shortcut for start/stop while the panel is active.
  const before = state.visibility.length;
  const toggle = button(container, "Start");
  document.dispatchEvent(new KeyboardEvent("keydown", { code: "Space", bubbles: true }));
  await tick(30);
  assert.ok(state.visibility.length > before, "flickercraft: Space starts");
  assert.equal(toggle.textContent, "Stop", "flickercraft: button reflects running");
  document.dispatchEvent(new KeyboardEvent("keydown", { code: "Space", bubbles: true }));
  assert.equal(toggle.textContent, "Start", "flickercraft: Space stops");
  plugin.deactivate(host);
  results.push(`flickercraft: ${state.visibility.length} visibility calls`);
}

// --- ProjectCraft ----------------------------------------------------------
{
  const bundle = await loadBundle("projectcraft");
  const { host, state, plugin, container } = await activate(bundle);
  const editor = container.querySelector("textarea");
  editor.value = JSON.stringify(
    {
      name: "Load test",
      layers: [
        { name: "DEM", type: "cog", url: "https://example.test/dem.tif", group: "Test/Raster" },
        { name: "Tiles", type: "xyz", url: "https://example.test/{z}/{x}/{y}.png", group: "Test/Raster" },
        { name: "Places", type: "xyz", url: "https://example.test/places/{z}/{x}/{y}.png", group: "Test/Vector" },
      ],
    },
    null,
    2,
  );
  editor.dispatchEvent(new Event("input", { bubbles: true }));
  button(container, "Add layers").click();
  await tick(60);
  assert.equal(state.cog.length, 1, "projectcraft: added the COG");
  assert.equal(state.tiles.length, 2, "projectcraft: added the tiles");
  assert.equal(
    state.groups.filter((group) => group.name === "Test").length,
    1,
    "projectcraft: shared parent group is reused",
  );
  assert.ok(state.groups.some((group) => group.name === "Test"), "projectcraft: parent group");
  assert.ok(
    state.groups.some((group) => group.name === "Raster" && group.parentId),
    "projectcraft: nested Raster group",
  );
  assert.ok(
    state.groups.some((group) => group.name === "Vector" && group.parentId),
    "projectcraft: nested Vector group",
  );
  plugin.deactivate(host);
  results.push(`projectcraft: ${state.groups.length} groups`);
}

// --- PixelCraft ------------------------------------------------------------
{
  const bundle = await loadBundle("pixelcraft");
  const { host, state, plugin, container } = await activate(bundle);
  // Target raster defaults to the first non-GeoJSON layer (DEM).
  button(container, "Sample view").click();
  await tick(40);
  assert.ok(hasText(container, "Sample at"), "pixelcraft: sampled the target raster");

  button(container, "Click to sample").click();
  assert.equal(state.mapHandlers.length, 1, "pixelcraft: attached a map click handler");
  const beforeClick = state.rasterReads;
  state.mapHandlers[0]({ lngLat: { lng: 0, lat: 0 }, point: { x: 0, y: 0 } });
  await tick(30);
  assert.ok(state.rasterReads > beforeClick, "pixelcraft: map click reads a pixel");
  button(container, "Stop click sampling").click();
  assert.equal(state.mapHandlers.length, 0, "pixelcraft: detached the click handler");

  button(container, "New edit layer").click();
  const editLayer = state.layers.find((layer) => layer.name === "PixelCraft Edits");
  assert.ok(editLayer, "pixelcraft: created an edit layer");

  button(container, "Add selection").click();
  assert.equal((state.features.get(editLayer.id) ?? []).length, 1, "pixelcraft: added selection");

  button(container, "Apply to selection").click();
  const edits = state.features.get(editLayer.id) ?? [];
  assert.equal(edits[0].properties.pc_status, "edited", "pixelcraft: applied batch status");

  button(container, "Export recipe").click();
  assert.equal(state.exported.length, 1, "pixelcraft: exported a recipe");
  const recipe = JSON.parse(state.exported[0].content);
  assert.equal(recipe.format, "pixelcraft-edit-recipe");
  assert.equal(recipe.version, 1);
  assert.equal(recipe.edits.length, 1);

  plugin.deactivate(host);
  results.push(`pixelcraft: recipe with ${recipe.edits.length} edit(s)`);
}

// --- lifecycle state -------------------------------------------------------
{
  const bundle = await loadBundle("gridcraft");
  const { host, state, plugin, container } = await activate(bundle);
  const saved = plugin.getProjectState();
  assert.equal(saved.cellValue, 1, "gridcraft: project state");
  const applied = plugin.applyProjectState(host, { ...saved, cellValue: 5 });
  assert.notEqual(applied, false, "gridcraft: applyProjectState");
  assert.equal(plugin.getProjectState().cellValue, 5, "gridcraft: state applied");
  assert.ok(state.panels.size > 0, "gridcraft: panel still registered");
  assert.ok(container.querySelector(".craft-panel"), "gridcraft: remounted after state apply");
  plugin.deactivate(host);
}

// --- cross-plugin defaults handoff -----------------------------------------
{
  const { host, state } = createHost();
  const projectBundle = await loadBundle("projectcraft");
  const gridBundle = await loadBundle("gridcraft");
  const flickerBundle = await loadBundle("flickercraft");
  const markerBundle = await loadBundle("markercraft");
  const pixelBundle = await loadBundle("pixelcraft");

  const mounted = new Map();
  for (const bundle of [projectBundle, gridBundle, flickerBundle, markerBundle, pixelBundle]) {
    await bundle.plugin.activate(host);
    const panel = state.panels.get(`${bundle.plugin.id}-panel`);
    assert.ok(panel, `handoff: ${bundle.plugin.id} registered panel`);
    const node = document.createElement("div");
    document.body.append(node);
    panel.render(node);
    mounted.set(bundle.plugin.id, node);
  }

  const projectNode = mounted.get("projectcraft");
  const editor = projectNode.querySelector("textarea");
  editor.value = JSON.stringify(
    {
      name: "AVIRIS-3 Handoff",
      layers: [
        {
          name: "dNBR Clip (Edit)",
          type: "cog",
          url: "https://example.test/edit.tif",
          bounds: [-118.54, 34.03, -118.49, 34.08],
          group: "Remote Sensing/dNBR",
        },
        {
          name: "dNBR Clip (Source)",
          type: "cog",
          url: "https://example.test/source.tif",
          bounds: [-118.54, 34.03, -118.49, 34.08],
          group: "Remote Sensing/dNBR",
        },
        {
          name: "AVIRIS-3 dNBR Color (ImageServer)",
          type: "imageserver",
          url: "https://example.test/arcgis/rest/services/dnbr/ImageServer",
          bounds: [-118.55, 34.02, -118.01, 34.23],
          group: "Remote Sensing/Reference",
        },
      ],
      defaults: {
        gridcraft: { source: "dNBR Clip (Edit)", cellValue: 0.5, unit: "km", labelStyle: "alphanumeric", addLabels: true },
        flickercraft: { layers: ["dNBR Clip (Edit)", "dNBR Clip (Source)"], intervalMs: 800, mode: "cycle" },
        markercraft: { field: "reviewed", value: "checked", noteField: "review_note" },
        pixelcraft: { target: "dNBR Clip (Edit)", source: "dNBR Clip (Source)", band: 1, status: "edited" },
      },
    },
    null,
    2,
  );
  editor.dispatchEvent(new Event("input", { bubbles: true }));
  button(projectNode, "Add layers").click();
  await tick(60);

  // ImageServer was registered via addTileLayer with /exportImage
  assert.ok(
    state.tiles.some((entry) => entry.name === "AVIRIS-3 dNBR Color (ImageServer)" && entry.url.includes("/exportImage?")),
    "handoff: projectcraft loaded imageserver via addTileLayer",
  );

  // GridCraft lists all project layers (geojson, cog, xyz) and pre-selected dNBR Clip (Edit)
  const gridNode = mounted.get("gridcraft");
  const gridSourceSelect = gridNode.querySelector("select");
  const gridSourceLabels = [...gridSourceSelect.options].map((option) => option.textContent);
  assert.ok(
    gridSourceLabels.some((label) => label.includes("dNBR Clip (Edit) (cog)")),
    "handoff: gridcraft lists COG layer",
  );
  assert.ok(
    gridSourceLabels.some((label) => label.includes("AVIRIS-3 dNBR Color (ImageServer) (xyz)")),
    "handoff: gridcraft lists ImageServer layer",
  );
  const editLayer = state.layers.find((layer) => layer.name === "dNBR Clip (Edit)");
  const sourceLayer = state.layers.find((layer) => layer.name === "dNBR Clip (Source)");
  assert.equal(gridBundle.plugin.getProjectState().sourceId, editLayer.id, "handoff: gridcraft sourceId");
  assert.equal(gridBundle.plugin.getProjectState().cellValue, 0.5, "handoff: gridcraft cellValue");
  assert.equal(gridBundle.plugin.getProjectState().unit, "km", "handoff: gridcraft unit");
  button(gridNode, "Create grid").click();
  const createdGrid = state.layers.find((layer) => layer.name.startsWith("GridCraft "));
  assert.ok(createdGrid, "handoff: gridcraft created grid");

  // FlickerCraft selected only the two dNBR Clip layers at 800 ms
  assert.equal(flickerBundle.plugin.getProjectState().intervalMs, 800, "handoff: flickercraft intervalMs");
  assert.equal(flickerBundle.plugin.getProjectState().selectedIds.length, 2, "handoff: flickercraft 2 layers");

  // MarkerCraft picked up the newly created GridCraft layer and review defaults
  assert.equal(markerBundle.plugin.getProjectState().layerId, createdGrid.id, "handoff: markercraft auto-selected grid");
  assert.equal(markerBundle.plugin.getProjectState().field, "reviewed", "handoff: markercraft field");
  assert.equal(markerBundle.plugin.getProjectState().value, "checked", "handoff: markercraft value");

  // PixelCraft pre-selected dNBR Clip (Edit) as target and dNBR Clip (Source) as source
  assert.equal(pixelBundle.plugin.getProjectState().targetId, editLayer.id, "handoff: pixelcraft targetId");
  assert.equal(pixelBundle.plugin.getProjectState().sourceId, sourceLayer.id, "handoff: pixelcraft sourceId");

  for (const bundle of [pixelBundle, markerBundle, flickerBundle, gridBundle, projectBundle]) {
    bundle.plugin.deactivate(host);
  }
  results.push("handoff: projectcraft defaults pre-loaded all 4 plugins");
}

console.log("Load test passed:");
for (const line of results) console.log(`  ok ${line}`);
