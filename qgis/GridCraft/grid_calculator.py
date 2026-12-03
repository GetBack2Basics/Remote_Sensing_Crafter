"""
Grid calculation functionality for the GridCraft QGIS plugin.
Contains functions for calculating optimal grid sizes.
"""
from PyQt5.QtGui import QGuiApplication

def calculate_optimal_grid_size(raster_layer, scale):
    """
    Calculate an optimal grid size based on the raster layer and scale
    
    Args:
        raster_layer: QgsRasterLayer to base calculations on
        scale: Map scale (e.g. 25000 for 1:25000)
        
    Returns:
        tuple (suggested_grid_size, width, height) or None if calculation fails
    """
    try:
        dpi = QGuiApplication.primaryScreen().logicalDotsPerInch()
        
        # Get map canvas size
        from qgis.utils import iface
        map_canvas = iface.mapCanvas()
        width_pixels = map_canvas.width()
        height_pixels = map_canvas.height()
        
        # Calculate physical size
        meters_per_inch = 0.0254
        map_unit_per_pixel = (1 / dpi) * meters_per_inch * scale
        width_meters = width_pixels * map_unit_per_pixel
        height_meters = height_pixels * map_unit_per_pixel
        
        # Calculate grid size
        smaller_value_meters = min(width_meters, height_meters)
        percent_less = smaller_value_meters * 0.75
        suggested_grid_size = round(percent_less / 100) * 100
        
        # Get layer dimensions
        layer_extent = raster_layer.extent()
        width = layer_extent.width()
        height = layer_extent.height()
        
        return suggested_grid_size, width, height
    except Exception as e:
        print(f"Error calculating optimal grid size: {str(e)}")
        return None

def adjust_grid_size_from_raster(raster_layer):
    """
    Adjust grid size based on raster layer dimensions
    
    Args:
        raster_layer: QgsRasterLayer to base calculations on
    
    Returns:
        Adjusted grid size value or None if calculation fails
    """
    try:
        layer_extent = raster_layer.extent()
        adjusted_width = layer_extent.width() - (layer_extent.width() % 100)
        return adjusted_width / 2
    except Exception as e:
        print(f"Error adjusting grid size: {str(e)}")
        return None

def format_map_info(suggested_grid_size, width, height):
    """
    Format the map information text
    
    Args:
        suggested_grid_size: Calculated suggested grid size
        width: Layer width
        height: Layer height
    
    Returns:
        Formatted string with map information
    """
    return f"Width: {width:.2f} m, Height: {height:.2f} m, Suggested Grid Size: {suggested_grid_size:.0f} m"
