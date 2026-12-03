# FlickerCraft

**Compare layers by flickering them.**

FlickerCraft is a QGIS plugin in the **Craft** suite. It rapidly toggles layer visibility so differences between imagery dates, classifications, or map themes stand out. It is the QGIS equivalent of ERDAS Imagine's flicker tool, with saved sequences, keyboard shortcuts, and map-theme support.

## Features

- **Cycle multiple layers** in a fixed order.
- **Toggle a single layer** on and off for a before/after blink.
- **Include layer groups and map themes**, not just individual layers.
- **Adjustable interval** — control the flicker speed in seconds.
- **Layer filtering** by type (vector, raster, groups, themes) and text search.
- **Saved configurations** — write and load JSON flicker sequences.
- **Keyboard shortcuts** for manual stepping, pause, and resume.
- **Dock widget and toolbar action** for quick access.

## Requirements

- QGIS 3.16 or newer.
- Layers, groups, or map themes loaded in the project.

## Installation

### From a ZIP

1. Zip the `FlickerCraft` folder so that `metadata.txt` is at the root.
2. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Select the ZIP and enable **FlickerCraft**.

### From source

Copy the `FlickerCraft` folder into your QGIS profile's `python/plugins` directory, restart QGIS, and enable the plugin.

## Usage

1. Open the project containing the layers to compare.
2. Open **FlickerCraft** from the **Craft** menu or toolbar.
3. Choose the item type: **All Items**, **Vector Only**, **Raster Only**, **Groups Only**, or **Themes Only**.
4. Filter by name if needed.
5. Add items to the flicker sequence and arrange their order.
6. Set the interval and click **Start Flickering**.
7. Click **Stop Flickering** when finished.

### Comparison patterns

| Items in sequence | Behaviour |
| --- | --- |
| One | Toggles that item on and off against the layers below. |
| Two | Before/after comparison, such as two imagery dates. |
| Three or more | Cycles through the sequence in order. |
| Map themes | Switches between saved layer configurations. |

### Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| `Alt+1` … `Alt+9` | Toggle a configured layer, group, or theme. |
| `Alt+Left` / `Alt+Right` | Step backward or forward through the sequence. |
| `Alt+,` | Pause. |
| `Alt+.` | Resume. |
| `Alt+<` / `Alt+>` | Alternative backward/forward navigation. |

## Configuration files

Flicker sequences can be saved as JSON and reloaded later:

```json
{
  "toggle_interval": 0.7,
  "layers": [
    {
      "name": "Layer Name",
      "source": "C:/path/to/data.gpkg",
      "type": "vector"
    }
  ],
  "groups": [
    { "name": "Group Name", "type": "group" }
  ],
  "themes": [
    { "name": "Theme Name", "type": "theme" }
  ]
}
```

Environment variables such as `%USERPROFILE%` and `%APPDATA%` are expanded, so configurations can be shared between machines.

## How it works

```text
__init__.py
  └── flickercraft.py          # plugin lifecycle and flicker engine
        ├── menu.py                  # menu, toolbar, dock widget
        ├── layer_settings_dialog.py # sequence editor
        ├── settings_manager.py      # saved settings and UI state
        ├── io_handler.py            # JSON import/export
        ├── layer_widget_initializer.py
        ├── flicker_filter.py        # type/text filtering
        ├── flicker_dialog.py        # available-items viewer
        ├── flicker_fix.py           # emergency layer-list recovery
        └── utils.py                 # metadata and layer-tree helpers
```

FlickerCraft stores its own state in `flicker_settings.json` and restores the last sequence when the plugin opens.

## Troubleshooting

| Problem | Check |
| --- | --- |
| Layers missing from the list | Click **Refresh Layer List**. |
| Themes missing | Create at least one map theme in the Layers panel. |
| Flicker does not start | The sequence is not empty and the interval is greater than zero. |
| Layer visibility left off | Stop flickering before closing the project; FlickerCraft restores the sequence state on stop. |
| Saved config does not load | Paths exist and environment variables expand correctly. |

## License

MIT. See the repository [LICENSE](../../LICENSE).

## Author

George Corea — [coreagc@gmail.com](mailto:coreagc@gmail.com)

Originally developed for the NSW Department of Environment & Heritage and maintained by the VMR team at Remote Sensing and Reg Map Services, Science and Insights, NSW Department of Climate Change, Energy, the Environment and Water.
