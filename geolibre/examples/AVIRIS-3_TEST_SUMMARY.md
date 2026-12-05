# AVIRIS-3 dNBR Grid-First Workflow Test

## Summary

Test infrastructure set up for the Remote Sensing Crafter suite using AVIRIS-3 dNBR data from the Southern California wildfires (January 2025).

## Data

- **Source**: NASA Earthdata Disasters ImageServer (`2501_aviris_dnbr_color/ImageServer`)
- **Clipped Source**: `palisades_dnbr_clip.tif` - 1800×1800 px Palisades Fire clip (`[-118.54, 34.03, -118.49, 34.08]`, `LAYOUT=COG`, 512×512 DEFLATE blocks, 4 overviews)
- **Edit Copy**: `palisades_dnbr_clip_edit.tif` - separate `_edit` copy for FlickerCraft/PixelCraft comparison
- **Location**: `geolibre/examples/aviris-data/`

## Grid-First Workflow (All 5 Plugins Verified in Live Browser Test)

### 1. ProjectCraft ✅
- Manifest is pre-loaded in `aviris-dnbr-test.geolibre.json` (`plugins.settings.projectcraft.manifest`)
- Validated manifest and loaded `3/3` layers: `dNBR Clip (Edit)` + `dNBR Clip (Source)` into `"Remote Sensing/dNBR"` and `AVIRIS-3 dNBR Color (ImageServer)` into `"Remote Sensing/Reference"`
- Broadcast `defaults` and layer bounds to GridCraft, FlickerCraft, MarkerCraft, and PixelCraft automatically

### 2. GridCraft ✅
- Lists **all** project layers (`Current map view`, `cog`, `xyz`/`imageserver`, `geojson`, `wms`) and resolves bounds for raster/tile layers
- Pre-loaded with `source = dNBR Clip (Edit)`, `0.5 km` cell size, `alphanumeric` labels, and `addLabels: true` via ProjectCraft defaults
- Created `GridCraft 12×12` (`144` cells at `500 m` / `0.00449°`, `0.0500° × 0.0500°` extent) with `reviewed: ""` initialized on every cell

### 3. FlickerCraft ✅
- Pre-selected `dNBR Clip (Edit)` and `dNBR Clip (Source)` (leaving the ImageServer and GridCraft layers unchecked) at `800 ms` `cycle` via ProjectCraft defaults
- Cycled (`1/2 · dNBR Clip (Edit)` ↔ `2/2 · dNBR Clip (Source)`) and blinked both layers, stepped with `Next ▶` / `◀ Prev`, and stopped via `Space` (`"Stopped; visibility restored."`)

### 4. MarkerCraft ✅
- Automatically selected the newly created `GridCraft 12×12` layer, defaulted to `reviewed` (`0/144 reviewed · feature 1 of 144`), and pre-filled `value = "checked"`
- Tested `Zoom`, `Mark & next` (`reviewed = "checked"`, `review_note = "test cell 1"`), `1/144 reviewed`, and verified `cell_size_deg` remained intact

### 5. PixelCraft ✅
- Pre-selected `dNBR Clip (Edit)` (Target), `dNBR Clip (Source)` (Source), and `edited` status via ProjectCraft defaults
- `Sample view` (`0`), `Click to sample` (`0`), and `Compare view` completed over a `32×32` window (`1024` pixels, range `0 – 255`)
- Created `PixelCraft Edits`, added `1` selected grid polygon, applied batch edit (`Replacement = 1`, `Status = edited`), and exported a recipe (`"Exported 1 edit(s) as a recipe."`)

## Fixes Applied During Testing

- Added `"imageserver"` manifest type (`projectcraft/index.ts`) using ArcGIS `/exportImage` tiles and metadata extent lookup
- Updated GridCraft (`gridcraft/index.ts`) to list all project layers and resolve bounds via manifest `bounds` or `fitLayer` fallback
- Clipped Palisades dNBR directly from NASA's `2501_aviris_dnbr_color/ImageServer`, converted to COG, and added a separate `_edit` copy (`palisades_dnbr_clip_edit.tif`)
- Added cross-plugin defaults bus (`shared/bus.ts`) so ProjectCraft manifests pre-configure GridCraft, FlickerCraft, MarkerCraft, and PixelCraft and GridCraft auto-notifies MarkerCraft
- Added `panelStillMounted` guard (`shared/ui.ts`) + `render` cleanups so inactive plugins never overwrite GeoLibre's shared right-panel container when defaults update
- Added `reviewed: ""` to GridCraft cells (`shared/geo.ts`) and defaulted MarkerCraft (`markercraft/index.ts`) to `reviewed` with live progress refresh on attribute change
- Fixed PixelCraft `Click to sample` (`pixelcraft/index.ts`) to report `"No readable raster window."` (`err`) when a sample returns `null`
- Excluded `docs/` in `geolibre/scripts/build.mjs` so `npm run package` skips documentation folders
- Updated `geolibre/scripts/launch-desktop.mjs` to honor an optional CLI project path argument

## Automated Checks (All Passing)

- `npm run verify` (`tsc --noEmit`, 8/8 unit tests, `package`, `smoke`, `loadtest`)
- `npm run hosttest` (all 5 zips accepted by GeoLibre's archive loader)
- `npm run install:desktop` (bundles packaged and installed to `%APPDATA%\org.geolibre.desktop\plugins`)

## Test Project

- **File**: `geolibre/examples/aviris-dnbr-test.geolibre.json`
- **URL**: `http://127.0.0.1:5173/?project=http://127.0.0.1:5173/aviris-dnbr-test.geolibre.json`
- **Plugins**: All five Remote Sensing Crafter plugins active

## HOT Tasking Manager Integration (Future)

```
GridCraft GeoJSON export → HOT Tasking Manager tasks
HOT assigns cells to reviewers → GeoLibre filters to assigned cells
MarkerCraft progress → HOT status API
PixelCraft recipe exports → HOT validation workflow
```

## Files Created

```
input/AVIRIS-3_dNBR/
├── README.md
├── convert_to_cog.py
├── clip_raster.py
├── data/
│   └── quick_test_dnbr.tif (48MB)
└── manifests/
    └── aviris_test_manifest.json

geolibre/examples/
├── aviris-dnbr-test.geolibre.json
├── aviris-data/
│   ├── quick_test_dnbr.tif
│   ├── dnbr_clip_100cells.tif (8.8MB)
│   └── quick_test_dnbr_cog.tif
└── AVIRIS-3_WORKFLOW.md
```

## Next Steps

1. Run a quick manual visual pass in GeoLibre Desktop or Web to verify COG colors, flicker feel, and downloaded recipe JSON
2. Test applying an exported PixelCraft recipe in QGIS (or via a Python/GDAL script)
3. Document HOT Tasking Manager API integration points
4. Capture screenshots/GIFs of all five panels for the README and registry release
