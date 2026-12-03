"""
Grid creation functionality for the GridCraft QGIS plugin.
Contains functions for creating grid cells and assigning labels.
"""
from qgis.core import (
    QgsVectorLayer, QgsField, QgsFeature, QgsGeometry, 
    QgsRectangle, QgsVectorFileWriter, QgsCoordinateTransform,
    QgsProcessingFeedback, QgsProcessingContext
)
from PyQt5.QtCore import QVariant
import processing

def pad_label(label):
    """Pad numeric part of a label with leading zeros to ensure consistent sorting"""
    num_start_index = None
    for i, char in enumerate(label):
        if char.isdigit():
            num_start_index = i
            break

    if num_start_index is None:
        return label

    alpha_part = label[:num_start_index]
    num_part = label[num_start_index:]

    padded_num_part = num_part.zfill(3)

    padded_label = alpha_part + padded_num_part
    return padded_label

def generate_row_label(index):
    """Generate alphabetic row labels (A-Z, AA-AZ, etc.)"""
    label = ""
    while index >= 0:
        label = chr(65 + index % 26) + label
        index = index // 26 - 1
        label = pad_label(label)
    return label

def create_grid(layer_extent, grid_size, crs):
    """
    Create a grid based on layer extent and grid size
    
    Args:
        layer_extent: QgsRectangle defining the area to create grid for
        grid_size: Size of each grid cell in map units
        crs: Coordinate reference system string (auth:code format)
    
    Returns:
        QgsVectorLayer with the created grid
    """
    grid_layer = QgsVectorLayer(f"Polygon?crs={crs}", "grid", "memory")
    grid_layer.startEditing()
    grid_layer.dataProvider().addAttributes([
        QgsField("grid_ref", QVariant.String),
        QgsField("comments", QVariant.String, len=254),
        QgsField("reviewed", QVariant.String, len=10)
    ])
    grid_layer.updateFields()

    # Extracting actual boundary coordinates from the raster layer extent
    xmin, ymin, xmax, ymax = layer_extent.xMinimum(), layer_extent.yMinimum(), layer_extent.xMaximum(), layer_extent.yMaximum()

    # Calculate the number of grid cells needed to cover the raster extent
    x_steps = int((xmax - xmin) / grid_size) + 1
    y_steps = int((ymax - ymin) / grid_size) + 1

    for y in range(y_steps):
        for x in range(x_steps):
            x_left = xmin + x * grid_size
            y_top = ymax - y * grid_size
            x_right = x_left + grid_size
            y_bottom = y_top - grid_size

            # Ensure grid cell doesn't extend beyond raster boundary
            x_right = min(x_right, xmax)
            y_bottom = max(y_bottom, ymin)

            row_label = generate_row_label(y)
            col_label = str(x + 1)
            grid_ref = f"{row_label}{col_label}"

            feature = QgsFeature()
            feature.setGeometry(QgsGeometry.fromRect(QgsRectangle(x_left, y_bottom, x_right, y_top)))
            feature.setAttributes([grid_ref, ""])
            grid_layer.dataProvider().addFeature(feature)

    grid_layer.commitChanges()
    return grid_layer

def clip_grid_layer(grid_layer, clip_layer):
    """
    Clip a grid layer with a polygon layer
    
    Args:
        grid_layer: The grid vector layer to clip
        clip_layer: The polygon layer to use as clip boundary
    
    Returns:
        Clipped vector layer or None if clipping failed
    """
    context = QgsProcessingContext()
    feedback = QgsProcessingFeedback()
    result = processing.run("qgis:clip", {
        'INPUT': grid_layer,
        'OVERLAY': clip_layer,
        'OUTPUT': 'memory:'
    }, context=context, feedback=feedback)
    
    return result['OUTPUT'] if 'OUTPUT' in result else None

def save_grid(layer, save_path, output_format, output_crs=None, source_crs=None):
    """
    Save the grid layer to file
    
    Args:
        layer: Vector layer to save
        save_path: Path where to save the file
        output_format: Format name (e.g., "ESRI Shapefile")
        output_crs: Target CRS (if reprojection needed)
        source_crs: Source CRS (if reprojection needed)
        
    Returns:
        (error_code, error_message) tuple
    """
    # Driver name mapping
    driver_mapping = {
        "ESRI Shapefile": "ESRI Shapefile",
        "GeoPackage": "GPKG",
        "GeoJSON": "GeoJSON",
        "KML": "KML",
        "MapInfo File": "MapInfo File"
    }
    
    driver = driver_mapping.get(output_format, "ESRI Shapefile")
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = driver
    options.layerName = layer.name()
    
    # Handle reprojection if needed
    if output_crs and source_crs and output_crs.authid() != source_crs.authid():
        options.ct = QgsCoordinateTransform(source_crs, output_crs, layer.project())
    
    return QgsVectorFileWriter.writeAsVectorFormat(layer, save_path, options)
