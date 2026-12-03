# MarkerCraft

**Systematic feature review with keyboard shortcuts.**

MarkerCraft is a QGIS plugin in the **Craft** suite. It turns a vector layer into a review queue: press a key to mark the current feature, optionally add a note, and jump to the next feature automatically. It is built for image interpretation, quality assurance, and data-verification work where every polygon must be checked and recorded.

## Features

- **Keyboard-driven marking** — apply attribute values and notes without leaving the map.
- **Automatic navigation** — advances to the next unprocessed feature.
- **Progress tracking** — dock widget shows completed, remaining, and per-value counts.
- **Custom notes** — free text or predefined dropdown options.
- **MGRS capture** — `Alt+M` + click copies an MGRS coordinate (falls back to lat/long if `mgrs` is unavailable).
- **Web-map integration** — open the current location in configurable services such as Wayback or Google Maps.
- **Visual status** — green/red tool indicator and a progress bar.
- **Debug logging** — optional detailed messages in the QGIS log panel.

## Requirements

- QGIS 3.16 or newer.
- A vector layer with the fields referenced in `settings.json`.
- Optional: the `mgrs` Python package for MGRS coordinates.

### Installing `mgrs`

Use the OSGeo Shell that ships with QGIS so the package lands in QGIS's Python environment:

```bash
python -m ensurepip --upgrade
python -m pip install mgrs
python -c "import mgrs; print(mgrs.__version__)"
```

If `mgrs` is missing, MarkerCraft falls back to latitude/longitude.

## Installation

### From a ZIP

1. Zip the `MarkerCraft` folder so that `metadata.txt` is at the root.
2. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Select the ZIP and enable **MarkerCraft**.

### From source

Copy the `MarkerCraft` folder into your QGIS profile's `python/plugins` directory, restart QGIS, and enable the plugin.

## Usage

1. Configure the layer and fields in `settings.json`.
2. Activate **MarkerCraft** from the **Craft** menu or toolbar. The status dot must be green.
3. Use the keyboard shortcuts to mark features.
4. Enter a note when prompted, or choose a predefined option.
5. MarkerCraft advances to the next unprocessed feature.

### Default shortcuts

| Shortcut | Action |
| --- | --- |
| `Alt+Y` | Mark as `y` and add a custom note. |
| `Alt+N` | Mark as `n` and choose a predefined note. |
| `Alt+U` | Mark as `u` without a note. |
| `Alt+<` | Previous feature. |
| `Alt+>` | Next feature. |
| `Alt+Z` / `Alt+X` | Previous / next feature (global shortcuts). |
| `Alt+M` + click | Capture an MGRS coordinate at the clicked point. |
| `Alt+B` | Zoom the current feature to the default scale. |
| `Alt+E` | Open the current location in the configured web map. |

### Dock widget

| Control | Purpose |
| --- | --- |
| **Status indicator** | Green when the tool is active; click to toggle. |
| **Save / Load** | Save or load a settings JSON file. |
| **Settings** | Edit `settings.json` in the system editor. |
| **Help** | Show the shortcut reference. |
| **Debug** | Toggle detailed logging. |
| **Progress bar** | Percentage of features processed. |
| **Counts** | Number of features per tracked value. |

## Configuration

`settings.json` controls the layer, fields, shortcuts, notes, and web maps:

```json
{
  "layer_settings": {
    "layer_name": "cvmsre",
    "name_field": "IsClearing",
    "notes_field": "Notes"
  },
  "tool_settings": {
    "zoom_scale": 10000,
    "debug_mode": true,
    "tool_name": "MarkerCraft",
    "help_text": "Use the following key combinations to mark features:"
  },
  "web_urls": {
    "wayback": "https://livingatlas.arcgis.com/wayback/#active=12428&mapCenter={lon}%2C{lat}%2C18",
    "google_maps": "https://www.google.com.au/maps/place/{lat_dms}%22S+{lon_dms}%22E/@{lat},{lon},18z"
  },
  "key_bindings": [
    {
      "key": "alt+y",
      "action": "mark_text",
      "field1": "y",
      "field2": "user_input",
      "instruction": "Mark as 'y' and add notes"
    },
    {
      "key": "alt+e",
      "action": "open_web_page",
      "web_page": "wayback",
      "instruction": "Open current location in web browser"
    }
  ],
  "filter_list": ["y", "n", "u"]
}
```

### Note types

For `mark_text` actions, `field2` accepts:

- `"user_input"` — prompt for free text.
- `["option1", "option2"]` — dropdown of predefined notes.
- `null` — no note.

### Web URL placeholders

- `{lat}`, `{lon}` — decimal degrees.
- `{lat_dms}`, `{lon_dms}` — degrees/minutes/seconds.

## How it works

```text
__init__.py
  └── plugin_main.py       # lifecycle, actions, shortcuts
        ├── settings_manager.py  # settings.json
        ├── ui_manager.py        # dock widget, progress, counts
        ├── feature_manager.py   # feature iteration and attribute writes
        ├── map_tool.py          # map click handling
        ├── marker.py            # marker tool state
        ├── coordinate_utils.py  # MGRS and lat/long helpers
        └── google_earth.py      # web-map link building
```

## Troubleshooting

| Problem | Check |
| --- | --- |
| Keys do nothing | The map canvas has focus and the status dot is green. |
| Features not loading | The layer name in `settings.json` matches the QGIS layer exactly. |
| MGRS not working | Install `mgrs` in QGIS's Python environment. |
| Settings changes ignored | Restart the plugin after editing `settings.json` directly. |
| Wrong field updated | Verify `name_field` and `notes_field` in `settings.json`. |

## License

MIT. See the repository [LICENSE](../../LICENSE).

## Author

George Corea — [coreagc@gmail.com](mailto:coreagc@gmail.com)

Originally developed for the NSW Department of Environment & Heritage and maintained by the VMR team at Remote Sensing and Reg Map Services, Science and Insights, NSW Department of Climate Change, Energy, the Environment and Water.
