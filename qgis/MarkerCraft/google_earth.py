import os
import subprocess
from qgis.core import QgsPointXY, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject
from qgis.utils import iface

def open_in_google_earth(marker_tool, map_point=None):
    """
    Opens Google Earth at the specified map point using send2ge.py.
    
    Args:
        marker_tool: The marker tool instance for debug printing and accessing settings
        map_point: Optional QgsPointXY. If None, uses the center of the current canvas
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        marker_tool.debug_print("Opening Google Earth")
        
        # Get the coordinates to use
        if map_point is None:
            # Use center of canvas if no point specified
            map_point = iface.mapCanvas().center()
            marker_tool.debug_print(f"Using canvas center: {map_point.x()}, {map_point.y()}")
        
        # Transform coordinates to EPSG:4326 (WGS84) if needed
        canvas_crs = iface.mapCanvas().mapSettings().destinationCrs()
        wgs84_crs = QgsCoordinateReferenceSystem("EPSG:4326")
        
        if canvas_crs != wgs84_crs:
            transform = QgsCoordinateTransform(canvas_crs, wgs84_crs, QgsProject.instance())
            map_point = transform.transform(map_point)
            marker_tool.debug_print(f"Transformed to WGS84: {map_point.x()}, {map_point.y()}")
        
        # Get the latitude and longitude
        lon = map_point.x()  # X coordinate is longitude
        lat = map_point.y()  # Y coordinate is latitude
        marker_tool.debug_print(f"Coordinates for Google Earth: lat={lat}, lon={lon}")
        
        # Get the path to send2ge.py
        plugin_dir = os.path.dirname(os.path.abspath(__file__))
        send2ge_path = os.path.join(plugin_dir, 'send2ge.py')
        
        # Check if the script exists
        if not os.path.exists(send2ge_path):
            marker_tool.debug_print(f"ERROR: send2ge.py not found at {send2ge_path}")
            iface.messageBar().pushMessage("Error", "Google Earth integration script not found", level=2, duration=5)
            return False
        
        # Run the script with appropriate arguments - pass lat and lon explicitly
        marker_tool.debug_print(f"Running: python {send2ge_path} --lat {lat} --lon {lon}")
        
        # Use subprocess.Popen to avoid blocking QGIS UI
        subprocess.Popen([
            "python",
            send2ge_path,
            "--lat", str(lat),
            "--lon", str(lon)
        ])
        
        marker_tool.debug_print("Google Earth process started")
        return True
        
    except Exception as e:
        marker_tool.debug_print(f"Error opening Google Earth: {str(e)}")
        import traceback
        marker_tool.debug_print(f"Traceback: {traceback.format_exc()}")
        iface.messageBar().pushMessage("Error", f"Failed to open Google Earth: {str(e)}", level=2, duration=5)
        return False
