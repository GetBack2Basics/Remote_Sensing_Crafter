from qgis.core import QgsProject, QgsMapLayer
from qgis.PyQt.QtWidgets import QMessageBox
from qgis.PyQt.QtCore import Qt
from .utils import get_layer_tree_groups, get_map_themes

def get_filtered_layers(plugin_instance):
    """Get layers, groups and themes filtered by type and text criteria
    
    Args:
        plugin_instance: The plugin instance with filter UI elements
        
    Returns:
        tuple: (filtered_layers, filtered_groups, filtered_themes) - Lists of layers, groups, and theme names
    """
    # Get all layers from the project
    project = QgsProject.instance()
    all_layers = list(project.mapLayers().values())
    
    # Get all groups
    all_groups = get_layer_tree_groups()
    
    # Get all themes
    all_themes = get_map_themes()
    
    # Apply type filter
    filtered_layers = []
    filtered_groups = []
    filtered_themes = []
    
    # Check which filters are active
    show_raster = hasattr(plugin_instance, 'raster_checkbox') and plugin_instance.raster_checkbox.isChecked()
    show_vector = hasattr(plugin_instance, 'vector_checkbox') and plugin_instance.vector_checkbox.isChecked()
    show_groups = hasattr(plugin_instance, 'groups_checkbox') and plugin_instance.groups_checkbox.isChecked()
    show_themes = hasattr(plugin_instance, 'themes_checkbox') and plugin_instance.themes_checkbox.isChecked()
    show_all = hasattr(plugin_instance, 'all_layers_checkbox') and plugin_instance.all_layers_checkbox.isChecked()
    
    # Apply filters based on checkboxes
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
    
    # Apply text filter if provided
    text_filter = ""
    if hasattr(plugin_instance, 'layer_filter_edit') and plugin_instance.layer_filter_edit:
        text_filter = plugin_instance.layer_filter_edit.text().strip().lower()
    
    if text_filter:
        filtered_layers = [layer for layer in filtered_layers if text_filter in layer.name().lower()]
        filtered_groups = [group for group in filtered_groups if text_filter in group.name().lower()]
        filtered_themes = [theme for theme in filtered_themes if text_filter in theme.lower()]
    
    # Update filter status label if it exists
    if hasattr(plugin_instance, 'filter_status_label'):
        filter_types = []
        if show_all:
            filter_types.append("All")
        else:
            if show_raster:
                filter_types.append("Raster")
            if show_vector:
                filter_types.append("Vector")
            if show_groups:
                filter_types.append("Groups")
            if show_themes:
                filter_types.append("Themes")
        
        filter_type = ", ".join(filter_types) if filter_types else "None"
            
        if text_filter:
            plugin_instance.filter_status_label.setText(
                f"Filter: {filter_type}, Text: '{text_filter}' "
                f"({len(filtered_layers)} layers, {len(filtered_groups)} groups, {len(filtered_themes)} themes)"
            )
        else:
            plugin_instance.filter_status_label.setText(
                f"Filter: {filter_type} "
                f"({len(filtered_layers)} layers, {len(filtered_groups)} groups, {len(filtered_themes)} themes)"
            )
    
    return filtered_layers, filtered_groups, filtered_themes

def _populate_available_layers_list(plugin_instance, filtered_layers, filtered_groups, filtered_themes):
    """Helper to populate the available_layers_list widget."""
    if plugin_instance.available_layers_list:
        plugin_instance.available_layers_list.clear()

        # Add themes
        for theme in filtered_themes:
            item = QListWidgetItem(f"[THEME] {theme}")
            item.setData(Qt.UserRole, theme)
            item.setData(Qt.UserRole + 1, "theme")
            plugin_instance.available_layers_list.addItem(item)

        # Add groups
        for group in filtered_groups:
            item = QListWidgetItem(f"[GROUP] {group.name()}")
            item.setData(Qt.UserRole, group.name())
            item.setData(Qt.UserRole + 1, "group")
            plugin_instance.available_layers_list.addItem(item)

        # Add layers
        for layer in filtered_layers:
            item = QListWidgetItem(layer.name())
            item.setData(Qt.UserRole, layer.id())
            item.setData(Qt.UserRole + 1, "layer")
            plugin_instance.available_layers_list.addItem(item)

        # Force visual update
        plugin_instance.available_layers_list.update()

def apply_layer_filter(plugin_instance):
    """Apply layer filtering to the available layers list

    Args:
        plugin_instance: The plugin instance with filter UI elements

    Returns:
        bool: True if filter was applied successfully, False otherwise
    """
    try:
        # Get filtered items
        filtered_layers, filtered_groups, filtered_themes = get_filtered_layers(plugin_instance)
        _populate_available_layers_list(plugin_instance, filtered_layers, filtered_groups, filtered_themes)
        return True
    except Exception as e:
        QMessageBox.critical(
            plugin_instance.iface.mainWindow(),
            "Filter Error",
            f"Error applying layer filter: {str(e)}"
        )
        return False

def filter_by_category(plugin_instance, category_type):
    """Filter layers by specific category (raster, vector, groups, themes, all)
    
    Args:
        plugin_instance: The plugin instance with filter UI elements
        category_type: The category to filter by ("raster", "vector", "groups", "themes", "all")
        
    Returns:
        bool: True if filter was applied successfully, False otherwise
    """
    # No need to set checkbox states here - the button group in the UI handles this
    # We'll just apply the filter directly using the current filter type
    
    # Apply the filter
    try:
        # Get filtered items based on current checkbox states
        filtered_layers, filtered_groups, filtered_themes = get_filtered_layers(plugin_instance)
        _populate_available_layers_list(plugin_instance, filtered_layers, filtered_groups, filtered_themes)
        return True
    except Exception as e:
        QMessageBox.critical(
            plugin_instance.iface.mainWindow(),
            "Filter Error",
            f"Error applying filter: {str(e)}"
        )
        return False
