/**
 * Lightweight cross-plugin event bus for ProjectCraft defaults and GridCraft
 * layer notifications. Uses `window` CustomEvents so independent ESM plugin
 * bundles can coordinate without shared runtime imports.
 */

import type { LngLatBounds } from "./host-api";

export interface GridCraftDefaults {
  source?: string;
  cellValue?: number;
  unit?: "m" | "km" | "deg";
  scale?: number;
  labelStyle?: "alphanumeric" | "numeric" | "rowcol";
  addLabels?: boolean;
}

export interface FlickerCraftDefaults {
  layers?: string[];
  intervalMs?: number;
  mode?: "cycle" | "blink";
}

export interface MarkerCraftDefaults {
  layer?: string;
  field?: string;
  value?: string;
  note?: string;
  noteField?: string;
}

export interface PixelCraftDefaults {
  target?: string;
  source?: string;
  band?: number;
  toValue?: string;
  status?: string;
  note?: string;
}

export interface CraftDefaults {
  gridcraft?: GridCraftDefaults;
  flickercraft?: FlickerCraftDefaults;
  markercraft?: MarkerCraftDefaults;
  pixelcraft?: PixelCraftDefaults;
}

export interface ProjectDefaultsEvent {
  manifestName?: string;
  layerIdsByName: Record<string, string>;
  layerBoundsById?: Record<string, LngLatBounds>;
  defaults: CraftDefaults;
}

const DEFAULTS_EVENT = "craft:project-defaults";
const GRID_CREATED_EVENT = "craft:grid-created";
const DEFAULTS_KEY = "__craftProjectDefaults";
const LAST_GRID_KEY = "__craftLastGridLayerId";

type GlobalWithDefaults = typeof globalThis & {
  [DEFAULTS_KEY]?: ProjectDefaultsEvent;
  [LAST_GRID_KEY]?: string;
};

export function publishProjectDefaults(payload: ProjectDefaultsEvent): void {
  (globalThis as GlobalWithDefaults)[DEFAULTS_KEY] = payload;
  if (typeof window !== "undefined" && typeof window.CustomEvent === "function") {
    window.dispatchEvent(new window.CustomEvent<ProjectDefaultsEvent>(DEFAULTS_EVENT, { detail: payload }));
  }
}

export function clearProjectDefaults(): void {
  delete (globalThis as GlobalWithDefaults)[DEFAULTS_KEY];
  delete (globalThis as GlobalWithDefaults)[LAST_GRID_KEY];
}

export function clearGridCreated(): void {
  delete (globalThis as GlobalWithDefaults)[LAST_GRID_KEY];
}

export function subscribeProjectDefaults(handler: (payload: ProjectDefaultsEvent) => void): () => void {
  const cached = (globalThis as GlobalWithDefaults)[DEFAULTS_KEY];
  if (cached) handler(cached);
  if (typeof window === "undefined") return () => {};
  const listener = (event: Event): void => {
    const custom = event as CustomEvent<ProjectDefaultsEvent>;
    if (custom.detail) handler(custom.detail);
  };
  window.addEventListener(DEFAULTS_EVENT, listener);
  return () => window.removeEventListener(DEFAULTS_EVENT, listener);
}

export function publishGridCreated(layerId: string): void {
  (globalThis as GlobalWithDefaults)[LAST_GRID_KEY] = layerId;
  if (typeof window !== "undefined" && typeof window.CustomEvent === "function") {
    window.dispatchEvent(new window.CustomEvent<string>(GRID_CREATED_EVENT, { detail: layerId }));
  }
}

export function subscribeGridCreated(handler: (layerId: string) => void): () => void {
  const cached = (globalThis as GlobalWithDefaults)[LAST_GRID_KEY];
  if (typeof cached === "string" && cached) handler(cached);
  if (typeof window === "undefined") return () => {};
  const listener = (event: Event): void => {
    const custom = event as CustomEvent<string>;
    if (typeof custom.detail === "string" && custom.detail) handler(custom.detail);
  };
  window.addEventListener(GRID_CREATED_EVENT, listener);
  return () => window.removeEventListener(GRID_CREATED_EVENT, listener);
}
