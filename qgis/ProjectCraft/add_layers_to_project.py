"""
add_layers_to_project.py

Usage in QGIS Python Console example:
  import sys
  sys.path.append(r"C:/Path/To/Scripts")  # so Python can find this script
  from add_layers_to_project import add_layers_to_project
  add_layers_to_project(r"C:/Data/Deploy_Aid/tests/layers.json")

This script expects the JSON to have a structure like:
{
  "layers": [
    {
      "data_file": "path/to/data.ext",
      "qml_file":  "path/to/style.qml" or null,
      "layer_name": "NameInQGIS",
      "group_name": "TopLevel,SubGroup"
    },
    ...
  ]
}
"""

import os
import json

# Safely import QGIS modules with error handling
try:
    from qgis.core import QgsProject, QgsVectorLayer, QgsRasterLayer
    print("QGIS core modules imported successfully")
except ImportError as e:
    print(f"ERROR: Failed to import QGIS modules: {str(e)}")
    print("This script must be run within QGIS Python console")
    raise

# Import the debug logger if available
try:
    from .debug_window import debug_logger
except ImportError:
    try:
        from debug_window import debug_logger
    except ImportError:
        # Create a minimal fallback logger
        class FallbackLogger:
            def __init__(self):
                self.enabled = False
            def enable(self, status=True): self.enabled = status
            def is_enabled(self): return self.enabled
            def log(self, *args, **kwargs): pass
            def info(self, *args, **kwargs): pass
            def warning(self, *args, **kwargs): pass
            def error(self, *args, **kwargs): pass
            def pattern_match(self, *args, **kwargs): pass
            def exclusion_match(self, *args, **kwargs): pass
        debug_logger = FallbackLogger()

# Flag to control debug output
DEBUG_MODE = True

def set_debug_mode(mode):
    """Set debug output mode (True=verbose, False=minimal)"""
    global DEBUG_MODE
    DEBUG_MODE = mode
    debug_logger.enable(mode)

def debug_print(*args, **kwargs):
    """Print only if debug mode is enabled"""
    if DEBUG_MODE:
        message = " ".join(str(arg) for arg in args)
        debug_logger.info(message)
        print(*args, **kwargs)

def create_or_find_group(group_list):
    """
    group_list is something like ["Main", "Change_Raster"].
    We'll traverse the layer tree, creating subgroups as needed,
    and return the final subgroup node.
    """
    debug_print(f"Creating/finding group: {group_list}")
    root = QgsProject.instance().layerTreeRoot()
    current_group = root
    for group_part in group_list:
        existing_group = current_group.findGroup(group_part)
        if not existing_group:
            debug_print(f"Creating new group: {group_part}")
            existing_group = current_group.addGroup(group_part)
        else:
            debug_print(f"Found existing group: {group_part}")
        current_group = existing_group
    return current_group

def apply_qml_preserve_crs(layer, qml_file):
    """
    Apply QML style while preserving the layer's original CRS.
    """
    if not qml_file:
        debug_print("No QML file provided, skipping style application")
        return
    if not os.path.exists(qml_file):
        debug_logger.warning(f"QML file not found: {qml_file}")
        print(f"Warning: QML file not found: {qml_file}")
        return

    debug_print(f"Applying QML style: {qml_file}")
    original_crs = layer.crs()
    ok, msg = layer.loadNamedStyle(qml_file)
    if not ok:
        debug_logger.warning(f"Style application issue: {msg}")
        print(f"Warning applying style from {qml_file}: {msg}")
    layer.setCrs(original_crs)
    layer.triggerRepaint()

def expand_path(path):
    """
    Expand any environment variables in a path and return the absolute path.
    Useful for converting %appdata% to the actual path on Windows.
    """
    if not path:
        return path
        
    # Expand environment variables like %appdata%
    expanded_path = os.path.expandvars(path)
    
    # Convert to absolute path
    if not os.path.isabs(expanded_path):
        # If it's a relative path, make it relative to the plugin directory
        plugin_dir = os.path.dirname(os.path.abspath(__file__))
        expanded_path = os.path.join(plugin_dir, expanded_path)
        
    return os.path.normpath(expanded_path)

def add_layers_to_project(json_path):
    """
    Reads the JSON from 'json_path' and loads each layer into the current
    QGIS project, placing it into the group(s) specified by 'group_name'.
    """
    # Expand environment variables in path
    json_path = expand_path(json_path)
    
    debug_logger.info("-------------- Layer Loading Started --------------")
    debug_print(f"Adding layers from: {json_path}")
    if not os.path.exists(json_path):
        error_msg = f"JSON file not found: {json_path}"
        debug_logger.error(error_msg)
        print(f"Error: {error_msg}")
        return

    try:
        with open(json_path, 'r') as f:
            data = json.load(f)
            debug_logger.info(f"JSON file loaded successfully: {json_path}")
    except Exception as e:
        error_msg = f"Error loading JSON: {str(e)}"
        debug_logger.error(error_msg)
        print(error_msg)
        return

    layers_info = data.get("layers", [])
    debug_print(f"Found {len(layers_info)} layer(s) in JSON")

    for idx, lyr in enumerate(layers_info, 1):
        try:
            # Expand environment variables in paths
            data_file = expand_path(lyr.get("data_file"))
            qml_file = expand_path(lyr.get("qml_file"))
            layer_name = lyr.get("layer_name", os.path.basename(data_file))
            group_name = lyr.get("group_name", "")  # e.g. "Main,Change_Raster"
            
            debug_print(f"Processing layer {idx}/{len(layers_info)}: {layer_name}")
            debug_print(f"  - Data file: {data_file}")
            debug_print(f"  - QML file: {qml_file}")
            debug_print(f"  - Group: {group_name}")

            # Check file exists
            if not os.path.exists(data_file):
                error_msg = f"Data file not found: {data_file}"
                debug_logger.error(error_msg)
                print(f"ERROR: {error_msg}")
                continue

            # 1) Create the layer (vector vs. raster)
            ext = os.path.splitext(data_file)[1].lower()
            if ext in [".gpkg", ".shp"]:
                debug_print(f"Creating vector layer from: {data_file}")
                layer = QgsVectorLayer(data_file, layer_name, "ogr")
            else:
                debug_print(f"Creating raster layer from: {data_file}")
                layer = QgsRasterLayer(data_file, layer_name)

            if not layer.isValid():
                error_msg = f"Failed to load: {data_file}"
                debug_logger.error(error_msg)
                print(f"Failed to load: {data_file}")
                continue
            
            debug_print("Layer loaded successfully")

            # 2) Apply QML style (preserve CRS)
            apply_qml_preserve_crs(layer, qml_file)

            # 3) Insert into correct group
            if group_name:
                debug_print(f"Adding to group: {group_name}")
                group_list = [g.strip() for g in group_name.split(",")]
                group_node = create_or_find_group(group_list)
                added_layer = QgsProject.instance().addMapLayer(layer, False)
                group_node.insertLayer(-1, added_layer)
                debug_print(f"Layer added to group: {group_name}")
            else:
                # If no group specified, add to root
                debug_print(f"Adding to root (no group specified)")
                QgsProject.instance().addMapLayer(layer)
                debug_print(f"Layer added to root")
        except Exception as e:
            error_msg = f"ERROR processing layer: {str(e)}"
            debug_logger.error(error_msg)
            print(error_msg)
            if DEBUG_MODE:
                import traceback
                trace_msg = traceback.format_exc()
                debug_logger.error(trace_msg)

    debug_print("All layers processed.")
    debug_logger.info("-------------- Layer Loading Finished --------------")

# Create function to open debug window directly from scripts
def open_debug_window():
    """Open debug window from scripts"""
    try:
        from .debug_window import DebugWindow
    except ImportError:
        try:
            from debug_window import DebugWindow
        except ImportError:
            print("Error: Could not import DebugWindow")
            return None
    
    # Create and show non-modal debug window
    debug_window = DebugWindow()
    debug_window.setModal(False)
    debug_window.show()
    return debug_window

debug_print("add_layers_to_project.py loaded successfully")
