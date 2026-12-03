from qgis.PyQt.QtWidgets import QListWidget, QVBoxLayout, QMessageBox, QListWidgetItem
from qgis.PyQt.QtCore import Qt, QSize
from qgis.utils import iface
from qgis.core import QgsProject, QgsMapLayer
from .utils import get_layer_tree_groups, is_group, get_shortcut_display, get_map_themes

def initialize_available_layers_list(plugin_instance):
    """
    Initialize the available layers list widget if it doesn't exist
    
    Args:
        plugin_instance: The FlickerCraft plugin instance
        
    Returns:
        bool: True if initialized successfully, False otherwise
    """
    try:
        # If it already exists, return True
        if hasattr(plugin_instance, 'available_layers_list') and plugin_instance.available_layers_list is not None:
            return True
            
        # Create the list widget if it doesn't exist
        plugin_instance.available_layers_list = QListWidget()
        plugin_instance.available_layers_list.setAlternatingRowColors(True)
        plugin_instance.available_layers_list.setSelectionMode(QListWidget.ExtendedSelection)
        plugin_instance.available_layers_list.setMinimumHeight(200)
        
        # Find the parent frame for this widget
        if hasattr(plugin_instance, 'available_layers_frame') and plugin_instance.available_layers_frame is not None:
            # Add to layout if one exists
            if plugin_instance.available_layers_frame.layout() is not None:
                plugin_instance.available_layers_frame.layout().addWidget(plugin_instance.available_layers_list)
            else:
                # Create layout if needed
                layout = QVBoxLayout(plugin_instance.available_layers_frame)
                layout.addWidget(plugin_instance.available_layers_list)
        else:
            # If we can't find the frame, add it to the dock widget as a fallback
            if plugin_instance.dock_widget is not None:
                # Try to find a suitable container in the dock widget
                container = find_suitable_container(plugin_instance.dock_widget)
                if container is not None and container.layout() is not None:
                    container.layout().addWidget(plugin_instance.available_layers_list)
                else:
                    # This is a last resort - notify user we need to find a better solution
                    iface.messageBar().pushMessage(
                        "FlickerCraft", 
                        "Could not find suitable container for layer list, using temporary solution.", 
                        level=1, 
                        duration=5
                    )
                    plugin_instance.dock_widget.layout().addWidget(plugin_instance.available_layers_list)
        
        # Force update visual properties
        plugin_instance.available_layers_list.setVisible(True)
        plugin_instance.available_layers_list.setMinimumSize(QSize(200, 150))
        plugin_instance.available_layers_list.update()
        
        return True
        
    except Exception as e:
        iface.messageBar().pushMessage(
            "Flicker Error", 
            f"Failed to initialize layer list: {str(e)}", 
            level=2, 
            duration=5
        )
        return False

def find_suitable_container(widget):
    """Find a suitable container widget to add our list to"""
    # Look for likely containers (frames, groupboxes, etc.)
    for child in widget.findChildren(object):
        # Check if it's likely a container for our list
        if hasattr(child, "objectName"):
            name = child.objectName().lower()
            if "layer" in name and ("frame" in name or "container" in name or "group" in name):
                return child
    return None

def populate_available_layers_list(plugin_instance):
    """Populate the available layers list with project layers, groups, and themes"""
    # Make sure the widget is initialized
    if not initialize_available_layers_list(plugin_instance):
        return False
        
    try:
        # Clear the list
        plugin_instance.available_layers_list.clear()
        
        # Get all layers from the project
        project = QgsProject.instance()
        all_layers = list(project.mapLayers().values())
        
        # Get all groups
        all_groups = get_layer_tree_groups()
        
        # Get all themes
        all_themes = get_map_themes()
        
        # Apply filters if needed
        filtered_layers = []
        filtered_groups = []
        filtered_themes = []
        
        # Check if filter checkboxes exist and are checked
        show_raster = True
        show_vector = True
        show_groups = True
        show_themes = True
        show_all = True
        
        if hasattr(plugin_instance, 'raster_checkbox'):
            show_raster = plugin_instance.raster_checkbox.isChecked()
        if hasattr(plugin_instance, 'vector_checkbox'):
            show_vector = plugin_instance.vector_checkbox.isChecked()
        if hasattr(plugin_instance, 'groups_checkbox'):
            show_groups = plugin_instance.groups_checkbox.isChecked()
        if hasattr(plugin_instance, 'themes_checkbox'):
            show_themes = plugin_instance.themes_checkbox.isChecked()
        if hasattr(plugin_instance, 'all_layers_checkbox'):
            show_all = plugin_instance.all_layers_checkbox.isChecked()
            
        # Filter by layer type
        if show_all:
            filtered_layers = all_layers
            filtered_groups = all_groups
            filtered_themes = all_themes
        else:
            if show_raster:
                filtered_layers.extend([l for l in all_layers if l.type() == QgsMapLayer.RasterLayer])
            if show_vector:
                filtered_layers.extend([l for l in all_layers if l.type() == QgsMapLayer.VectorLayer])
            if show_groups:
                filtered_groups = all_groups
            if show_themes:
                filtered_themes = all_themes
                
        # Apply text filter if it exists
        if hasattr(plugin_instance, 'layer_filter_edit') and plugin_instance.layer_filter_edit:
            text_filter = plugin_instance.layer_filter_edit.text().strip().lower()
            if text_filter:
                filtered_layers = [layer for layer in filtered_layers if text_filter in layer.name().lower()]
                filtered_groups = [group for group in filtered_groups if text_filter in group.name().lower()]
                filtered_themes = [theme for theme in filtered_themes if text_filter in theme.lower()]
        
        # Add themes first with a prefix to distinguish them
        for theme in filtered_themes:
            item = QListWidgetItem(f"[THEME] {theme}")
            item.setData(Qt.UserRole, theme)
            item.setData(Qt.UserRole + 1, "theme")  # Store item type
            plugin_instance.available_layers_list.addItem(item)
        
        # Add groups next
        for group in filtered_groups:
            item = QListWidgetItem(f"[GROUP] {group.name()}")
            item.setData(Qt.UserRole, group.name())  # Store group name as ID
            item.setData(Qt.UserRole + 1, "group")  # Store item type
            plugin_instance.available_layers_list.addItem(item)
            
        # Add layers
        for layer in filtered_layers:
            item = QListWidgetItem(layer.name())
            item.setData(Qt.UserRole, layer.id())
            item.setData(Qt.UserRole + 1, "layer")  # Store item type
            plugin_instance.available_layers_list.addItem(item)
            
        # Show a status message with the count
        iface.messageBar().pushMessage(
            "FlickerCraft", 
            f"Displaying {len(filtered_layers)} layers, {len(filtered_groups)} groups, and {len(filtered_themes)} themes", 
            level=0, 
            duration=3
        )
        
        # Force update of the widget
        plugin_instance.available_layers_list.update()
        
        return True
        
    except Exception as e:
        iface.messageBar().pushMessage(
            "Flicker Error", 
            f"Error populating item list: {str(e)}", 
            level=2, 
            duration=5
        )
        return False

def update_shortcut_labels(plugin_instance):
    """Update the layer list items to show keyboard shortcuts"""
    if not hasattr(plugin_instance, 'layer_list') or not plugin_instance.layer_list:
        return False
        
    try:
        # Update each item in the layer list
        for i in range(plugin_instance.layer_list.count()):
            item = plugin_instance.layer_list.item(i)
            item_text = item.text()
            
            # Remove any existing shortcut label
            if '[Ctrl+' in item_text:
                item_text = item_text.split(' [Ctrl+')[0]
                
            # Add shortcut if available
            shortcut = get_shortcut_display(i)
            if shortcut:
                item.setText(f"{item_text} [{shortcut}]")
                
        return True
    except Exception as e:
        print(f"Error updating shortcut labels: {str(e)}")
        return False
