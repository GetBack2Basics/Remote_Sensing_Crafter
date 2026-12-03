import os
import tempfile
import subprocess
from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject, QgsPointXY
from qgis.PyQt.QtCore import Qt

def send_to_google_earth(point_x, point_y, source_crs_id="EPSG:4326"):
    """
    Send coordinates to Google Earth by creating a KML file.
    
    Args:
        point_x (float): X coordinate (longitude)
        point_y (float): Y coordinate (latitude)
        source_crs_id (str): Source coordinate reference system ID (default: EPSG:4326/WGS84)
        
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        # Create point from coordinates
        point = QgsPointXY(point_x, point_y)
        
        # Transform to WGS84 if needed
        crsSrc = QgsCoordinateReferenceSystem(source_crs_id)
        crsWGS = QgsCoordinateReferenceSystem("EPSG:4326")
        
        if crsSrc.authid() != "EPSG:4326":
            xform = QgsCoordinateTransform(crsSrc, crsWGS, QgsProject.instance())
            point = xform.transform(point)
        
        # Get the transformed coordinates
        lon = point.x()
        lat = point.y()
        
        # Create KML
        with tempfile.NamedTemporaryFile(suffix='.kml', delete=False, mode='w', encoding='utf-8') as f:
            kml_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Placemark>
    <name>Selected Location</name>
    <Point>
      <coordinates>{lon},{lat},0</coordinates>
    </Point>
  </Placemark>
</kml>'''
            f.write(kml_content)
            kml_path = f.name
        
        print(f"Created KML file at: {kml_path}")
        print(f"Opening Google Earth at coordinates: {lon}, {lat}")
        
        # Open in Google Earth
        if os.name == 'nt':  # Windows
            ge_path = r"C:\Program Files\Google\Google Earth Pro\googleearth.exe"
            if os.path.exists(ge_path):
                subprocess.Popen([ge_path, kml_path])
            else:
                # Try alternative paths
                alt_path = r"C:\Program Files (x86)\Google\Google Earth Pro\googleearth.exe"
                if os.path.exists(alt_path):
                    subprocess.Popen([alt_path, kml_path])
                else:
                    # Fallback to using os.startfile
                    os.startfile(kml_path)
        elif os.name == 'posix':  # Linux/Mac
            import platform
            if platform.system() == 'Linux':
                subprocess.call(['google-earth-pro', kml_path])
            else:  # macOS
                subprocess.call(['open', kml_path])
        
        return True
        
    except Exception as e:
        print(f"Error sending to Google Earth: {str(e)}")
        return False

# The following is used when the script is run directly as a tool
if __name__ == "__main__":
    from qgis.utils import iface
    from qgis.PyQt.QtCore import Qt
    from qgis.gui import QgsMapTool

    class GEPointTool(QgsMapTool):
        def __init__(self, canvas):
            super().__init__(canvas)
            self.canvas = canvas
            
        def canvasPressEvent(self, event):
            if event.button() == Qt.LeftButton:
                # Get coordinates from click
                x = event.pos().x()
                y = event.pos().y()
                point = self.canvas.getCoordinateTransform().toMapCoordinates(x, y)
                
                # Get the source CRS
                crsSrc = self.canvas.mapSettings().destinationCrs()
                send_to_google_earth(point.x(), point.y(), crsSrc.authid())
                
                # Deactivate tool after use
                self.canvas.unsetMapTool(self)

    # Create and activate the tool
    tool = GEPointTool(iface.mapCanvas())
    iface.mapCanvas().setMapTool(tool)
