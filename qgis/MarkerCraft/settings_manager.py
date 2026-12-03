import os
import json
from qgis.core import QgsMessageLog

class SettingsManager:
    """Class to manage plugin settings"""
    
    def __init__(self, plugin_dir):
        """Initialize the settings manager
        
        :param plugin_dir: Path to plugin directory
        """
        self.plugin_dir = plugin_dir
        self.settings_file = os.path.join(self.plugin_dir, "settings.json")
        self.settings = {}
        self.load_settings()
        
    def load_settings(self):
        """Load settings from the JSON file"""
        try:
            if os.path.exists(self.settings_file):
                with open(self.settings_file, 'r') as f:
                    self.settings = json.load(f)
            else:
                self.log_message("Settings file not found, creating with defaults")
                self._create_default_settings()
        except Exception as e:
            self.log_message(f"Error loading settings: {str(e)}")
            self._create_default_settings()
            
    def reload_settings(self):
        """Reload settings from the JSON file"""
        self.load_settings()
        
    def _create_default_settings(self):
        """Create default settings"""
        self.settings = {
            "layer_settings": {
                "layer_name": "grid",
                "field_1": "reviewed",
                "field_2": "comments",
                "filter_field": "reviewed",
                "field_1_enabled": True,
                "field_2_enabled": True
            },
            "tool_settings": {
                "zoom_scale": 5000,
                "highlight": True,
                "highlight_color": "#ff0000",
                "highlight_width": 2,
                "reset_when_empty": False,
                "debug_mode": False,
                "tool_name": "Marker",
                "help_text": "Use the following key combinations to mark features:",
                "web_urls": {
                    "Google": "https://www.google.com/maps/place/{lat},{lon}",
                    "Maps": "https://maps.app.goo.gl/?q={lat},{lon}"
                }
            },            "filter_list": ["y", "n", "u"],
            "key_bindings": {
                "y": {"action": "mark_text", "field_1": "y", "field_2": "", "instruction": "Mark as Yes"},
                "n": {"action": "mark_text", "field_1": "n", "field_2": "", "instruction": "Mark as No"},
                "u": {"action": "mark_text", "field_1": "u", "field_2": "", "instruction": "Mark as Unsure"},
                "m": {"action": "capture_mgrs", "field_1": "", "field_2": "", "instruction": "Capture MGRS coordinates"}
            }
        }
        # Save the default settings
        self.save_settings()
            
    def save_settings(self, settings=None):
        """Save settings to the JSON file
        
        :param settings: Optional settings to save, if not provided uses self.settings
        """
        try:
            # Use provided settings if supplied, otherwise use self.settings
            data_to_save = settings if settings is not None else self.settings
            
            with open(self.settings_file, 'w') as f:
                json.dump(data_to_save, f, indent=2)
                
            # Update internal settings if external settings were provided
            if settings is not None:
                self.settings = settings
                
            self.log_message("Settings saved successfully")
            return True
        except Exception as e:
            self.log_message(f"Error saving settings: {str(e)}")
            return False
            
    def get_layer_setting(self, key, default=None):
        """Get a specific layer setting
        
        :param key: Setting key
        :param default: Default value if setting doesn't exist
        :return: Setting value
        """
        if "layer_settings" not in self.settings:
            return default
        
        return self.settings["layer_settings"].get(key, default)
        
    def get_tool_setting(self, key, default=None):
        """Get a specific tool setting
        
        :param key: Setting key
        :param default: Default value if setting doesn't exist
        :return: Setting value
        """
        if "tool_settings" not in self.settings:
            return default
            
        return self.settings["tool_settings"].get(key, default)
    
    def get_web_urls(self):
        """Get configured web URLs
        
        :return: Dictionary of web URLs
        """
        if "tool_settings" not in self.settings:
            return {}
            
        if "web_urls" not in self.settings["tool_settings"]:
            return {}
            
        return self.settings["tool_settings"]["web_urls"]
    
    def get_key_bindings(self):
        """Get configured key bindings
        
        :return: Dictionary of key bindings
        """
        return self.settings.get("key_bindings", {})
    
    def get_filter_list(self):
        """Get the list of filter values
        
        :return: List of filter values
        """
        return self.settings.get("filter_list", ["y"])
    
    def log_message(self, message):
        """Log a message to the QGIS message log
        
        :param message: Message to log
        """
        QgsMessageLog.logMessage(message, 'MarkerCraft', 0)

    def get_settings_file_path(self):
        """Get the path to the settings file
        
        :return: Path to settings file
        """
        return self.settings_file
    
    def get_settings(self):
        """Get the current settings
        
        :return: Dictionary of settings
        """
        return self.settings
        
    def update_settings(self, new_settings):
        """Update settings with new values and save to file
        
        :param new_settings: New settings dictionary
        """
        self.settings = new_settings
        self.save_settings()  # No need to pass settings as they're already stored in self.settings
