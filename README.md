# Remote Sensing Crafter — the Craft plugin suite

**Remote Sensing Crafter** implements the same five-step remote-sensing production workflow across **two independent plugin streams**: a **QGIS** suite (`qgis/`, Python/PyQt5) and a **GeoLibre** suite (`geolibre/`, TypeScript, all **v1.0.0**). Each plugin is standalone and can be installed on its own, while sharing a common **Craft** menu, naming, documentation style, and release process.

Both streams follow the same end-to-end workflow:

```text
ProjectCraft (setup) → GridCraft (reference grid) → FlickerCraft (visual compare) → MarkerCraft (QA & attribution) → PixelCraft (raster recoding / recipe)
```

The suite grew out of the [QGIS Remote Sensing Workflow](https://github.com/GetBack2Basics/QGIS_Remote_Sensing_Workflow) toolset. The original plugins were developed for the NSW Department of Environment & Heritage and maintained by the VMR team at Remote Sensing and Reg Map Services, Science and Insights, NSW Department of Climate Change, Energy, the Environment and Water.

## Layout

```text
Remote_Sensing_Crafter/
├── README.md                  # this file
├── LICENSE                    # MIT
├── .gitignore
├── graphify-out/              # codebase knowledge graph (report, JSON, interactive HTML)
├── qgis/                      # QGIS plugin stream (Python / PyQt5)
│   ├── scripts/
│   │   └── package_plugins.py # build installable QGIS ZIPs
│   ├── dist/                  # generated QGIS ZIPs, git-ignored
│   ├── ProjectCraft/          # 1. project/layer setup
│   ├── GridCraft/             # 2. reference grids
│   ├── FlickerCraft/          # 3. layer flicker
│   ├── MarkerCraft/           # 4. feature review
│   └── PixelCraft/            # 5. raster recoding and review
└── geolibre/                  # GeoLibre plugin stream (TypeScript, v1.0.0)
    ├── docs/
    │   └── GEOLIBRE_PLUGIN_SUITE_PLAN.md
    ├── package.json
    ├── tsconfig.json
    ├── README.md
    ├── scripts/               # build, package, install, test
    ├── shared/                # host types, DOM, geometry, raster, export
    ├── projectcraft/          # 1. project/layer setup
    ├── gridcraft/             # 2. reference grids
    ├── flickercraft/          # 3. layer flicker
    ├── markercraft/           # 4. feature review
    ├── pixelcraft/            # 5. raster inspection & edit recipe planning
    ├── examples/
    ├── test/
    └── dist/                  # generated, git-ignored
```

## Plugins

Each plugin exists in both the QGIS and GeoLibre streams for the same workflow step:

| Step | Plugin | What it does | Original name |
| --- | --- | --- | --- |
| 1 | **[ProjectCraft](qgis/ProjectCraft/README.md)** | Loads a standard layer set with QML styles and nested groups from a JSON manifest, and manages map themes. | ProjectManager |
| 2 | **[GridCraft](qgis/GridCraft/README.md)** | Creates a labelled reference grid from a raster extent, with scale-aware sizing, optional polygon clipping, and multiple output formats. | CreateGrid |
| 3 | **[FlickerCraft](qgis/FlickerCraft/README.md)** | Rapidly alternates layers, groups, or map themes to compare imagery dates and classifications. | Flicker |
| 4 | **[MarkerCraft](qgis/MarkerCraft/README.md)** | Steps through vector features with keyboard shortcuts, applies attribute values and notes, and tracks review progress. | Marker |
| 5 | **[PixelCraft](qgis/PixelCraft/README.md)** | Vector-driven raster editing: inspect target/source pixels, batch-edit codes, apply edits with GDAL (QGIS) or export an edit recipe (GeoLibre), restore, and polygonize differences. | ReCode |

### At a glance

- **ProjectCraft** — repeatable project setup for teams.
- **GridCraft** — field-mapping and image-review grids.
- **FlickerCraft** — before/after and multi-date visual comparison.
- **MarkerCraft** — systematic QA and feature attribution.
- **PixelCraft** — categorical raster correction with an audit trail.

## QGIS

### Requirements

- **QGIS 3.16 or newer** for the full suite. PixelCraft itself supports QGIS 3.10+.
- QGIS's bundled Python 3, PyQt5, GDAL/OGR, and NumPy.
- Optional: the [`mgrs`](https://pypi.org/project/mgrs/) Python package for MarkerCraft's MGRS coordinate capture.

No plugin vendors GDAL or requires `pip` beyond the optional `mgrs` package.

### Installation

#### Install one plugin from a ZIP

Each plugin folder under `qgis/` is a complete QGIS plugin. Zip the **contents** of the plugin folder so that `metadata.txt` is at the root of the archive, then use **Plugins → Manage and Install Plugins → Install from ZIP**.

#### Install from source

Copy the plugin folder into your QGIS profile's `python/plugins` directory:

| Platform | Typical location |
| --- | --- |
| Windows | `%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\` |
| macOS | `~/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins/` |
| Linux | `~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/` |

Restart QGIS and enable the plugin under **Plugins → Manage and Install Plugins → Installed**. All five plugins add their actions to the **Craft** menu.

#### Build all ZIPs

```bash
python qgis/scripts/package_plugins.py
```

The archives are written to `qgis/dist/` as `<PluginName>-<version>.zip`, ready for **Install from ZIP**.

### Development

These are pure-Python QGIS plugins; there is no compile step.

```bash
# Syntax-check every plugin
python -m compileall qgis/PixelCraft qgis/GridCraft qgis/FlickerCraft qgis/MarkerCraft qgis/ProjectCraft

# Build installable ZIPs
python qgis/scripts/package_plugins.py
```

For iterative work, install the plugin from its folder and use a QGIS plugin reloader (for example **Plugin Reloader**) or restart QGIS after changes.

There is currently no automated test suite. Validate changes against a small project and a copy of the data before using them on production layers.

## GeoLibre

Five GeoLibre external plugins, all **v1.0.0**: PixelCraft, GridCraft, FlickerCraft, MarkerCraft, ProjectCraft. PixelCraft is read-only/planning and exports a versioned edit recipe; the other four use host-native layers, groups, visibility, and feature updates.

Full install, build, and test instructions live in [`geolibre/README.md`](geolibre/README.md).

Quick start:

```bash
cd geolibre
npm install
npm run verify          # typecheck + unit tests + package + smoke + load test
npm run install:desktop # copies the five zips into %APPDATA%/org.geolibre.desktop/plugins
npm run launch          # opens the test project (requires a GeoLibre Desktop install)
```

## Relationship to the original workflow suite

The original workflow was a set of separate QGIS plugins, each in its own repository:

| Original | Craft name |
| --- | --- |
| ReCode | PixelCraft |
| CreateGrid | GridCraft |
| Flicker | FlickerCraft |
| Marker | MarkerCraft |
| ProjectManager | ProjectCraft |

This repository consolidates the QGIS plugins into one stream (`qgis/`) with consistent naming, menus, documentation, and packaging, alongside the shipped **v1.0.0** GeoLibre TypeScript stream (`geolibre/`). Architecture notes and future write-bridge options for GeoLibre are documented in [geolibre/docs/GEOLIBRE_PLUGIN_SUITE_PLAN.md](geolibre/docs/GEOLIBRE_PLUGIN_SUITE_PLAN.md).

## Documentation

- [ProjectCraft](qgis/ProjectCraft/README.md) — manifest format, layer discovery, styles, and map themes.
- [GridCraft](qgis/GridCraft/README.md) — grid sizing, clipping, labels, and output formats.
- [FlickerCraft](qgis/FlickerCraft/README.md) — flicker sequences, shortcuts, and saved configurations.
- [MarkerCraft](qgis/MarkerCraft/README.md) — keyboard workflow, settings, MGRS, and web maps.
- [PixelCraft](qgis/PixelCraft/README.md) — raster editing, backups, audit fields, and limitations.
- [GeoLibre suite README](geolibre/README.md) — build, install, and test the TypeScript stream.
- [GeoLibre plugin suite plan](geolibre/docs/GEOLIBRE_PLUGIN_SUITE_PLAN.md) — architecture, recipe format, and write-bridge roadmap.
- [Knowledge Graph Report](graphify-out/GRAPH_REPORT.md) & [Interactive Graph](graphify-out/graph.html) — Graphify map of both streams.

## License

MIT. See [LICENSE](LICENSE).

## Author and credits

George Corea — [coreagc@gmail.com](mailto:coreagc@gmail.com)

Originally developed for the NSW Department of Environment & Heritage and maintained by the VMR team at Remote Sensing and Reg Map Services, Science and Insights, NSW Department of Climate Change, Energy, the Environment and Water.
