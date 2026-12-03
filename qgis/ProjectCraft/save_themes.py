# -*- coding: utf-8 -*-
"""
Independent script to save map themes to a JSON file.
Fixed isVisible as boolean attribute.
"""

print("DEBUG: save_themes.py loaded successfully")

import os
import json
import traceback as tb
from qgis.core import QgsProject, QgsMapThemeCollection
from qgis.PyQt.QtWidgets import QFileDialog, QMessageBox
from qgis.PyQt.QtCore import QSettings
from qgis.utils import iface

def save_map_themes_to_file(file_path):
    """Save all QGIS map themes to a JSON file with corrected visibility handling."""
    print("DEBUG: Entering save_map_themes_to_file")
    try:
        print(f"DEBUG: Saving to: {file_path}")
        iface.messageBar().pushInfo("Theme Saver", f"Saving to: {file_path}")
        
        theme_collection = QgsProject.instance().mapThemeCollection()
        if not theme_collection:
            print("DEBUG: No map theme collection found.")
            return False, "No map theme collection found."
        
        theme_names = theme_collection.mapThemes()
        print(f"DEBUG: Found {len(theme_names)} themes: {theme_names}")
        
        themes_data = {}
        print(f"DEBUG: themes_data initialized as: {type(themes_data)}")
        
        for theme_name in theme_names:
            print(f"DEBUG: Processing theme: {theme_name}")
            theme_data = theme_collection.mapThemeState(theme_name)
            serializable_theme = {"name": theme_name, "layers": []}
            
            layer_records = theme_data.layerRecords()
            print(f"DEBUG: Theme {theme_name} has {len(layer_records)} layer records")
            
            for record in layer_records:
                layer = record.layer()
                print(f"DEBUG: Layer record: {record}, Layer: {layer}")
                if layer:
                    try:
                        # Check if isVisible is callable or a boolean
                        is_visible_method = record.isVisible
                        print(f"DEBUG: isVisible type: {type(is_visible_method)}")
                        if callable(is_visible_method):
                            visible = record.isVisible()
                        else:
                            visible = record.isVisible  # Use as boolean attribute
                        print(f"DEBUG: Layer {layer.name()} visibility: {visible}")
                        
                        layer_data = {
                            "id": layer.id(),
                            "name": layer.name(),
                            "visible": visible,
                        }
                        serializable_theme["layers"].append(layer_data)
                        print(f"DEBUG: Added layer {layer.name()} to {theme_name}, visible: {visible}")
                    except Exception as e:
                        print(f"DEBUG: Error building layer data in {theme_name}: {str(e)}")
                        tb.print_exc()
            
            print(f"DEBUG: Before assignment, themes_data: {type(themes_data)}, serializable_theme: {serializable_theme}")
            themes_data[theme_name] = serializable_theme
            print(f"DEBUG: Assigned {theme_name} to themes_data, now has {len(themes_data)} themes")
        
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(themes_data, f, indent=2)
        
        print(f"DEBUG: Saved to: {file_path}")
        return True, f"Map themes saved to: {file_path}"
    except Exception as e:
        print(f"DEBUG: Error in save_map_themes_to_file: {str(e)}")
        tb.print_exc()
        return False, f"Error saving themes: {str(e)}"

def save_themes_dialog():
    """Save themes with hardcoded path."""
    print("DEBUG: Entering save_themes_dialog")
    try:
        file_path = "C:/temp/test_map_themes.json"  # Adjust this path
        print(f"DEBUG: Using hardcoded path: {file_path}")
        
        if not file_path:
            print("DEBUG: No file path, cancelling.")
            return False
        
        success, message = save_map_themes_to_file(file_path)
        print(f"DEBUG: Result: {success}, {message}")
        iface.messageBar().pushInfo("Theme Saver", message)
        return success
    except Exception as e:
        print(f"DEBUG: Error in save_themes_dialog: {str(e)}")
        tb.print_exc()
        return False

def main():
    """Run with immediate feedback."""
    print("DEBUG: Starting main")
    if not iface:
        print("DEBUG: Not running in QGIS")
        return
    iface.messageBar().pushInfo("Theme Saver", "Starting...")
    success = save_themes_dialog()
    print(f"DEBUG: Main completed, success: {success}")

print("DEBUG: Executing main")
main()