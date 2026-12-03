import os
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QMessageBox
from qgis.core import QgsProject, Qgis, QgsMessageLog, QgsGeometry, QgsPointXY, QgsWkbTypes
from qgis.utils import iface

# Use absolute imports instead of relative imports
import sys
# Add the parent directory to sys.path if needed
plugin_dir = os.path.dirname(os.path.abspath(__file__))
if plugin_dir not in sys.path:
    sys.path.append(plugin_dir)

# Import our modules with relative imports
from .settings_manager import SettingsManager
from .feature_manager import FeatureManager
from .ui_manager import UIManager
from .map_tool import MarkerMapTool
from .coordinate_utils import format_as_mgrs, MGRS_AVAILABLE

# Add imports for web page functionality
import webbrowser
import math

class MarkerTool:
    """Main class that coordinates the marker tool components."""
    
    def __init__(self, canvas):
        self.debug_mode = True  # Default until settings are loaded
        self.debug_print("MarkerTool initialization started...")
        
        # Initialize settings manager first to load configuration
        try:
            self.settings_manager = SettingsManager()
            self.settings = self.settings_manager.load_settings()
            self.debug_mode = self.settings["tool_settings"]["debug_mode"]
            
            # Print active settings on startup
            self.debug_print(f"Loaded settings: {self.settings}")
            self.debug_print(f"Target layer: {self.settings.get('layer_settings', {}).get('layer_name', 'NONE')}")
            
            # Verify the layer exists
            layer_name = self.settings.get("layer_settings", {}).get("layer_name", "")
            layers = QgsProject.instance().mapLayersByName(layer_name)
            if layers:
                self.debug_print(f"Found target layer: {layer_name} with {layers[0].featureCount()} features")
            else:
                self.debug_print(f"WARNING: Target layer '{layer_name}' not found in project!")
                # List available layers for debugging
                all_layers = QgsProject.instance().mapLayers().values()
                layer_names = [layer.name() for layer in all_layers]
                self.debug_print(f"Available layers: {layer_names}")
                
        except Exception as e:
            print(f"Error loading settings: {e}")
            # If settings fail to load, use defaults
            self.settings = {
                "tool_settings": {"debug_mode": True},
                "layer_settings": {"layer_name": "cvmsre", "attribute_name": "IsClearing", "notes_column": "Notes"}
            }
        
        # Initialize state variables
        self.canvas = canvas
        self.is_active = False
        
        # Initialize components
        try:
            self.feature_manager = FeatureManager(self)
            self.ui_manager = UIManager(self)
            self.map_tool = MarkerMapTool(canvas, self)
            
            # Connect to the mapToolSet signal to track when our tool is deactivated externally
            self.canvas.mapToolSet.connect(self.on_map_tool_changed)
            
            self.debug_print("MarkerTool components initialized")
        except Exception as e:
            print(f"Error initializing components: {e}")
            # Handle initialization errors
            iface.messageBar().pushMessage(
                "Marker Tool Error", 
                f"Failed to initialize tool: {str(e)}", 
                level=Qgis.Critical
            )
    
    def toggle_tool(self):
        """Toggle the tool's active state."""
        self.is_active = not self.is_active
        if self.is_active:
            self.debug_print("Activating tool...")
            self.ui_manager.update_ui_active()
            
            # Print active settings on activation
            self.debug_print(f"Active settings: {self.settings}")
            self.debug_print(f"Target layer: {self.settings.get('layer_settings', {}).get('layer_name', 'NONE')}")
            
            # Use a timer to delay loading features slightly
            # This ensures proper thread handling
            from qgis.PyQt.QtCore import QTimer
            QTimer.singleShot(100, self.feature_manager.load_features)
            
            # Critical: Set this as the active map tool to take control of the map canvas
            self.canvas.setMapTool(self.map_tool)
            
            # Force canvas to take focus - critical for key events
            self.canvas.setFocus()
            
            # Make sure tool is shown as active
            self.map_tool.activate()  # Explicitly call activate
            
            self.debug_print("Tool activated and has control of map canvas")
        else:
            self.deactivate_tool()
    
    def deactivate_tool(self):
        """Deactivate the tool without toggling the is_active flag."""
        self.debug_print("Deactivating tool...")
        self.is_active = False
        self.ui_manager.update_ui_inactive()
        
        # Reset map tool to standard one
        if self.map_tool == self.canvas.mapTool():
            self.canvas.unsetMapTool(self.map_tool)
        
        self.debug_print("Tool deactivated")
    
    def on_map_tool_changed(self, new_tool):
        """Called when the map tool is changed by any means."""
        if new_tool != self.map_tool and self.is_active:
            self.debug_print("Map tool changed externally - tool lost control of canvas")
            self.deactivate_tool()
    
    def _show_activation_message(self):
        """Show a message box to confirm the tool is activated."""
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Information)
        msg.setWindowTitle("MarkerCraft Activated")
        msg.setText("The Marker Tool is now active and has control of the map window.")
        
        # Add information about key combinations
        key_info = "Use the following key combinations:\n"
        for marker in self.settings["markers"]:
            key = marker["key"]
            value = marker["value"]
            notes_info = "with notes" if marker["notes"] else "without notes"
            key_info += f"- {key}: Mark as '{value}' {notes_info}\n"
        
        msg.setInformativeText(key_info)
        msg.setStandardButtons(QMessageBox.Ok)
        msg.exec_()
    
    def close_tool(self):
        """Completely remove the tool."""
        self.is_active = False
        self.canvas.unsetMapTool(self.map_tool)
        self.ui_manager.remove_ui_components()
        self.debug_print("Tool closed and removed entirely")
    
    def debug_print(self, message):
        """Print debug messages if debug mode is enabled."""
        if not hasattr(self, 'debug_mode'):
            # Assume true if not set yet
            self.debug_mode = True
            
        if self.debug_mode:
            # Print to console and QGIS log panel
            print(f"[MarkerTool] {message}")
            QgsMessageLog.logMessage(f"{message}", "Marker Tool", Qgis.Info)

    def go_to_previous_feature(self):
        """Go back to the last processed feature."""
        self.debug_print("Going to previous feature")
        # Logic to go back to the last processed feature
        if hasattr(self, 'feature_manager') and hasattr(self.feature_manager, 'go_to_previous_feature'):
            self.feature_manager.go_to_previous_feature()
        else:
            self.debug_print("Feature manager doesn't support going to previous feature")

    def go_to_next_feature(self):
        """Go to the next feature."""
        self.debug_print("Going to next feature")
        # Logic to go to the next feature
        if hasattr(self, 'feature_manager') and hasattr(self.feature_manager, 'go_to_next_feature'):
            self.feature_manager.go_to_next_feature()
        else:
            self.debug_print("Feature manager doesn't support going to next feature")

    def capture_mgrs_coordinate(self, map_point=None):
        """Capture the MGRS coordinate at the specified map point or current mouse location."""
        self.debug_print(f"Capturing MGRS coordinate from map point: {map_point}")
        try:
            from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject, Qgis
            from qgis.PyQt.QtCore import QPoint, QTimer
            from qgis.PyQt.QtGui import QGuiApplication, QColor
            from qgis.gui import QgsRubberBand
            
            # We already have QgsGeometry, QgsPointXY and QgsWkbTypes imported at the module level
            
            # If no map point provided, try to get current mouse position
            if map_point is None:
                self.debug_print("No map point provided, using current cursor position")
                cursor_point = self.canvas.mouseLastXY()
                map_point = self.canvas.getCoordinateTransform().toMapCoordinates(cursor_point)
            
            self.debug_print(f"Using map coordinates: {map_point.x()}, {map_point.y()}")
            
            # Convert to WGS84
            source_crs = self.canvas.mapSettings().destinationCrs()
            dest_crs = QgsCoordinateReferenceSystem('EPSG:4326')  # WGS84
            transform = QgsCoordinateTransform(source_crs, dest_crs, QgsProject.instance())
            wgs84_point = transform.transform(map_point)
            
            self.debug_print(f"Converted to WGS84: {wgs84_point.y()}, {wgs84_point.x()}")
            
            # Get coordinate in MGRS format or fallback to lat/lon
            mgrs_string = None
            
            # Try using coordinate_utils module first
            try:
                from coordinate_utils import format_as_mgrs, MGRS_AVAILABLE
                mgrs_string = format_as_mgrs(wgs84_point.x(), wgs84_point.y(), self.debug_print)
                self.debug_print(f"Formatted using coordinate_utils: {mgrs_string}")
                
                if not MGRS_AVAILABLE:
                    self.debug_print("MGRS package not available - using lat/lon format")
                    # Create a regular lat/lon format as fallback
                    mgrs_string = f"Lat/Lon: {wgs84_point.y():.6f}, {wgs84_point.x():.6f}"
                    
                    iface.messageBar().pushMessage(
                        "MGRS Coordinates Unavailable", 
                        "Using Lat/Lon instead. For MGRS coordinates, install the mgrs package: pip install mgrs", 
                        level=Qgis.Warning, 
                        duration=5
                    )
            except ImportError as e:
                self.debug_print(f"coordinate_utils import error: {str(e)}")
                
                # Direct implementation as fallback
                try:
                    import mgrs
                    self.debug_print("Using direct MGRS package")
                    m = mgrs.MGRS()
                    # The toMGRS function expects lat/lon order (y, x)
                    mgrs_string = m.toMGRS(wgs84_point.y(), wgs84_point.x())
                    self.debug_print(f"MGRS coordinate: {mgrs_string}")
                except ImportError:
                    self.debug_print("MGRS package not installed - using lat/lon format")
                    mgrs_string = f"Lat/Lon: {wgs84_point.y():.6f}, {wgs84_point.x():.6f}"
                    iface.messageBar().pushMessage(
                        "MGRS Coordinates Unavailable", 
                        "Using Lat/Lon instead. For MGRS coordinates, install the mgrs package: pip install mgrs", 
                        level=Qgis.Warning, 
                        duration=5
                    )
                except Exception as e:
                    self.debug_print(f"Error in MGRS conversion: {str(e)}")
                    mgrs_string = f"Lat/Lon: {wgs84_point.y():.6f}, {wgs84_point.x():.6f}"
            
            # Ensure we have a coordinate string to copy
            if not mgrs_string:
                mgrs_string = f"Lat/Lon: {wgs84_point.y():.6f}, {wgs84_point.x():.6f}"
            
            # CLIPBOARD OPERATION - with enhanced error handling
            try:
                # Try multiple clipboard approaches for better compatibility
                
                # Method 1: QGuiApplication clipboard
                clipboard = QGuiApplication.clipboard()
                clipboard.setText(mgrs_string)
                self.debug_print("Coordinate copied to clipboard using QGuiApplication")
                
                # Method 2: Use pyperclip as backup if available
                try:
                    import pyperclip
                    pyperclip.copy(mgrs_string)
                    self.debug_print("Coordinate also copied using pyperclip")
                except ImportError:
                    pass  # pyperclip not available, continue with Qt clipboard
                
                clipboard_success = True
            except Exception as e:
                self.debug_print(f"Error copying to clipboard: {str(e)}")
                clipboard_success = False
            
            # Create a more visible effect to show the user something happened
            # Create a temporary point rubber band (larger and more visible)
            point_marker = QgsRubberBand(self.canvas, QgsWkbTypes.PointGeometry)
            point_marker.setColor(QColor(255, 0, 0, 200))  # Bright red
            point_marker.setWidth(15)  # Make it bigger
            point_marker.addPoint(QgsPointXY(map_point))
            
            # Create expanding circle effect for visual feedback
            circle_marker = QgsRubberBand(self.canvas, QgsWkbTypes.PolygonGeometry)
            circle_marker.setColor(QColor(255, 0, 0, 100))  # Semi-transparent red
            
            # Schedule animations
            def expand_circle():
                radius = 50  # Start with small radius in map units
                sides = 30  # Number of sides for the circle polygon
                
                def create_circle_points(center, r):
                    points = []
                    for i in range(sides + 1):
                        angle = 2 * math.pi * i / sides
                        x = center.x() + r * math.cos(angle)
                        y = center.y() + r * math.sin(angle)
                        points.append(QgsPointXY(x, y))
                    return points
                
                # Initial circle - QgsGeometry is available from the module import
                circle_marker.setToGeometry(QgsGeometry.fromPolygonXY([create_circle_points(map_point, radius)]), None)
                
                # Animation steps
                step = 0
                max_steps = 10
                
                def animate_circle():
                    nonlocal step, radius
                    step += 1
                    
                    # Increase radius and decrease opacity
                    radius += 20
                    opacity = int(100 * (1 - step/max_steps))
                    
                    # Update circle
                    circle_marker.setColor(QColor(255, 0, 0, max(opacity, 10)))
                    circle_marker.setToGeometry(QgsGeometry.fromPolygonXY([create_circle_points(map_point, radius)]), None)
                    
                    # Continue animation or clean up
                    if step < max_steps:
                        QTimer.singleShot(50, animate_circle)
                    else:
                        circle_marker.reset()
                
                # Start animation
                animate_circle()
            
            # Schedule the circle animation and cleanup
            QTimer.singleShot(10, expand_circle)
            QTimer.singleShot(1000, point_marker.reset)
            
            # Show success message with visual indication
            if clipboard_success:
                success_msg = f"{mgrs_string} copied to clipboard"
            else:
                success_msg = f"{mgrs_string} (clipboard copy failed)"
                
            iface.messageBar().pushMessage(
                "Coordinate Captured", 
                success_msg,
                level=Qgis.Success if clipboard_success else Qgis.Warning,
                duration=5
            )
            
            return mgrs_string
            
        except Exception as e:
            self.debug_print(f"Error capturing coordinate: {str(e)}")
            # Add more detailed error debugging
            import traceback
            self.debug_print(f"Detailed error: {traceback.format_exc()}")
            iface.messageBar().pushMessage(
                "Error", 
                f"Failed to capture coordinate: {str(e)}", 
                level=Qgis.Warning,
                duration=5
            )
            return None

    def zoom_to_default_scale(self):
        """Zoom current feature to default scale."""
        self.debug_print("Zooming to default scale")
        # Use the zoom_scale from settings to zoom the current feature
        if hasattr(self, 'feature_manager'):
            current_feature_id = self.feature_manager.current_feature_id
            if current_feature_id is not None:
                zoom_scale = self.settings.get("tool_settings", {}).get("zoom_scale", 10000)
                # Find the feature with the current ID
                layer_name = self.settings.get("layer_settings", {}).get("layer_name", "")
                if layer_name:
                    from qgis.core import QgsProject, QgsFeatureRequest
                    layer = QgsProject.instance().mapLayersByName(layer_name)
                    if layer:
                        layer = layer[0]
                        # Get the feature by ID
                        request = QgsFeatureRequest().setFilterFid(current_feature_id)
                        feature = next(layer.getFeatures(request), None)
                        if feature:
                            # Zoom to the feature at the default scale
                            geom = feature.geometry()
                            if geom:
                                bbox = geom.boundingBox()
                                self.canvas.setExtent(bbox)
                                self.canvas.zoomScale(float(zoom_scale))
                                self.canvas.refresh()
                                self.debug_print(f"Zoomed to feature ID {current_feature_id} at scale {zoom_scale}")
                            else:
                                self.debug_print("Feature has no geometry")
                        else:
                            self.debug_print(f"Feature ID {current_feature_id} not found")
                    else:
                        self.debug_print(f"Layer {layer_name} not found")
                else:
                    self.debug_print("No layer name specified in settings")
            else:
                self.debug_print("No current feature ID")
        else:
            self.debug_print("Feature manager not initialized")

    def open_web_page(self, web_page_key=None, map_point=None):
        """Open a web page with the current map coordinates.
        
        :param web_page_key: Which web page from settings to open
        :type web_page_key: str
        :param map_point: Explicit map point, or use current feature if None
        :type map_point: QgsPointXY
        """
        self.debug_print(f"Opening web page: {web_page_key} with point: {map_point}")
        try:
            from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject
            
            # If web_page_key is still None, default to "wayback" 
            if web_page_key is None:
                web_page_key = "wayback"
                # Try to get from settings if available
                for marker in self.settings.get("markers", []):
                    if marker.get("action") == "open_web_page" or (marker.get("key") == "e" and marker.get("action") == "click_required"):
                        web_page_key = marker.get("web_page", "wayback")
                        break
                        
            self.debug_print(f"Using web page key: {web_page_key}")

            # Get coordinates - prioritize map_point if provided
            point_to_use = None
            if map_point is not None:
                # Use the explicitly provided map point (from click)
                point_to_use = map_point
                self.debug_print(f"Using provided map point: {point_to_use.x()}, {point_to_use.y()}")
            elif self.feature_manager.current_feature is not None:
                # Fall back to current feature centroid if no map_point provided
                point_to_use = self.feature_manager.get_feature_centroid()
                self.debug_print(f"Using current feature centroid: {point_to_use.x()}, {point_to_use.y()}")
            else:
                # No point available
                from qgis.utils import iface
                from qgis.core import Qgis
                iface.messageBar().pushMessage(
                    "Error", 
                    "No coordinate available - click on the map or select a feature", 
                    level=Qgis.Warning, 
                    duration=3
                )
                self.debug_print("No coordinate available for web page")
                return
            
            # Transform to WGS84 for web mapping
            source_crs = self.canvas.mapSettings().destinationCrs()
            dest_crs = QgsCoordinateReferenceSystem("EPSG:4326")
            transform = QgsCoordinateTransform(source_crs, dest_crs, QgsProject.instance())
            wgs84_point = transform.transform(point_to_use)
            
            # Now we have the right coordinates in WGS84
            lat = wgs84_point.y()
            lon = wgs84_point.x()
            self.debug_print(f"Transformed coordinates: lat={lat}, lon={lon}")
            
            # Remaining code to format URL and open web page
            # Get web page URL template from settings
            web_urls = self.settings.get("web_urls", {})
            
            if not web_page_key:
                # If no specific page requested, get from the marker config
                for marker in self.settings.get("markers", []):
                    if marker.get("action") == "open_web_page":
                        web_page_key = marker.get("web_page")
                        break
            
            if web_page_key and web_page_key in web_urls:
                url_template = web_urls[web_page_key]
                
                # Format URL with coordinates
                url = url_template.format(
                    lat=lat,
                    lon=lon
                )
                
                self.debug_print(f"Opening URL: {url}")
                webbrowser.open(url)
                
                # Show success message
                iface.messageBar().pushMessage(
                    "Web Page Opened",
                    f"Opening {web_page_key} in your browser for location: {lat:.6f}, {lon:.6f}",
                    level=Qgis.Info,
                    duration=5
                )
            else:
                available_pages = ", ".join(web_urls.keys())
                iface.messageBar().pushMessage(
                    "Error",
                    f"Web page '{web_page_key}' not found in settings. Available: {available_pages}",
                    level=Qgis.Warning,
                    duration=5
                )
                
        except Exception as e:
            self.debug_print(f"Error opening web page: {str(e)}")
            iface.messageBar().pushMessage(
                "Error",
                f"Failed to open web page: {str(e)}",
                level=Qgis.Critical,
                duration=5
            )

    def open_in_google_earth(self, map_point=None):
        """
        Opens Google Earth at the specified map point using send2ge.py.
        
        Args:
            map_point: Optional QgsPointXY. If None, uses the center of the current canvas
        
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            self.debug_print("Opening Google Earth")
            
            # Get the coordinates to use
            if map_point is None:
                # Use center of canvas if no point specified
                map_point = self.canvas.center()
                self.debug_print(f"Using canvas center: {map_point.x()}, {map_point.y()}")
            
            # Import send2ge module
            import send2ge
            
            # Get source CRS
            canvas_crs = self.canvas.mapSettings().destinationCrs()
            
            # Use send2ge directly with the coordinates
            success = send2ge.send_to_google_earth(
                map_point.x(),  # X coordinate
                map_point.y(),  # Y coordinate
                canvas_crs.authid()  # Source CRS
            )
            
            if success:
                self.debug_print("Successfully opened Google Earth")
            else:
                self.debug_print("Failed to open Google Earth")
            
            return success
            
        except Exception as e:
            self.debug_print(f"Error opening Google Earth: {str(e)}")
            import traceback
            self.debug_print(f"Traceback: {traceback.format_exc()}")
            iface.messageBar().pushMessage("Error", f"Failed to open Google Earth: {str(e)}", level=2, duration=5)
            return False