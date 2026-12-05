/**
 * The subset of the GeoLibre host contract these plugins use.
 *
 * Kept structural and free of host imports so each plugin bundles into a
 * self-contained ESM file. Signatures mirror GeoLibre's
 * `packages/plugins/src/types.ts`; every capability beyond the layer methods is
 * optional because host variants differ.
 */

export type LngLatBounds = [number, number, number, number];

export interface GeoLibreFeature {
  type: "Feature";
  id?: string | number;
  geometry: { type: string; coordinates: unknown } | null;
  properties: Record<string, unknown> | null;
}

export interface GeoLibreFeatureCollection {
  type: "FeatureCollection";
  features: GeoLibreFeature[];
}

export interface LayerSummary {
  id: string;
  name: string;
  type: string;
  visible: boolean;
  opacity: number;
}

export interface RasterWindowOptions {
  bounds: LngLatBounds;
  width?: number;
  height?: number;
  band?: number;
  signal?: AbortSignal;
}

export interface RasterWindowReading {
  values: number[];
  width: number;
  height: number;
  band: number;
  nodata: number | null;
  overviewLevel: number;
}

export interface MapClickEvent {
  lngLat: { lng: number; lat: number };
  point?: { x: number; y: number };
}

export interface MapLike {
  on(type: "click", handler: (event: MapClickEvent) => void): unknown;
  off(type: "click", handler: (event: MapClickEvent) => void): unknown;
  once?(type: "moveend", handler: () => void): unknown;
  getCanvas?(): HTMLCanvasElement;
}

export interface PanelRegistration {
  id: string;
  title: string;
  icon?: string;
  defaultWidth?: number;
  dock?: string;
  render: (container: HTMLElement) => void | (() => void);
  onOpen?: () => void;
  onClose?: () => void;
  onExplicitClose?: () => void;
}

export interface ToolbarMenuItem {
  type?: "action" | "submenu" | "separator";
  id?: string;
  label?: string;
  items?: ToolbarMenuItem[];
  onSelect?: () => void;
}

export interface ToolbarMenu {
  id: string;
  label: string;
  icon?: string;
  items: ToolbarMenuItem[];
}

export interface CogOptions {
  bands?: string;
  rescaleMin?: number;
  rescaleMax?: number;
  colormap?: string;
  nodata?: number;
  opacity?: number;
  zoomTo?: boolean;
}

export interface TileOptions {
  tileSize?: number;
  attribution?: string;
  minZoom?: number;
  maxZoom?: number;
  opacity?: number;
  bounds?: LngLatBounds;
}

export interface WmsOptions {
  url: string;
  layers: string;
  format?: string;
  transparent?: boolean;
  version?: string;
  crs?: string;
}

export interface AppAPI {
  // Layers
  addGeoJsonLayer(name: string, data: GeoLibreFeatureCollection, sourcePath?: string): string;
  updateGeoJsonLayer?(layerId: string, data: GeoLibreFeatureCollection): boolean;
  removeLayer?(layerId: string): void;
  listLayers?(): LayerSummary[];
  getLayerFeatures?(layerId: string): GeoLibreFeature[];
  setLayerVisibility?(layerId: string, visible: boolean): void;
  getSelectedFeatures?(): GeoLibreFeature[];
  getSelectedLayerId?(): string | null;
  getActiveMapTool?(): "identify" | "feature-selection" | "geo-editor" | null;

  // Rasters
  readRasterWindow?(
    layerId: string,
    options: RasterWindowOptions,
  ): Promise<RasterWindowReading | null>;
  addCogLayer?(name: string, url: string, options?: CogOptions): Promise<string>;
  addTileLayer?(name: string, url: string, options?: TileOptions): string;
  addWmsLayer?(name: string, options: WmsOptions): string;

  // View and map
  getViewBounds?(): LngLatBounds | null;
  fitBounds?(bounds: LngLatBounds): void;
  fitLayer?(layerId: string): boolean;
  getMap?(): MapLike | null;
  getMapRenderer?(): string;

  // Groups and styles
  addLayerGroup?(name?: string, layerIds?: string[]): string;
  moveLayersToGroup?(layerIds: string[], groupId: string | null): void;
  moveLayerGroupToGroup?(id: string, parentId: string | null): void;
  importLayerStyle?(
    layerId: string,
    text: string,
  ): { ok?: boolean; reason?: string } | void;

  // Panels and menus
  registerRightPanel?(panel: PanelRegistration): () => void;
  unregisterRightPanel?(id: string): void;
  openRightPanel?(id: string): boolean;
  getActiveRightPanel?(): string | null;
  registerToolbarMenu?(menu: ToolbarMenu): () => void;

  // Output
  exportTextFile?(
    filename: string,
    content: string,
    options?: { mimeType?: string },
  ): void;
}

export interface GeoLibrePlugin {
  id: string;
  name: string;
  version: string;
  activate(app: AppAPI): boolean | void | Promise<boolean | void>;
  deactivate(app: AppAPI): void;
  getProjectState?(): unknown;
  applyProjectState?(app: AppAPI, state: unknown): boolean | void;
}

export interface PluginManifest {
  id: string;
  name: string;
  version: string;
  entry: string;
  description?: string;
  style?: string;
  engines?: string[];
}
