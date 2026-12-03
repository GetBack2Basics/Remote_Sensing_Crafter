# -*- coding: utf-8 -*-
"""
Map theme management functionality for the ProjectCraft plugin
"""

import os
import json
from qgis.core import QgsProject, QgsMapThemeCollection
from qgis.PyQt.QtWidgets import QFileDialog, QMessageBox
from qgis.PyQt.QtCore import QSettings
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtCore import QUrl

# Try to import the debug logger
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
        debug_logger = FallbackLogger()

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

def save_map_themes_to_file(file_path):
    """Save all QGIS map themes to a JSON file"""
    try:
        debug_logger.info(f"Saving map themes to: {file_path}")
        
        # Get the map theme collection
        theme_collection = QgsProject.instance().mapThemeCollection()
        if not theme_collection:
            debug_logger.error("No map theme collection found.")
            return False, "No map theme collection found."
        
        # Get a list of all theme names
        theme_names = theme_collection.mapThemes()
        debug_logger.info(f"Found {len(theme_names)} map themes to save")
        
        # Build a dictionary containing all theme data
        themes_data = {}
        for theme_name in theme_names:
            debug_logger.info(f"Processing theme: {theme_name}")
            theme_data = theme_collection.mapThemeState(theme_name)
            
            # Convert the theme data to a serializable format
            serializable_theme = {
                "name": theme_name,
                "layers": []
            }
            
            # Add each layer's information
            for record in theme_data.layerRecords():
                layer = record.layer()
                if layer:
                    try:
                        # Check if isVisible is callable or a boolean
                        is_visible_method = record.isVisible
                        if callable(is_visible_method):
                            visible = is_visible_method()
                        else:
                            visible = is_visible_method  # Use as boolean attribute

                        layer_data = {
                            "name": layer.name(),  # Primary identifier for matching
                            "id": layer.id(),      # Keep ID for reference only
                            "source": layer.source() if hasattr(layer, 'source') else "",  # Add source for better matching
                            "visible": visible,
                            "expanded": True
                        }
                        serializable_theme["layers"].append(layer_data)
                        debug_logger.info(f"Added layer {layer.name()} to theme {theme_name}")
                    except Exception as e:
                        debug_logger.error(f"Error processing layer {layer.name()} in theme {theme_name}: {str(e)}")
                        import traceback
                        debug_logger.error(traceback.format_exc())
            
            themes_data[theme_name] = serializable_theme
            debug_logger.info(f"Processed theme: {theme_name} with {len(serializable_theme['layers'])} layers")
        
        # Ensure the directory exists
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        # Write to JSON file
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(themes_data, f, indent=2)
            
        debug_logger.info(f"Map themes saved successfully to: {file_path}")
        return True, f"Map themes saved successfully to: {file_path}"
    except Exception as e:
        debug_logger.error(f"Error saving map themes: {str(e)}")
        import traceback
        debug_logger.error(traceback.format_exc())
        return False, f"Error saving map themes: {str(e)}"

def load_map_themes_from_file(file_path):
    """Load map themes from a JSON file"""
    try:
        debug_logger.info(f"Loading map themes from: {file_path}")
        
        # Check if file exists
        if not os.path.exists(file_path):
            message = f"Map theme file not found: {file_path}"
            debug_logger.error(message)
            return False, message
        
        # Load the JSON file
        with open(file_path, 'r') as f:
            themes_data = json.load(f)
        
        # Get the map theme collection
        theme_collection = QgsProject.instance().mapThemeCollection()
        
        # Current project layers to find matches
        project = QgsProject.instance()
        
        # Process each theme
        loaded_count = 0
        for theme_name, theme_data in themes_data.items():
            debug_logger.info(f"Processing theme: {theme_name}")
            
            # Create a new map theme state
            theme_state = QgsMapThemeCollection.MapThemeRecord()
            
            # Add layers that exist in the current project
            layer_count = 0
            for layer_data in theme_data.get("layers", []):
                # Get layer information from JSON
                layer_name = layer_data.get("name", "")
                layer_id = layer_data.get("id", "")  # We'll use this only as fallback
                visible = layer_data.get("visible", True)
                source = layer_data.get("source", "")
                
                # Try to find layer by name first (more reliable than ID)
                layer = None
                match_method = None
                
                # Method 1: Try matching by name (primary method)
                for project_layer in project.mapLayers().values():
                    if project_layer.name() == layer_name:
                        layer = project_layer
                        match_method = "name"
                        break
                
                # Method 2: Try matching by ID (fallback)
                if not layer and layer_id:
                    layer = project.mapLayer(layer_id)
                    if layer:
                        match_method = "id"
                
                # Method 3: Try partial matching by source (extra fallback)
                if not layer and source:
                    for project_layer in project.mapLayers().values():
                        if hasattr(project_layer, 'source'):
                            project_source = project_layer.source()
                            # Match based on filename if paths differ
                            if (os.path.basename(project_source) == os.path.basename(source)):
                                layer = project_layer
                                match_method = "source filename"
                                break
                
                if layer:
                    try:
                        # Create a layer record for this layer
                        layer_record = QgsMapThemeCollection.MapThemeLayerRecord(layer)
                        debug_logger.info(f"Found layer {layer.name()} matching '{layer_name}' via {match_method}")
                        
                        # Try different approaches to set visibility based on QGIS version
                        try:
                            # Method 1: Use setVisible if it exists
                            if hasattr(layer_record, 'setVisible'):
                                layer_record.setVisible(visible)
                            # Method 2: Set visibility property directly if it exists
                            elif hasattr(layer_record, 'isVisible') and not callable(layer_record.isVisible):
                                layer_record.isVisible = visible
                            # Otherwise, just add the record - visibility might be handled differently
                            debug_logger.info(f"Set visibility to {visible} for layer {layer_name}")
                        except Exception as e:
                            debug_logger.warning(f"Could not set visibility for {layer_name}: {str(e)}")
                        
                        # Add the layer record to the theme
                        theme_state.addLayerRecord(layer_record)
                        layer_count += 1
                    except Exception as e:
                        debug_logger.error(f"Error adding layer {layer_name} to theme: {str(e)}")
                        import traceback
                        debug_logger.error(traceback.format_exc())
                else:
                    debug_logger.warning(f"Layer not found in project: {layer_name}")
            
            # Only add the theme if it has at least one layer
            if layer_count > 0:
                # Add the theme to the collection
                theme_collection.insert(theme_name, theme_state)
                loaded_count += 1
                debug_logger.info(f"Added theme: {theme_name} with {layer_count} layers")
            else:
                debug_logger.warning(f"Skipped theme: {theme_name} (no matching layers)")
        
        if loaded_count > 0:
            message = f"Loaded {loaded_count} map themes from: {file_path}"
            debug_logger.info(message)
            return True, message
        else:
            message = "No map themes were loaded (no matching layers found in project)"
            debug_logger.warning(message)
            return False, message
    except Exception as e:
        debug_logger.error(f"Error loading map themes: {str(e)}")
        import traceback
        debug_logger.error(traceback.format_exc())
        return False, f"Error loading map themes: {str(e)}"

def view_map_theme_file(file_path):
    """Open map theme file in default text editor"""
    try:
        debug_logger.info(f"Opening map theme file: {file_path}")
        
        # Check if file exists
        if not os.path.exists(file_path):
            message = f"Map theme file not found: {file_path}"
            debug_logger.error(message)
            return False, message
        
        # Open the file in the default text editor
        QDesktopServices.openUrl(QUrl.fromLocalFile(file_path))
        debug_logger.info(f"Opened map theme file in default text editor")
        return True, "Map theme file opened in default text editor"
    except Exception as e:
        debug_logger.error(f"Error opening map theme file: {str(e)}")
        return False, f"Error opening map theme file: {str(e)}"

class MapThemeManager:
    """Class for managing map themes with a GUI"""
    
    def __init__(self, parent=None):
        self.parent = parent
        self.last_theme_file = None
        
        # Try to load last used theme file path
        settings = QSettings()
        self.last_theme_file = settings.value("AddLayers/last_theme_file", "")
    
    def save_themes(self):
        """Save map themes with file dialog"""
        start_path = self.last_theme_file or os.path.expanduser("~/map_themes.json")
        file_path, _ = QFileDialog.getSaveFileName(
            self.parent,
            "Save Map Themes",
            start_path,
            "JSON Files (*.json)"
        )
        
        if file_path:
            self.last_theme_file = file_path
            QSettings().setValue("AddLayers/last_theme_file", file_path)
            
            # Save the themes
            success, message = save_map_themes_to_file(file_path)
            
            # Show the result
            if success:
                QMessageBox.information(self.parent, "Success", message)
                return True
            else:
                QMessageBox.critical(self.parent, "Error", message)
        
        return False
    
    def load_themes(self):
        """Load map themes with file dialog"""
        start_path = self.last_theme_file or os.path.expanduser("~")
        file_path, _ = QFileDialog.getOpenFileName(
            self.parent,
            "Load Map Themes",
            start_path,
            "JSON Files (*.json)"
        )
        
        if file_path:
            self.last_theme_file = file_path
            QSettings().setValue("AddLayers/last_theme_file", file_path)
            
            # Load the themes
            success, message = load_map_themes_from_file(file_path)
            
            # Show the result
            if success:
                QMessageBox.information(self.parent, "Success", message)
                return True
            else:
                QMessageBox.critical(self.parent, "Error", message)
        
        return False
    
    def view_themes(self):
        """View map theme file"""
        if not self.last_theme_file:
            # If no file is set, prompt to select one
            start_path = os.path.expanduser("~")
            file_path, _ = QFileDialog.getOpenFileName(
                self.parent,
                "Select Map Theme File to View",
                start_path,
                "JSON Files (*.json)"
            )
            
            if file_path:
                self.last_theme_file = file_path
                QSettings().setValue("AddLayers/last_theme_file", file_path)
            else:
                return False
        
        # View the theme file
        success, message = view_map_theme_file(self.last_theme_file)
        
        # Show error message if failed
        if not success:
            QMessageBox.critical(self.parent, "Error", message)
        
        return success

# Standalone functions for use without creating a MapThemeManager instance

def standalone_save_themes(parent=None):
    """Save map themes to a file (standalone function)"""
    manager = MapThemeManager(parent)
    try:
        saved = manager.save_themes()
        if saved:
            return True, "Map themes saved successfully"
        else:
            return False, "Map themes save operation cancelled or failed"
    except Exception as e:
        # Add specific error handling here
        debug_logger.error(f"Error in standalone_save_themes: {str(e)}")
        return False, f"Error saving map themes: {str(e)}"

def standalone_load_themes(parent=None):
    """Load map themes from a file (standalone function)"""
    manager = MapThemeManager(parent)
    return manager.load_themes(), "Map themes loaded successfully"

def standalone_view_themes(parent=None):
    """View map theme file (standalone function)"""
    manager = MapThemeManager(parent)
    return manager.view_themes(), "Map theme file opened"
