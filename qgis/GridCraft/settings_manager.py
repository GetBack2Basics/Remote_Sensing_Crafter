"""
Settings manager for the GridCraft plugin.
Handles saving and loading settings from a JSON file.
"""
import os
import json
from pathlib import Path

class SettingsManager:
    """
    Manages plugin settings using a JSON file stored in the plugin directory.
    """
    def __init__(self, plugin_dir=None):
        """
        Initialize settings manager with the plugin directory
        
        Args:
            plugin_dir: Path to plugin directory (determined automatically if None)
        """
        if plugin_dir is None:
            plugin_dir = os.path.dirname(os.path.abspath(__file__))
        
        self.settings_file = os.path.join(plugin_dir, "settings.json")
        self.settings = self.load_settings()
    
    def load_settings(self):
        """Load settings from JSON file or return defaults if file doesn't exist"""
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                # Return defaults if file is corrupted or can't be read
                return self.get_default_settings()
        else:
            return self.get_default_settings()
    
    def save_settings(self, settings):
        """Save settings to JSON file"""
        try:
            with open(self.settings_file, 'w') as f:
                json.dump(settings, f, indent=4)
            return True
        except IOError:
            return False
    
    def get_default_settings(self):
        """Get default settings"""
        return {
            "raster_layer": "",
            "clip_layer": "No clip",
            "scale_input": "17857",
            "grid_size_input": "",
            "output_filename": "grid",
            "output_format": "ESRI Shapefile",
            "use_raster_crs": True,
            "output_crs": "EPSG:4326"  # Default to WGS 84 if not using raster CRS
        }
    
    def get_value(self, key, default=None):
        """Get a specific setting value"""
        return self.settings.get(key, default)
    
    def set_value(self, key, value):
        """Set a specific setting value and save immediately"""
        self.settings[key] = value
        return self.save_settings(self.settings)
    
    def get_all_settings(self):
        """Get all settings as dict"""
        return self.settings
    
    def update_settings(self, new_settings):
        """Update multiple settings at once"""
        self.settings.update(new_settings)
        return self.save_settings(self.settings)
