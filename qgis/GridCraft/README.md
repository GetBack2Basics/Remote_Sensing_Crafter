# GridCraft

**Reference grids for field mapping and image review, generated from a raster extent.**

GridCraft is a QGIS plugin in the **Craft** suite. It divides a raster layer into a labelled grid so field teams and image analysts can work through large areas in consistent, manageable tiles.

## Features

- **Raster-based grid creation** — build a grid from any raster layer's extent.
- **Scale-aware sizing** — enter a map scale and let GridCraft suggest a cell size.
- **Manual override** — set an exact grid cell size in map units.
- **Polygon clipping** — optionally clip the grid to a polygon boundary.
- **Automatic labels** — alphabetic row labels (`A`–`Z`, `AA`–`AZ`, …) and numeric column labels, zero-padded for correct sorting.
- **Multiple output formats** — Shapefile, GeoPackage, GeoJSON, KML, and MapInfo.
- **CRS control** — use the raster's CRS or choose a custom output CRS.
- **Saved settings** — remembers the last layer, scale, grid size, format, and CRS.

## Requirements

- QGIS 3.0 or newer.
- A raster layer loaded in the project.
- Optional: a polygon layer to clip the grid.
- Write access to the project directory (the grid is saved beside the project by default).

## Installation

### From a ZIP

1. Zip the `GridCraft` folder so that `metadata.txt` is at the root of the archive.
2. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Select the ZIP and enable **GridCraft**.

### From source

Copy the `GridCraft` folder into your QGIS profile's `python/plugins` directory, restart QGIS, and enable the plugin.

## Usage

1. Load the raster that defines the area to cover.
2. Open **GridCraft** from the **Craft** menu or the toolbar.
3. Select the raster layer.
4. Set the map scale, then use the suggested grid size or enter a custom size.
5. Optionally select a polygon layer in **Clip Layer**.
6. Choose the output filename, format, and CRS.
7. Click **Create Grid**. The new layer is added to the project and saved to disk.

### Interface

| Control | Purpose |
| --- | --- |
| **Raster Layer** | Raster whose extent defines the grid. |
| **Clip Layer** | Optional polygon layer used to clip the grid. Choose **No clip** to skip. |
| **Scale** | Map scale used for the size suggestion. |
| **Suggested** | Calculated grid size for the current raster and scale. |
| **Grid Size** | Custom cell size in map units. |
| **Output Filename** | Base name for the output file. |
| **Output Format** | Shapefile, GeoPackage, GeoJSON, KML, or MapInfo. |
| **Use Raster CRS** | Write the grid in the raster's CRS. |
| **Output CRS** | Custom CRS when **Use Raster CRS** is unchecked. |

### Grid labels

- Rows use alphabetic labels: `A`, `B`, … `Z`, `AA`, `AB`, …
- Columns use numeric labels starting at `1`.
- Labels are zero-padded so they sort correctly in attribute tables.

## Output formats

| Format | Extension |
| --- | --- |
| ESRI Shapefile | `.shp` |
| GeoPackage | `.gpkg` |
| GeoJSON | `.geojson` |
| KML | `.kml` |
| MapInfo File | `.tab` |

## How it works

```text
__init__.py
  └── gridcraft.py        # plugin lifecycle, menu action, dock
        ├── ui_handler.py        # dock widgets and controls
        ├── grid_creator.py      # grid geometry and labels
        ├── grid_calculator.py   # scale/size suggestions
        ├── settings_manager.py  # settings.json persistence
        └── metadata_helper.py   # metadata.txt reader
```

The plugin creates a vector grid in memory, optionally clips it with QGIS's native clipping, then writes it with `QgsVectorFileWriter` in the selected format.

## Troubleshooting

| Problem | Check |
| --- | --- |
| Grid not created | A valid raster is selected and the grid size is appropriate for its extent. |
| Clipping fails | The polygon layer has valid geometries and intersects the raster. |
| Output not written | The project is saved and the project directory is writable. |
| Slow on large rasters | Use a larger grid size or clip to a smaller AOI first. |

## License

MIT. See the repository [LICENSE](../../LICENSE).

## Author

George Corea — [coreagc@gmail.com](mailto:coreagc@gmail.com)

Originally developed for the NSW Department of Environment & Heritage and maintained by the VMR team at Remote Sensing and Reg Map Services, Science and Insights, NSW Department of Climate Change, Energy, the Environment and Water.
