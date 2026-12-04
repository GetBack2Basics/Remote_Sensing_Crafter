# Craft for GeoLibre - Plugin Suite Plan

**Status:** Implemented as the five-plugin **Craft** suite for GeoLibre, v1.0.0. The QGIS plugins remain the reference implementation. Build, test, and install instructions live in [`geolibre/README.md`](../geolibre/README.md).
**Working copy:** `C:\Projects\Remote_Sensing_Crafter` (fork/clone of `GetBack2Basics/PixelCraft`)
**Target:** GeoLibre Web, GeoLibre Desktop, and the GeoLibre Python/Jupyter embed
**Related:** [Craft suite README](../README.md) · [PixelCraft plugin README](../qgis/PixelCraft/README.md) · [GeoLibre Plugin API](https://github.com/opengeos/GeoLibre/blob/main/docs/plugin-api.md)

---

## 1. Executive summary

PixelCraft is currently a QGIS plugin that edits **band 1 of a local raster** through a **vector edit layer**. GeoLibre is a browser/desktop GIS with a TypeScript plugin API, a store-driven layer model, and client-side COG reading. The goal is to ship PixelCraft's workflow as a **GeoLibre plugin suite** without pretending the two platforms have the same capabilities.

The single most important constraint:

> **GeoLibre's plugin API can read raster windows and add/replace layers, but it has no method that writes edited pixels back into a COG or GeoTIFF.**

That means the port must be split into two layers:

1. **Client-side planning, inspection, and review** — fully implementable today with `readRasterWindow`, `addGeoJsonLayer`, selection APIs, deck.gl, and GeoLibre's UI surfaces.
2. **Authoritative raster writes** — remain in QGIS for now, with an optional local sidecar or an experimental in-browser GeoTIFF writer as follow-on work.

**Recommendation:** ship the GeoLibre port as **five external plugins** that mirror the QGIS suite - `pixelcraft`, `gridcraft`, `flickercraft`, `markercraft`, and `projectcraft` - each with its own right-sidebar panel. PixelCraft stays read-only/planning and exports a versioned edit recipe; the other four use host-native layers, groups, visibility, and feature updates. Do not market PixelCraft as "edits your COG in place" until a write path actually exists.

---

## 2. What exists today (QGIS plugin)

| Capability | QGIS implementation | Reusable logic |
| --- | --- | --- |
| Pixel Inspector | `QgsMapToolEmitPoint` samples target/source via `dataProvider().identify()` | Sampling semantics, target/source pairing |
| Batch Edit | Dialog writes `orig_vals`, `new_val`, `note`, `status` to selected features | Form model, value parsing, status vocabulary |
| Apply Codes | GDAL window read + polygon raster mask + `np.isin` replacement | Window/mask algorithm, edit summary |
| Restore | Same window/mask, copies values from a source raster | Diff/restore condition |
| Difference Calc | GDAL chunk read, `Polygonize`, categorized style | Difference semantics, increase/decrease styling |
| Layer Watcher | `QFileSystemWatcher` + `dataProvider().reload()` | Desktop-only idea; no web equivalent |
| Add Selections | Placeholder | Selection-copy intent |
| Trace Pixel | Placeholder | Flood-fill intent |

Useful details to preserve:

- `parse_value_string("41, 42, 50-55")` → `[41, 42, 50, 51, 52, 53, 54, 55]`.
- Edits apply **only inside selected polygons**.
- `orig_vals` is a string so one polygon can match several classes.
- `new_val` is an integer class/code.
- Audit fields (`editor`, `edit_date`, `edit_sum`) are optional and name-based.
- Backups are timestamped and pruned to `backup_count`.
- The current implementation is single-band and local-file only.

---

## 3. GeoLibre constraints and opportunities

### 3.1 What the plugin API gives us

| Need | GeoLibre API | Notes |
| --- | --- | --- |
| Sample raster values over an area | `app.readRasterWindow(layerId, { bounds, width, height, band, signal })` | WGS84 bounds; returns a sampled grid plus `nodata` and `overviewLevel`. Default 32×32. |
| Exact pixel reads / band metadata | Host `maplibre-gl-raster` module (`loadGeoTIFF`, `readPixelValues`) where exposed | Used by GeoLibre's own Identify and spectral profile plugins. Range requests, CORS-dependent. |
| Add vector results | `app.addGeoJsonLayer(name, FeatureCollection)` | Returns layer id; appears in Layers panel and persists with the project. |
| Replace vector results | `app.updateGeoJsonLayer(layerId, FeatureCollection)` | Keeps id, style, order, group. Refuses while a GeoEditor session is open. |
| Remove results | `app.removeLayer(layerId)` | Cleans selection/legend references. |
| Read selection | `app.getSelectedFeatures()`, `app.getSelectedLayerId()`, `app.onSelectionChange(cb)` | Read-only; do not mutate host features. |
| Read a layer's features | `app.getLayerFeatures(layerId)` | Read-only. |
| Add a COG layer | `app.addCogLayer(name, url, options)` | Useful for a generated/derived raster, not for in-place edits. |
| Add tile/WMS layers | `app.addTileLayer`, `app.addWmsLayer`, `app.addWmtsLayer` | Not needed for MVP. |
| Draw UI | `registerRightPanel`, `registerFloatingPanel`, `registerToolbarMenu`, `registerMenuContribution` | Plain DOM render callbacks; no React required. |
| Save state | `getProjectState` / `applyProjectState` | External plugin state is stripped from shared projects unless the registry declares `publishableSettings`. |
| Export files | `app.exportTextFile`, `app.exportGeoParquetFile` | Good for recipes and derived vectors. |
| CRS helpers | `app.getProj4()`, `app.getMapCrs()` | Host's proj4; register only plugin-prefixed definitions. |
| Deck.gl | `app.getDeckGL()` | Never bundle deck.gl/luma.gl. |
| Assistant | `app.registerAssistantToolSpec` | Expose "plan an edit" / "trace a region" later. |

### 3.2 What the API does **not** give us

- No `writeRasterPixels`, `applyRasterEdit`, or COG update method.
- No generic host-layer attribute editor. GeoEditor sessions edit **geometry**, not arbitrary attributes.
- No cross-origin write access to a remote COG.
- No web file-system watcher or "reload this raster from disk" method.
- No guarantee that `readRasterWindow` supports every renderer/engine; verify per target version.

### 3.3 Consequences

- **Batch Edit** must write to a **plugin-owned GeoJSON edit layer**, not to the user's original vector layer.
- **Apply Codes / Restore** must either:
  - export a recipe for QGIS/sidecar execution, or
  - produce a **new** raster file (download/sidecar), or
  - render a visual preview only.
- **Layer Watcher** is out of scope for web; treat it as a desktop-only research item.
- **Difference Calc** can be client-side if we accept sampled grids or tiled reads; full-resolution polygonization is expensive.

---

## 4. Capability matrix

| QGIS tool | GeoLibre v1 | Approach | Confidence |
| --- | --- | --- | --- |
| Pixel Inspector | **Ship** | Floating panel + map move/click + `readRasterWindow` (or host pixel reader) for target/source. | High |
| Batch Edit | **Ship as Edit Planner** | Selection → plugin-owned GeoJSON edit features with `orig_vals`, `new_val`, `note`, `status`; form edits the plugin layer. | High |
| Apply Codes | **Recipe export in v1; write bridge later** | Export JSON recipe + optional Python script. Optional sidecar / browser GeoTIFF writer in later phases. | Medium |
| Restore | **Recipe/export in v1** | Same write constraint; include restore instructions in the recipe. | Medium |
| Difference Calc | **Ship as Difference View** | Read both rasters over the viewport/selection; render a diff overlay and stats; export changed-cell polygons at a chosen resolution. | Medium |
| Trace Pixel | **Ship (windowed)** | Flood-fill a local window around the click, trace boundary, simplify, add polygon. Warn when the region touches the window edge. | Medium |
| Add Selections | **Ship** | Copy `getSelectedFeatures()` into the plugin edit layer or a new GeoJSON layer. | High |
| Layer Watcher | **Defer** | No web equivalent. Research Tauri/desktop polling later; do not promise it. | Low |

---

## 5. Product shape

### 5.1 Five plugins, one suite

Ship one plugin per Craft tool, so each has its own panel, manifest, version, and
activation state:

| GeoLibre plugin | id | v1 surface |
| --- | --- | --- |
| **PixelCraft** | `pixelcraft` | Right panel: target/source raster inspector, edit layer, batch edit, view comparison, recipe export. |
| **GridCraft** | `gridcraft` | Right panel: grid from the view or a vector extent; cells in m, km, degrees, or from a map scale; labelled cells. |
| **FlickerCraft** | `flickercraft` | Right panel: layer checklist, cycle/blink timer, keyboard stepping, visibility restore. |
| **MarkerCraft** | `markercraft` | Right panel: feature review queue, attribute + note write-back, progress. |
| **ProjectCraft** | `projectcraft` | Right panel: JSON manifest of GeoJSON/COG/XYZ/WMS layers and nested groups. |

Shared code lives in `geolibre/shared/` (host types, DOM helpers, geometry,
raster sampling, export). Each bundle is self-contained and built with esbuild;
none bundles a host library.

If a raster write bridge is later shipped as a companion (for example
`pixelcraft-raster-io`), it can be a sixth plugin. Keep the default install
read-only and safe.

### 5.2 UI surfaces

| Surface | Use |
| --- | --- |
| **Right panel** (`<id>-panel`) | Every plugin's primary UI, registered with `registerRightPanel` and opened with `openRightPanel`. |
| **Project state** | `getProjectState` / `applyProjectState` persist each panel's selections and options. |
| **Export** | PixelCraft writes recipes with `exportTextFile`; the other plugins create normal layers. |
| **Future** | Toolbar menus, a floating inspector, and assistant tools. |

### 5.3 Naming

- Plugin ids: `pixelcraft`, `gridcraft`, `flickercraft`, `markercraft`, `projectcraft`
- Display names: `PixelCraft`, `GridCraft`, `FlickerCraft`, `MarkerCraft`, `ProjectCraft`
- All suite versions: **1.0.0**
- PixelCraft edit layer: `PixelCraft Edits`
- PixelCraft recipe fields: `pc_from`, `pc_to`, `pc_status`, `pc_note`
- Recipe format: `pixelcraft-edit-recipe` v1

---

## 6. Repository layout

The GeoLibre suite and the QGIS suite live in sibling folders inside
`Remote_Sensing_Crafter`:

```text
Remote_Sensing_Crafter/
├── README.md
├── LICENSE
├── qgis/                       # QGIS plugin suite
│   ├── scripts/
│   │   └── package_plugins.py  # builds installable QGIS ZIPs
│   ├── PixelCraft/             # QGIS plugin
│   ├── GridCraft/              # QGIS plugin
│   ├── FlickerCraft/           # QGIS plugin
│   ├── MarkerCraft/            # QGIS plugin
│   └── ProjectCraft/           # QGIS plugin
└── geolibre/                   # GeoLibre suite, all v1.0.0
    ├── docs/
    │   └── GEOLIBRE_PLUGIN_SUITE_PLAN.md
    ├── package.json
    ├── tsconfig.json
    ├── README.md
    ├── scripts/
    │   ├── build.mjs           # esbuild bundle per plugin
    │   ├── package.mjs         # reproducible zips
    │   ├── install-desktop.mjs # copy zips into app data
    │   ├── launch-desktop.mjs  # open the test project
    │   ├── smoke-test.mjs      # manifest + zip checks
    │   ├── load-test.mjs       # activate bundles in jsdom
    │   ├── host-loader-test.mjs # optional GeoLibre loader check
    │   └── zip.mjs             # minimal zip writer/reader
    ├── shared/                 # host types, DOM, geometry, raster, export
    ├── pixelcraft/
    ├── gridcraft/
    ├── flickercraft/
    ├── markercraft/
    ├── projectcraft/
    ├── examples/
    │   └── craft-test.geolibre
    ├── test/
    └── dist/                   # generated, git-ignored
```

Each plugin folder holds `plugin.json` and `index.ts`; the build writes
`dist/<id>/plugin.json` plus the self-contained `dist/<id>/dist/index.js`.

---

## 7. Data model

### 7.1 Edit recipe

The recipe is the portable contract between GeoLibre planning and any writer (QGIS, sidecar, or browser). PixelCraft v1.0.0 exports this exact shape:

```ts
export type PixelCraftStatus = "planned" | "edited" | "checked" | "rejected";

export interface PixelCraftRecipe {
  format: "pixelcraft-edit-recipe";
  version: 1;
  generator: string;                 // e.g. "PixelCraft 1.0.0 for GeoLibre"
  created: string;                   // ISO 8601
  target: { layerId: string; name: string } | null;
  source: { layerId: string; name: string } | null;
  band: number;                      // v1: user-selected band, default 1
  edits: Array<{
    geometry: GeoJSON.Geometry | null; // polygon in WGS84
    from: number | null;             // value to replace, null when range-based
    to: number | null;               // replacement value
    status: PixelCraftStatus | null;
    note: string | null;
  }>;
}
```

The QGIS PixelCraft plugin uses a richer internal model (`orig_vals` ranges, backups, audit fields). The GeoLibre recipe is the smaller cross-platform contract; a writer maps `from`/`to` onto its own range logic.

### 7.2 GeoJSON edit layer properties

Each feature in **PixelCraft Edits** carries the recipe fields as `pc_`-prefixed properties, plus a copy of the source feature's properties:

| Property | Type | Notes |
| --- | --- | --- |
| `pc_from` | number/null | Value to replace. |
| `pc_to` | number/null | Replacement value chosen in Batch edit. |
| `pc_status` | string | `planned`, `edited`, `checked`, or `rejected`. |
| `pc_note` | string | Optional free text. |

The layer is the visible, editable representation; the recipe is the export. The plugin owns the layer, so it never mutates the user's original vector layer.

### 7.3 Project state

```ts
export interface PixelCraftState {
  targetId: string;
  sourceId: string;
  band: number;                      // default 1
  editLayerId: string;
  toValue: string;                   // replacement input
  status: PixelCraftStatus;
  note: string;
  clickSample: boolean;              // MapLibre click sampling on/off
}
```

Persist with `getProjectState` / `applyProjectState`. Treat the state as non-secret. External plugin state is removed from shared projects unless the registry declares `publishableSettings`; the edit layer itself is ordinary project data and travels with the project.

---

## 8. Tool designs

> **v1.0.0 note:** the sections below are the original designs. The shipped PixelCraft
> panel implements the inspector (view-centre sample plus optional click sampling),
> the Edit Planner, a sampled Difference View, and Selections. The floating panel,
> Trace Pixel, and the write bridge remain deferred. Shipped edit properties use
> `pc_from`, `pc_to`, `pc_status`, and `pc_note` (see section 7).

### 8.1 Pixel Inspector

**Goal:** show target and source raster values under the cursor, like the QGIS dock readout.

**Implementation:**

1. Register a floating panel with a two-value readout (`target / source`), a band label, and a status line.
2. On panel open, subscribe to the map's `mousemove` (and `click` for touch) via `app.getMap()`.
3. Debounce to ~50–100 ms.
4. For each event:
   - Convert `lngLat` to a tiny WGS84 bounds window (for example ±1 pixel at the current zoom, or a fixed ~3×3 sample).
   - Call `app.readRasterWindow(targetLayerId, { bounds, width: 1, height: 1, band, signal })`.
   - Repeat for the source raster.
   - Display the center value, or `--` for null/nodata/outside coverage.
5. Prefer exact reads through the host's `maplibre-gl-raster` module when available (`readPixelValues`); fall back to `readRasterWindow`.
6. Respect `app.getActiveMapTool()`: hide/clear the readout while Identify, feature selection, or GeoEditor owns the pointer.
7. Clean up listeners and abort in-flight reads on panel close/deactivate.

**Edge cases:** outside coverage, nodata, multiband (show band 1 in v1), layer removed, CORS failure, source raster not configured.

**Acceptance criteria:**

- Moving over a COG shows the same value as GeoLibre Identify for band 1.
- No readout while another map tool is active.
- No unhandled promise rejections when panning off the raster or removing a layer.

### 8.2 Edit Planner (Batch Edit equivalent)

**Goal:** turn selected polygons into edit features with `orig_vals`, `new_val`, `note`, `status`.

**Implementation:**

1. Right-panel form with target/source raster pickers (from `app.listLayers()` filtered to raster/COG layers), editor name, and status options.
2. Subscribe to `app.onSelectionChange`.
3. Show the selected feature count and source layer.
4. On **Add to edits**:
   - Read `app.getSelectedFeatures()`.
   - Validate each geometry is a polygon/multipolygon.
   - Create one edit feature per selected feature with a new `pixelcraftId` and the form values.
   - Append to the existing **PixelCraft Edits** layer with `app.updateGeoJsonLayer`, or create it with `app.addGeoJsonLayer` on first use.
5. Allow editing an existing edit feature:
   - When the user selects a feature in **PixelCraft Edits**, populate the form from its properties.
   - **Update selected** replaces properties via `updateGeoJsonLayer`.
   - **Delete selected** removes those features from the GeoJSON collection and updates the layer.
6. **Export recipe** writes `pixelcraft-recipe.json` with `app.exportTextFile`.
7. **Export GeoParquet** optionally writes the edit features with `app.exportGeoParquetFile`.
8. Show validation messages for empty/invalid `origVals`, non-integer `newVal`, missing geometry, and features whose source layer was removed.

**Important:** the plugin cannot write the original vector layer's attributes. Make this explicit in the UI: "Edits are stored in the PixelCraft Edits layer." If the user needs the attributes back on the source layer, export the recipe/GeoJSON and join it in QGIS.

**Acceptance criteria:**

- Selecting N polygons and clicking **Add to edits** produces N features in one layer with the form values.
- Re-opening the project restores the edit layer and the panel's state.
- Editing an existing feature updates it in place (same layer id, order, style).
- Export produces a valid recipe that round-trips through the parser.

### 8.3 Difference View

**Goal:** review what changed between target and source rasters.

**Implementation (v1, sampled):**

1. Determine the analysis bounds: the current view (`app.getViewBounds()`), the selected polygons' bbox, or a user-drawn AOI.
2. Choose a sample size (default 256×256, configurable) and call `readRasterWindow` for target and source with the same bounds and dimensions.
3. Compare cell-by-cell, excluding nodata in either raster.
4. Render a deck.gl overlay:
   - `BitmapLayer` with an `ImageData` texture (red = decrease, blue = increase, transparent = unchanged), or
   - `GridCellLayer` for a coarse grid with per-cell `orig`/`new`/`change` values.
5. Show stats: changed cell count, increase/decrease counts, min/max delta, sample resolution.
6. **Export changed cells** at the chosen resolution as GeoJSON grid cells or polygons (with `orig_val`, `new_val`, `change` properties), added with `addGeoJsonLayer` or exported with `exportTextFile`.
7. Keep the overlay in sync with the map view; debounce re-reads on `moveend`/`zoomend`.
8. Clean up the overlay on close/deactivate.

**Full-resolution option (later):** tile the AOI into windows, run the same comparison per tile, and polygonize with marching squares. This is a background-job feature; start sampled.

**Acceptance criteria:**

- Two identical rasters produce "no differences".
- Changing a polygon's `newVal` and re-running shows the changed area in the expected color.
- Nodata in either raster is never counted as a change.
- The overlay does not leak or duplicate on repeated opens.

### 8.4 Trace Pixel

**Goal:** click a pixel and get a polygon around the connected region of the same value.

**Implementation:**

1. Activate a trace mode from the workbench or toolbar; change the cursor and show a hint.
2. On map click:
   - Read a local window around the click (default 512×512, configurable) from the target raster.
   - Get the clicked value; if nodata, show "no data here" and stop.
   - Flood-fill 4-connected cells with the same value (exact match; optional tolerance for continuous rasters later).
   - If the region touches the window edge, warn that the trace may be clipped and offer a larger window or a tiled expansion.
   - Trace the mask boundary with marching squares, simplify with Turf (`@turf/simplify` or a small local implementation), and build a polygon/multipolygon.
   - Add the polygon to **PixelCraft Traces** with properties (`value`, `pixelCount`, `windowSize`, `clipped`).
3. Optionally add a matching edit feature to **PixelCraft Edits** with `origVals = String(value)` and a user-entered `newVal`.
4. Deactivate trace mode after one click (or keep it armed with a toggle).

**Performance:** 512×512 is 262k cells; flood fill and contour tracing are fine in a worker. For larger regions, tile the read and stitch masks, or cap the region and tell the user.

**Acceptance criteria:**

- A click inside a uniform patch produces a polygon whose area matches the pixel count × pixel area (within simplification tolerance).
- Clicking nodata reports "no data" and adds nothing.
- A region touching the window edge is flagged.
- The trace layer is reusable and does not accumulate duplicates.

### 8.5 Selections

**Goal:** copy polygons selected in another layer into the edit layer.

**Implementation:**

1. Read `app.getSelectedFeatures()` and `app.getSelectedLayerId()`.
2. Validate polygon geometries.
3. Append them to **PixelCraft Edits** as features with blank `origVals`, `newVal`, `status = "Pending"`, or to a separate **PixelCraft Selection Copy** layer.
4. If the selection is empty, show a hint.
5. If the source layer is not polygonal, explain why it cannot be used.

**Acceptance criteria:**

- N selected polygons become N edit features with geometry preserved.
- No mutation of the source layer.
- Works after switching the selected layer.

### 8.6 Apply Codes / Restore (write bridge)

**Goal:** actually change raster values. This is the hard part.

#### Option A — Recipe export + QGIS script (recommended v1)

- Export `pixelcraft-recipe.json`.
- Also export a standalone Python script (`apply_pixelcraft_recipe.py`) that:
  - reads the recipe with `json`,
  - opens the target raster with `rasterio` (or GDAL),
  - rasterizes each polygon,
  - replaces matching values in band 1,
  - writes a **new** output raster (never edits the input in place by default),
  - writes a summary JSON.
- The user runs it in QGIS's Python console, a desktop Python environment, or a notebook.
- This is honest, portable, testable, and reuses the QGIS algorithm without pretending the browser wrote a COG.

#### Option B — Local sidecar (recommended v2, if allowed)

- Add a small local HTTP service (FastAPI + rasterio) with:
  - `POST /pixelcraft/apply` — recipe + input path → output path + stats.
  - `POST /pixelcraft/restore` — recipe + target/source paths → output path + stats.
  - `GET /pixelcraft/health` — capability probe.
- The plugin detects the service (user-configured URL) and enables **Apply** / **Restore** buttons only when healthy.
- The service writes a **new** file under a configured root and returns a URL/path the user can add with `addCogLayer` or download.
- This requires either a GeoLibre core change (to ship/start the sidecar) or a separately installed service. External plugins cannot start processes through the plugin API, so do not assume the plugin can launch it.

#### Option C — In-browser GeoTIFF writer (research spike)

- Evaluate `geotiff.js` / `@developmentseed/geotiff` writing, or a GDAL-WASM build, to produce a new GeoTIFF from the source + edits.
- Constraints: full-file memory, tiling/overviews, compression, CRS, nodata, large rasters, browser download limits.
- Start with small rasters (< ~100 MB) and a clear "export a new file" UX. Do not attempt in-place writes to a remote COG.
- If this works, add the output with `app.addCogLayer` from a blob URL or download it.

#### Option D — Visual preview only

- Use a deck.gl shader or recolored raster layer to show the intended result.
- Always label it "preview, not written".
- Useful as a stopgap while Option A/B is built.

**Recommendation:** ship **A** in the first public release; prototype **B** only after confirming sidecar support is acceptable; treat **C** as an experiment, not a promise.

**Acceptance criteria (A):**

- A recipe with two polygons applies the expected values to a fixture raster.
- Output is a new file; the input is unchanged.
- Nodata and out-of-bounds polygons are handled safely.
- The script runs with only `rasterio` + `numpy` (or GDAL) and reports a summary.

### 8.7 Layer Watcher

**Status:** defer.

- Web: no file watching. For URL layers, you could poll `HEAD`/`ETag` and refresh a GeoJSON layer, but there is no generic "reload this raster" API.
- Desktop: a Tauri command could watch a path and tell the plugin, but that requires host support and a desktop-only plugin path.
- Do not include a "Watch" button in the GeoLibre UI until there is a real mechanism. Mention it in the roadmap only.

---

## 9. Raster reading strategy

Use a layered reader with graceful fallbacks:

1. **`app.readRasterWindow`** — preferred, engine-neutral, returns a sampled grid. Good for inspector, diff, and coarse traces.
2. **Host `maplibre-gl-raster`** — exact pixel/band reads and metadata; use `app.getMaplibreGlRaster?.()` where the host exposes it. Range requests need CORS; fall back to `app.fetchArrayBuffer` for whole-file reads.
3. **`app.getProj4()`** — transform between WGS84 and the raster CRS when doing our own indexing. Never assume the raster is EPSG:4326.
4. **Abort signals** — every read takes an `AbortSignal`; cancel on panel close, map move, and new clicks.
5. **Caching** — cache opened images/headers per URL for the session; bound the cache. Do not cache full pixel grids.
6. **Workers** — move flood fill, marching squares, and diff computation to a Web Worker for windows above ~256×256.

**Nodata:** always read `nodata` from the window/reading and exclude it from diffs and traces. Do not treat `0` as nodata unless the raster declares it.

**Band:** v1 uses band 1 only, matching the QGIS plugin. Show the band number in the UI and document the limitation.

---

## 10. Packaging and distribution

Every plugin follows the GeoLibre external-plugin contract:

```text
plugin.json
dist/index.js
```

`plugin.json` (GridCraft shown; the others differ only in id/name/description):

```json
{
  "id": "gridcraft",
  "name": "GridCraft",
  "version": "1.0.0",
  "entry": "dist/index.js",
  "description": "Create a labelled reference grid from a vector layer extent or the current map view.",
  "engines": ["maplibre", "mapbox", "cesium", "arcgis"]
}
```

Rules:

- The exported plugin's `id`, `name`, and `version` must match `plugin.json`.
- The entry must be a self-contained ESM bundle; no relative imports inside the zip.
- Do not set `activeByDefault` on an external plugin.
- Do not bundle deck.gl, luma.gl, `maplibre-gl-raster`, or proj4. Use the host getters.
- Shared panel CSS is injected from the bundle under the `craft-` prefix; there is no separate `style.css` in v1.
- Keep secrets out of project state; v1 needs no credentials.

Commands:

| Task | Command |
| --- | --- |
| Build bundles | `npm run build` -> `geolibre/dist/<id>/` |
| Package zips | `npm run package` -> `geolibre/dist/zips/<id>-1.0.0.zip` |
| Install for Desktop | `npm run install:desktop` -> `%APPDATA%\org.geolibre.desktop\plugins\<id>.zip` |
| Open the test project | `npm run launch` (uses `GEOLIBRE_EXE` or a standard install path) |
| Verify | `npm run verify` (typecheck, unit tests, package, smoke, jsdom load test) |
| Host loader check | `npm run hosttest` (optional, needs a GeoLibre checkout or `GEOLIBRE_REPO`) |

Distribution paths:

| Channel | How |
| --- | --- |
| Desktop | `npm run install:desktop`, or **Manage Plugins -> Settings -> Install from file** with a zip from `dist/zips/`. |
| Web | Host each unpacked bundle over HTTPS with CORS and add its `plugin.json` URL, or install the zip from file (stored in IndexedDB). |
| Bundled drop-in | Copy a bundle folder to `apps/geolibre-desktop/public/plugins/<id>/` in a GeoLibre build. |
| Registry | Publish the zips and a registry entry in `opengeos/geolibre-plugins`. |

---

## 11. Delivery status

Delivered in v1.0.0:

| Area | State |
| --- | --- |
| Build/package/install pipeline | Done: esbuild bundles, reproducible zips, SHA-256 sums, desktop install, launch helper. |
| PixelCraft | Done: raster sampling, view comparison, GeoJSON edit layer, batch edit, recipe v1 export. |
| GridCraft | Done: view/layer extents, m/km/deg/scale sizing, labelled cells, outline + label styles. |
| FlickerCraft | Done: checklist, cycle/blink, interval, prev/next, Space/arrow/Esc, visibility restore. |
| MarkerCraft | Done: feature queue, attribute/note write-back, progress, zoom-to-current. |
| ProjectCraft | Done: JSON manifest, GeoJSON/COG/XYZ/WMS, nested groups, sample manifest. |
| Test project | Done: `examples/craft-test.geolibre` with Natural Earth layers and a COG. |
| Automated checks | Done: unit tests, zip/manifest smoke test, jsdom load test. |
| Desktop manual pass | Pending on a machine with GeoLibre Desktop installed; `npm run launch` locates it, otherwise open the project manually. |

Deferred (not in v1.0.0):

- Writing raster pixels back to a COG from GeoLibre.
- Trace Pixel and a browser flood-fill tool.
- Toolbar menus, floating inspector, and assistant tools.
- Registry publication and screenshots.

---

## 12. Testing plan

Automated:

- `npm run typecheck` - strict TypeScript over `src/`.
- `npm test` - `node:test` + `tsx`: grid labels/extents/limits, nodata-aware summaries and diffs, manifest/export agreement for all five plugins.
- `npm run smoke` - checks each built manifest, ESM entry, no relative imports, and the zip root layout.
- `npm run loadtest` - imports each built bundle in jsdom, activates it against a mock `GeoLibreAppAPI`, renders the panel, and drives its primary action (grid creation, marker write-back, flicker start/stop + Space, manifest load + groups, sample/edit/recipe export).
- `npm run hosttest` - optional; unpacks the zips with GeoLibre's own `bundleFromZipBytes` loader when a checkout is available.

Manual matrix:

| Case | Expected |
| --- | --- |
| Remote COG, permissive CORS | `Sample view` reads values and `Compare view` reports differences |
| COG with nodata | Nodata excluded from inspector and comparison stats |
| COG, no CORS | Clear status message; the panel stays usable |
| Vector selection | PixelCraft copies polygons; MarkerCraft steps to the feature |
| Grid too large | GridCraft refuses above 5,000 cells with the current cell size |
| Metric grid at high latitude | Cells are geographic WGS84 and narrow away from the equator; sizes are converted at 111.32 km/° |
| Flicker while layers change | Stop restores the original visibility |
| Build manifest in ProjectCraft | Invalid JSON or missing fields is rejected before any layer is added |
| Project reload | Panel selections and options restore from `plugins.settings` |
| Deactivate | Panels unregister, timers/listeners stop, visibility is restored |

---

## 13. Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Users expect in-place COG edits | Trust/UX failure | Label v1 as planning/review; export a new raster; never claim a write that did not happen. |
| No host raster write API | Core feature gap | Recipe + QGIS/Python writer; optional sidecar; experimental browser writer. |
| CORS/range-request failures | Inspector/diff/trace fail | Use `readRasterWindow`; fall back to `fetchArrayBuffer`; show actionable errors. |
| Large rasters / memory | Browser hangs | Sample grids, window caps, workers, abort, tiling. |
| CRS mismatch | Wrong pixel values | Use `readRasterWindow` (WGS84) or host proj4; test projected fixtures. |
| Host API drift | Plugin breaks | Optional chaining, capability detection, `minGeoLibreVersion`, CI against a pinned GeoLibre. |
| External state stripped from shared projects | Edit recipe lost on share | Keep edits in a normal GeoJSON layer; export recipe; document sharing behavior. |
| Plugin CSS leaks | Restyles host | Prefix selectors; review against GeoLibre UI. |
| Bundling host libraries | Runtime crashes | Use `getDeckGL`/`getMaplibreGlRaster`; enforce the template's bundle guard. |
| Flood fill on continuous rasters | Unusable polygons | Restrict v1 to categorical/integer values; add tolerance later. |
| License compatibility | Cannot distribute | MIT is selected for the suite; confirm that all imported code can be redistributed under MIT and keep the original attribution. |
| QGIS and GeoLibre code diverge | Two algorithms | Keep the recipe schema and value parser as the shared contract; test both. |

---

## 14. Open questions

1. **Raster write bridge.** Resolved for v1: PixelCraft exports a recipe; a later plugin may apply it with a sidecar or an in-browser writer.
2. **In-browser GeoTIFF export.** Still a research spike; not promised.
3. **Minimum GeoLibre version.** v1 is verified against the 3.8 plugin types and the external-plugin loader; pin the minimum after a desktop pass.
4. **Engines.** The manifests declare MapLibre, Mapbox, Cesium, and ArcGIS; panels use only renderer-neutral APIs, and PixelCraft click sampling falls back to `Sample view` when `getMap()` is absent.
5. **Registry publication.** Zips and SHA-256 sums are ready; publishing is a release step.
6. **QGIS parity.** GeoLibre now covers all five workflows; Trace Pixel remains QGIS-only.

---

## 15. README update checklist

The suite README and each plugin README describe the actual code. Keep them current:

- [x] Replace the fictional library overview with the QGIS plugin description.
- [x] Document the real feature set and mark placeholders.
- [x] Document requirements, installation, settings, fields, and workflow.
- [x] Document backups, safety, and known limitations.
- [x] Add the GeoLibre suite summary and link to this plan.
- [x] Add an MIT `LICENSE` and a license section to every plugin.
- [x] Restructure the repository as the five-plugin Craft suite.
- [x] Add a suite README and per-plugin READMEs.
- [x] Add `qgis/scripts/package_plugins.py` for installable ZIPs.
- [x] Add the GeoLibre suite, install scripts, and test project.
- [x] Add unit, smoke, and jsdom load tests.
- [ ] Add screenshots/GIFs of each dock and the main dialogs.
- [ ] Add a changelog or release notes link.

---

## 16. Remaining release steps

1. **Manual desktop pass** - install GeoLibre Desktop, run `npm run install:desktop`, open `examples/craft-test.geolibre`, and exercise each panel. `npm run launch` opens it when the executable is discoverable.
2. **Capture screenshots/GIFs** for the suite README and registry entry.
3. **Publish** the five zips plus `SHA256SUMS.txt` and a registry entry.
4. **Keep the QGIS suite healthy** - package with `python qgis/scripts/package_plugins.py` and smoke-test in QGIS.
5. **Consider a write bridge** (`pixelcraft-raster-io`) only after the reading/planning workflow has users.
