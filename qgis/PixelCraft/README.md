# PixelCraft

**Vector-driven raster editing for QGIS.**

PixelCraft is a QGIS plugin for correcting raster cell values by drawing or selecting polygons in a vector layer. It is built for categorical rasters such as land-cover and land-use classifications, where an analyst needs to say "these pixels should be class 90, not 41–55" and keep an audit trail of every change.

PixelCraft is part of the **[Craft suite](../../README.md)** for QGIS, alongside [GridCraft](../GridCraft/README.md), [FlickerCraft](../FlickerCraft/README.md), [MarkerCraft](../MarkerCraft/README.md), and [ProjectCraft](../ProjectCraft/README.md).

> **Project status:** PixelCraft is a working QGIS plugin (v1.1.0), not a standalone Python library. An earlier README described a general-purpose raster library (`src/engine`, `src/spectral`, NDVI/NDWI, etc.) that does not exist in this repository; that description has been replaced with documentation for the code that is actually here. The matching GeoLibre TypeScript suite architecture is documented in [geolibre/docs/GEOLIBRE_PLUGIN_SUITE_PLAN.md](../../geolibre/docs/GEOLIBRE_PLUGIN_SUITE_PLAN.md).

---

## Features

| Tool | Status | What it does |
| --- | --- | --- |
| **Pixel Inspector** | Implemented | Shows the target and source raster values under the cursor. |
| **Batch Edit** | Implemented | Sets edit attributes on all selected polygons in one form. |
| **Apply Codes** | Implemented | Writes the edits to the target raster, pixel by pixel, inside the selected polygons. |
| **Restore** | Implemented | Copies values back from the original/source raster for the selected polygons. |
| **Difference Calc** | Implemented | Compares target and source rasters and adds a polygon layer of changed cells. |
| **Layer Watcher** | Implemented | Reloads a raster layer when its file changes on disk. |
| **Add Selections** | Placeholder | Intended to copy polygons selected in another layer into the edit layer. |
| **Trace Pixel** | Placeholder | Intended to create a polygon by flood-filling connected pixels from a click. |

The two placeholders are wired into the dock and menu but currently only print a message to the QGIS Python console.

---

## How it works

PixelCraft edits a **target raster** through a **vector edit layer**:

1. A polygon layer (for example an AOI or parcel layer) carries the edit instructions in its attribute table.
2. You select one or more polygons and use **Batch Edit** to fill in the original value(s), the new value, a status, and an optional note.
3. **Apply Codes** reads each selected polygon, rasterizes it as a mask, and replaces matching cell values in band 1 of the target raster.
4. **Restore** reverses an edit for the selected polygons by copying values from a second, unedited **source raster**.
5. **Difference Calc** polygonizes the cells that differ between the two rasters and adds the result as a new layer, styled by increase/decrease.

All raster writes are made in place with GDAL. A timestamped backup is created before the first write (see [Backups and safety](#backups-and-safety)).

### Edit-layer fields

The field names are configurable in **Settings → Layers & Fields**.

| Field | Type | Purpose | Example |
| --- | --- | --- | --- |
| `orig_vals` | String | One or more values to match. Comma-separated values and ranges are accepted. | `41, 42, 50-55` |
| `new_val` | Integer | Value written to matching cells. | `90` |
| `note` | String | Free-text note about the edit. | `Misclassified plantation` |
| `status` | String | Edit state. Options come from **Settings → General → Status Options**. | `Pending`, `Applied`, `Rejected`, `Restored` |

`pc_utils.update_vector_attributes()` also writes optional audit fields when they exist on the layer. Their names are read from `pc_settings.json` and default to:

| Field | Default name | Content |
| --- | --- | --- |
| Editor | `editor` | The **User Account Name** from settings. |
| Edit date | `edit_date` | Timestamp of the operation. |
| Edit summary | `edit_sum` | A summary of the cells changed, appended to any existing text and left-truncated to the field length. |

Only **selected** features are processed. Nothing is written to the raster until you run **Apply Codes** or **Restore**.

---

## Requirements

- **QGIS 3.10 or newer** (QGIS 3.x with its bundled Python 3, PyQt5, GDAL/OGR and NumPy).
- The `osgeo` Python bindings that ship with QGIS.
- A **local, file-based, single-band raster** that QGIS can open for update (GeoTIFF, COG, etc.). Remote WMS/WMTS layers and database rasters are not supported.
- Write permission on the raster file and its folder.

PixelCraft is developed and used inside the QGIS Python environment; it is not installed with `pip` and does not vendor its own GDAL.

---

## Installation

### From a folder (development)

Copy the `PixelCraft` folder from this repository into your QGIS profile's `python/plugins` directory, so that the folder itself is named `PixelCraft`:

| Platform | Typical location |
| --- | --- |
| Windows | `%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\PixelCraft` |
| macOS | `~/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins/PixelCraft` |
| Linux | `~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/PixelCraft` |

Then in QGIS open **Plugins → Manage and Install Plugins → Installed**, enable **PixelCraft**, and click its toolbar/menu entry. If it does not appear, restart QGIS.

### From a ZIP

Zip the `PixelCraft` folder so that `metadata.txt` is at the root of the archive, then use **Plugins → Manage and Install Plugins → Install from ZIP**.

### Dependencies

No extra packages are required beyond a normal QGIS installation. `numpy` and the GDAL Python bindings are used directly.

---

## Configuration

Open **PixelCraft → Settings** (or the **Settings** button in the dock). Settings are stored in `pc_settings.json` next to the plugin code and apply to the whole QGIS profile, not to an individual project.

### General

| Setting | Description |
| --- | --- |
| **User Account Name** | Written to the audit `editor` field. |
| **Backup Count** | Number of timestamped raster backups to keep. `0` disables backups. |
| **Status Options** | Comma-separated choices for the **Status** dropdown. |

### Layers & Fields

| Setting | Description |
| --- | --- |
| **Target Raster Layer** | The raster that will be modified. |
| **Source (Original) Raster** | An unedited copy used by **Restore** and **Difference Calc**. |
| **Vector (Editing) Layer** | The polygon layer that holds the edit instructions. |
| **Original Values Field** | Field containing values/ranges to match. |
| **New Value Field** | Field containing the replacement value. |
| **Note Field** | Optional free-text field. |
| **Status Field** | Field containing the edit status. |

### Behavior

| Setting | Description |
| --- | --- |
| **Automatically watch layers for file changes** | Starts the layer watcher when the dock opens. |

Because layer references are stored by **name**, renaming a layer in the QGIS project requires updating the matching setting. Keep the target and source rasters as separate layers (a duplicate of the original is the usual approach).

---

## Quick start

1. Add the raster you want to edit as **Target Raster Layer**.
2. Add an unedited copy of the same raster as **Source (Original) Raster**.
3. Add or create a polygon layer for your AOIs and add the fields listed above.
4. Configure all three layers and the field names in **Settings**.
5. Select the polygons to edit.
6. Click **Batch Edit**, fill in **Original Value(s)**, **New Value**, **Status**, and **Note**, then choose:
   - **Update Codes** — update the vector attributes only, or
   - **Apply Codes** — update the attributes *and* write the raster.
7. Use **Difference Calc** to review what changed, or **Restore** to undo an edit for the selected polygons.
8. Save the QGIS project. Raster edits are already on disk.

Example: to reclassify ESA WorldCover classes 41, 42 and 50–55 to class 90 inside a polygon, set `orig_vals = 41, 42, 50-55` and `new_val = 90`.

---

## Backups and safety

- Before writing, `backup_raster()` copies the target raster to a `backups` folder beside it, named `<raster>_<YYYYMMDD_HHMMSS>.<ext>`.
- Only the newest `backup_count` backups are kept.
- Backups are ordinary file copies; restore one manually if you need to roll back.
- **Apply Codes** and **Restore** write directly to the source file with GDAL. Work on a copy, keep the original source raster, and test on a small area first.
- Editing a COG in place is supported through GDAL's `IGNORE_COG_LAYOUT_BREAK=YES` open option, but it can rewrite large parts of the file and is slower than editing a plain GeoTIFF.

---

## Repository layout

```text
PixelCraft/
├── __init__.py                 # QGIS classFactory entry point
├── metadata.txt                # QGIS plugin metadata, menu group, tooltips
├── icon.png                    # Plugin icon
├── pc_plugin.py                # Plugin lifecycle: menu action, dock, cleanup
├── pc_config.py                # Load/save pc_settings.json and metadata.txt
├── pc_watch.py                 # QFileSystemWatcher-based raster reload service
├── pc_settings.json            # Persisted user settings
├── functions/
│   ├── pc_utils.py             # Backups, value parsing, masks, audit attributes
│   ├── pc_apply_codes.py       # Core raster write for selected polygons
│   ├── pc_batch_edit.py        # Batch Edit dialog and attribute update
│   ├── pc_restore.py           # Restore values from the source raster
│   ├── pc_difference_calc.py   # Polygonized target/source difference layer
│   ├── pc_inspector.py         # Cursor-following target/source pixel readout
│   ├── pc_add_selections.py    # Placeholder
│   └── pc_trace_pixel.py       # Placeholder
└── ui/
    ├── pc_dock.py              # Main dock widget and button wiring
    └── pc_settings_dialog.py   # Settings tabs
```

Suite-level documentation, the license, and the other plugins live at the repository root.

### How the pieces fit

- `pc_plugin.py` creates a **Craft** menu entry and a single **PixelCraft** dock action.
- `ui/pc_dock.py` builds the button grid, the inspector readout, and the watcher status. It activates the inspector map tool while the dock is visible.
- `pc_config.py` parses `metadata.txt` (for names/tooltips) and reads/writes `pc_settings.json`.
- `functions/pc_apply_codes.py` and `pc_restore.py` share the windowing, masking, and audit helpers in `functions/pc_utils.py`.
- `pc_watch.py` uses `QFileSystemWatcher` (no polling) and reloads the layer's data provider when the file changes.

---

## Known limitations

- **Band 1 only.** All reads and writes target the first raster band.
- **Local files only.** The watcher and writer require a real file path; WMS, WMTS, and database providers are rejected or skipped.
- **No in-plugin undo.** Rollback means restoring a backup or using **Restore** against the source raster.
- **Settings are global and name-based.** Layer names must match exactly; moving the plugin to another project means re-checking the settings.
- **Placeholders.** **Add Selections** and **Trace Pixel** are not implemented.
- **Audit fields are optional and name-based.** `editor`, `edit_date`, and `edit_sum` are only written when present; the summary is truncated from the left when it exceeds the field length.
- **No automated test suite.** Validate changes on a small raster before using them on production data.

---

## GeoLibre plugin suite (planned)

GeoLibre is a browser/desktop GIS with a TypeScript plugin API. PixelCraft is a natural fit for it, but the two environments differ in one important way: **GeoLibre's plugin API can read raster windows and add layers, but it does not expose a "write these pixels back to the COG" method.** The port therefore separates *planning and inspection* (fully client-side) from *authoritative raster writes* (QGIS today, an optional desktop sidecar later).

The proposed suite is one external GeoLibre plugin, **PixelCraft for GeoLibre**, with a right-side workbench panel and a toolbar menu containing:

- **Pixel Inspector** — sample target and source COG values under the cursor.
- **Edit Planner** — turn a selection into an edit recipe layer (`orig_vals`, `new_val`, `note`, `status`).
- **Difference View** — compare two COGs and render changed cells.
- **Trace Pixel** — flood-fill a connected region into a polygon.
- **Selections** — copy selected features into the edit layer.
- **Apply / Restore (optional)** — generate a new GeoTIFF or call a local sidecar; never silently pretend a remote COG was edited.

The full capability matrix, API mapping, data model, milestones, risks, and open questions are in **[geolibre/docs/GEOLIBRE_PLUGIN_SUITE_PLAN.md](../../geolibre/docs/GEOLIBRE_PLUGIN_SUITE_PLAN.md)**.

---

## Author

George Corea — [coreagc@gmail.com](mailto:coreagc@gmail.com)

Part of the **Craft** suite for QGIS. Licensed under the [MIT License](../../LICENSE).
