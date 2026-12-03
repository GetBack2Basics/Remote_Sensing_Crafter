# ProjectCraft

**Repeatable QGIS project setup from a JSON manifest.**

ProjectCraft is a QGIS plugin in the **Craft** suite. It loads a standard set of layers with assigned QML styles and layer groups from a JSON file, so every project starts with the same structure. It can also scan a data folder to generate the manifest, manage map themes, and show detailed debug output when a pattern does not match.

## Features

- **Manifest-driven layer loading** — paths, styles, names, and groups come from JSON.
- **Pattern-based discovery** — find files by tile code, era/year, or wildcard.
- **QML styling** — apply a style file per layer.
- **Nested groups** — comma-separated group names create nested layer groups.
- **Map theme management** — save, load, and inspect map themes.
- **Environment variables** — `%APPDATA%`, `%USERPROFILE%`, `$HOME`, and similar variables expand in paths.
- **Debug window** — full log, pattern-matching detail, auto-scroll, word wrap, and log export.
- **Built-in documentation** — view and edit the plugin README from QGIS.

## Requirements

- QGIS 3.16 or newer.
- A data folder containing the layers to load.
- A `layer_config.json` manifest describing the patterns.
- QML style files referenced by the manifest (optional).

## Installation

### From a ZIP

1. Zip the `ProjectCraft` folder so that `metadata.txt` is at the root.
2. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Select the ZIP and enable **ProjectCraft**.

### From source

Copy the `ProjectCraft` folder into your QGIS profile's `python/plugins` directory, restart QGIS, and enable the plugin.

## Usage

1. Create or select a `layer_config.json` manifest.
2. Open **ProjectCraft** from the **Craft** menu or toolbar.
3. Choose the data folder, the manifest, and the output layer list.
4. Optionally enter a tile code and era/year for the `[code]` and `[era]` placeholders.
5. Click **Generate Layer List**.
6. Click **Load Layers** to add the matched layers, styles, and groups to the project.

### Dialog

| Section | Purpose |
| --- | --- |
| **Data list** | JSON manifest defining patterns for layer detection. |
| **Layer list** | Output JSON file containing the detected layers. |
| **Data Folder** | Folder to scan. |
| **Key 1** | Primary identifier, usually a tile code. |
| **Key 2** | Secondary identifier, usually an era or year. |
| **Generate Layer List** | Write the matched layers to the output JSON. |
| **Load Layers** | Add the layers from the output JSON to QGIS. |
| **Map Themes** | Save, load, or view map themes. |
| **Debug** | Toggle detailed logging and open the debug window. |

## Manifest format

`layer_config.json` describes how to find and style layers:

```json
{
  "layer_configs": [
    {
      "pattern": "*[code]_e[era]*.gpkg",
      "qml": "AOI.qml",
      "layer_name": "AOI",
      "group_name": "SLATS"
    },
    {
      "pattern": "*[code]_e[era]*_xe6m5*.shp",
      "qml": "AI.qml",
      "layer_name": "AI",
      "group_name": "SLATS"
    }
  ]
}
```

| Field | Meaning |
| --- | --- |
| `pattern` | File pattern with `[code]` and `[era]` placeholders. |
| `qml` | Style file to apply, or `null`. |
| `layer_name` | Display name in QGIS. |
| `group_name` | Group path; commas create nested groups. |
| `take_first` | Use only the first match (optional). |
| `exclusions` | Patterns to exclude (optional). |
| `date_extraction` | Rules for dated files (optional). |

The generated layer list looks like this:

```json
{
  "layers": [
    {
      "data_file": "C:/path/to/data.gpkg",
      "qml_file": "C:/path/to/style.qml",
      "layer_name": "Layer Name",
      "group_name": "Group,SubGroup"
    }
  ]
}
```

## Cross-platform paths

- Use forward slashes (`/`) in patterns, even on Windows.
- Prefer relative patterns such as `*.shp` over absolute paths.
- Use environment variables for absolute paths:
  - Windows: `%APPDATA%/QGIS/...`
  - Linux/macOS: `$HOME/.local/share/QGIS/...`
- Linux and macOS are case-sensitive; keep pattern casing consistent.

## How it works

```text
__init__.py
  └── plugin.py             # lifecycle, menu, toolbar
        ├── plugin_main.py        # run/load entry points
        ├── layer_manager.py      # main dialog
        ├── add_layers_to_project.py  # layer loading and styling
        ├── build_json.py         # manifest generation from a folder
        ├── theme_manager.py      # map themes
        ├── save_themes.py        # theme export
        ├── debug_window.py       # debug log viewer
        ├── path_utils.py         # environment-variable path handling
        └── readme_editor.py      # built-in documentation viewer
```

## Standalone use

The loading and manifest-generation modules can be used from Python:

```python
from add_layers_to_project import add_layers_to_project
add_layers_to_project("C:/path/to/layers.json")

import sys
sys.path.append("C:/path/to/ProjectCraft")
from build_json import main as build_json_main
sys.argv = [
    "build_json.py", "--folder", "C:/Data", "--code", "t55hfc",
    "--era", "2425", "--output", "layers.json"
]
build_json_main()
```

## Troubleshooting

| Problem | Check |
| --- | --- |
| No layers found | The data folder is correct and the pattern placeholders match the filenames. |
| Styles not applied | The QML path resolves and the file is valid. |
| Wrong group nesting | `group_name` uses commas between levels, for example `SLATS,2024`. |
| Manifest not found | The path uses forward slashes or expanded environment variables. |
| Unexpected matches | Add `exclusions` or use `take_first`. |

## License

MIT. See the repository [LICENSE](../../LICENSE).

## Author

George Corea — [coreagc@gmail.com](mailto:coreagc@gmail.com)

Originally developed for the NSW Department of Environment & Heritage and maintained by the VMR team at Remote Sensing and Reg Map Services, Science and Insights, NSW Department of Climate Change, Energy, the Environment and Water.
