/**
 * FlickerCraft for GeoLibre, v1.0.0.
 *
 * Cycles a chosen set of layers through visibility, or blinks one layer, using
 * the host's store-backed `setLayerVisibility`. Original visibility is restored
 * when flickering stops or the plugin is deactivated.
 */

import manifest from "./plugin.json";
import type { AppAPI, GeoLibrePlugin, LayerSummary } from "../shared/host-api";
import { ICON_FLICKER } from "../shared/icons";
import { subscribeProjectDefaults, type ProjectDefaultsEvent } from "../shared/bus";
import {
  button,
  checkbox,
  el,
  field,
  formatNumber,
  mountPanel,
  note,
  numberInput,
  panelStillMounted,
  row,
  section,
  select,
  type PanelParts,
} from "../shared/ui";

type Mode = "cycle" | "blink";

interface FlickerState {
  selectedIds: string[];
  intervalMs: number;
  mode: Mode;
}

interface Mounted {
  container: HTMLElement;
  parts: PanelParts;
  list: HTMLElement;
  intervalInput: HTMLInputElement;
  modeSelect: HTMLSelectElement;
  toggleButton: HTMLButtonElement;
  current: HTMLElement;
}

const PANEL_ID = "flickercraft-panel";
const PANEL_TITLE = "FlickerCraft";

const state: FlickerState = {
  selectedIds: [],
  intervalMs: 600,
  mode: "cycle",
};

let app: AppAPI | null = null;
let disposePanel: (() => void) | null = null;
let disposeDefaults: (() => void) | null = null;
let mounted: Mounted | null = null;

function applyProjectDefaults(payload: ProjectDefaultsEvent): void {
  const defaults = payload.defaults.flickercraft;
  if (!defaults) return;
  const available = layers();
  const availableIds = new Set(available.map((layer) => layer.id));
  if (Array.isArray(defaults.layers)) {
    const resolved = defaults.layers
      .map(
        (name) =>
          payload.layerIdsByName[name] ?? available.find((layer) => layer.name === name)?.id,
      )
      .filter((id): id is string => Boolean(id && availableIds.has(id)));
    if (resolved.length > 0) state.selectedIds = resolved;
  }
  if (typeof defaults.intervalMs === "number" && Number.isFinite(defaults.intervalMs)) {
    state.intervalMs = Math.max(50, Math.round(defaults.intervalMs));
  }
  if (defaults.mode === "cycle" || defaults.mode === "blink") {
    state.mode = defaults.mode;
  }
  if (
    mounted &&
    panelStillMounted(mounted.container, PANEL_TITLE, app?.getActiveRightPanel?.(), PANEL_ID)
  ) {
    mount(mounted.container);
  }
}
let timer: ReturnType<typeof setInterval> | null = null;
let running = false;
let index = 0;
let originalVisibility = new Map<string, boolean>();
let keyHandler: ((event: KeyboardEvent) => void) | null = null;

function layers(): LayerSummary[] {
  return (app?.listLayers?.() ?? []).filter(
    (layer) => layer.name !== "MarkerCraft Active" && layer.name !== "MarkerCraft Reviewed",
  );
}

function selectedLayers(): LayerSummary[] {
  const all = layers();
  const selected = state.selectedIds.length
    ? all.filter((layer) => state.selectedIds.includes(layer.id))
    : all;
  return selected;
}

function setVisible(layerId: string, visible: boolean): void {
  try {
    app?.setLayerVisibility?.(layerId, visible);
  } catch {
    // A layer removed while flickering should not break the cycle.
  }
}

function refreshLayers(): void {
  if (!mounted) return;
  const all = layers();
  const available = new Set(all.map((layer) => layer.id));
  state.selectedIds = state.selectedIds.filter((id) => available.has(id));
  if (state.selectedIds.length === 0) state.selectedIds = all.map((layer) => layer.id);

  mounted.list.replaceChildren();
  for (const layer of all) {
    mounted.list.append(
      checkbox(
        layer.name,
        state.selectedIds.includes(layer.id),
        (checked) => {
          if (checked) {
            if (!state.selectedIds.includes(layer.id)) state.selectedIds.push(layer.id);
          } else {
            state.selectedIds = state.selectedIds.filter((id) => id !== layer.id);
          }
        },
        layer.type,
      ),
    );
  }
  if (all.length === 0) {
    mounted.list.append(el("span", { class: "craft-note", text: "No layers in the project." }));
  }
  updateCurrent();
}

function updateCurrent(): void {
  if (!mounted) return;
  const selected = selectedLayers();
  if (!running || selected.length === 0) {
    mounted.current.textContent = running ? "No layers selected." : "Stopped.";
    return;
  }
  const layer = selected[index % selected.length];
  mounted.current.textContent = `${index % selected.length + 1}/${selected.length} · ${layer.name}`;
}

function applyFrame(): void {
  const selected = selectedLayers();
  if (selected.length === 0) return;
  if (state.mode === "blink") {
    const layer = selected[index % selected.length];
    const summary = layers().find((item) => item.id === layer.id);
    setVisible(layer.id, !(summary?.visible ?? true));
    updateCurrent();
    return;
  }
  selected.forEach((layer, position) => {
    setVisible(layer.id, position === index % selected.length);
  });
  updateCurrent();
}

function start(): void {
  if (!mounted) return;
  const selected = selectedLayers();
  if (selected.length === 0) {
    mounted.parts.setStatus("Select at least one layer.", "err");
    return;
  }
  stop(false);
  originalVisibility = new Map(selected.map((layer) => [layer.id, layer.visible]));
  index = 0;
  running = true;
  applyFrame();
  timer = setInterval(() => {
    index += 1;
    applyFrame();
  }, state.intervalMs);
  mounted.toggleButton.textContent = "Stop";
  mounted.toggleButton.classList.add("danger");
  mounted.parts.setStatus(`Flickering ${selected.length} layer(s) every ${state.intervalMs} ms.`, "ok");
}

function stop(announce = true): void {
  if (timer) clearInterval(timer);
  timer = null;
  running = false;
  if (originalVisibility.size > 0) {
    for (const [layerId, visible] of originalVisibility) setVisible(layerId, visible);
    originalVisibility = new Map();
  }
  if (mounted) {
    mounted.toggleButton.textContent = "Start";
    mounted.toggleButton.classList.remove("danger");
    updateCurrent();
    if (announce) mounted.parts.setStatus("Stopped; visibility restored.", "ok");
  }
}

function step(delta: number): void {
  const selected = selectedLayers();
  if (selected.length === 0) return;
  index = (index + delta + selected.length) % selected.length;
  if (!running) {
    // Manual stepping while stopped: show the chosen layer without flickering.
    selected.forEach((layer, position) => setVisible(layer.id, position === index));
  }
  updateCurrent();
}

function solo(): void {
  const selected = new Set(selectedLayers().map((layer) => layer.id));
  for (const layer of layers()) setVisible(layer.id, selected.has(layer.id));
  if (mounted) mounted.parts.setStatus("Only the selected layers are visible.", "ok");
}

function installKeyboard(): void {
  keyHandler = (event: KeyboardEvent) => {
    // Only claim the shortcuts while this panel is the active workspace, so an
    // active-but-closed plugin does not swallow Space and the arrow keys.
    const activePanel = app?.getActiveRightPanel?.();
    if (activePanel !== undefined && activePanel !== PANEL_ID) return;
    const target = event.target as HTMLElement | null;
    const tag = target?.tagName?.toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select" || target?.isContentEditable) {
      return;
    }
    if (event.code === "Space") {
      event.preventDefault();
      if (running) stop();
      else start();
    } else if (event.code === "ArrowRight") {
      event.preventDefault();
      step(1);
    } else if (event.code === "ArrowLeft") {
      event.preventDefault();
      step(-1);
    } else if (event.code === "Escape" && running) {
      stop();
    }
  };
  document.addEventListener("keydown", keyHandler);
}

function mount(container: HTMLElement): void {
  const parts = mountPanel(container, {
    title: PANEL_TITLE,
    tagline: "Toggle layers to make differences between dates and classes pop.",
    badge: "v" + manifest.version,
  });
  const { body } = parts;

  const list = el("div", { class: "craft-list" });
  const intervalInput = numberInput(state.intervalMs, "50");
  const modeSelect = select(
    [
      { value: "cycle", label: "Cycle layers (one at a time)" },
      { value: "blink", label: "Blink the current layer" },
    ],
    state.mode,
  );
  const toggleButton = button("Start", () => (running ? stop() : start()), "primary");
  const current = el("div", { class: "craft-note", text: "Stopped." });

  intervalInput.addEventListener("change", () => {
    state.intervalMs = Math.max(50, Math.round(Number(intervalInput.value) || 600));
    if (running) {
      if (timer) clearInterval(timer);
      timer = setInterval(() => {
        index += 1;
        applyFrame();
      }, state.intervalMs);
    }
  });
  modeSelect.addEventListener("change", () => {
    state.mode = modeSelect.value as Mode;
    if (running) start();
  });

  body.append(
    section("Layers", [
      list,
      row([button("Refresh layers", refreshLayers), button("Solo selected", solo)]),
    ]),
    section("Timing", [
      field("Interval (ms)", intervalInput, `${formatNumber(1000 / Math.max(50, state.intervalMs), 2)} fps`),
      field("Mode", modeSelect),
    ]),
    section("Run", [
      row([
        toggleButton,
        button("◀ Prev", () => step(-1)),
        button("Next ▶", () => step(1)),
      ]),
      current,
      note("Space starts or stops, ← and → step, Esc stops. Visibility is restored when you stop."),
    ]),
  );

  mounted = {
    container,
    parts,
    list,
    intervalInput,
    modeSelect,
    toggleButton,
    current,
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
      icon: ICON_FLICKER,
      defaultWidth: 330,
      render: (container) => {
        mount(container);
        return () => {
          if (mounted?.container === container) mounted = null;
        };
      },
    }) ?? null;
    if (!disposePanel) return false;
    disposeDefaults = subscribeProjectDefaults(applyProjectDefaults);
    installKeyboard();
    host.openRightPanel?.(PANEL_ID);
  },
  deactivate(host) {
    disposeDefaults?.();
    disposeDefaults = null;
    stop(false);
    if (keyHandler) document.removeEventListener("keydown", keyHandler);
    keyHandler = null;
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
    const next = value as Partial<FlickerState>;
    if (Array.isArray(next.selectedIds)) {
      state.selectedIds = next.selectedIds.filter((id): id is string => typeof id === "string");
    }
    if (typeof next.intervalMs === "number") state.intervalMs = Math.max(50, next.intervalMs);
    if (next.mode === "cycle" || next.mode === "blink") state.mode = next.mode;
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
