import os
import json
from qgis.PyQt.QtWidgets import QFileDialog, QMessageBox, QDialog, QTextEdit, QVBoxLayout, QPushButton
from qgis.PyQt.QtCore import Qt
from qgis.core import QgsProject, QgsMapLayer
from .utils import get_portable_path, expand_portable_path

class IOHandler:
    """Class for handling file input/output operations for the FlickerCraft plugin"""
    
    def __init__(self, plugin_instance):
        """Initialize with a reference to the plugin instance
        
        Args:
            plugin_instance: The FlickerCraft plugin instance
        """
        self.plugin = plugin_instance
        self.last_json_file = ""
        
        # Look for default JSON file in the plugin directory
        plugin_dir = os.path.dirname(os.path.abspath(__file__))
        default_json = os.path.join(plugin_dir, 'ecm_default.json')
        if os.path.exists(default_json):
            self.last_json_file = default_json
    
    def set_last_file(self, file_path):
        """Set the last used JSON file path"""
        if file_path and os.path.exists(file_path):
            self.last_json_file = file_path
    
    def save_to_json(self):
        """Save current configuration to a JSON file"""
        # Ask user for file location
        file_path, _ = QFileDialog.getSaveFileName(
            self.plugin.iface.mainWindow(),
            "Save Configuration",
            os.path.dirname(self.last_json_file) if self.last_json_file else "",
            "JSON Files (*.json)"
        )
        
        if not file_path:
            return
            
        self.last_json_file = file_path
        
        # Prepare data to save
        config_data = {
            "toggle_interval": self.plugin.toggle_interval,
            "layers": [],
            "groups": [],
            "themes": [],  # New section for themes
            "version": self.plugin.version,
            # Add default keyboard shortcuts
            "keyboard_shortcuts": {
                "pause": "Alt+,",
                "resume": "Alt+.",
                "previous": "Alt+Left",
                "next": "Alt+Right"
            }
        }
        
        # Add item information - separating layers, groups, and themes
        for item in self.plugin.selected_items:
            if isinstance(item, QgsMapLayer):
                # It's a layer
                layer_info = {
                    "name": item.name(),
                    "id": item.id(),
                    "source": get_portable_path(item.source()),  # Use portable path
                    "type": "raster" if item.type() == QgsMapLayer.RasterLayer else "vector"
                }
                config_data["layers"].append(layer_info)
            elif hasattr(item, 'name'):  # It's a group
                group_info = {
                    "name": item.name(),
                    "type": "group"
                }
                config_data["groups"].append(group_info)
            elif isinstance(item, str):  # It's a theme
                theme_info = {
                    "name": item,
                    "type": "theme"
                }
                config_data["themes"].append(theme_info)
        
        # Add shortcut items too
        config_data["shortcut_layers"] = []
        config_data["shortcut_groups"] = []
        config_data["shortcut_themes"] = []  # New section for shortcut themes
        
        for item in self.plugin.shortcut_items:
            if isinstance(item, QgsMapLayer):
                shortcut_info = {
                    "name": item.name(),
                    "id": item.id(),
                    "source": get_portable_path(item.source()),
                    "type": "raster" if item.type() == QgsMapLayer.RasterLayer else "vector"
                }
                config_data["shortcut_layers"].append(shortcut_info)
            elif hasattr(item, 'name'):  # It's a group
                shortcut_group = {
                    "name": item.name(),
                    "type": "group"
                }
                config_data["shortcut_groups"].append(shortcut_group)
            elif isinstance(item, str):  # It's a theme
                shortcut_theme = {
                    "name": item,
                    "type": "theme"
                }
                config_data["shortcut_themes"].append(shortcut_theme)
        
        # Add shortcut key mappings
        shortcut_mappings = []
        for i, item in enumerate(self.plugin.shortcut_items[:9]):  # Only first 9 get shortcuts
            if isinstance(item, QgsMapLayer):
                shortcut_mappings.append({
                    "key": f"Alt+{i+1}",
                    "item": item.name(),
                    "type": "layer"
                })
            elif hasattr(item, 'name'):  # Group
                shortcut_mappings.append({
                    "key": f"Alt+{i+1}",
                    "item": item.name(),
                    "type": "group"
                })
            elif isinstance(item, str):  # Theme
                shortcut_mappings.append({
                    "key": f"Alt+{i+1}",
                    "item": item,
                    "type": "theme"
                })
        
        # Add the shortcut mappings to the config
        config_data["shortcut_mappings"] = shortcut_mappings
        
        # Save to file
        try:
            with open(file_path, 'w') as f:
                json.dump(config_data, f, indent=4)
                
            QMessageBox.information(
                self.plugin.iface.mainWindow(),
                "Save Successful",
                f"Configuration saved to {file_path}"
            )
        except Exception as e:
            QMessageBox.critical(
                self.plugin.iface.mainWindow(),
                "Save Error",
                f"Failed to save configuration: {str(e)}"
            )
    
    def load_from_json(self):
        """Load configuration from a JSON file"""
        # Ask user for file location
        file_path, _ = QFileDialog.getOpenFileName(
            self.plugin.iface.mainWindow(),
            "Load Configuration",
            os.path.dirname(self.last_json_file) if self.last_json_file else "",
            "JSON Files (*.json)"
        )
        
        if not file_path:
            return
            
        self.last_json_file = file_path
        
        try:
            with open(file_path, 'r') as f:
                config_data = json.load(f)
            
            # Check if this is a settings file or a layer configuration file
            if "ui_state" in config_data or "keyboard_shortcuts" in config_data:
                # This is a settings file, use settings manager to load it
                from .settings_manager import SettingsManager
                success = SettingsManager.load_settings_from_file(self.plugin, file_path)
                
                if success:
                    QMessageBox.information(
                        self.plugin.iface.mainWindow(),
                        "Load Successful",
                        f"Settings loaded from {file_path}"
                    )
                    # Update UI
                    self.plugin.update_ui_from_layers()
                    return
                else:
                    # Try to continue with regular loading if settings manager failed
                    pass
            
            # Apply loaded configuration
            if "toggle_interval" in config_data:
                self.plugin.toggle_interval = config_data["toggle_interval"]
                if self.plugin.interval_spinner:
                    self.plugin.interval_spinner.setValue(config_data["toggle_interval"])
            
            # Clear existing items
            self.plugin.selected_layers = []  # For backwards compatibility
            self.plugin.selected_items = []   # Our main container
            self.plugin.shortcut_items = []   # Shortcut items
            if self.plugin.layer_list:
                self.plugin.layer_list.clear()
            
            # Get the project instance
            project = QgsProject.instance()
            
            # Process layers
            if "layers" in config_data:
                for layer_info in config_data["layers"]:
                    layer_name = layer_info.get("name", "")
                    
                    # Try to get layer by ID first if available
                    layer = None
                    if "id" in layer_info:
                        layer = project.mapLayer(layer_info["id"])
                    
                    # If not found by ID, try by name and source
                    if not layer and "source" in layer_info:
                        source = expand_portable_path(layer_info["source"])
                        for lyr in project.mapLayers().values():
                            if lyr.name() == layer_name and lyr.source() == source:
                                layer = lyr
                                break
                    
                    # If still not found, try just by name as last resort
                    if not layer:
                        for lyr in project.mapLayers().values():
                            if lyr.name() == layer_name:
                                layer = lyr
                                break
                    
                    # Add to flicker sequence if found
                    if layer:
                        self.plugin.selected_layers.append(layer)
                        self.plugin.selected_items.append(layer)
                        if self.plugin.layer_list:
                            item = QListWidgetItem(layer.name())
                            item.setData(Qt.UserRole, layer.id())
                            item.setData(Qt.UserRole + 1, "layer") 
                            self.plugin.layer_list.addItem(item)
                    else:
                        # Notify about missing layer
                        self.plugin.iface.messageBar().pushMessage(
                            "FlickerCraft", 
                            f"Layer not found: {layer_name}", 
                            level=1, 
                            duration=3
                        )
            
            # Process groups (new)
            if "groups" in config_data:
                from .utils import get_layer_tree_groups
                all_groups = get_layer_tree_groups()
                
                for group_info in config_data["groups"]:
                    group_name = group_info["name"]
                    
                    # Find group by name
                    group = None
                    for g in all_groups:
                        if g.name() == group_name:
                            group = g
                            break
                    
                    # Add to flicker sequence if found
                    if group:
                        self.plugin.selected_items.append(group)
                        if self.plugin.layer_list:
                            item = QListWidgetItem(f"[GROUP] {group.name()}")
                            item.setData(Qt.UserRole, group.name())
                            item.setData(Qt.UserRole + 1, "group") 
                            self.plugin.layer_list.addItem(item)
                    else:
                        # Notify about missing group
                        self.plugin.iface.messageBar().pushMessage(
                            "FlickerCraft", 
                            f"Group not found: {group_name}", 
                            level=1, 
                            duration=3
                        )
                            
            # Process themes (NEW!)
            if "themes" in config_data:
                from .utils import get_map_themes
                all_themes = get_map_themes()
                
                for theme_info in config_data["themes"]:
                    theme_name = theme_info["name"]
                    
                    # Check if theme exists in the project
                    if theme_name in all_themes:
                        # Add theme to the flicker sequence
                        self.plugin.selected_items.append(theme_name)
                        if self.plugin.layer_list:
                            item = QListWidgetItem(f"[THEME] {theme_name}")
                            item.setData(Qt.UserRole, theme_name)
                            item.setData(Qt.UserRole + 1, "theme")
                            self.plugin.layer_list.addItem(item)
                    else:
                        # Notify about missing theme
                        self.plugin.iface.messageBar().pushMessage(
                            "FlickerCraft", 
                            f"Theme not found: {theme_name}", 
                            level=1, 
                            duration=3
                        )
            
            # Process shortcut items from unified mappings list
            if "shortcut_mappings" in config_data:
                # Get all available groups and themes for reference
                from .utils import get_layer_tree_groups, get_map_themes
                all_groups = get_layer_tree_groups()
                all_themes = get_map_themes()
                
                for mapping in config_data["shortcut_mappings"]:
                    item_name = mapping.get("item", "")
                    item_type = mapping.get("type", "")
                    
                    if item_type == "layer":
                        # Try to find the layer by name
                        layer = None
                        for lyr in project.mapLayers().values():
                            if lyr.name() == item_name:
                                layer = lyr
                                break
                        
                        if layer and layer not in self.plugin.shortcut_items:
                            self.plugin.shortcut_items.append(layer)
                    
                    elif item_type == "group":
                        # Find group by name
                        group = None
                        for g in all_groups:
                            if g.name() == item_name:
                                group = g
                                break
                        
                        if group and group not in self.plugin.shortcut_items:
                            self.plugin.shortcut_items.append(group)
                    
                    elif item_type == "theme":
                        # Check if theme exists
                        if item_name in all_themes and item_name not in self.plugin.shortcut_items:
                            self.plugin.shortcut_items.append(item_name)
            
            # Fallbacks for older configuration formats
            # Process shortcut layers
            if "shortcut_layers" in config_data:
                for layer_info in config_data["shortcut_layers"]:
                    # Similar to above, try to find the layer
                    layer_name = layer_info["name"]
                    layer = None
                    
                    if "id" in layer_info:
                        layer = project.mapLayer(layer_info["id"])
                    
                    if not layer and "source" in layer_info:
                        source = expand_portable_path(layer_info["source"])
                        for lyr in project.mapLayers().values():
                            if lyr.name() == layer_name and lyr.source() == source:
                                layer = lyr
                                break
                    
                    if not layer:
                        for lyr in project.mapLayers().values():
                            if lyr.name() == layer_name:
                                layer = lyr
                                break
                    
                    if layer and layer not in self.plugin.shortcut_items:
                        self.plugin.shortcut_items.append(layer)
            
            # Process shortcut groups
            if "shortcut_groups" in config_data:
                from .utils import get_layer_tree_groups
                all_groups = get_layer_tree_groups()
                
                for group_info in config_data["shortcut_groups"]:
                    group_name = group_info["name"]
                    group = None
                    
                    for g in all_groups:
                        if g.name() == group_name:
                            group = g
                            break
                    
                    if group and group not in self.plugin.shortcut_items:
                        self.plugin.shortcut_items.append(group)
                        
            # Process shortcut themes
            if "shortcut_themes" in config_data:
                from .utils import get_map_themes
                all_themes = get_map_themes()
                
                for theme_info in config_data["shortcut_themes"]:
                    theme_name = theme_info["name"]
                    
                    # Check if theme exists in the project
                    if theme_name in all_themes and theme_name not in self.plugin.shortcut_items:
                        self.plugin.shortcut_items.append(theme_name)
            
            # Update UI
            self.plugin.update_ui_from_layers()
            
            # Setup shortcuts based on the loaded configuration
            self.plugin.setup_shortcuts()
            
            # Show success message
            total_items = len(self.plugin.selected_items)
            total_shortcuts = len(self.plugin.shortcut_items)
            QMessageBox.information(
                self.plugin.iface.mainWindow(),
                "Load Successful",
                f"Configuration loaded from {file_path}\n"
                f"Added {total_items} items to flickering sequence and {total_shortcuts} shortcut items."
            )
        except Exception as e:
            QMessageBox.critical(
                self.plugin.iface.mainWindow(),
                "Load Error",
                f"Failed to load configuration: {str(e)}"
            )
    
    def view_json(self):
        """View the content of a JSON file"""
        # If we have a last file, start with that one, otherwise ask user
        file_path = self.last_json_file
        
        if not file_path or not os.path.exists(file_path):
            file_path, _ = QFileDialog.getOpenFileName(
                self.plugin.iface.mainWindow(),
                "Select JSON File to View",
                "",
                "JSON Files (*.json)"
            )
        
        if not file_path:
            return
            
        try:
            with open(file_path, 'r') as f:
                json_content = f.read()
            
            # Create a dialog to display JSON content
            dialog = QDialog(self.plugin.iface.mainWindow())
            dialog.setWindowTitle(f"JSON Viewer - {os.path.basename(file_path)}")
            dialog.resize(600, 400)
            
            layout = QVBoxLayout()
            
            # Text area for JSON content
            text_edit = QTextEdit()
            text_edit.setReadOnly(True)
            text_edit.setPlainText(json_content)
            layout.addWidget(text_edit)
            
            # Close button
            close_button = QPushButton("Close")
            close_button.clicked.connect(dialog.accept)
            layout.addWidget(close_button)
            
            dialog.setLayout(layout)
            dialog.exec_()
            
        except Exception as e:
            QMessageBox.critical(
                self.plugin.iface.mainWindow(),
                "View Error",
                f"Failed to view JSON file: {str(e)}"
            )
