import os
import json
from qgis.core import QgsProject, QgsApplication, QgsMapLayer
from qgis.PyQt.QtWidgets import QMessageBox
from qgis.utils import iface
import os.path

class SettingsManager:
    """Handles saving and loading plugin settings"""
    
    @staticmethod
    def get_settings_file_path():
        """Get path to the settings file"""
        plugin_dir = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(plugin_dir, "flicker_settings.json")
    
    @staticmethod
    def is_first_run():
        """Check if this is the first run of the plugin"""
        settings_file = SettingsManager.get_settings_file_path()
        return not os.path.exists(settings_file)
    
    @staticmethod
    def save_settings(plugin_instance):
        """Save current settings to file"""
        # Add documentation comments that will be preserved in the JSON output
        settings = {
            "// FLICKER KEYBOARD SHORTCUTS": "===================================================",
            "// Alt+1-9": "Toggle visibility of layers/groups in shortcut_items list",
            "// Alt+Left/Right": "Navigate manually through flicker sequence",
            "// Alt+,": "Pause flickering",
            "// Alt+.": "Resume flickering",
            
            "keyboard_shortcuts": {
                "pause": "Alt+,",  # Default shortcuts
                "resume": "Alt+."
            },
            
            "toggle_interval": plugin_instance.toggle_interval,
            "selected_layers": [],
            "layer_filter": {
                "all_layers": True,  # Default values
                "vector": False,
                "raster": False,
                "groups": False,
                "themes": False
            }
        }
        
        # Safely check UI components that might have been deleted
        try:
            if hasattr(plugin_instance, 'all_layers_checkbox') and plugin_instance.all_layers_checkbox:
                settings["layer_filter"]["all_layers"] = plugin_instance.all_layers_checkbox.isChecked()
        except RuntimeError:
            # Widget was deleted, keep default value
            pass
            
        try:
            if hasattr(plugin_instance, 'vector_checkbox') and plugin_instance.vector_checkbox:
                settings["layer_filter"]["vector"] = plugin_instance.vector_checkbox.isChecked()
        except RuntimeError:
            # Widget was deleted, keep default value
            pass
            
        try:
            if hasattr(plugin_instance, 'raster_checkbox') and plugin_instance.raster_checkbox:
                settings["layer_filter"]["raster"] = plugin_instance.raster_checkbox.isChecked()
        except RuntimeError:
            # Widget was deleted, keep default value
            pass
            
        try:
            if hasattr(plugin_instance, 'groups_checkbox') and plugin_instance.groups_checkbox:
                settings["layer_filter"]["groups"] = plugin_instance.groups_checkbox.isChecked()
        except RuntimeError:
            # Widget was deleted, keep default value
            pass
            
        try:
            if hasattr(plugin_instance, 'themes_checkbox') and plugin_instance.themes_checkbox:
                settings["layer_filter"]["themes"] = plugin_instance.themes_checkbox.isChecked()
        except RuntimeError:
            # Widget was deleted, keep default value
            pass
        
        # Save selected layer details
        if hasattr(plugin_instance, 'selected_layers') and plugin_instance.selected_layers:
            for layer in plugin_instance.selected_layers:
                try:
                    if layer and layer.isValid():
                        layer_info = {
                            "id": layer.id(),
                            "name": layer.name(),
                            "source": layer.source(),
                            "provider": layer.providerType()
                        }
                        settings["selected_layers"].append(layer_info)
                except (RuntimeError, AttributeError):
                    # Skip layers that have been deleted or cause errors
                    continue
        
        # Save shortcut items
        settings["shortcut_items"] = []
        if hasattr(plugin_instance, 'shortcut_items') and plugin_instance.shortcut_items:
            for idx, item in enumerate(plugin_instance.shortcut_items[:9]):  # Only first 9 get shortcuts
                try:
                    if isinstance(item, QgsMapLayer) and item.isValid():
                        item_info = {
                            "id": item.id(),
                            "name": item.name(),
                            "source": item.source(),
                            "provider": item.providerType(),
                            "type": "layer",
                            "shortcut": f"Alt+{idx+1}"  # Clearly indicate which shortcut
                        }
                        settings["shortcut_items"].append(item_info)
                    elif hasattr(item, 'name'):  # It's a group
                        item_info = {
                            "name": item.name(),
                            "type": "group",
                            "shortcut": f"Alt+{idx+1}"  # Clearly indicate which shortcut
                        }
                        settings["shortcut_items"].append(item_info)
                    elif isinstance(item, str):  # It's a theme
                        item_info = {
                            "name": item,
                            "type": "theme",
                            "shortcut": f"Alt+{idx+1}"  # Clearly indicate which shortcut
                        }
                        settings["shortcut_items"].append(item_info)
                except (RuntimeError, AttributeError):
                    # Skip items that have been deleted or cause errors
                    continue
        
        # Save UI state settings
        settings["ui_state"] = SettingsManager.save_ui_state(plugin_instance)
        
        # Save keyboard shortcuts - either keep existing ones or use defaults
        settings_file = SettingsManager.get_settings_file_path()
        if os.path.exists(settings_file):
            try:
                with open(settings_file, 'r') as f:
                    existing_settings = json.load(f)
                if "keyboard_shortcuts" in existing_settings:
                    settings["keyboard_shortcuts"] = existing_settings["keyboard_shortcuts"]
            except Exception:
                pass  # Use defaults if there's an error reading
        
        # Save to file
        try:
            with open(SettingsManager.get_settings_file_path(), 'w') as f:
                json.dump(settings, f, indent=2)
            return True
        except Exception as e:
            # Only show message if UI is still available
            try:
                if hasattr(plugin_instance, 'iface') and plugin_instance.iface:
                    plugin_instance.iface.messageBar().pushMessage(
                        "Error", 
                        f"Could not save settings: {str(e)}", 
                        level=1, 
                        duration=5
                    )
            except RuntimeError:
                # UI is gone, just print to console
                print(f"Error saving FlickerCraft settings: {str(e)}")
            return False
    
    @staticmethod
    def save_ui_state(plugin_instance):
        """Save UI state settings (moved from flicker.py)"""
        ui_state = {
            "dock_widget_visible": False,
            "dock_widget_position": "right",
            "simplified_ui": True,
            "debug_mode": False
        }
        
        # Save dock widget state if it exists
        try:
            if hasattr(plugin_instance, 'dock_widget') and plugin_instance.dock_widget:
                ui_state["dock_widget_visible"] = plugin_instance.dock_widget.isVisible()
                
                # Determine dock position
                dock_area = plugin_instance.iface.mainWindow().dockWidgetArea(plugin_instance.dock_widget)
                if dock_area == 1:  # Qt.LeftDockWidgetArea
                    ui_state["dock_widget_position"] = "left"
                elif dock_area == 2:  # Qt.RightDockWidgetArea
                    ui_state["dock_widget_position"] = "right"
                elif dock_area == 4:  # Qt.TopDockWidgetArea
                    ui_state["dock_widget_position"] = "top"
                elif dock_area == 8:  # Qt.BottomDockWidgetArea
                    ui_state["dock_widget_position"] = "bottom"
        except (RuntimeError, AttributeError):
            pass
        
        # Save detailed UI settings
        ui_state["debug_mode"] = getattr(plugin_instance, 'debug_mode', False)
        ui_state["has_valid_settings"] = SettingsManager.has_valid_settings(plugin_instance)
        
        return ui_state
    
    @staticmethod
    def has_valid_settings(plugin_instance):
        """Check if plugin has valid settings for simplified UI (moved from flicker.py)"""
        # We need at least one layer and a valid interval
        if not plugin_instance.selected_layers:
            return False
        
        # Make sure all selected layers still exist and are valid
        valid_layers = []
        for layer in plugin_instance.selected_layers:
            try:
                if layer and layer.isValid():
                    valid_layers.append(layer)
            except RuntimeError:
                # Layer was deleted or is invalid
                continue
        
        # Need at least one valid layer for flickering to work
        if not valid_layers:
            return False
        
        # Make sure interval is valid
        if plugin_instance.toggle_interval < 0.1 or plugin_instance.toggle_interval > 10.0:
            return False
        
        return True
    
    @staticmethod
    def load_settings(plugin_instance):
        """Load settings from file"""
        settings_file = SettingsManager.get_settings_file_path()
        
        # If settings file doesn't exist, nothing to load
        if not os.path.exists(settings_file):
            return False
        
        try:
            with open(settings_file, 'r') as f:
                settings = json.load(f)
            
            # Load toggle interval
            if "toggle_interval" in settings:
                plugin_instance.toggle_interval = settings["toggle_interval"]
                if hasattr(plugin_instance, 'interval_spinner') and plugin_instance.interval_spinner:
                    try:
                        plugin_instance.interval_spinner.setValue(settings["toggle_interval"])
                    except (RuntimeError, AttributeError):
                        # Widget might not be ready
                        pass
            
            # Load layer filter settings - use try/except to safely handle UI elements that might not exist yet
            if "layer_filter" in settings:
                filter_settings = settings["layer_filter"]
                
                # All layers checkbox
                try:
                    if (hasattr(plugin_instance, 'all_layers_checkbox') and 
                        plugin_instance.all_layers_checkbox is not None):
                        plugin_instance.all_layers_checkbox.setChecked(filter_settings.get("all_layers", True))
                except (RuntimeError, AttributeError):
                    pass
                
                # Vector checkbox
                try:
                    if (hasattr(plugin_instance, 'vector_checkbox') and 
                        plugin_instance.vector_checkbox is not None):
                        plugin_instance.vector_checkbox.setChecked(filter_settings.get("vector", False))
                except (RuntimeError, AttributeError):
                    pass
                
                # Raster checkbox
                try:
                    if (hasattr(plugin_instance, 'raster_checkbox') and 
                        plugin_instance.raster_checkbox is not None):
                        plugin_instance.raster_checkbox.setChecked(filter_settings.get("raster", False))
                except (RuntimeError, AttributeError):
                    pass
                
                # Groups checkbox
                try:
                    if (hasattr(plugin_instance, 'groups_checkbox') and 
                        plugin_instance.groups_checkbox is not None):
                        plugin_instance.groups_checkbox.setChecked(filter_settings.get("groups", False))
                except (RuntimeError, AttributeError):
                    pass
                
                # Themes checkbox
                try:
                    if (hasattr(plugin_instance, 'themes_checkbox') and 
                        plugin_instance.themes_checkbox is not None):
                        plugin_instance.themes_checkbox.setChecked(filter_settings.get("themes", False))
                except (RuntimeError, AttributeError):
                    pass
            
            # Load selected layers
            if "selected_layers" in settings and settings["selected_layers"]:
                project = QgsProject.instance()
                selected_layers = []
                
                # Track which layers couldn't be loaded
                missing_layers = []
                
                for layer_info in settings["selected_layers"]:
                    # Try to get by ID first
                    layer = project.mapLayer(layer_info["id"]) if "id" in layer_info else None
                    
                    # If not found by ID, try by name and source
                    if not layer and "name" in layer_info and "source" in layer_info:
                        for proj_layer in project.mapLayers().values():
                            if (proj_layer.name() == layer_info["name"] and 
                                proj_layer.source() == layer_info["source"]):
                                layer = proj_layer
                                break
                    
                    if layer:
                        selected_layers.append(layer)
                    elif "name" in layer_info:
                        missing_layers.append(layer_info["name"])
                
                # Update plugin's selected layers
                plugin_instance.selected_layers = selected_layers
                
                # Update UI if layer list exists and is valid
                try:
                    if hasattr(plugin_instance, 'layer_list') and plugin_instance.layer_list:
                        from qgis.PyQt.QtWidgets import QListWidgetItem
                        from qgis.PyQt.QtCore import Qt
                        
                        plugin_instance.layer_list.clear()
                        for layer in selected_layers:
                            item = QListWidgetItem(layer.name())
                            item.setData(Qt.UserRole, layer.id())
                            plugin_instance.layer_list.addItem(item)
                except (RuntimeError, AttributeError):
                    pass
                
                # Load shortcut items
                SettingsManager.load_shortcut_items(plugin_instance, settings)
                
                # Notify about missing layers if UI is ready and there are missing layers
                if missing_layers and len(missing_layers) > 0:
                    try:
                        if hasattr(plugin_instance, 'iface') and plugin_instance.iface:
                            plugin_instance.iface.messageBar().pushMessage(
                                "Warning", 
                                f"Some layers could not be loaded from settings: {', '.join(missing_layers)}",
                                level=1, 
                                duration=5
                            )
                    except (RuntimeError, AttributeError):
                        # UI might not be ready
                        pass
            
            # Load UI state settings
            if "ui_state" in settings:
                SettingsManager.restore_ui_state(plugin_instance, settings["ui_state"])
            
            return True
        
        except Exception as e:
            try:
                if hasattr(plugin_instance, 'iface') and plugin_instance.iface:
                    plugin_instance.iface.messageBar().pushMessage(
                        "Error", 
                        f"Could not load settings: {str(e)}", 
                        level=1, 
                        duration=5
                    )
            except (RuntimeError, AttributeError):
                # UI might not be ready
                print(f"Error loading settings: {str(e)}")
            return False
    
    @staticmethod
    def load_shortcut_items(plugin_instance, settings):
        """Load shortcut items from settings (moved from flicker.py)"""
        if "shortcut_items" not in settings:
            return
            
        project = QgsProject.instance()
        shortcut_items = []
        
        for item_info in settings["shortcut_items"]:
            if item_info["type"] == "layer":
                # Try to get by ID first
                layer = project.mapLayer(item_info["id"]) if "id" in item_info else None
                
                # If not found by ID, try by name and source
                if not layer and "name" in item_info and "source" in item_info:
                    for proj_layer in project.mapLayers().values():
                        if (proj_layer.name() == item_info["name"] and 
                            proj_layer.source() == item_info["source"]):
                            layer = proj_layer
                            break
                
                if layer:
                    shortcut_items.append(layer)
            elif item_info["type"] == "group":
                # Find group by name
                from .utils import get_layer_tree_groups
                for group in get_layer_tree_groups():
                    if group.name() == item_info["name"]:
                        shortcut_items.append(group)
                        break
            elif item_info["type"] == "theme":
                # Add theme name directly
                from .utils import get_map_themes
                all_themes = get_map_themes()
                if item_info["name"] in all_themes:
                    shortcut_items.append(item_info["name"])
        
        # Update plugin's shortcut items
        plugin_instance.shortcut_items = shortcut_items
    
    @staticmethod
    def restore_ui_state(plugin_instance, ui_state):
        """Restore UI state from settings (moved from flicker.py)"""
        # Debug mode should always be False for production
        plugin_instance.debug_mode = False
        
        # Set dock widget position if needed
        try:
            if (hasattr(plugin_instance, 'dock_widget') and plugin_instance.dock_widget and 
                "dock_widget_position" in ui_state):
                
                position = ui_state["dock_widget_position"]
                from qgis.PyQt.QtCore import Qt
                
                # Map position string to Qt constant
                area = Qt.RightDockWidgetArea  # Default
                if position == "left":
                    area = Qt.LeftDockWidgetArea
                elif position == "right":
                    area = Qt.RightDockWidgetArea
                elif position == "top":
                    area = Qt.TopDockWidgetArea
                elif position == "bottom":
                    area = Qt.BottomDockWidgetArea
                
                # Update dock widget position
                plugin_instance.iface.mainWindow().removeDockWidget(plugin_instance.dock_widget)
                plugin_instance.iface.mainWindow().addDockWidget(area, plugin_instance.dock_widget)
                
                # Set visibility
                if "dock_widget_visible" in ui_state:
                    plugin_instance.dock_widget.setVisible(ui_state["dock_widget_visible"])
        except (RuntimeError, AttributeError):
            pass
    
    @staticmethod
    def get_keyboard_shortcuts():
        """Get keyboard shortcuts from settings file"""
        settings_file = SettingsManager.get_settings_file_path()
        
        # Default shortcuts
        default_shortcuts = {
            "pause": "Alt+,",
            "resume": "Alt+."
        }
        
        # If settings file doesn't exist, return defaults
        if not os.path.exists(settings_file):
            return default_shortcuts
        
        try:
            with open(settings_file, 'r') as f:
                settings = json.load(f)
            
            if "keyboard_shortcuts" in settings:
                return settings["keyboard_shortcuts"]
            else:
                return default_shortcuts
        except Exception:
            return default_shortcuts

    @staticmethod
    def load_settings_from_file(plugin_instance, file_path):
        """Load settings from a specific JSON file instead of the default location"""
        try:
            with open(file_path, 'r') as f:
                settings = json.load(f)
            
            # Load toggle interval
            if "toggle_interval" in settings:
                plugin_instance.toggle_interval = settings["toggle_interval"]
                if hasattr(plugin_instance, 'interval_spinner') and plugin_instance.interval_spinner:
                    try:
                        plugin_instance.interval_spinner.setValue(settings["toggle_interval"])
                    except (RuntimeError, AttributeError):
                        # Widget might not be ready
                        pass
            
            # Initialize containers
            plugin_instance.selected_layers = []  # For backwards compatibility
            plugin_instance.selected_items = []   # Our main container
            plugin_instance.shortcut_items = []   # Shortcut items
            
            project = QgsProject.instance()
            
            # Process layers
            if "layers" in settings:
                for layer_info in settings["layers"]:
                    layer_name = layer_info.get("name", "")
                    
                    # Try to get layer by ID first
                    layer = None
                    if "id" in layer_info:
                        layer = project.mapLayer(layer_info["id"])
                    
                    # Try by name and source if not found by ID
                    if not layer and "source" in layer_info:
                        from .utils import expand_portable_path
                        source = expand_portable_path(layer_info["source"])
                        for lyr in project.mapLayers().values():
                            if lyr.name() == layer_name or (lyr.source() == source and source):
                                layer = lyr
                                break
                    
                    # Try just by name as last resort
                    if not layer:
                        for lyr in project.mapLayers().values():
                            if lyr.name() == layer_name:
                                layer = lyr
                                break
                    
                    # Add to selected items if found
                    if layer:
                        plugin_instance.selected_layers.append(layer)
                        plugin_instance.selected_items.append(layer)
                    else:
                        iface.messageBar().pushMessage(
                            "FlickerCraft", 
                            f"Could not find layer: {layer_name}", 
                            level=1, 
                            duration=3
                        )
            
            # Process groups
            if "groups" in settings:
                from .utils import get_layer_tree_groups
                all_groups = get_layer_tree_groups()
                
                for group_info in settings["groups"]:
                    group_name = group_info.get("name", "")
                    
                    # Find group by name
                    group = None
                    for g in all_groups:
                        if g.name() == group_name:
                            group = g
                            break
                    
                    # Add to selected items if found
                    if group:
                        plugin_instance.selected_items.append(group)
                    else:
                        iface.messageBar().pushMessage(
                            "FlickerCraft", 
                            f"Could not find group: {group_name}", 
                            level=1, 
                            duration=3
                        )
            
            # Process themes
            if "themes" in settings:
                from .utils import get_map_themes
                all_themes = get_map_themes()
                
                for theme_info in settings["themes"]:
                    theme_name = theme_info.get("name", "")
                    
                    # Check if theme exists
                    if theme_name in all_themes:
                        plugin_instance.selected_items.append(theme_name)
                    else:
                        iface.messageBar().pushMessage(
                            "FlickerCraft", 
                            f"Could not find theme: {theme_name}", 
                            level=1, 
                            duration=3
                        )
            
            # Process shortcut mappings (preferred method)
            if "shortcut_mappings" in settings:
                from .utils import get_layer_tree_groups, get_map_themes
                all_groups = get_layer_tree_groups()
                all_themes = get_map_themes()
                
                for mapping in settings["shortcut_mappings"]:
                    item_name = mapping.get("item", "")
                    item_type = mapping.get("type", "")
                    
                    if item_type == "layer":
                        # Find layer by name
                        layer = None
                        for lyr in project.mapLayers().values():
                            if lyr.name() == item_name:
                                layer = lyr
                                break
                        
                        if layer and layer not in plugin_instance.shortcut_items:
                            plugin_instance.shortcut_items.append(layer)
                    
                    elif item_type == "group":
                        # Find group by name
                        group = None
                        for g in all_groups:
                            if g.name() == item_name:
                                group = g
                                break
                        
                        if group and group not in plugin_instance.shortcut_items:
                            plugin_instance.shortcut_items.append(group)
                    
                    elif item_type == "theme":
                        # Check if theme exists
                        if item_name in all_themes and item_name not in plugin_instance.shortcut_items:
                            plugin_instance.shortcut_items.append(item_name)
            
            # Legacy shortcut processing
            elif "shortcut_layers" in settings or "shortcut_groups" in settings or "shortcut_themes" in settings:
                # Process shortcut layers
                if "shortcut_layers" in settings:
                    for layer_info in settings["shortcut_layers"]:
                        layer_name = layer_info.get("name", "")
                        
                        # Find layer by ID first
                        layer = None
                        if "id" in layer_info:
                            layer = project.mapLayer(layer_info["id"])
                        
                        # Try by name and source if not found by ID
                        if not layer and "source" in layer_info:
                            from .utils import expand_portable_path
                            source = expand_portable_path(layer_info["source"])
                            for lyr in project.mapLayers().values():
                                if lyr.name() == layer_name or (lyr.source() == source and source):
                                    layer = lyr
                                    break
                        
                        # Try just by name as last resort
                        if not layer:
                            for lyr in project.mapLayers().values():
                                if lyr.name() == layer_name:
                                    layer = lyr
                                    break
                        
                        if layer and layer not in plugin_instance.shortcut_items:
                            plugin_instance.shortcut_items.append(layer)
                
                # Process shortcut groups
                if "shortcut_groups" in settings:
                    from .utils import get_layer_tree_groups
                    all_groups = get_layer_tree_groups()
                    
                    for group_info in settings["shortcut_groups"]:
                        group_name = group_info.get("name", "")
                        
                        # Find group by name
                        group = None
                        for g in all_groups:
                            if g.name() == group_name:
                                group = g
                                break
                        
                        if group and group not in plugin_instance.shortcut_items:
                            plugin_instance.shortcut_items.append(group)
                
                # Process shortcut themes
                if "shortcut_themes" in settings:
                    from .utils import get_map_themes
                    all_themes = get_map_themes()
                    
                    for theme_info in settings["shortcut_themes"]:
                        theme_name = theme_info.get("name", "")
                        
                        # Check if theme exists
                        if theme_name in all_themes and theme_name not in plugin_instance.shortcut_items:
                            plugin_instance.shortcut_items.append(theme_name)
            
            # Update UI
            try:
                if hasattr(plugin_instance, 'layer_list') and plugin_instance.layer_list:
                    from qgis.PyQt.QtWidgets import QListWidgetItem
                    from qgis.PyQt.QtCore import Qt
                    
                    plugin_instance.layer_list.clear()
                    for item in plugin_instance.selected_items:
                        if isinstance(item, QgsMapLayer):
                            list_item = QListWidgetItem(item.name())
                            list_item.setData(Qt.UserRole, item.id())
                            list_item.setData(Qt.UserRole + 1, "layer")
                            plugin_instance.layer_list.addItem(list_item)
                        elif hasattr(item, 'name'):  # Group
                            list_item = QListWidgetItem(f"[GROUP] {item.name()}")
                            list_item.setData(Qt.UserRole, item.name())
                            list_item.setData(Qt.UserRole + 1, "group")
                            plugin_instance.layer_list.addItem(list_item)
                        elif isinstance(item, str):  # Theme
                            list_item = QListWidgetItem(f"[THEME] {item}")
                            list_item.setData(Qt.UserRole, item)
                            list_item.setData(Qt.UserRole + 1, "theme")
                            plugin_instance.layer_list.addItem(list_item)
            except (RuntimeError, AttributeError):
                # UI might not be ready
                pass
            
            # Set up shortcuts
            plugin_instance.setup_shortcuts()
            
            return True
            
        except Exception as e:
            try:
                if hasattr(plugin_instance, 'iface') and plugin_instance.iface:
                    plugin_instance.iface.messageBar().pushMessage(
                        "Error", 
                        f"Could not load settings from file: {str(e)}", 
                        level=1, 
                        duration=5
                    )
            except (RuntimeError, AttributeError):
                # UI might not be ready
                print(f"Error loading settings from file: {str(e)}")
            return False
