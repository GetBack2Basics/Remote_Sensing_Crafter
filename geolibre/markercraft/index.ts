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
} from "../shared/host-api";
import { ICON_MARKER } from "../shared/icons";
import {
  button,
  el,
  field,
  formatBounds,
  input,
  kv,
  mountPanel,
  note,
  row,
  section,
  select,
  type PanelParts,
} from "../shared/ui";
import { featureBounds } from "../shared/geo";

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
let mounted: Mounted | null = null;

function layers(): LayerSummary[] {
  return app?.listLayers?.() ?? [];
}

function vectorLayers(): LayerSummary[] {
  return layers().filter((layer) => layer.type === "geojson");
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
  const keys = new Set<string>();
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

function refreshLayers(): void {
  if (!mounted) return;
  const options = vectorLayers().map((layer) => ({ value: layer.id, label: layer.name }));
  fillSelect(mounted.layerSelect, options, state.layerId);
  if (!options.some((option) => option.value === state.layerId)) {
    state.layerId = options[0]?.value ?? "";
    mounted.layerSelect.value = state.layerId;
  }
  loadLayer();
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
    state.field = keys[0] ?? "";
    mounted.fieldSelect.value = state.field;
  }
}

function loadLayer(): void {
  if (!mounted) return;
  runtime.features = state.layerId ? app?.getLayerFeatures?.(state.layerId) ?? [] : [];
  runtime.cursor = 0;
  refreshFields();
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
    mounted.current.textContent = "—";
    mounted.detail.replaceChildren(
      el("p", { class: "craft-note", text: state.layerId ? "The layer has no features." : "Choose a layer." }),
    );
    return;
  }

  mounted.current.textContent = String(feature.id ?? `feature ${runtime.cursor + 1}`);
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
  runtime.cursor = Math.min(runtime.cursor + 1, next.length - 1);
  render();
  mounted.parts.setStatus(
    `Wrote ${state.field} = ${state.value}. ${reviewedCount()}/${next.length} reviewed.`,
    "ok",
  );
}

function step(delta: number): void {
  if (!mounted) return;
  const total = runtime.features.length;
  if (total === 0) return;
  runtime.cursor = (runtime.cursor + delta + total) % total;
  render();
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
  zoomToCurrent();
}

function zoomToCurrent(): void {
  if (!app || !mounted) return;
  const feature = currentFeature();
  if (!feature) return;
  const bounds = featureBounds(feature);
  if (!bounds) {
    mounted.parts.setStatus("The current feature has no geometry.", "err");
    return;
  }
  app.fitBounds?.(bounds);
  mounted.parts.setStatus(`Zoomed to ${formatBounds(bounds)}.`, "ok");
}

function mount(container: HTMLElement): void {
  const parts = mountPanel(container, {
    title: "MarkerCraft",
    tagline: "Review features one at a time; each mark is written back to the layer.",
    badge: "v" + manifest.version,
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

  layerSelect.addEventListener("change", () => {
    state.layerId = layerSelect.value;
    loadLayer();
  });
  fieldSelect.addEventListener("change", () => {
    state.field = fieldSelect.value;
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

  body.append(
    section("Layer", [
      field("Review layer", layerSelect),
      row([button("Refresh layers", refreshLayers), button("Use selected", jumpToSelection)]),
    ]),
    section("Mark", [
      field("Attribute", fieldSelect),
      field("Value", valueInput),
      field("Note", noteInput),
      field("Note field (optional)", noteFieldInput),
      note("The value goes to the attribute; the note goes to the note field."),
    ]),
    section("Navigate", [
      row([
        button("◀ Prev", () => step(-1)),
        button("Skip ▶", () => step(1)),
        button("Zoom", zoomToCurrent),
      ]),
      button("Mark & next", applyAndAdvance, "primary"),
    ]),
    section("Progress", [progress, current, detail]),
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
  refreshLayers();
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
      render: (container) => mount(container),
    }) ?? null;
    if (!disposePanel) return false;
    host.openRightPanel?.(PANEL_ID);
  },
  deactivate(host) {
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
    if (mounted) mount(mounted.container);
    return true;
  },
};

export default plugin;
