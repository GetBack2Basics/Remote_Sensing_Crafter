# Craft for GeoLibre — v1.0.0

Five GeoLibre plugins that bring the Craft workflows to GeoLibre Desktop and the
web app. Each plugin is a self-contained external plugin bundle: `plugin.json` +
one ESM entry, installed as a zip.

| Plugin | id | What it does in GeoLibre |
| --- | --- | --- |
| **PixelCraft** | `pixelcraft` | Reads target/source raster windows, plans edits on a GeoJSON layer, and exports a versioned edit recipe. GeoLibre has no raster-pixel write API, so v1 never claims to write a COG. |
| **GridCraft** | `gridcraft` | Builds a labelled reference grid from a vector layer extent or the current view; cell size in m, km, degrees, or from a map scale. |
| **FlickerCraft** | `flickercraft` | Cycles or blinks layers with keyboard control; restores visibility on stop. |
| **MarkerCraft** | `markercraft` | Steps through features, writes an attribute value and note with `updateGeoJsonLayer`, and tracks review progress. |
| **ProjectCraft** | `projectcraft` | Loads a JSON manifest of GeoJSON, COG, XYZ, and WMS layers and creates nested layer groups. |

All five are version **1.0.0** and declare support for the MapLibre, Mapbox,
Cesium, and ArcGIS renderers. Panels are host-rendered right-sidebar panels; the
plugins do not bundle MapLibre, deck.gl, or any other host library.

## Requirements

- **GeoLibre Desktop 3.8+** (the app-data plugin folder is
  `%APPDATA%\org.geolibre.desktop\plugins` on Windows).
- **Node.js 20+** to build and package the plugins.

## Install into GeoLibre Desktop

```bash
cd geolibre
npm install
npm run install:desktop
```

`install:desktop` builds all five bundles, packages them as
`dist/zips/<id>-1.0.0.zip`, and copies each archive into the desktop app-data
`plugins` folder as `<id>.zip`. Restart GeoLibre, then open
**Plugins → Installed**. Each plugin registers a right-sidebar panel and opens it
when activated.

To install a single plugin by hand, use **Manage Plugins → Settings → Install
from file** and pick a zip from `dist/zips/`.

Set `GEOLIBRE_PLUGINS_DIR` to install somewhere else (for example a development
directory configured in GeoLibre's Plugins settings).

If GeoLibre Desktop is installed, `npm run launch` opens the test project. It
looks for `GeoLibre.exe` in the usual install locations, on `PATH`, or at
`GEOLIBRE_EXE`. To run GeoLibre from source instead, use `npm run tauri dev` in a
GeoLibre checkout.

## Load the test project

### Craft Suite Test (Natural Earth + COG)

Open [`examples/craft-test.geolibre`](examples/craft-test.geolibre) in GeoLibre
(**File → Open**, or drag it onto the window). It contains:

- **World countries** and **Populated places** (Natural Earth GeoJSON) for
  GridCraft, MarkerCraft, and PixelCraft edit polygons.
- **Reno–Tahoe DEM** (a public COG) for PixelCraft and FlickerCraft.
- All five plugin ids in `plugins.activePluginIds`, so the suite activates on
  load.

Then try:

1. **ProjectCraft** — press **Load sample** and **Add layers** to add a grouped
   sample set.
2. **GridCraft** — choose *Current map view*, 1,000 km cells, and **Create grid**.
3. **MarkerCraft** — pick *World countries*, set `reviewed` to `yes`, and step
   through with **Mark & next**.
4. **FlickerCraft** — add the DEM and countries, set interval to 1 s, press
   **Start**.
5. **PixelCraft** — select the DEM, press **Sample view**, then **Click to sample**
   and click the map.

### AVIRIS-3 dNBR Grid Review Test (Grid-First Workflow)

Open [`examples/aviris-dnbr-test.geolibre`](examples/aviris-dnbr-test.geolibre) to
test the grid-first review workflow with real burn severity data:

- **dNBR Quick Test (48MB)** — AVIRIS-3 dNBR tile for Southern California wildfires
  (January 2025), local file in `examples/aviris-data/`.

Workflow:

1. **ProjectCraft** — Load additional dNBR tiles from [JPL POPO](https://popo.jpl.nasa.gov/pub/LA_Fires/dist/nbrs/)
2. **GridCraft** — Create review grid over dNBR extent (work units)
3. **FlickerCraft** — Compare multiple dNBR tiles within grid cells
4. **MarkerCraft** — Step through grid cells, mark as reviewed
5. **PixelCraft** — Inspect dNBR values, export edit recipes

dNBR values: -0.5 (unburned) to +1.0 (high severity). The test project rescales
to [-0.5, 1.0] for visualization.

### Future: HOT Tasking Manager Integration

Grid cells exported as GeoJSON → [HOT Tasking Manager](https://github.com/hotosm/tasking-manager) tasks  
Reviewers assigned cells → GeoLibre filters to assigned cells  
MarkerCraft progress → HOT status API
4. **FlickerCraft** — select the countries and DEM layers, press **Start**, then
   Space to stop.
5. **PixelCraft** — pick the DEM as the target, press **Sample view**, create an
   edit layer, add a selection, and **Export recipe**.

The test project needs network access for the Natural Earth layers and the COG.
If a layer fails to load, the rest of the project and all plugins still work.

## Build and verify

```bash
cd geolibre
npm install
npm run typecheck     # tsc --noEmit
npm test              # geometry, raster, and manifest tests
npm run build         # dist/<id>/plugin.json + dist/<id>/dist/index.js
npm run package       # dist/zips/<id>-1.0.0.zip + SHA256SUMS.txt
npm run smoke         # validates bundles and zip roots
npm run loadtest      # imports each bundle in jsdom and drives its panel
npm run hosttest      # optional: validate zips with GeoLibre's own loader
npm run verify        # all of the above except hosttest, in order
```

`npm run smoke` checks that each manifest matches its bundle, that the entry is a
self-contained ESM file with no relative imports, and that `plugin.json` sits at
the zip root.

`npm run loadtest` goes further: it imports the built `dist/<id>/dist/index.js`
as an ES module, activates it against a mock `GeoLibreAppAPI`, renders the
registered right panel in jsdom, and clicks the plugin's primary action. That
catches broken panels, missing host calls, and manifest/export mismatches before
the app is launched.

`npm run hosttest` is optional. When a GeoLibre checkout is available (a sibling
`../GeoLibre` folder or `GEOLIBRE_REPO`), it unpacks each zip with GeoLibre's own
`bundleFromZipBytes` loader and imports the extracted entry, verifying the exact
code path the desktop app uses.

## Layout

```text
geolibre/
├── package.json
├── tsconfig.json
├── README.md
├── scripts/
│   ├── build.mjs            # esbuild bundle per plugin
│   ├── package.mjs          # reproducible zips
│   ├── install-desktop.mjs  # copy zips into GeoLibre app data
│   ├── launch-desktop.mjs   # open the test project in Desktop
│   ├── smoke-test.mjs       # manifest + zip checks
│   ├── load-test.mjs        # activate bundles in jsdom and drive panels
│   ├── host-loader-test.mjs # optional GeoLibre loader check
│   └── zip.mjs              # minimal zip writer/reader
├── shared/                  # host API types, DOM, geometry, raster, export
├── pixelcraft/
├── gridcraft/
├── flickercraft/
├── markercraft/
├── projectcraft/
├── examples/
│   └── craft-test.geolibre
├── test/
└── dist/                    # generated, git-ignored
```

## Known limitations

- **PixelCraft does not write pixels.** GeoLibre has no raster-pixel write API; v1
  reads, compares, and exports a recipe (see below).
- **Click sampling needs MapLibre.** On Mapbox, Cesium, or ArcGIS, use
  **Sample view**, which reads the view centre through renderer-neutral APIs.
- **GridCraft cells are geographic (WGS84).** Metric sizes are converted at
  111.32 km/° and are approximate away from the equator.
- **MarkerCraft writes attributes only.** It does not move geometry; use
  GeoLibre's GeoEditor for that.
- **ProjectCraft fetches GeoJSON itself.** Remote files must allow CORS. COG,
  XYZ, and WMS layers are added through the host, which applies its own rules.
- **FlickerCraft restores visibility on Stop and on deactivate.** A hard app
  crash can leave the last frame's visibility in the saved project.

## Why PixelCraft exports a recipe

GeoLibre's plugin API exposes `readRasterWindow` and native COG rendering, but no
API to write pixels back into a COG. PixelCraft v1 therefore splits the workflow:

1. **Read** target/source values and compare windows in GeoLibre.
2. **Plan** edits as GeoJSON polygons with `pc_from`, `pc_to`, `pc_status`, and
   `pc_note`.
3. **Export** a `pixelcraft-edit-recipe` v1 JSON file.

Apply the recipe in the QGIS PixelCraft plugin (or a Python/GDAL writer). This is
the same design recorded in
[`geolibre/docs/GEOLIBRE_PLUGIN_SUITE_PLAN.md`](docs/GEOLIBRE_PLUGIN_SUITE_PLAN.md).

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Plugin does not appear under **Installed** | The zip root must contain `plugin.json`, not a nested folder. Re-run `npm run package` and `npm run smoke`. |
| Panel opens but lists no layers | Add a layer first; use **Refresh layers** after changing the project. |
| Grid refuses to create | The grid would exceed 5,000 cells; increase the cell size. |
| MarkerCraft will not write | The layer is open in the GeoEditor, or it is not a GeoJSON layer. |
| COG sample fails | Network/CORS access to `data.source.coop`; the rest of the project still loads. |
| PixelCraft click sampling is unavailable | It needs the MapLibre renderer; use **Sample view** on other engines. |

## License

MIT. See the repository [LICENSE](../LICENSE).
