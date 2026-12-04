# Graph Report - Remote_Sensing_Crafter  (2026-12-05)

## Corpus Check
- 113 files · ~86,472 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 7 file(s) not represented in the graph (top: .tif 3, (none) 2, .geolibre 1)

## Summary
- 1625 nodes · 2931 edges · 93 communities (45 shown, 48 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 106 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- QGIS: MarkerCraft Feature Manager
- QGIS: MarkerCraft Settings Dialog
- QGIS: FlickerCraft I/O & Settings
- QGIS: Path & Coordinate Helpers
- QGIS: MarkerCraft Map Tool
- QGIS: MarkerCraft Core & Entrypoint
- QGIS: FlickerCraft Layer Settings
- GeoLibre: FlickerCraft Plugin
- GeoLibre: GridCraft Plugin
- GeoLibre: PixelCraft Plugin
- GeoLibre: ProjectCraft & Lifecycle
- QGIS: MarkerCraft Circle Marker Tool
- QGIS: FlickerCraft Layer Filter Dialogs
- GeoLibre: Host App API
- QGIS: MarkerCraft Plugin Entrypoint
- QGIS: GridCraft UI & Plugin
- QGIS: MarkerCraft UI Manager
- QGIS: PixelCraft GDAL Apply & Restore
- GeoLibre: MarkerCraft Plugin
- QGIS: FlickerCraft Menu & GUI
- QGIS: FlickerCraft Sequence Controls
- QGIS: PixelCraft Plugin & Watcher
- QGIS: PixelCraft Inspector Dock
- QGIS: ProjectCraft Debug Window
- QGIS: ProjectCraft Debug Logger
- QGIS: ProjectCraft Map Themes
- GeoLibre: Plugin Contract Types
- QGIS: MarkerCraft Coordinate Utils
- QGIS: PixelCraft Function Entrypoints
- QGIS: ProjectCraft Plugin Entrypoint
- QGIS: ProjectCraft Layer Manager
- QGIS: ProjectCraft Layer & QML Loader
- GeoLibre: TypeScript Config
- QGIS: ProjectCraft Theme Saver
- QGIS: GridCraft Vector Grid Creator
- QGIS: GridCraft Plugin & CRS
- QGIS: GridCraft Settings Manager
- QGIS: ProjectCraft Layer Dialog
- GeoLibre: Suite & AVIRIS-3 Workflow
- QGIS: ProjectCraft Folder & JSON Loader
- GeoLibre: Package Metadata
- QGIS: Google Earth & Grid Settings
- QGIS: GridCraft Metadata Helper
- GeoLibre: Desktop Install & Launch
- QGIS: PixelCraft Docs & Metadata
- GeoLibre: Plugin Registry Exports
- GeoLibre: Packaging & ZIP CRC
- QGIS: GridCraft & PixelCraft Config UI
- QGIS: PixelCraft Batch Edit Dialog
- GeoLibre: Build & Host Loader Tests
- GeoLibre: Load Test Harness
- QGIS: FlickerCraft Metadata Reader
- QGIS: GridCraft Scale Calculator
- QGIS: MarkerCraft Coordinate Class
- GeoLibre: Architecture & Edit Recipe
- GeoLibre: NPM Scripts
- QGIS: FlickerCraft Docs & Metadata
- QGIS: ProjectCraft README Dialog
- QGIS: ProjectCraft Add-Layers Logger
- QGIS: ProjectCraft Docs & Metadata
- QGIS: GridCraft Docs & Metadata
- QGIS: MarkerCraft Docs & Metadata
- GeoLibre: ZIP Smoke Tests
- QGIS: FlickerCraft Layer View Dialog
- QGIS: FlickerCraft Widget Recovery
- QGIS: FlickerCraft Shortcut Labels
- QGIS: PixelCraft Settings Dialog
- QGIS: ProjectCraft Theme Logger
- Root: Suite & QGIS Workflow
- QGIS: PixelCraft Plugin Icon
- QGIS: FlickerCraft Plugin Icon
- QGIS: ProjectCraft Plugin Icon
- QGIS: GridCraft Plugin Icon
- QGIS: MarkerCraft Plugin Icon
- QGIS: ProjectCraft Show Debug
- GeoLibre: SLATS Grid Review Workflow

## God Nodes (most connected - your core abstractions)
1. `FlickerCraft` - 57 edges
2. `UIManager` - 57 edges
3. `FeatureManager` - 50 edges
4. `AppAPI` - 37 edges
5. `MarkerMapTool` - 30 edges
6. `SettingsDialog` - 30 edges
7. `LayerSettingsDialog` - 28 edges
8. `el()` - 27 edges
9. `MarkerCraftPlugin` - 26 edges
10. `SettingsManager` - 24 edges

## Surprising Connections (you probably didn't know these)
- `FlickerCraft` --implements--> `FlickerCraft (QGIS)`  [EXTRACTED]
  qgis/FlickerCraft/flickercraft.py → README.md
- `GridCraft` --implements--> `GridCraft (QGIS)`  [EXTRACTED]
  qgis/GridCraft/gridcraft.py → README.md
- `MarkerCraftPlugin` --implements--> `MarkerCraft (QGIS)`  [EXTRACTED]
  qgis/MarkerCraft/plugin_main.py → README.md
- `PixelCraftPlugin` --implements--> `PixelCraft (QGIS)`  [EXTRACTED]
  qgis/PixelCraft/pc_plugin.py → README.md
- `ProjectCraftPlugin` --implements--> `ProjectCraft (QGIS)`  [EXTRACTED]
  qgis/ProjectCraft/plugin.py → README.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Five-Plugin Craft Suite** — readme_pixelcraft, readme_gridcraft, readme_flickercraft, readme_markercraft, readme_projectcraft [EXTRACTED 1.00]
- **PixelCraft Read-Only Planning and Write Bridge Flow** — docs_geolibre_plugin_suite_plan_edit_planner, docs_geolibre_plugin_suite_plan_pixelcraft_edits_layer, docs_geolibre_plugin_suite_plan_pixelcraft_edit_recipe, docs_geolibre_plugin_suite_plan_write_bridge_options [EXTRACTED 1.00]
- **AVIRIS-3 dNBR Grid-First Review Pipeline** — geolibre_readme_projectcraft, geolibre_readme_gridcraft, geolibre_readme_flickercraft, geolibre_readme_markercraft, geolibre_readme_pixelcraft, geolibre_examples_aviris_3_test_summary_grid_first_workflow [EXTRACTED 1.00]
- **Craft Suite QGIS Plugins** — qgis_pixelcraft_readme_pixelcraft, qgis_flickercraft_readme_flickercraft, qgis_gridcraft_readme_gridcraft, qgis_markercraft_readme_markercraft, qgis_projectcraft_readme_projectcraft [EXTRACTED 1.00]
- **PixelCraft Raster Editing and Audit Workflow** — qgis_pixelcraft_readme_pixel_inspector, qgis_pixelcraft_readme_batch_edit, qgis_pixelcraft_readme_apply_codes, qgis_pixelcraft_readme_restore, qgis_pixelcraft_readme_difference_calc [EXTRACTED 1.00]
- **ProjectCraft Manifest Discovery and Loading Flow** — qgis_projectcraft_readme_layer_config_json, qgis_projectcraft_readme_pattern_discovery, qgis_projectcraft_build_json, qgis_projectcraft_add_layers_to_project, qgis_projectcraft_readme_qml_styling [EXTRACTED 1.00]
- **FlickerCraft Layer Visibility Toggling Metaphor** — qgis_flickercraft_icon_isometric_layer_stack, qgis_flickercraft_icon_eye_visibility_symbol, qgis_flickercraft_icon_power_toggle_badge, qgis_flickercraft_icon_layer_flicker_metaphor [INFERRED 0.85]

## Communities (93 total, 48 thin omitted)

### Community 2 - "QGIS: FlickerCraft I/O & Settings"
Cohesion: 0.06
Nodes (6): IOHandler, SettingsManager, expand_portable_path(), get_layer_tree_groups(), get_map_themes(), get_portable_path()

### Community 3 - "QGIS: Path & Coordinate Helpers"
Cohesion: 0.07
Nodes (16): open_in_google_earth_app(), convert_to_platform_path(), expand_path(), FallbackLogger, main(), add_layer(), normalize_path(), replace_variables() (+8 more)

### Community 7 - "GeoLibre: FlickerCraft Plugin"
Cohesion: 0.18
Nodes (33): applyFrame(), FlickerState, installKeyboard(), layers(), Mode, mount(), originalVisibility, refreshLayers() (+25 more)

### Community 8 - "GeoLibre: GridCraft Plugin"
Cohesion: 0.11
Nodes (29): applyScale(), cellSizeDegrees(), createGrid(), fillSelect(), GridState, layers(), refreshSources(), sourceBounds() (+21 more)

### Community 9 - "GeoLibre: PixelCraft Plugin"
Cohesion: 0.13
Nodes (30): addSelection(), applyBatch(), compareView(), editFeatures(), exportRecipe(), fillSelect(), layerName(), layers() (+22 more)

### Community 10 - "GeoLibre: ProjectCraft & Lifecycle"
Cohesion: 0.09
Nodes (27): Mounted, Mounted, Mounted, Mounted, addLayers(), addOne(), clearLog(), createGroup() (+19 more)

### Community 11 - "QGIS: MarkerCraft Circle Marker Tool"
Cohesion: 0.10
Nodes (4): MarkerTool, expand_circle(), animate_circle(), create_circle_points()

### Community 12 - "QGIS: FlickerCraft Layer Filter Dialogs"
Cohesion: 0.13
Nodes (7): apply_layer_filter(), filter_by_category(), get_filtered_layers(), _populate_available_layers_list(), find_suitable_container(), initialize_available_layers_list(), populate_available_layers_list()

### Community 17 - "QGIS: PixelCraft GDAL Apply & Restore"
Cohesion: 0.19
Nodes (11): _process_raster_update(), _update_raster_for_feature_optimized(), _find_changed_codes(), _process_raster_restore(), _restore_raster_for_feature(), run_restore(), backup_raster(), create_mask_for_chunk() (+3 more)

### Community 18 - "GeoLibre: MarkerCraft Plugin"
Cohesion: 0.17
Nodes (24): applyAndAdvance(), coerce(), currentFeature(), fieldKeys(), fillSelect(), isReviewed(), jumpToSelection(), layers() (+16 more)

### Community 21 - "QGIS: PixelCraft Plugin & Watcher"
Cohesion: 0.11
Nodes (3): classFactory(), PixelCraftPlugin, LayerWatcher

### Community 26 - "QGIS: ProjectCraft Map Themes"
Cohesion: 0.11
Nodes (5): MapThemeManager, standalone_load_themes(), standalone_save_themes(), standalone_view_themes(), view_map_theme_file()

### Community 27 - "GeoLibre: Plugin Contract Types"
Cohesion: 0.10
Nodes (12): CogOptions, GeoLibrePlugin, LayerSummary, MapClickEvent, MapLike, PanelRegistration, PluginManifest, RasterWindowOptions (+4 more)

### Community 28 - "QGIS: MarkerCraft Coordinate Utils"
Cohesion: 0.11
Nodes (8): convert_to_mgrs(), format_as_mgrs(), format_dms_coordinate(), format_google_maps_url(), format_wayback_url(), get_coordinate_transform(), get_mgrs_from_canvas_point(), transform_point()

### Community 29 - "QGIS: PixelCraft Function Entrypoints"
Cohesion: 0.17
Nodes (7): run_add_selections(), run_apply_codes(), run_batch_edit(), _apply_styling(), _calculate_differences_optimized(), run_difference_calc(), run_trace_pixel()

### Community 32 - "QGIS: ProjectCraft Layer Manager"
Cohesion: 0.13
Nodes (5): LayerManager, expand_path(), load_from_json(), run_plugin(), open_readme_editor()

### Community 33 - "QGIS: ProjectCraft Layer & QML Loader"
Cohesion: 0.16
Nodes (6): add_layers_to_project(), apply_qml_preserve_crs(), create_or_find_group(), debug_print(), expand_path(), set_debug_mode()

### Community 34 - "GeoLibre: TypeScript Config"
Cohesion: 0.11
Nodes (17): compilerOptions, esModuleInterop, isolatedModules, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+9 more)

### Community 35 - "QGIS: ProjectCraft Theme Saver"
Cohesion: 0.16
Nodes (6): main(), save_map_themes_to_file(), save_themes_dialog(), expand_path(), load_map_themes_from_file(), save_map_themes_to_file()

### Community 36 - "QGIS: GridCraft Vector Grid Creator"
Cohesion: 0.18
Nodes (5): clip_grid_layer(), create_grid(), generate_row_label(), pad_label(), save_grid()

### Community 40 - "GeoLibre: Suite & AVIRIS-3 Workflow"
Cohesion: 0.17
Nodes (15): examples/craft-test.geolibre, GeoLibre External Plugin Contract, AVIRIS-3 dNBR Wildfire Dataset, geolibre/examples/aviris-dnbr-test.geolibre.json, AVIRIS-3 Preparation Scripts & Manifest, AVIRIS-3 dNBR Grid-First Workflow, examples/aviris-dnbr-test.geolibre, FlickerCraft (GeoLibre) (+7 more)

### Community 45 - "GeoLibre: Package Metadata"
Cohesion: 0.17
Nodes (14): description, devDependencies, esbuild@^0.25.0, jsdom@^31.0.1, tsx@^4.19.2, typescript@^5.7.2, name, private (+6 more)

### Community 46 - "QGIS: Google Earth & Grid Settings"
Cohesion: 0.19
Nodes (3): open_in_google_earth(), GEPointTool, send_to_google_earth()

### Community 47 - "QGIS: GridCraft Metadata Helper"
Cohesion: 0.19
Nodes (6): get_description(), get_help_text(), get_metadata_path(), get_plugin_name(), get_version(), read_metadata()

### Community 48 - "GeoLibre: Desktop Install & Launch"
Cohesion: 0.15
Nodes (7): root, target, zipRoot, zips, candidates, project, root

### Community 49 - "QGIS: PixelCraft Docs & Metadata"
Cohesion: 0.14
Nodes (14): Remote Sensing Crafter: PixelCraft (v1.1.0), qgisMinimumVersion=3.10, ReCode (original plugin name), Apply Codes, backup_raster() timestamped backups, Batch Edit, Difference Calc, PixelCraft for GeoLibre (planned TypeScript plugin suite) (+6 more)

### Community 50 - "GeoLibre: Plugin Registry Exports"
Cohesion: 0.15
Nodes (6): plugin, plugin, plugin, plugin, plugin, plugins

### Community 51 - "GeoLibre: Packaging & ZIP CRC"
Cohesion: 0.18
Nodes (9): checksums, distRoot, ids, root, zipRoot, crc32(), CRC_TABLE, createZip() (+1 more)

### Community 54 - "GeoLibre: Build & Host Loader Tests"
Cohesion: 0.18
Nodes (8): outRoot, pluginIds, root, SKIP, loaderPath, root, zipRoot, zips

### Community 55 - "GeoLibre: Load Test Harness"
Cohesion: 0.20
Nodes (6): activate(), createHost(), dom, feature(), results, root

### Community 57 - "QGIS: GridCraft Scale Calculator"
Cohesion: 0.20
Nodes (3): adjust_grid_size_from_raster(), calculate_optimal_grid_size(), format_map_info()

### Community 59 - "GeoLibre: Architecture & Edit Recipe"
Cohesion: 0.22
Nodes (10): Craft for GeoLibre - Plugin Suite Plan, Difference View, Edit Planner, GeoLibre Plugin API, Layered Raster Reading Strategy, Pixel Inspector, pixelcraft-edit-recipe v1, PixelCraft Edits GeoJSON Layer (+2 more)

### Community 60 - "GeoLibre: NPM Scripts"
Cohesion: 0.18
Nodes (11): scripts, build, hosttest, install:desktop, launch, loadtest, package, smoke (+3 more)

### Community 61 - "QGIS: FlickerCraft Docs & Metadata"
Cohesion: 0.18
Nodes (11): Remote Sensing Crafter plugin_menu_group, Remote Sensing Crafter: FlickerCraft (v2.3.0), qgisMinimumVersion=3.16, Craft suite, ERDAS Imagine flicker tool, FlickerCraft, JSON flicker sequences, QGIS 3.16 or newer (+3 more)

### Community 66 - "QGIS: ProjectCraft Docs & Metadata"
Cohesion: 0.22
Nodes (9): Map themes, Remote Sensing Crafter: ProjectCraft (v1.3.0), qgisMinimumVersion=3.16, Map theme management, Nested layer groups, Pattern-based discovery ([code], [era]), ProjectCraft, QGIS 3.16 or newer (+1 more)

### Community 67 - "QGIS: GridCraft Docs & Metadata"
Cohesion: 0.22
Nodes (9): Remote Sensing Crafter: GridCraft (v1.1.0), qgisMinimumVersion=3.0, Alphabetic row and numeric column labels, GridCraft, Output formats (Shapefile, GeoPackage, GeoJSON, KML, MapInfo), Polygon boundary clipping, QGIS 3.0 or newer, QgsVectorFileWriter (+1 more)

### Community 68 - "QGIS: MarkerCraft Docs & Metadata"
Cohesion: 0.22
Nodes (9): Remote Sensing Crafter: MarkerCraft (v2.1.0), qgisMinimumVersion=3.16, MarkerCraft, mgrs Python package / MGRS coordinate capture, plugin_main.py, QGIS 3.16 or newer, settings.json, Keyboard shortcuts (Alt+Y/N/U, Alt+</>, Alt+Z/X, Alt+M, Alt+B, Alt+E) (+1 more)

### Community 70 - "GeoLibre: ZIP Smoke Tests"
Cohesion: 0.25
Nodes (6): distRoot, failures, ids, root, zipRoot, listZipEntries()

### Community 73 - "QGIS: FlickerCraft Shortcut Labels"
Cohesion: 0.25
Nodes (3): update_shortcut_labels(), get_shortcut_display(), get_shortcut_key()

### Community 79 - "Root: Suite & QGIS Workflow"
Cohesion: 0.39
Nodes (8): FlickerCraft (QGIS), GridCraft (QGIS), MarkerCraft (QGIS), PixelCraft (QGIS), ProjectCraft (QGIS), QGIS Stream (Python / PyQt5 Plugin Suite), QGIS Remote Sensing Workflow, Remote Sensing Crafter

### Community 83 - "QGIS: PixelCraft Plugin Icon"
Cohesion: 0.33
Nodes (6): Coordinate Sampling Crosshair Target, PixelCraft QGIS Plugin Icon, Geospatial Location Pin Marker, Connected Spectral or Feature Node Indicators, Raster Pixel Grid with Green Highlighted Cells, Curved Processing Arrow

### Community 84 - "QGIS: FlickerCraft Plugin Icon"
Cohesion: 0.60
Nodes (5): Eye Visibility Symbol with Green Iris and Vertical Toggle Bar, FlickerCraft Icon, Isometric Stack of Three Map Layers (Cream and Emerald Green), Rapid Layer Toggling and Visual Comparison Metaphor, Circular Power/Toggle Switch Badge on Layer Stack

### Community 85 - "QGIS: ProjectCraft Plugin Icon"
Cohesion: 0.40
Nodes (5): Stacked Cylindrical Spatial Database Icon, ProjectCraft Icon (Stacked GIS Map Layers, Location Pin, and Database Cylinder), Location Pin Map Marker, Stacked Isometric Green-and-White GIS Map Layers, Vector Road Lines and Circular Point Markers

### Community 87 - "QGIS: GridCraft Plugin Icon"
Cohesion: 0.67
Nodes (4): Dark Green Rounded Square Frame, GridCraft Icon (Dark green rounded-square badge with white map grid and central location pin), Central White Location Pin Marker, White Spatial Map Block Grid

### Community 88 - "QGIS: MarkerCraft Plugin Icon"
Cohesion: 0.67
Nodes (4): MarkerCraft Plugin Icon (Minimalist dark-blue line-art logo featuring a hollow-ringed map location pin above a winding dashed S-curve path/road on a white background), Map Location Pin (Outlined teardrop marker with concentric inner circle), MarkerCraft QGIS Plugin Branding, Winding Path / Route (S-shaped road with solid borders and dashed centerline)

## Knowledge Gaps
- **56 isolated node(s):** `QGIS Remote Sensing Workflow`, `Difference View`, `Trace Pixel (Deferred)`, `Raster Write Bridge Options`, `examples/craft-test.geolibre` (+51 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 761 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **48 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `QGIS Stream (Python / PyQt5 Plugin Suite)` connect `Root: Suite & QGIS Workflow` to `QGIS: Path & Coordinate Helpers`?**
  _High betweenness centrality (0.346) - this node is a cross-community bridge._
- **Are the 6 inferred relationships involving `FlickerCraft` (e.g. with `LayerViewDialog` and `IOHandler`) actually correct?**
  _`FlickerCraft` has 6 INFERRED edges - model-reasoned connections that need verification._
- **What connects `QGIS Remote Sensing Workflow`, `Difference View`, `Trace Pixel (Deferred)` to the rest of the system?**
  _56 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `QGIS: MarkerCraft Feature Manager` be split into smaller, more focused modules?**
  _Cohesion score 0.05924978687127025 - nodes in this community are weakly interconnected._
- **Why does `GeoLibre Stream (TypeScript Plugin Suite)` connect `GeoLibre: Suite & AVIRIS-3 Workflow` to `GeoLibre: Architecture & Edit Recipe`, `GeoLibre: Host App API`, `Root: Suite & QGIS Workflow`?**
  _High betweenness centrality (0.343) - this node is a cross-community bridge._
- **Are the 3 inferred relationships involving `UIManager` (e.g. with `MarkerTool` and `MarkerCraftPlugin`) actually correct?**
  _`UIManager` has 3 INFERRED edges - model-reasoned connections that need verification._
- **Should `QGIS: MarkerCraft Settings Dialog` be split into smaller, more focused modules?**
  _Cohesion score 0.05673758865248227 - nodes in this community are weakly interconnected._