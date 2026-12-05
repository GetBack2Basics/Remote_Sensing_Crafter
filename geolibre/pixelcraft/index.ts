/**
 * PixelCraft for GeoLibre, v1.0.0.
 *
 * GeoLibre's plugin API can read raster windows but cannot write pixels back to
 * a COG. v1 is therefore API-honest: inspect target/source values, plan edits on
 * a GeoJSON layer, compare windows, and export a versioned edit recipe that the
 * QGIS PixelCraft plugin (or a Python writer) can apply.
 */

import manifest from "./plugin.json";
import type {
  AppAPI,
  GeoLibreFeature,
  GeoLibreFeatureCollection,
  GeoLibrePlugin,
  LayerSummary,
  MapClickEvent,
  MapLike,
} from "../shared/host-api";
import { ICON_PIXEL } from "../shared/icons";
import { subscribeProjectDefaults, type ProjectDefaultsEvent } from "../shared/bus";
import {
  button,
  divider,
  el,
  field,
  formatNumber,
  input,
  kv,
  mountPanel,
  note,
  numberInput,
  panelStillMounted,
  row,
  section,
  select,
  type PanelParts,
} from "../shared/ui";
import { exportJson, safeFilename } from "../shared/export";
import { diffReadings, formatValue, samplePixel, readViewWindow, type SampleResult } from "../shared/raster";

interface PixelState {
  targetId: string;
  sourceId: string;
  band: number;
  editLayerId: string;
  toValue: string;
  status: string;
  note: string;
  clickSample: boolean;
}

interface Mounted {
  container: HTMLElement;
  parts: PanelParts;
  targetSelect: HTMLSelectElement;
  sourceSelect: HTMLSelectElement;
  bandInput: HTMLInputElement;
  editSelect: HTMLSelectElement;
  toInput: HTMLInputElement;
  statusSelect: HTMLSelectElement;
  noteInput: HTMLInputElement;
  inspector: HTMLElement;
  compareBox: HTMLElement;
  clickButton: HTMLButtonElement;
}

const PANEL_ID = "pixelcraft-panel";
const PANEL_TITLE = "PixelCraft";
const EDIT_LAYER_NAME = "PixelCraft Edits";

const state: PixelState = {
  targetId: "",
  sourceId: "",
  band: 1,
  editLayerId: "",
  toValue: "",
  status: "edited",
  note: "",
  clickSample: false,
};

let app: AppAPI | null = null;
let disposePanel: (() => void) | null = null;
let disposeDefaults: (() => void) | null = null;
let mounted: Mounted | null = null;

function applyProjectDefaults(payload: ProjectDefaultsEvent): void {
  const defaults = payload.defaults.pixelcraft;
  if (!defaults) return;
  const available = layers();
  const availableIds = new Set(available.map((layer) => layer.id));
  const resolveLayer = (name?: string): string | undefined => {
    if (!name) return undefined;
    const id = payload.layerIdsByName[name] ?? available.find((layer) => layer.name === name)?.id;
    return id && availableIds.has(id) ? id : undefined;
  };
  const targetId = resolveLayer(defaults.target);
  if (targetId) state.targetId = targetId;
  const sourceId = resolveLayer(defaults.source);
  if (sourceId) state.sourceId = sourceId;
  if (typeof defaults.band === "number" && Number.isFinite(defaults.band)) {
    state.band = Math.max(1, Math.round(defaults.band));
  }
  if (typeof defaults.toValue === "string") state.toValue = defaults.toValue;
  if (typeof defaults.status === "string") state.status = defaults.status;
  if (typeof defaults.note === "string") state.note = defaults.note;
  if (
    mounted &&
    panelStillMounted(mounted.container, PANEL_TITLE, app?.getActiveRightPanel?.(), PANEL_ID)
  ) {
    mount(mounted.container);
  }
}
let map: MapLike | null = null;
let clickHandler: ((event: MapClickEvent) => void) | null = null;

function layers(): LayerSummary[] {
  return app?.listLayers?.() ?? [];
}

function layerName(id: string): string {
  return layers().find((layer) => layer.id === id)?.name ?? id ?? "—";
}

function editFeatures(): GeoLibreFeature[] {
  if (!state.editLayerId) return [];
  return app?.getLayerFeatures?.(state.editLayerId) ?? [];
}

function writeEditLayer(features: GeoLibreFeature[]): boolean {
  if (!app) return false;
  const collection: GeoLibreFeatureCollection = { type: "FeatureCollection", features };
  const updater = app.updateGeoJsonLayer;
  if (state.editLayerId && updater) {
    if (updater(state.editLayerId, collection)) return true;
    // The layer may be open in the GeoEditor, which refuses updates, or the
    // host may reject the write for another reason. Do not remove it (that
    // would destroy the user's layer); report the refusal and let the caller
    // explain.
    if (app.listLayers?.().some((layer) => layer.id === state.editLayerId)) return false;
  } else if (state.editLayerId) {
    // No replace API on this host: rebuild our own edit layer, and only that.
    const existing = app.listLayers?.().find((layer) => layer.id === state.editLayerId);
    if (existing && existing.name !== EDIT_LAYER_NAME) return false;
    if (existing) app.removeLayer?.(state.editLayerId);
  }
  state.editLayerId = app.addGeoJsonLayer(EDIT_LAYER_NAME, collection);
  if (mounted) refreshLayers();
  return true;
}

function fillSelect(
  node: HTMLSelectElement,
  options: Array<{ value: string; label: string }>,
  current: string,
): void {
  node.replaceChildren();
  for (const option of options) {
    const opt = el("option", { value: option.value, text: option.label });
    if (option.value === current) opt.selected = true;
    node.append(opt);
  }
  if (!options.some((option) => option.value === current) && options.length > 0) {
    node.selectedIndex = 0;
  }
}

function refreshLayers(): void {
  if (!mounted) return;
  const all = layers();
  const rasterPool = all.some((layer) => layer.type === "cog" || layer.type === "raster")
    ? all.filter((layer) => layer.type === "cog" || layer.type === "raster")
    : all.filter((layer) => layer.type !== "geojson");
  const vectorPool = all.filter((layer) => layer.type === "geojson");
  const rasterOptions = [
    { value: "", label: "— none —" },
    ...rasterPool.map((layer) => ({ value: layer.id, label: layer.name })),
  ];
  const vectorOptions = [
    { value: "", label: "— none —" },
    ...vectorPool.map((layer) => ({ value: layer.id, label: layer.name })),
  ];
  fillSelect(mounted.targetSelect, rasterOptions, state.targetId);
  fillSelect(mounted.sourceSelect, rasterOptions, state.sourceId);
  fillSelect(mounted.editSelect, vectorOptions, state.editLayerId);
  if (!rasterPool.some((layer) => layer.id === state.targetId)) {
    state.targetId = rasterPool[0]?.id ?? "";
    mounted.targetSelect.value = state.targetId;
  }
  if (state.sourceId && !rasterPool.some((layer) => layer.id === state.sourceId)) {
    state.sourceId = "";
    mounted.sourceSelect.value = "";
  }
  if (state.editLayerId && !vectorPool.some((layer) => layer.id === state.editLayerId)) {
    state.editLayerId = "";
    mounted.editSelect.value = "";
  }
}

function updateInspector(sample: SampleResult | null, source: SampleResult | null): void {
  if (!mounted) return;
  const entries: Array<[string, string]> = [];
  if (!sample) {
    entries.push(["Target", "click the map or sample the view"]);
  } else {
    entries.push(["Target", formatValue(sample.value)], ["Band", String(sample.band)]);
    if (sample.value === null) entries.push(["Note", `nodata = ${formatValue(sample.nodata)}`]);
  }
  if (source) {
    entries.push(["Source", formatValue(source.value)]);
    if (sample?.value !== null && sample?.value !== undefined && source.value !== null) {
      entries.push(["Delta", formatNumber(source.value - sample.value, 3)]);
    }
  }
  mounted.inspector.replaceChildren(kv(entries));
}

async function sampleView(): Promise<void> {
  if (!app || !state.targetId) return;
  const bounds = app.getViewBounds?.();
  if (!bounds) {
    mounted?.parts.setStatus("No map view available on this renderer.", "err");
    return;
  }
  const lng = (bounds[0] + bounds[2]) / 2;
  const lat = (bounds[1] + bounds[3]) / 2;
  mounted?.parts.setStatus("Sampling view centre…", "busy");
  try {
    const sample = await samplePixel(app, state.targetId, lng, lat, state.band);
    const source = state.sourceId
      ? await samplePixel(app, state.sourceId, lng, lat, state.band)
      : null;
    updateInspector(sample, source);
    mounted?.parts.setStatus(
      sample ? `Sample at ${lng.toFixed(4)}, ${lat.toFixed(4)}.` : "No readable raster window.",
      sample ? "ok" : "err",
    );
  } catch (error) {
    updateInspector(null, null);
    mounted?.parts.setStatus(error instanceof Error ? error.message : String(error), "err");
  }
}

async function compareView(): Promise<void> {
  if (!app || !mounted) return;
  if (!state.targetId || !state.sourceId) {
    mounted.parts.setStatus("Choose both a target and a source raster.", "err");
    return;
  }
  mounted.parts.setStatus("Comparing view windows…", "busy");
  let target;
  let source;
  try {
    target = await readViewWindow(app, state.targetId, state.band);
    source = await readViewWindow(app, state.sourceId, state.band);
  } catch (error) {
    mounted.parts.setStatus(error instanceof Error ? error.message : String(error), "err");
    return;
  }
  if (!target || !source) {
    mounted.parts.setStatus("Could not read one of the rasters.", "err");
    return;
  }
  const diff = diffReadings(target, source);
  const percent = diff.compared ? (diff.changed / diff.compared) * 100 : 0;
  mounted.compareBox.replaceChildren(
    kv([
      ["Window", `${diff.target.reading.width}×${diff.target.reading.height}`],
      ["Compared", String(diff.compared)],
      ["Changed", `${diff.changed} (${percent.toFixed(1)}%)`],
      ["Unchanged", String(diff.unchanged)],
      ["No data", String(diff.nodata)],
      ["Target", `${formatValue(diff.target.min)} – ${formatValue(diff.target.max)}`],
      ["Source", `${formatValue(diff.source.min)} – ${formatValue(diff.source.max)}`],
    ]),
  );
  mounted.parts.setStatus("Comparison complete.", "ok");
}

function newEditLayer(): void {
  if (!app || !mounted) return;
  const collection: GeoLibreFeatureCollection = { type: "FeatureCollection", features: [] };
  state.editLayerId = app.addGeoJsonLayer(EDIT_LAYER_NAME, collection);
  refreshLayers();
  mounted.editSelect.value = state.editLayerId;
  mounted.parts.setStatus(`Created “${EDIT_LAYER_NAME}”. Draw polygons there, then add them.`, "ok");
}

function addSelection(): void {
  if (!app || !mounted) return;
  if (!state.editLayerId) {
    mounted.parts.setStatus("Create an edit layer first.", "err");
    return;
  }
  const selected = (app.getSelectedFeatures?.() ?? []).filter((feature) => feature.geometry);
  if (selected.length === 0) {
    mounted.parts.setStatus("No selected features. Select polygons in a vector layer first.", "err");
    return;
  }
  const existing = editFeatures();
  const additions = selected.map((feature, index) => ({
    type: "Feature" as const,
    id: `pc-${Date.now()}-${index}`,
    geometry: feature.geometry,
    properties: {
      ...(feature.properties ?? {}),
      pc_from: feature.properties?.pc_from ?? null,
      pc_to: feature.properties?.pc_to ?? null,
      pc_status: feature.properties?.pc_status ?? "planned",
      pc_note: feature.properties?.pc_note ?? "",
    },
  }));
  if (!writeEditLayer([...existing, ...additions])) {
    mounted.parts.setStatus(
      "Could not write the edit layer. Close it in the GeoEditor and try again.",
      "err",
    );
    return;
  }
  mounted.parts.setStatus(`Added ${additions.length} polygon(s) to the edit layer.`, "ok");
}

function applyBatch(): void {
  if (!app || !mounted) return;
  if (!state.editLayerId) {
    mounted.parts.setStatus("Create an edit layer first.", "err");
    return;
  }
  const features = editFeatures();
  if (features.length === 0) {
    mounted.parts.setStatus("The edit layer is empty.", "err");
    return;
  }
  const selectedLayer = app.getSelectedLayerId?.();
  const selected = selectedLayer === state.editLayerId ? app.getSelectedFeatures?.() ?? [] : [];
  // Selection callbacks hand back their own feature objects, so match by id,
  // then by geometry, rather than by reference.
  const selectedIds = new Set(
    selected.map((feature) => (feature.id === undefined ? null : String(feature.id))).filter((id): id is string => id !== null),
  );
  const selectedGeometry = new Set(
    selected.filter((feature) => feature.id === undefined).map((feature) => JSON.stringify(feature.geometry)),
  );
  const isTarget = (feature: GeoLibreFeature): boolean => {
    if (selected.length === 0) return true;
    if (feature.id !== undefined && selectedIds.has(String(feature.id))) return true;
    return selectedGeometry.has(JSON.stringify(feature.geometry));
  };
  const to = state.toValue.trim() === "" ? null : Number(state.toValue);
  if (to !== null && !Number.isFinite(to)) {
    mounted.parts.setStatus("Replacement value must be a number.", "err");
    return;
  }
  let changed = 0;
  const updated = features.map((feature) => {
    if (!isTarget(feature)) return feature;
    changed += 1;
    return {
      ...feature,
      properties: {
        ...(feature.properties ?? {}),
        pc_to: to,
        pc_status: state.status,
        pc_note: state.note,
      },
    };
  });
  if (!writeEditLayer(updated)) {
    mounted.parts.setStatus(
      "Could not write the edit layer. Close it in the GeoEditor and try again.",
      "err",
    );
    return;
  }
  mounted.parts.setStatus(
    changed === 0 ? "No edit polygons matched the selection." : `Updated ${changed} edit polygon(s).`,
    changed === 0 ? "err" : "ok",
  );
}

function exportRecipe(): void {
  if (!app || !mounted) return;
  const features = editFeatures();
  if (features.length === 0) {
    mounted.parts.setStatus("Nothing to export: the edit layer is empty.", "err");
    return;
  }
  const recipe = {
    format: "pixelcraft-edit-recipe",
    version: 1,
    generator: `${manifest.name} ${manifest.version} for GeoLibre`,
    created: new Date().toISOString(),
    target: { layerId: state.targetId, name: layerName(state.targetId) },
    source: state.sourceId
      ? { layerId: state.sourceId, name: layerName(state.sourceId) }
      : null,
    band: state.band,
    edits: features.map((feature) => ({
      geometry: feature.geometry,
      from: feature.properties?.pc_from ?? null,
      to: feature.properties?.pc_to ?? null,
      status: feature.properties?.pc_status ?? null,
      note: feature.properties?.pc_note ?? null,
    })),
  };
  exportJson(app, safeFilename(`pixelcraft-recipe-${Date.now()}`) + ".json", recipe);
  mounted.parts.setStatus(`Exported ${features.length} edit(s) as a recipe.`, "ok");
}

function setClickSampling(enabled: boolean): void {
  if (!app || !mounted) return;
  state.clickSample = enabled;
  if (enabled) {
    const activeMap = app.getMap?.() ?? null;
    if (!activeMap) {
      state.clickSample = false;
      mounted.parts.setStatus("Click sampling needs the MapLibre renderer; use Sample view instead.", "err");
      return;
    }
    map = activeMap;
    clickHandler = (event: MapClickEvent) => {
      void (async () => {
        if (!app || !state.targetId) return;
        // Let Identify, feature selection, or the GeoEditor own the click.
        if (app.getActiveMapTool?.()) return;
        const { lng, lat } = event.lngLat;
        try {
          const sample = await samplePixel(app, state.targetId, lng, lat, state.band);
          const source = state.sourceId
            ? await samplePixel(app, state.sourceId, lng, lat, state.band)
            : null;
          updateInspector(sample, source);
          mounted?.parts.setStatus(
            sample ? `Sample at ${lng.toFixed(4)}, ${lat.toFixed(4)}.` : "No readable raster window.",
            sample ? "ok" : "err",
          );
        } catch (error) {
          mounted?.parts.setStatus(error instanceof Error ? error.message : String(error), "err");
        }
      })();
    };
    map.on("click", clickHandler);
    mounted.parts.setStatus("Click the map to sample. Click the button again to stop.", "ok");
  } else {
    if (map && clickHandler) map.off("click", clickHandler);
    map = null;
    clickHandler = null;
    mounted.parts.setStatus("Click sampling off.", "ok");
  }
  mounted.clickButton.textContent = state.clickSample ? "Stop click sampling" : "Click to sample";
}

function mount(container: HTMLElement): void {
  const parts = mountPanel(container, {
    title: PANEL_TITLE,
    tagline: "Inspect rasters and plan edits. GeoLibre reads pixels; Apply exports a recipe.",
    badge: "v" + manifest.version,
  });
  const { body } = parts;

  const targetSelect = select([], state.targetId);
  const sourceSelect = select([], state.sourceId);
  const bandInput = numberInput(state.band, "1");
  const editSelect = select([], state.editLayerId);
  const toInput = input(state.toValue, "e.g. 90");
  const statusSelect = select(
    [
      { value: "planned", label: "planned" },
      { value: "edited", label: "edited" },
      { value: "checked", label: "checked" },
      { value: "rejected", label: "rejected" },
    ],
    state.status,
  );
  const noteInput = input(state.note, "optional note");
  const inspector = el("div", {});
  const compareBox = el("div", {});
  const clickButton = button("Click to sample", () => setClickSampling(!state.clickSample));

  targetSelect.addEventListener("change", () => {
    state.targetId = targetSelect.value;
  });
  sourceSelect.addEventListener("change", () => {
    state.sourceId = sourceSelect.value;
  });
  bandInput.addEventListener("change", () => {
    state.band = Math.max(1, Math.round(Number(bandInput.value) || 1));
  });
  editSelect.addEventListener("change", () => {
    state.editLayerId = editSelect.value;
  });
  toInput.addEventListener("input", () => {
    state.toValue = toInput.value;
  });
  statusSelect.addEventListener("change", () => {
    state.status = statusSelect.value;
  });
  noteInput.addEventListener("input", () => {
    state.note = noteInput.value;
  });

  body.append(
    section("Rasters", [
      field("Target raster", targetSelect),
      field("Source raster (optional)", sourceSelect),
      row([field("Band", bandInput), button("Sample view", () => void sampleView())]),
      row([clickButton, button("Refresh layers", () => refreshLayers())]),
      el("div", { class: "craft-divider" }),
      inspector,
    ]),
    section("Edit layer", [
      field("Layer", editSelect, "Polygons carry pc_from, pc_to, pc_status and pc_note."),
      row([button("New edit layer", newEditLayer), button("Add selection", addSelection)]),
    ]),
    section("Batch edit", [
      row([
        field("Replacement", toInput),
        field("Status", statusSelect),
      ]),
      field("Note", noteInput),
      button("Apply to selection", applyBatch, "primary"),
      note("Applies to selected edit polygons, or to the whole layer when nothing is selected."),
    ]),
    section("Compare", [
      button("Compare view", () => void compareView()),
      el("div", { class: "craft-divider" }),
      compareBox,
    ]),
    divider(),
    section("Export", [
      button("Export recipe", exportRecipe, "primary"),
      note(
        "The recipe records geometry, from/to values, status and notes. Apply it in QGIS PixelCraft or a Python writer; GeoLibre does not write COG pixels.",
      ),
    ]),
  );

  mounted = {
    container,
    parts,
    targetSelect,
    sourceSelect,
    bandInput,
    editSelect,
    toInput,
    statusSelect,
    noteInput,
    inspector,
    compareBox,
    clickButton,
  };
  refreshLayers();
  updateInspector(null, null);
  if (state.clickSample) setClickSampling(true);
  parts.setStatus(
    layers().length === 0 ? "Add a raster layer to start." : "Ready.",
    "ok",
  );
}

export const plugin: GeoLibrePlugin = {
  id: manifest.id,
  name: manifest.name,
  version: manifest.version,
  activate(host) {
    app = host;
    disposePanel = host.registerRightPanel?.({
      id: PANEL_ID,
      title: manifest.name,
      icon: ICON_PIXEL,
      defaultWidth: 360,
      render: (container) => {
        mount(container);
        return () => {
          if (mounted?.container === container) mounted = null;
        };
      },
      onClose: () => {
        if (map && clickHandler) map.off("click", clickHandler);
        map = null;
        clickHandler = null;
        state.clickSample = false;
      },
    }) ?? null;
    if (!disposePanel) return false;
    disposeDefaults = subscribeProjectDefaults(applyProjectDefaults);
    host.openRightPanel?.(PANEL_ID);
  },
  deactivate(host) {
    disposeDefaults?.();
    disposeDefaults = null;
    if (map && clickHandler) map.off("click", clickHandler);
    map = null;
    clickHandler = null;
    state.clickSample = false;
    disposePanel?.();
    disposePanel = null;
    host.unregisterRightPanel?.(PANEL_ID);
    mounted = null;
    app = null;
  },
  getProjectState() {
    return { ...state };
  },
  applyProjectState(_host, value) {
    if (!value || typeof value !== "object") return false;
    const next = value as Partial<PixelState>;
    if (typeof next.targetId === "string") state.targetId = next.targetId;
    if (typeof next.sourceId === "string") state.sourceId = next.sourceId;
    if (typeof next.band === "number") state.band = next.band;
    if (typeof next.editLayerId === "string") state.editLayerId = next.editLayerId;
    if (typeof next.toValue === "string") state.toValue = next.toValue;
    if (typeof next.status === "string") state.status = next.status;
    if (typeof next.note === "string") state.note = next.note;
    if (
      mounted &&
      panelStillMounted(mounted.container, manifest.name, app?.getActiveRightPanel?.(), PANEL_ID)
    ) {
      mount(mounted.container);
    }
    return true;
  },
};

export default plugin;
