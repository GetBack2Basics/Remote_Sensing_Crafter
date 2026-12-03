# -*- coding: utf-8 -*-
"""
Main implementation of the ProjectCraft plugin
"""

import os
import json
from qgis.PyQt.QtWidgets import QAction, QMenu
from qgis.PyQt.QtGui import QIcon
from qgis.core import QgsProject

from .layer_manager import LayerManager
from .add_layers_to_project import add_layers_to_project, set_debug_mode


def run_plugin(iface):
    """Launch the plugin dialog"""
    # Create and show the dialog
    layer_manager = LayerManager(iface)
    layer_manager.run()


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

def load_from_json(iface, json_path=None):
    """Load layers from a JSON file"""
    if not json_path:
        # Use the default JSON path from settings
        settings_file = os.path.join(os.path.dirname(__file__), "plugin_settings.json")
        try:
            with open(settings_file, 'r') as f:
                settings = json.load(f)
                json_path = expand_path(settings.get("json_path", ""))
                set_debug_mode(settings.get("debug_mode", True))
        except Exception:
            iface.messageBar().pushWarning(
                "ProjectCraft", "Could not load settings file"
            )
            return
    
    # Expand the JSON path
    json_path = expand_path(json_path)
    
    # Check if the JSON file exists
    if not json_path or not os.path.exists(json_path):
        iface.messageBar().pushWarning(
            "ProjectCraft", f"JSON file not found: {json_path}"
        )
        return
    
    # Load the layers
    try:
        add_layers_to_project(json_path)
        iface.messageBar().pushInfo(
            "ProjectCraft", f"Layers loaded successfully from {json_path}"
        )
    except Exception as e:
        iface.messageBar().pushCritical(
            "ProjectCraft", f"Error loading layers: {str(e)}"
        )
