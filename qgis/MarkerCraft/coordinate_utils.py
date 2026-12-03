import logging
from qgis.core import QgsCoordinateTransform, QgsProject, QgsCoordinateReferenceSystem, Qgis
from qgis.utils import iface

# Check if mgrs package is available
try:
    import mgrs
    MGRS_AVAILABLE = True
except ImportError:
    MGRS_AVAILABLE = False
    print("MGRS module not available. Install using: pip install mgrs")

def get_coordinate_transform(source_crs, dest_crs):
    """Create a coordinate transform between two CRSs"""
    try:
        transform = QgsCoordinateTransform(source_crs, dest_crs, QgsProject.instance())
        return transform
    except Exception as e:
        print(f"Error creating coordinate transform: {e}")
        return None

def transform_point(point, transform):
    """Transform a point using the provided transform"""
    try:
        return transform.transform(point)
    except Exception as e:
        print(f"Error transforming point: {e}")
        return point

def get_wgs84_crs():
    """Get the WGS84 CRS"""
    return QgsCoordinateReferenceSystem('EPSG:4326')

def format_as_mgrs(x, y, debug_print=None):
    """
    Format coordinates as an MGRS string.
    
    Args:
        x (float): Longitude (X coordinate)
        y (float): Latitude (Y coordinate)
        debug_print (function): Optional function to print debug messages
    
    Returns:
        str: MGRS formatted string
    """
    if debug_print is None:
        debug_print = lambda x: None
    
    # Try using the dedicated mgrs package (preferred)
    if MGRS_AVAILABLE:
        try:
            debug_print("Using dedicated MGRS package")
            m = mgrs.MGRS()
            # Note: MGRS expects lat/lon order (y, x)
            mgrs_str = m.toMGRS(y, x)
            debug_print(f"MGRS coordinate: {mgrs_str}")
            return mgrs_str
        except Exception as e:
            debug_print(f"Error with MGRS package: {e}")
            iface.messageBar().pushMessage(
                "Error", 
                f"MGRS conversion error: {str(e)}", 
                level=Qgis.Warning, 
                duration=5
            )
    
    # Try using pyproj as a fallback
    try:
        import pyproj
        debug_print(f"Trying pyproj version {getattr(pyproj, '__version__', 'unknown')}")
        
        # Try different methods depending on pyproj version
        if hasattr(pyproj, 'CRS') and hasattr(pyproj.CRS, 'from_epsg'):
            # Modern pyproj (2.0+)
            crs_4326 = pyproj.CRS.from_epsg(4326)
            transformer = pyproj.Transformer.from_crs(crs_4326, crs_4326, always_xy=True)
            debug_print("Using newer pyproj API")
            
            # This doesn't give MGRS directly, but ensures coordinates are properly formatted
            lon, lat = transformer.transform(x, y)
            # Format a basic substitute
            mgrs_str = f"LON/LAT: {lon:.6f}, {lat:.6f}"
            debug_print("WARNING: True MGRS conversion not available, returning formatted coordinates")
            return mgrs_str
        else:
            # Older pyproj versions
            debug_print("Using older pyproj API")
            p = pyproj.Proj(proj='latlong', datum='WGS84')
            lon, lat = p(x, y, inverse=True)
            mgrs_str = f"LON/LAT: {lon:.6f}, {lat:.6f}"
            debug_print("WARNING: True MGRS conversion not available, returning formatted coordinates")
            return mgrs_str
    
    except ImportError:
        debug_print("Neither mgrs nor pyproj packages available")
        return f"COORD: {x:.6f}, {y:.6f} (Install mgrs package for MGRS format)"
    
    except Exception as e:
        debug_print(f"Error in pyproj conversion: {str(e)}")
        return f"COORD: {x:.6f}, {y:.6f} (Error: {str(e)})"

import os
import subprocess
import platform
import tempfile
from qgis.core import QgsPointXY, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject
from qgis.utils import iface
from qgis.PyQt.QtCore import Qt

def convert_to_mgrs(lat, lon):
    """Convert WGS84 lat/lon to MGRS coordinate string."""
    try:
        # Import the pyproj module - install using pip if not available
        import pyproj
        
        # Create the MGRS converter
        mgrs = pyproj.Proj(proj='mgrs')
        
        # Convert to MGRS
        mgrs_str = mgrs.to_string(lon, lat)
        
        return mgrs_str
    except ImportError:
        return "ERROR: pyproj module not available. Install using pip install pyproj"
    except Exception as e:
        return f"ERROR: {str(e)}"

def format_dms_coordinate(decimal_degrees, is_lat=True):
    """Format a decimal degree coordinate as DMS (degrees, minutes, seconds)."""
    # Ensure positive value for calculation
    abs_val = abs(decimal_degrees)
    
    # Calculate components
    degrees = int(abs_val)
    minutes_full = (abs_val - degrees) * 60
    minutes = int(minutes_full)
    seconds = (minutes_full - minutes) * 60
    
    # Format with proper direction
    if is_lat:
        direction = "N" if decimal_degrees >= 0 else "S"
    else:
        direction = "E" if decimal_degrees >= 0 else "W"
    
    # Return formatted string
    return f"{degrees}°{minutes}'{seconds:.2f}\"{direction}"

def get_mgrs_from_canvas_point(point=None):
    """Get MGRS coordinate from a canvas point."""
    if point is None:
        # Use center of canvas if no point specified
        point = iface.mapCanvas().center()
    
    # Transform to WGS84 if needed
    canvas_crs = iface.mapCanvas().mapSettings().destinationCrs()
    wgs84_crs = QgsCoordinateReferenceSystem("EPSG:4326")
    
    if canvas_crs != wgs84_crs:
        transform = QgsCoordinateTransform(canvas_crs, wgs84_crs, QgsProject.instance())
        point = transform.transform(point)
    
    # Get the latitude and longitude
    lon = point.x()  # X coordinate is longitude
    lat = point.y()  # Y coordinate is latitude
    
    # Convert to MGRS
    mgrs = convert_to_mgrs(lat, lon)
    
    return mgrs, lat, lon

def format_wayback_url(lon, lat, zoom=18):
    """Format a Wayback Earth URL for the given coordinates."""
    return f"https://livingatlas.arcgis.com/wayback/#active=12428&mapCenter={lon}%2C{lat}%2C{zoom}"

def format_google_maps_url(lat, lon, zoom=18):
    """Format a Google Maps URL for the given coordinates."""
    # Get DMS format for nicer URL
    lat_dms = format_dms_coordinate(lat, is_lat=True).replace("°", "%C2%B0").replace("'", "%27").replace("\"", "%22")
    lon_dms = format_dms_coordinate(lon, is_lat=False).replace("°", "%C2%B0").replace("'", "%27").replace("\"", "%22")
    
    return f"https://www.google.com.au/maps/place/{lat_dms}+{lon_dms}/@{lat},{lon},{zoom}z"

def open_in_google_earth_app(marker_tool, map_point, param3=None):
    """
    Open Google Earth at the specified coordinates.
    
    Args:
        marker_tool: The marker tool instance (can be None)
        map_point: A QgsPointXY with the coordinates to use
        param3: Third parameter that might be passed, ignored for compatibility
        
    Returns:
        bool: Success or failure
    """
    try:
        # If map_point is None, use center of canvas
        if map_point is None:
            map_point = iface.mapCanvas().center()
            
        # Transform to WGS84 if needed
        canvas_crs = iface.mapCanvas().mapSettings().destinationCrs()
        wgs84_crs = QgsCoordinateReferenceSystem("EPSG:4326")
        
        if canvas_crs != wgs84_crs:
            transform = QgsCoordinateTransform(canvas_crs, wgs84_crs, QgsProject.instance())
            map_point = transform.transform(map_point)
        
        # Get the latitude and longitude
        lon = map_point.x()  # X coordinate is longitude
        lat = map_point.y()  # Y coordinate is latitude
        
        # Use the earth:// protocol which is simpler and more reliable
        system = platform.system()
        
        # Format the URL for Google Earth
        ge_url = f"earth://ll={lat},{lon}"
        
        if system == 'Windows':
            # On Windows, use os.startfile
            import os
            os.startfile(ge_url)
        elif system == 'Darwin':  # macOS
            subprocess.run(['open', ge_url], check=True)
        else:  # Linux and other Unix-like
            subprocess.run(['xdg-open', ge_url], check=True)
        
        # Log success
        print(f"Opened Google Earth at coordinates: {lat}, {lon}")
        if marker_tool and hasattr(marker_tool, 'debug_print'):
            marker_tool.debug_print(f"Opened Google Earth at coordinates: {lat}, {lon}")
        return True
        
    except Exception as e:
        print(f"Error opening Google Earth: {str(e)}")
        # Show error in QGIS message bar
        iface.messageBar().pushMessage(
            "Error", 
            f"Failed to open Google Earth: {str(e)}", 
            level=Qgis.Critical, 
            duration=5
        )
        if marker_tool and hasattr(marker_tool, 'debug_print'):
            marker_tool.debug_print(f"Error opening Google Earth: {str(e)}")
        return False

import webbrowser
from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject, QgsPointXY
from qgis.PyQt.QtWidgets import QApplication

class CoordinateUtils:
    """Utility class for coordinate operations like MGRS conversion and web map links"""
    
    def __init__(self, marker_tool):
        """Initialize the coordinate utils with a reference to the marker tool."""
        self.marker_tool = marker_tool
        self.canvas = marker_tool.canvas
    
    def capture_mgrs_coordinate(self, point=None):
        """Capture MGRS coordinate for the given point or current location"""
        try:
            # If no point is provided, use the center of the canvas
            if not point:
                point = self.canvas.center()
                self.marker_tool.debug_print("Using canvas center for MGRS coordinate")
                
            # Get point coordinates
            x = point.x()
            y = point.y()
            
            # Get the canvas CRS
            canvas_crs = self.canvas.mapSettings().destinationCrs()
            
            # Try to import the mgrs module (must be installed)
            try:
                import mgrs
                m = mgrs.MGRS()
                
                # If needed, convert to WGS84 first
                if canvas_crs.authid() != 'EPSG:4326':
                    wgs84 = QgsCoordinateReferenceSystem('EPSG:4326')
                    transform = QgsCoordinateTransform(canvas_crs, wgs84, QgsProject.instance())
                    wgs84_point = transform.transform(x, y)
                    x, y = wgs84_point.x(), wgs84_point.y()
                
                # Convert to MGRS
                mgrs_str = m.toMGRS(y, x, MGRSPrecision=5)  # Note: lat then lon for MGRS
                
                # Show the result in a dialog
                msg = f"MGRS Coordinate: {mgrs_str}"
                self.marker_tool.iface.messageBar().pushMessage("MGRS Coordinate", msg, level=0, duration=5)
                self.marker_tool.debug_print(msg)
                
                # Optionally copy to clipboard
                clipboard = QApplication.clipboard()
                clipboard.setText(mgrs_str)
                self.marker_tool.debug_print("MGRS coordinate copied to clipboard")
                
                return True
                
            except ImportError:
                # MGRS module not found, use a simple dialog
                msg = f"Coordinates (not MGRS): {x:.6f}, {y:.6f} - CRS: {canvas_crs.authid()}"
                self.marker_tool.iface.messageBar().pushMessage("Coordinates", msg, level=1, duration=5)
                self.marker_tool.debug_print(f"MGRS module not available. Raw coordinates: {x:.6f}, {y:.6f}")
                return True
                
        except Exception as e:
            self.marker_tool.debug_print(f"Error capturing MGRS coordinate: {str(e)}")
            import traceback
            self.marker_tool.debug_print(traceback.format_exc())
            return False
    
    def open_web_page(self, web_page_key=None, map_point=None):
        """Open a web page with coordinates from the current map view"""
        try:
            # Get the web URLs from settings
            web_urls = self.marker_tool.settings.get('tool_settings', {}).get('web_urls', {})
            self.marker_tool.debug_print(f"Available web URLs: {list(web_urls.keys())}")
            
            # If no specific web page key is provided, use the first one or 'wayback' if available
            if not web_page_key:
                web_page_key = 'wayback' if 'wayback' in web_urls else next(iter(web_urls), None)
                self.marker_tool.debug_print(f"Using default web page key: {web_page_key}")
            
            # Get the URL template
            if web_page_key not in web_urls:
                self.marker_tool.debug_print(f"Web page key '{web_page_key}' not found in settings")
                # If key not found but we have URLs, use the first one
                if web_urls:
                    web_page_key = next(iter(web_urls))
                    self.marker_tool.debug_print(f"Using first available web page key: {web_page_key}")
                else:
                    self.marker_tool.debug_print("No web URLs defined in settings")
                    return False
            
            url_template = web_urls[web_page_key]
            self.marker_tool.debug_print(f"URL template: {url_template}")
            
            # Get coordinates - use provided point or canvas center
            if not map_point:
                map_point = self.canvas.center()
                self.marker_tool.debug_print("Using canvas center for web URL coordinates")
            
            x, y = map_point.x(), map_point.y()
            
            # Get the canvas CRS
            canvas_crs = self.canvas.mapSettings().destinationCrs()
            
            # Convert to WGS84 if needed (most web maps use WGS84)
            if canvas_crs.authid() != 'EPSG:4326':
                wgs84 = QgsCoordinateReferenceSystem('EPSG:4326')
                transform = QgsCoordinateTransform(canvas_crs, wgs84, QgsProject.instance())
                wgs84_point = transform.transform(x, y)
                lon, lat = wgs84_point.x(), wgs84_point.y()
            else:
                lon, lat = x, y
                
            # Convert to Degrees Minutes Seconds format if needed for the URL
            if '{lat_dms}' in url_template or '{lon_dms}' in url_template:
                lat_dms = self._decimal_to_dms(lat, 'lat')
                lon_dms = self._decimal_to_dms(lon, 'lon')
                
                # Format the URL with DMS coordinates
                url = url_template.replace('{lat_dms}', lat_dms).replace('{lon_dms}', lon_dms)
            else:
                # Format the URL with decimal coordinates
                url = url_template.replace('{lat}', f"{lat}").replace('{lon}', f"{lon}")
            
            # Open the URL in the default web browser
            self.marker_tool.debug_print(f"Opening URL: {url}")
            webbrowser.open(url)
            return True
            
        except Exception as e:
            self.marker_tool.debug_print(f"Error opening web page: {str(e)}")
            import traceback
            self.marker_tool.debug_print(traceback.format_exc())
            return False
    
    def _decimal_to_dms(self, decimal, coord_type):
        """Convert decimal degrees to DMS format (degrees minutes seconds)"""
        negative = decimal < 0
        decimal = abs(decimal)
        degrees = int(decimal)
        decimal_minutes = (decimal - degrees) * 60
        minutes = int(decimal_minutes)
        seconds = (decimal_minutes - minutes) * 60
        
        # Format with hemisphere
        if coord_type == 'lat':
            hemisphere = 'S' if negative else 'N'
        else:  # lon
            hemisphere = 'W' if negative else 'E'
            
        return f"{degrees}%C2%B0{minutes}'{seconds:06.3f}{hemisphere}"
