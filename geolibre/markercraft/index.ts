/**
 * MarkerCraft for GeoLibre, v1.0.0.
 *
 * Turns a GeoJSON layer into a review queue: step through features, apply a
 * value to a chosen attribute, optionally record a note, and write each change
 * back through `updateGeoJsonLayer`. Progress is derived from the attribute.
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
import { ICON_MARKER } from "../shared/icons";
import {
  subscribeGridCreated,
  subscribeProjectDefaults,
  type ProjectDefaultsEvent,
} from "../shared/bus";
import {
  button,
  el,
  field,
  formatBounds,
  input,
  kv,
  mountPanel,
  note,
  panelStillMounted,
  row,
  section,
  select,
  type PanelParts,
} from "../shared/ui";
import { expandBounds, featureBounds, pointInFeature } from "../shared/geo";

interface MarkerState {
  layerId: string;
  field: string;
  value: string;
  note: string;
  noteField: string;
}

interface Runtime {
  features: GeoLibreFeature[];
  cursor: number;
}

interface Mounted {
  container: HTMLElement;
  parts: PanelParts;
  layerSelect: HTMLSelectElement;
  fieldSelect: HTMLSelectElement;
  valueInput: HTMLInputElement;
  noteInput: HTMLInputElement;
  noteFieldInput: HTMLInputElement;
  progress: HTMLElement;
  current: HTMLElement;
  detail: HTMLElement;
}

const PANEL_ID = "markercraft-panel";
const PANEL_TITLE = "MarkerCraft";
const DEFAULT_REVIEW_FIELD = "reviewed";
const ACTIVE_HIGHLIGHT_NAME = "MarkerCraft Active";
const REVIEWED_OVERLAY_NAME = "MarkerCraft Reviewed";
const ZOOM_PADDING_FACTOR = 0.25;

const ACTIVE_STYLE_JSON = JSON.stringify({
  version: 8,
  name: ACTIVE_HIGHLIGHT_NAME,
  layers: [
    {
      id: "markercraft-active-fill",
      type: "fill",
      paint: { "fill-color": "#facc15", "fill-opacity": 0 },
    },
    {
      id: "markercraft-active-line",
      type: "line",
      paint: { "line-color": "#facc15", "line-width": 3.5, "line-opacity": 1 },
    },
  ],
});

const REVIEWED_STYLE_JSON = JSON.stringify({
  version: 8,
  name: REVIEWED_OVERLAY_NAME,
  layers: [
    {
      id: "markercraft-reviewed-fill",
      type: "fill",
      paint: { "fill-color": "#22c55e", "fill-opacity": 0.35 },
    },
    {
      id: "markercraft-reviewed-line",
      type: "line",
      paint: { "line-color": "#16a34a", "line-width": 1.6, "line-opacity": 0.95 },
    },
  ],
});

const state: MarkerState = {
  layerId: "",
  field: "",
  value: "checked",
  note: "",
  noteField: "review_note",
};

const runtime: Runtime = { features: [], cursor: 0 };

let app: AppAPI | null = null;
let disposePanel: (() => void) | null = null;
let disposeDefaults: (() => void) | null = null;
let disposeGrid: (() => void) | null = null;
let mounted: Mounted | null = null;
let settingsOpen = false;
let clickSelectEnabled = true;
let boundMap: MapLike | null = null;
let mapClickHandler: ((event: MapClickEvent) => void) | null = null;
let activeHighlightLayerId = "";
let reviewedOverlayId = "";

function featureLabel(feature: GeoLibreFeature, index: number): string {
  return String(feature.properties?.label ?? feature.id ?? `feature ${index + 1}`);
}

function detachMapClick(): void {
  if (boundMap && mapClickHandler) boundMap.off("click", mapClickHandler);
  boundMap = null;
  mapClickHandler = null;
}

function attachMapClick(): void {
  detachMapClick();
  if (!clickSelectEnabled || !app) return;
  const activeMap = app.getMap?.() ?? null;
  if (!activeMap) return;
  boundMap = activeMap;
  mapClickHandler = (event: MapClickEvent) => {
    if (!clickSelectEnabled || !app || !mounted) return;
    const activePanel = app.getActiveRightPanel?.();
    if (activePanel !== undefined && activePanel !== null && activePanel !== PANEL_ID) return;
    if (app.getActiveMapTool?.()) return;
    if (runtime.features.length === 0) refreshLayers(false);
    const { lng, lat } = event.lngLat;
    const index = runtime.features.findIndex((feature) => pointInFeature(lng, lat, feature));
    if (index < 0) return;
    runtime.cursor = index;
    render();
    zoomToCurrent(false);
    mounted.parts.setStatus(
      `Selected ${featureLabel(runtime.features[index], index)} (${index + 1}/${runtime.features.length}).`,
      "ok",
    );
  };
  boundMap.on("click", mapClickHandler);
}

function applyProjectDefaults(payload: ProjectDefaultsEvent): void {
  const defaults = payload.defaults.markercraft;
  if (!defaults) return;
  if (typeof defaults.field === "string") state.field = defaults.field;
  if (typeof defaults.value === "string") state.value = defaults.value;
  if (typeof defaults.note === "string") state.note = defaults.note;
  if (typeof defaults.noteField === "string") state.noteField = defaults.noteField;
  if (typeof defaults.layer === "string") {
    const vectors = vectorLayers();
    const resolved =
      payload.layerIdsByName[defaults.layer] ??
      vectors.find((layer) => layer.name === defaults.layer)?.id;
    if (resolved && vectors.some((layer) => layer.id === resolved)) {
      state.layerId = resolved;
    }
  }
  if (
    mounted &&
    panelStillMounted(mounted.container, PANEL_TITLE, app?.getActiveRightPanel?.(), PANEL_ID)
  ) {
    mount(mounted.container);
  }
}

function layers(): LayerSummary[] {
  return app?.listLayers?.() ?? [];
}

function isGridPolygonLayer(layer: LayerSummary): boolean {
  return /^GridCraft\b/i.test(layer.name) && !/\blabels\b/i.test(layer.name);
}

function preferredLayerId(candidates: LayerSummary[]): string {
  return candidates.find(isGridPolygonLayer)?.id ?? candidates[0]?.id ?? "";
}

function isInternalOverlay(layer: LayerSummary): boolean {
  return (
    layer.id === activeHighlightLayerId ||
    layer.id === reviewedOverlayId ||
    layer.name === ACTIVE_HIGHLIGHT_NAME ||
    layer.name === REVIEWED_OVERLAY_NAME
  );
}

function vectorLayers(): LayerSummary[] {
  return layers().filter(
    (layer) =>
      !isInternalOverlay(layer) &&
      (layer.type === "geojson" ||
        (!["cog", "raster", "xyz", "wms"].includes(layer.type) &&
          (app?.getLayerFeatures?.(layer.id)?.length ?? 0) > 0)),
  );
}

function removeOverlay(id: string, name: string): void {
  if (!app) return;
  const targets = new Set<string>();
  if (id) targets.add(id);
  for (const layer of layers()) {
    if (layer.name === name) targets.add(layer.id);
  }
  for (const targetId of targets) {
    try {
      app.removeLayer?.(targetId);
    } catch {
      // Ignore already-removed overlays.
    }
  }
}

function upsertOverlay(
  currentId: string,
  name: string,
  features: GeoLibreFeature[],
  styleJson: string,
): string {
  if (!app) return "";
  const existing = layers().find((layer) => layer.id === currentId || layer.name === name);
  const collection: GeoLibreFeatureCollection = { type: "FeatureCollection", features };
  if (existing && app.updateGeoJsonLayer?.(existing.id, collection)) {
    return existing.id;
  }
  const createdId = app.addGeoJsonLayer(name, collection);
  try {
    app.importLayerStyle?.(createdId, styleJson);
  } catch {
    // Styling enhancement should not break attribute editing.
  }
  return createdId;
}

function syncReviewedOverlay(): void {
  if (!app) return;
  const reviewed = state.field ? runtime.features.filter(isReviewed) : [];
  const hasReviewedLayer = layers().some(
    (layer) => layer.id === reviewedOverlayId || layer.name === REVIEWED_OVERLAY_NAME,
  );
  if (reviewed.length === 0 && !hasReviewedLayer) {
    reviewedOverlayId = "";
    return;
  }
  // Keep Reviewed below Active in draw order so the yellow active border stays on top.
  if (!hasReviewedLayer && activeHighlightLayerId) {
    removeOverlay(activeHighlightLayerId, ACTIVE_HIGHLIGHT_NAME);
    activeHighlightLayerId = "";
  }
  reviewedOverlayId = upsertOverlay(reviewedOverlayId, REVIEWED_OVERLAY_NAME, reviewed, REVIEWED_STYLE_JSON);
}

function syncActiveHighlight(feature: GeoLibreFeature | null): void {
  if (!app) return;
  if (!feature || !feature.geometry) {
    if (activeHighlightLayerId) {
      removeOverlay(activeHighlightLayerId, ACTIVE_HIGHLIGHT_NAME);
      activeHighlightLayerId = "";
    }
    return;
  }
  const activeFeature: GeoLibreFeature = {
    type: "Feature",
    id: "markercraft-active",
    geometry: feature.geometry,
    properties: { label: feature.properties?.label ?? "" },
  };
  activeHighlightLayerId = upsertOverlay(
    activeHighlightLayerId,
    ACTIVE_HIGHLIGHT_NAME,
    [activeFeature],
    ACTIVE_STYLE_JSON,
  );
}

function clearOverlays(): void {
  removeOverlay(activeHighlightLayerId, ACTIVE_HIGHLIGHT_NAME);
  removeOverlay(reviewedOverlayId, REVIEWED_OVERLAY_NAME);
  activeHighlightLayerId = "";
  reviewedOverlayId = "";
}

function fillSelect(
  node: HTMLSelectElement,
  options: Array<{ value: string; label: string }>,
  current: string,
): void {
  node.replaceChildren();
  for (const option of options) {
    const opt = document.createElement("option");
    opt.value = option.value;
    opt.textContent = option.label;
    if (option.value === current) opt.selected = true;
    node.append(opt);
  }
  if (!options.some((option) => option.value === current) && options.length > 0) {
    node.selectedIndex = 0;
  }
}

function fieldKeys(features: GeoLibreFeature[]): string[] {
  const keys = new Set<string>([DEFAULT_REVIEW_FIELD]);
  for (const feature of features.slice(0, 100)) {
    for (const key of Object.keys(feature.properties ?? {})) keys.add(key);
  }
  return [...keys].sort((a, b) => a.localeCompare(b));
}

function currentFeature(): GeoLibreFeature | null {
  return runtime.features[runtime.cursor] ?? null;
}

function isReviewed(feature: GeoLibreFeature): boolean {
  const value = feature.properties?.[state.field];
  return value !== undefined && value !== null && value !== "";
}

function reviewedCount(): number {
  return runtime.features.filter(isReviewed).length;
}

function coerce(previous: unknown, raw: string): unknown {
  if (typeof previous === "number" && raw.trim() !== "" && Number.isFinite(Number(raw))) {
    return Number(raw);
  }
  if (typeof previous === "boolean") return raw === "true" || raw === "1";
  return raw;
}

function refreshLayers(announce = false): void {
  if (!mounted) return;
  const candidates = vectorLayers();
  const options = candidates.map((layer) => ({ value: layer.id, label: layer.name }));
  const currentLayer = candidates.find((layer) => layer.id === state.layerId);
  const gridLayer = candidates.find(isGridPolygonLayer);
  if (
    !currentLayer ||
    (gridLayer && !isGridPolygonLayer(currentLayer) && /\blabels\b/i.test(currentLayer.name))
  ) {
    state.layerId = preferredLayerId(candidates);
  }
  fillSelect(mounted.layerSelect, options, state.layerId);
  mounted.layerSelect.value = state.layerId;
  loadLayer();
  if (announce) {
    if (options.length === 0) {
      mounted.parts.setStatus("No vector layers found. Create a grid in GridCraft first.", "err");
    } else {
      const selectedLabel =
        options.find((option) => option.value === state.layerId)?.label ?? state.layerId;
      mounted.parts.setStatus(
        `Found ${options.length} layer(s); loaded ${selectedLabel} (${runtime.features.length} features).`,
        "ok",
      );
    }
  }
}

function refreshFields(): void {
  if (!mounted) return;
  const keys = fieldKeys(runtime.features);
  fillSelect(
    mounted.fieldSelect,
    keys.map((key) => ({ value: key, label: key })),
    state.field,
  );
  if (!keys.includes(state.field)) {
    state.field = keys.includes(DEFAULT_REVIEW_FIELD) ? DEFAULT_REVIEW_FIELD : (keys[0] ?? "");
    mounted.fieldSelect.value = state.field;
  }
}

function loadLayer(): void {
  if (!mounted) return;
  runtime.features = state.layerId ? app?.getLayerFeatures?.(state.layerId) ?? [] : [];
  runtime.cursor = 0;
  refreshFields();
  syncReviewedOverlay();
  render();
}

function render(): void {
  if (!mounted) return;
  const feature = currentFeature();
  const total = runtime.features.length;
  mounted.progress.textContent = total
    ? `${reviewedCount()}/${total} reviewed · feature ${runtime.cursor + 1} of ${total}`
    : "No features loaded.";

  if (!feature) {
    syncActiveHighlight(null);
    mounted.current.textContent = "—";
    mounted.detail.replaceChildren(
      el("p", { class: "craft-note", text: state.layerId ? "The layer has no features." : "Choose a layer." }),
    );
    return;
  }

  syncActiveHighlight(feature);
  mounted.current.textContent = `Active: ${featureLabel(feature, runtime.cursor)}`;
  const props = feature.properties ?? {};
  const entries = Object.entries(props)
    .slice(0, 12)
    .map(([key, value]) => [key, String(value ?? "")] as [string, string]);
  mounted.detail.replaceChildren(kv(entries));
}

function applyAndAdvance(): void {
  if (!app || !mounted) return;
  const feature = currentFeature();
  if (!feature || !state.layerId) {
    mounted.parts.setStatus("Load a layer with features first.", "err");
    return;
  }
  if (!state.field) {
    mounted.parts.setStatus("Choose the attribute to write.", "err");
    return;
  }

  const prevLabel = featureLabel(feature, runtime.cursor);
  const props = { ...(feature.properties ?? {}) };
  props[state.field] = coerce(props[state.field], state.value);
  const noteField = state.noteField.trim();
  if (noteField) props[noteField] = state.note;

  const next = runtime.features.slice();
  next[runtime.cursor] = { ...feature, properties: props };
  const collection: GeoLibreFeatureCollection = { type: "FeatureCollection", features: next };
  if (!app.updateGeoJsonLayer?.(state.layerId, collection)) {
    mounted.parts.setStatus(
      "The host refused the update (the layer may be open in the GeoEditor).",
      "err",
    );
    return;
  }
  runtime.features = next;
  syncReviewedOverlay();
  const hadNext = runtime.cursor + 1 < next.length;
  if (hadNext) runtime.cursor += 1;
  render();
  zoomToCurrent(false);
  if (hadNext) {
    const nextLabel = featureLabel(next[runtime.cursor], runtime.cursor);
    mounted.parts.setStatus(
      `Marked ${prevLabel} (${state.field} = ${state.value}) → ${nextLabel}. ${reviewedCount()}/${next.length} reviewed.`,
      "ok",
    );
  } else {
    mounted.parts.setStatus(
      `Marked ${prevLabel} (${state.field} = ${state.value}). End of layer (${reviewedCount()}/${next.length} reviewed).`,
      "ok",
    );
  }
}

function step(delta: number): void {
  if (!mounted) return;
  const total = runtime.features.length;
  if (total === 0) return;
  runtime.cursor = (runtime.cursor + delta + total) % total;
  render();
  zoomToCurrent(false);
}

function jumpToSelection(): void {
  if (!app || !mounted) return;
  const selected = app.getSelectedFeatures?.() ?? [];
  if (selected.length === 0) {
    mounted.parts.setStatus("Select a feature on the map first.", "err");
    return;
  }
  const target = selected[0];
  const index = runtime.features.findIndex((feature) => {
    if (feature.id !== undefined && target.id !== undefined) return feature.id === target.id;
    return JSON.stringify(feature.geometry) === JSON.stringify(target.geometry);
  });
  if (index < 0) {
    mounted.parts.setStatus("The selected feature is not in this layer.", "err");
    return;
  }
  runtime.cursor = index;
  render();
  zoomToCurrent(false);
}

function zoomToCurrent(announce = true): void {
  if (!app || !mounted) return;
  const feature = currentFeature();
  if (!feature) return;
  const bounds = featureBounds(feature);
  if (!bounds) {
    if (announce) mounted.parts.setStatus("The current feature has no geometry.", "err");
    return;
  }
  const padded = expandBounds(bounds, ZOOM_PADDING_FACTOR);
  app.fitBounds?.(padded);
  if (announce) mounted.parts.setStatus(`Zoomed to ${formatBounds(bounds)}.`, "ok");
}

function mount(container: HTMLElement): void {
  let settingsDrawer!: HTMLElement;
  const settingsBtn = el("button", {
    class: "craft-icon-btn",
    type: "button",
    title: "Settings",
    "aria-label": "Settings",
    "aria-expanded": String(settingsOpen),
    text: "⚙",
    onclick: () => {
      settingsOpen = !settingsOpen;
      settingsDrawer.hidden = !settingsOpen;
      settingsBtn.setAttribute("aria-expanded", String(settingsOpen));
    },
  });

  const parts = mountPanel(container, {
    title: PANEL_TITLE,
    tagline: "Click a grid cell on the map or step through features; open ⚙ for layer & field settings.",
    badge: "v" + manifest.version,
    actions: [settingsBtn],
  });
  const { body } = parts;

  const layerSelect = select([], state.layerId);
  const fieldSelect = select([], state.field);
  const valueInput = input(state.value, "checked");
  const noteInput = input(state.note, "optional note");
  const noteFieldInput = input(state.noteField, "review_note");
  const progress = el("div", { class: "craft-note" });
  const current = el("div", { class: "craft-note" });
  const detail = el("div", {});
  const clickToggleBtn = button(
    clickSelectEnabled ? "Click map to select: ON" : "Click map to select: OFF",
    () => {
      clickSelectEnabled = !clickSelectEnabled;
      clickToggleBtn.textContent = clickSelectEnabled
        ? "Click map to select: ON"
        : "Click map to select: OFF";
      if (clickSelectEnabled) attachMapClick();
      else detachMapClick();
    },
  );

  layerSelect.addEventListener("change", () => {
    state.layerId = layerSelect.value;
    loadLayer();
  });
  fieldSelect.addEventListener("change", () => {
    state.field = fieldSelect.value;
    syncReviewedOverlay();
    render();
  });
  valueInput.addEventListener("input", () => {
    state.value = valueInput.value;
  });
  noteInput.addEventListener("input", () => {
    state.note = noteInput.value;
  });
  noteFieldInput.addEventListener("input", () => {
    state.noteField = noteFieldInput.value;
  });

  settingsDrawer = el(
    "div",
    { class: "craft-settings-drawer", "data-craft-settings": "true" },
    [
      section("Layer", [
        field("Review layer", layerSelect),
        row([button("Refresh layers", () => refreshLayers(true)), button("Use selected", jumpToSelection)]),
      ]),
      section("Mark settings", [
        field("Attribute", fieldSelect),
        field("Value", valueInput),
        field("Note field (optional)", noteFieldInput),
        note("The value goes to the attribute; the note goes to the note field."),
      ]),
    ],
  );
  settingsDrawer.hidden = !settingsOpen;

  body.append(
    settingsDrawer,
    section("Progress", [progress, current, row([clickToggleBtn]), detail]),
    section("Review", [
      field("Note", noteInput),
      row([
        button("◀ Prev", () => step(-1)),
        button("Skip ▶", () => step(1)),
        button("Zoom", () => zoomToCurrent(true)),
      ]),
      button("Mark & next", applyAndAdvance, "primary"),
    ]),
  );

  mounted = {
    container,
    parts,
    layerSelect,
    fieldSelect,
    valueInput,
    noteInput,
    noteFieldInput,
    progress,
    current,
    detail,
  };
  refreshLayers(false);
  if (clickSelectEnabled) attachMapClick();
  parts.setStatus("Ready.", "ok");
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
      icon: ICON_MARKER,
      defaultWidth: 340,
      render: (container) => {
        mount(container);
        return () => {
          detachMapClick();
          if (mounted?.container === container) mounted = null;
        };
      },
      onClose: () => detachMapClick(),
    }) ?? null;
    if (!disposePanel) return false;
    disposeDefaults = subscribeProjectDefaults(applyProjectDefaults);
    disposeGrid = subscribeGridCreated((layerId) => {
      if (!vectorLayers().some((layer) => layer.id === layerId)) return;
      state.layerId = layerId;
      if (
        mounted &&
        panelStillMounted(mounted.container, PANEL_TITLE, app?.getActiveRightPanel?.(), PANEL_ID)
      ) {
        refreshLayers();
      }
    });
    host.openRightPanel?.(PANEL_ID);
  },
  deactivate(host) {
    detachMapClick();
    clearOverlays();
    settingsOpen = false;
    disposeDefaults?.();
    disposeDefaults = null;
    disposeGrid?.();
    disposeGrid = null;
    disposePanel?.();
    disposePanel = null;
    host.unregisterRightPanel?.(PANEL_ID);
    mounted = null;
    app = null;
    runtime.features = [];
    runtime.cursor = 0;
  },
  getProjectState() {
    return { ...state };
  },
  applyProjectState(_host, value) {
    if (!value || typeof value !== "object") return false;
    const next = value as Partial<MarkerState>;
    if (typeof next.layerId === "string") state.layerId = next.layerId;
    if (typeof next.field === "string") state.field = next.field;
    if (typeof next.value === "string") state.value = next.value;
    if (typeof next.note === "string") state.note = next.note;
    if (typeof next.noteField === "string") state.noteField = next.noteField;
    if (
      mounted &&
      panelStillMounted(mounted.container, PANEL_TITLE, app?.getActiveRightPanel?.(), PANEL_ID)
    ) {
      mount(mounted.container);
    }
    return true;
  },
};

export default plugin;
