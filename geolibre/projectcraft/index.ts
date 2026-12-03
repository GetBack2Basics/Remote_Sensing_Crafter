/**
 * ProjectCraft for GeoLibre, v1.0.0.
 *
 * Loads a JSON manifest of layers (GeoJSON, COG, XYZ tiles, WMS) and optionally
 * creates nested layer groups. It is the GeoLibre counterpart of the QGIS
 * ProjectCraft manifest: same idea, host-native layer types.
 */

import manifest from "./plugin.json";
import type {
  AppAPI,
  GeoLibreFeatureCollection,
  GeoLibrePlugin,
} from "../shared/host-api";
import { ICON_PROJECT } from "../shared/icons";
import {
  button,
  el,
  field,
  kv,
  mountPanel,
  note,
  section,
  textarea,
  type PanelParts,
} from "../shared/ui";

interface ManifestLayer {
  name: string;
  type: "geojson" | "cog" | "xyz" | "wms";
  url: string;
  group?: string;
  layers?: string;
  format?: string;
  transparent?: boolean;
}

interface Manifest {
  name?: string;
  layers: ManifestLayer[];
}

interface ProjectState {
  manifest: string;
}

interface Mounted {
  container: HTMLElement;
  parts: PanelParts;
  editor: HTMLTextAreaElement;
  summary: HTMLElement;
  log: HTMLElement;
}

const PANEL_ID = "projectcraft-panel";

const SAMPLE: Manifest = {
  name: "Craft sample",
  layers: [
    {
      name: "World countries",
      type: "geojson",
      url: "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson",
      group: "Craft sample/Vector",
    },
    {
      name: "Populated places",
      type: "geojson",
      url: "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_populated_places_simple.geojson",
      group: "Craft sample/Vector",
    },
    {
      name: "Reno–Tahoe DEM",
      type: "cog",
      url: "https://data.source.coop/opengeos/data/workshops/ngis-2026/reno_tahoe_dem.tif",
      group: "Craft sample/Raster",
    },
  ],
};

const state: ProjectState = {
  manifest: JSON.stringify(SAMPLE, null, 2),
};

let app: AppAPI | null = null;
let disposePanel: (() => void) | null = null;
let mounted: Mounted | null = null;
let lastLayerIds: string[] = [];

function parseManifest(text: string): Manifest | null {
  try {
    const parsed = JSON.parse(text) as Manifest;
    if (!parsed || !Array.isArray(parsed.layers)) return null;
    for (const layer of parsed.layers) {
      if (!layer || typeof layer.name !== "string" || typeof layer.type !== "string") return null;
      if (!["geojson", "cog", "xyz", "wms"].includes(layer.type)) return null;
      if (typeof layer.url !== "string" || layer.url.length === 0) return null;
      if (layer.group !== undefined && typeof layer.group !== "string") return null;
      if (layer.format !== undefined && typeof layer.format !== "string") return null;
      if (layer.transparent !== undefined && typeof layer.transparent !== "boolean") return null;
      if (layer.type === "wms" && (typeof layer.layers !== "string" || layer.layers.length === 0)) {
        return null;
      }
    }
    return parsed;
  } catch {
    return null;
  }
}

function log(message: string): void {
  if (!mounted) return;
  const line = el("div", { class: "craft-note", text: message });
  mounted.log.append(line);
  mounted.log.scrollTop = mounted.log.scrollHeight;
}

function clearLog(): void {
  if (mounted) mounted.log.replaceChildren();
}

function validate(): void {
  if (!mounted) return;
  const parsed = parseManifest(state.manifest);
  if (!parsed) {
    mounted.summary.replaceChildren();
    mounted.parts.setStatus("Manifest is not valid JSON or a layer is missing name/type/url.", "err");
    return;
  }
  const counts = parsed.layers.reduce<Record<string, number>>((acc, layer) => {
    acc[layer.type] = (acc[layer.type] ?? 0) + 1;
    return acc;
  }, {});
  mounted.summary.replaceChildren(
    kv([
      ["Manifest", parsed.name ?? "unnamed"],
      ["Layers", String(parsed.layers.length)],
      ...Object.entries(counts).map(([type, count]) => [type, String(count)] as [string, string]),
    ]),
  );
  mounted.parts.setStatus("Manifest is valid.", "ok");
}

async function loadGeoJson(layer: ManifestLayer): Promise<string> {
  if (!app) throw new Error("No host");
  const response = await fetch(layer.url);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const data = (await response.json()) as GeoLibreFeatureCollection;
  if (!data || data.type !== "FeatureCollection" || !Array.isArray(data.features)) {
    throw new Error("not a FeatureCollection");
  }
  return app.addGeoJsonLayer(layer.name, data, layer.url);
}

async function addOne(layer: ManifestLayer): Promise<string> {
  if (!app) throw new Error("No host");
  if (layer.type === "geojson") return loadGeoJson(layer);
  if (layer.type === "cog") {
    if (!app.addCogLayer) throw new Error("host has no COG support");
    return app.addCogLayer(layer.name, layer.url);
  }
  if (layer.type === "xyz") {
    if (!app.addTileLayer) throw new Error("host has no tile support");
    return app.addTileLayer(layer.name, layer.url);
  }
  if (!app.addWmsLayer) throw new Error("host has no WMS support");
  return app.addWmsLayer(layer.name, {
    url: layer.url,
    layers: layer.layers ?? "",
    format: layer.format ?? "image/png",
    transparent: layer.transparent ?? true,
  });
}

async function addLayers(): Promise<void> {
  if (!app || !mounted) return;
  const parsed = parseManifest(state.manifest);
  if (!parsed) {
    mounted.parts.setStatus("Fix the manifest before loading.", "err");
    return;
  }
  clearLog();
  mounted.parts.setStatus(`Loading ${parsed.layers.length} layer(s)…`, "busy");

  const added: Array<{ layer: ManifestLayer; id: string }> = [];
  for (const layer of parsed.layers) {
    try {
      const id = await addOne(layer);
      added.push({ layer, id });
      log(`added ${layer.type}: ${layer.name}`);
    } catch (error) {
      log(`skipped ${layer.name}: ${error instanceof Error ? error.message : String(error)}`);
    }
  }

  lastLayerIds = added.map((entry) => entry.id);
  if (added.length === 0) {
    mounted.parts.setStatus("No layers were added.", "err");
    return;
  }

  const groups = new Map<string, string[]>();
  for (const entry of added) {
    if (!entry.layer.group) continue;
    const ids = groups.get(entry.layer.group) ?? [];
    ids.push(entry.id);
    groups.set(entry.layer.group, ids);
  }
  if (app.addLayerGroup) {
    const cache = new Map<string, string>();
    for (const [path, ids] of groups) {
      try {
        createGroup(path, ids, cache);
        log(`grouped ${ids.length} layer(s) under ${path}`);
      } catch (error) {
        log(`group ${path} failed: ${error instanceof Error ? error.message : String(error)}`);
      }
    }
  }

  const first = added[0].id;
  app.fitLayer?.(first);
  mounted.parts.setStatus(
    `Added ${added.length}/${parsed.layers.length} layer(s).`,
    added.length === parsed.layers.length ? "ok" : "err",
  );
}

function createGroup(path: string, layerIds: string[], cache: Map<string, string>): void {
  if (!app?.addLayerGroup) return;
  const parts = path.split("/").map((part) => part.trim()).filter(Boolean);
  let parentId: string | null = null;
  let prefix = "";
  for (let index = 0; index < parts.length; index += 1) {
    const part = parts[index];
    prefix = prefix ? `${prefix}/${part}` : part;
    const isLeaf = index === parts.length - 1;
    let groupId = cache.get(prefix);
    if (!groupId) {
      groupId = app.addLayerGroup(part, isLeaf ? layerIds : undefined);
      if (parentId) app.moveLayerGroupToGroup?.(groupId, parentId);
      cache.set(prefix, groupId);
    } else if (isLeaf) {
      app.moveLayersToGroup?.(layerIds, groupId);
    }
    parentId = groupId;
  }
}

function loadSample(): void {
  state.manifest = JSON.stringify(SAMPLE, null, 2);
  if (mounted) mounted.editor.value = state.manifest;
  validate();
}

function fitLayers(): void {
  if (!mounted) return;
  if (lastLayerIds.length === 0) {
    mounted.parts.setStatus("Load layers first.", "err");
    return;
  }
  app?.fitLayer?.(lastLayerIds[0]);
  mounted.parts.setStatus("Framed the first added layer.", "ok");
}

function mount(container: HTMLElement): void {
  const parts = mountPanel(container, {
    title: "ProjectCraft",
    tagline: "Load a standard layer set with groups from a JSON manifest.",
    badge: "v" + manifest.version,
  });
  const { body } = parts;

  const editor = textarea(state.manifest, 12);
  const summary = el("div", {});
  const logBox = el("div", {
    class: "craft-list",
    style: "max-height:150px;font-size:11.5px;",
  });

  editor.addEventListener("input", () => {
    state.manifest = editor.value;
  });

  body.append(
    section("Manifest", [
      field("Layer manifest (JSON)", editor),
      note("Types: geojson, cog, xyz, wms. A group path like “A/B” creates nested groups."),
    ]),
    section("Load", [
      el("div", { class: "craft-row wrap" }, [
        button("Validate", validate),
        button("Add layers", () => void addLayers(), "primary"),
        button("Fit layers", fitLayers),
      ]),
      el("div", { class: "craft-row wrap", style: "margin-top:8px" }, [
        button("Load sample", loadSample),
      ]),
      summary,
    ]),
    section("Log", [logBox]),
  );

  mounted = { container, parts, editor, summary, log: logBox };
  validate();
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
      icon: ICON_PROJECT,
      defaultWidth: 380,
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
    lastLayerIds = [];
  },
  getProjectState() {
    return { ...state };
  },
  applyProjectState(_host, value) {
    if (!value || typeof value !== "object") return false;
    const next = value as Partial<ProjectState>;
    if (typeof next.manifest === "string") state.manifest = next.manifest;
    if (mounted) mount(mounted.container);
    return true;
  },
};

export default plugin;
