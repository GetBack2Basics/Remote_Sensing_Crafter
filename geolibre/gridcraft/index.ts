/**
 * GridCraft for GeoLibre, v1.0.0.
 *
 * Generates a rectangular reference grid from a vector layer's extent or the
 * current view, adds it as a GeoJSON layer, and optionally adds a label point
 * layer. Grid size can be given in metres, kilometres, degrees, or derived from
 * a map scale denominator.
 */

import manifest from "./plugin.json";
import type { AppAPI, GeoLibrePlugin, LayerSummary } from "../shared/host-api";
import { ICON_GRID } from "../shared/icons";
import {
  button,
  checkbox,
  field,
  formatNumber,
  kv,
  mountPanel,
  note,
  numberInput,
  row,
  section,
  select,
  type PanelParts,
} from "../shared/ui";
import {
  boundsOf,
  buildGrid,
  degreesToMetres,
  labelPoints,
  metresToDegrees,
  type LabelStyle,
} from "../shared/geo";

type Unit = "m" | "km" | "deg";

interface GridState {
  sourceId: string;
  cellValue: number;
  unit: Unit;
  labelStyle: LabelStyle;
  scale: number;
  addLabels: boolean;
}

interface Mounted {
  container: HTMLElement;
  parts: PanelParts;
  sourceSelect: HTMLSelectElement;
  cellInput: HTMLInputElement;
  unitSelect: HTMLSelectElement;
  scaleInput: HTMLInputElement;
  labelSelect: HTMLSelectElement;
  result: HTMLElement;
}

const PANEL_ID = "gridcraft-panel";
const VIEW_SOURCE = "__view__";

const state: GridState = {
  sourceId: VIEW_SOURCE,
  cellValue: 1,
  unit: "km",
  labelStyle: "alphanumeric",
  scale: 25000,
  addLabels: true,
};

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
}

function refreshSources(): void {
  if (!mounted) return;
  const options = [
    { value: VIEW_SOURCE, label: "Current map view" },
    ...vectorLayers().map((layer) => ({ value: layer.id, label: layer.name })),
  ];
  fillSelect(mounted.sourceSelect, options, state.sourceId);
  if (!options.some((option) => option.value === state.sourceId)) {
    state.sourceId = VIEW_SOURCE;
    mounted.sourceSelect.value = VIEW_SOURCE;
  }
}

function cellSizeDegrees(): number {
  if (state.unit === "deg") return state.cellValue;
  if (state.unit === "km") return metresToDegrees(state.cellValue * 1000);
  return metresToDegrees(state.cellValue);
}

function sourceBounds(): [number, number, number, number] | null {
  if (!app) return null;
  if (state.sourceId === VIEW_SOURCE) return app.getViewBounds?.() ?? null;
  const features = app.getLayerFeatures?.(state.sourceId) ?? [];
  return boundsOf(features);
}

function applyScale(): void {
  if (!mounted) return;
  // 0.2 mm on the map at the chosen scale denominator.
  const metres = state.scale * 0.0002;
  state.unit = "m";
  state.cellValue = Math.max(0.001, Math.round(metres * 1000) / 1000);
  mounted.unitSelect.value = "m";
  mounted.cellInput.value = String(state.cellValue);
  mounted.parts.setStatus(
    `1:${state.scale} → ${formatNumber(metres, 1)} m cells (using ${state.cellValue} m).`,
    "ok",
  );
}

function createGrid(): void {
  if (!app || !mounted) return;
  const bounds = sourceBounds();
  if (!bounds) {
    mounted.parts.setStatus(
      state.sourceId === VIEW_SOURCE
        ? "No map view available on this renderer."
        : "The selected layer has no geometry to bound.",
      "err",
    );
    return;
  }

  const cellSize = cellSizeDegrees();
  const grid = buildGrid({
    bounds,
    cellSize,
    labelStyle: state.labelStyle,
    maxCells: 5000,
  });
  if (!grid) {
    mounted.parts.setStatus(
      `Grid would exceed 5,000 cells. Increase the cell size (currently ${formatNumber(cellSize, 5)}°).`,
      "err",
    );
    return;
  }

  const name = `GridCraft ${grid.cols}×${grid.rows}`;
  const layerId = app.addGeoJsonLayer(name, grid.collection);
  let labelId = "";
  if (state.addLabels) {
    labelId = app.addGeoJsonLayer(`${name} labels`, labelPoints(grid));
  }

  // Dress the cells as unfilled outlines and switch on the label field, so the
  // grid reads as a reference overlay instead of hiding the layers below it.
  let styled = false;
  try {
    const outline = app.importLayerStyle?.(
      layerId,
      JSON.stringify({
        version: 8,
        name: "GridCraft cells",
        layers: [
          {
            id: "gridcraft-cells",
            type: "line",
            paint: { "line-color": "#0f766e", "line-width": 0.8, "line-opacity": 0.8 },
          },
        ],
      }),
    );
    styled = outline ? outline.ok !== false : false;
    if (labelId) {
      app.importLayerStyle?.(
        labelId,
        JSON.stringify({
          version: 8,
          name: "GridCraft labels",
          layers: [
            {
              id: "gridcraft-labels",
              type: "symbol",
              layout: {
                "text-field": ["get", "label"],
                "text-size": 11,
                "text-allow-overlap": false,
              },
            },
          ],
        }),
      );
    }
  } catch {
    // Styling is a nicety; the layers are already usable without it.
  }

  const widthDeg = bounds[2] - bounds[0];
  const heightDeg = bounds[3] - bounds[1];
  mounted.result.replaceChildren(
    kv([
      ["Layer", name],
      ["Cells", String(grid.rows * grid.cols)],
      ["Rows × cols", `${grid.rows} × ${grid.cols}`],
      ["Cell size", `${formatNumber(cellSize, 5)}° / ${formatNumber(degreesToMetres(cellSize), 1)} m`],
      ["Extent", `${formatNumber(widthDeg, 4)}° × ${formatNumber(heightDeg, 4)}°`],
      ["Labels", state.addLabels ? "added as a labelled point layer" : "off"],
      ["Style", styled ? "outline overlay applied" : "default layer style"],
    ]),
  );
  if (labelId) {
    mounted.parts.setStatus(
      "Grid added with labels. Use the Style panel to change the label font or colour.",
      "ok",
    );
  } else {
    mounted.parts.setStatus("Grid added.", "ok");
  }
  app.fitLayer?.(layerId);
}

function mount(container: HTMLElement): void {
  const parts = mountPanel(container, {
    title: "GridCraft",
    tagline: "Build a labelled reference grid from a layer extent or the current view.",
    badge: "v" + manifest.version,
  });
  const { body } = parts;

  const sourceSelect = select([], state.sourceId);
  const cellInput = numberInput(state.cellValue, "any");
  const unitSelect = select(
    [
      { value: "m", label: "metres" },
      { value: "km", label: "kilometres" },
      { value: "deg", label: "degrees" },
    ],
    state.unit,
  );
  const scaleInput = numberInput(state.scale, "1000");
  const labelSelect = select(
    [
      { value: "alphanumeric", label: "A1, B2 …" },
      { value: "numeric", label: "1-1, 2-3 …" },
      { value: "rowcol", label: "R1C1, R2C3 …" },
    ],
    state.labelStyle,
  );
  const result = document.createElement("div");

  sourceSelect.addEventListener("change", () => {
    state.sourceId = sourceSelect.value;
  });
  cellInput.addEventListener("change", () => {
    state.cellValue = Math.max(0.000001, Number(cellInput.value) || 0.000001);
  });
  unitSelect.addEventListener("change", () => {
    state.unit = unitSelect.value as Unit;
  });
  scaleInput.addEventListener("change", () => {
    state.scale = Math.max(1, Number(scaleInput.value) || 1);
  });
  labelSelect.addEventListener("change", () => {
    state.labelStyle = labelSelect.value as LabelStyle;
  });

  body.append(
    section("Source", [
      field("Extent from", sourceSelect),
      row([button("Refresh layers", refreshSources)]),
    ]),
    section("Cell size", [
      row([field("Size", cellInput), field("Unit", unitSelect)]),
      field("Map scale (1:N)", scaleInput),
      row([button("Use scale", applyScale)]),
      note("A 1:25,000 scale gives 5 m cells at 0.2 mm on the map."),
      note("Metric sizes convert at the equator (111.32 km/°); the grid is geographic WGS84, so cells narrow away from it."),
    ]),
    section("Labels", [
      field("Label format", labelSelect),
      checkbox("Add a label point layer", state.addLabels, (checked) => {
        state.addLabels = checked;
      }),
    ]),
    section("Create", [
      button("Create grid", createGrid, "primary"),
      document.createElement("div"),
      result,
    ]),
  );

  mounted = {
    container,
    parts,
    sourceSelect,
    cellInput,
    unitSelect,
    scaleInput,
    labelSelect,
    result,
  };
  refreshSources();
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
      icon: ICON_GRID,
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
  },
  getProjectState() {
    return { ...state };
  },
  applyProjectState(_host, value) {
    if (!value || typeof value !== "object") return false;
    const next = value as Partial<GridState>;
    if (typeof next.sourceId === "string") state.sourceId = next.sourceId;
    if (typeof next.cellValue === "number") state.cellValue = next.cellValue;
    if (next.unit === "m" || next.unit === "km" || next.unit === "deg") state.unit = next.unit;
    if (next.labelStyle) state.labelStyle = next.labelStyle;
    if (typeof next.scale === "number") state.scale = next.scale;
    if (typeof next.addLabels === "boolean") state.addLabels = next.addLabels;
    if (mounted) mount(mounted.container);
    return true;
  },
};

export default plugin;
