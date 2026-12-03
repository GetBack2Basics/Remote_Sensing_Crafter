from qgis.core import (
    QgsProject, Qgis, QgsFeatureRequest, QgsWkbTypes, QgsMessageLog,
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsGeometry, QgsPointXY, 
    QgsRectangle
)
from qgis.utils import iface
from qgis.gui import QgsRubberBand
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtCore import QTimer, Qt # Added Qt import
from qgis.PyQt.QtWidgets import QMessageBox # Added QMessageBox import

class FeatureManager:
    """Handles feature operations for the marker tool."""
    
    def __init__(self, marker_tool):
        self.marker_tool = marker_tool
        self.settings = marker_tool.settings
          # Initialize feature tracking
        self.filtered_features = []
        self.unprocessed_features = []
        self.total_feature_count = 0
        self.processed_features = set()
        self.current_feature_id = None
        self.filter_counts = {}
        
        # Initialize viewing history tracking
        self.viewed_features_history = []  # List of feature IDs in order of viewing
        self.history_index = -1  # Current position in history (-1 means no current feature)
        self.max_history_size = 100  # Limit history size to prevent memory issues
        
        # Initialize highlight rubber band for selected feature
        self.highlight_rubber_band = QgsRubberBand(
            self.marker_tool.canvas, 
            QgsWkbTypes.PolygonGeometry
        )
        self.highlight_rubber_band.setStrokeColor(QColor(255, 255, 0))  # Yellow border
        self.highlight_rubber_band.setFillColor(QColor(0, 0, 0, 0))     # Transparent fill        self.highlight_rubber_band.setWidth(3)
    
    def reset(self):
        """Reset internal state to prepare for new settings."""
        self.filtered_features = []
        self.unprocessed_features = []
        self.total_feature_count = 0
        self.processed_features = set()
        self.current_feature_id = None
        self.filter_counts = {}
        
        # Clear viewing history
        self.viewed_features_history = []
        self.history_index = -1
        
        # Clear any highlight
        if hasattr(self, 'highlight_rubber_band'):
            self.highlight_rubber_band.reset(QgsWkbTypes.PolygonGeometry)
        
        self.marker_tool.debug_print("Feature manager internal state reset")
    
    def load_features(self, auto_zoom=True):
        """Load all features from the specified layer and filter them.
        
        Args:
            auto_zoom (bool, optional): Whether to automatically zoom to the first unprocessed feature.
        """
        # Always check if we're in initialization mode - if so, disable auto_zoom
        if hasattr(self.marker_tool, 'initializing') and self.marker_tool.initializing:
            auto_zoom = False
            self.marker_tool.debug_print("Auto-zooming disabled during initialization")
        
        # Log the current settings before loading
        try:
            layer_name = self.settings["layer_settings"]["layer_name"]
            filter_field = self.settings["layer_settings"]["filter_field"]
            
            self.marker_tool.debug_print(f"About to load features. Target layer: '{layer_name}', Filter field: '{filter_field}'")
        except Exception as e:
            self.marker_tool.debug_print(f"Error accessing settings: {str(e)}")
            
        # Store the canvas extent BEFORE any operations
        if hasattr(self.marker_tool, 'canvas') and self.marker_tool.canvas:
            self._pre_load_extent = self.marker_tool.canvas.extent()
            
        # Store the auto_zoom parameter value to use later
        self._auto_zoom = auto_zoom
        
        # Use a timer with 0ms delay to ensure this runs in the main thread
        # This helps avoid threading issues with QgsProject
        QTimer.singleShot(0, self._load_features_impl)
    
    def _load_features_impl(self):
        """Implementation of load_features that runs in the main thread."""
        try:
            # Get settings and log them
            layer_name = self.settings["layer_settings"]["layer_name"]
            filter_field = self.settings["layer_settings"]["filter_field"]    
            filter_list = self.settings.get("filter_list", [])
            
            self.marker_tool.debug_print(f"Loading features from layer: '{layer_name}'")
            self.marker_tool.debug_print(f"Using filter field: '{filter_field}'")
            self.marker_tool.debug_print(f"Filter list: {filter_list}")
            
            # List all available layers for debugging
            all_layers = QgsProject.instance().mapLayers().values()
            layer_names = [layer.name() for layer in all_layers]
            self.marker_tool.debug_print(f"Available layers in project: {layer_names}")
            
            # Find the layer - using more robust methods to locate the layer
            # Method 1: Try exact name match first
            layers = QgsProject.instance().mapLayersByName(layer_name)
            # Method 2: If no exact match, try case-insensitive match
            if not layers:
                self.marker_tool.debug_print(f"Exact layer name '{layer_name}' not found, trying case-insensitive match")
                # Try a case-insensitive match
                layer_name_lower = layer_name.lower()
                for layer in all_layers:
                    if layer.name().lower() == layer_name_lower:
                        layers = [layer]
                        self.marker_tool.debug_print(f"Found case-insensitive match: '{layer.name()}'")
                        break
            # Method 3: As last resort, try partial name match
            if not layers:
                self.marker_tool.debug_print(f"No case-insensitive match found, trying partial match")
                for layer in all_layers:
                    if layer_name.lower() in layer.name().lower() or layer.name().lower() in layer_name.lower():
                        layers = [layer]
                        self.marker_tool.debug_print(f"Found partial name match: '{layer.name()}'")
                        break
            if not layers:
                # Show detailed error with all available layer names
                error_msg = f"Layer '{layer_name}' not found! Available layers: {', '.join(layer_names)}"
                self._show_message(error_msg, Qgis.Warning)
                self.marker_tool.debug_print(f"ERROR: Layer '{layer_name}' not found")
                return False
            
            layer = layers[0]
            self.marker_tool.debug_print(f"Found layer '{layer.name()}' with {layer.featureCount()} features")
            
            # Show the actual layer fields for debugging
            field_names = [field.name() for field in layer.fields()]
            self.marker_tool.debug_print(f"Layer fields: {field_names}")
            
            # Check if the attribute exists
            if filter_field not in field_names:
                self._show_message(f"Attribute '{filter_field}' not found in layer '{layer.name()}'! Available fields: {', '.join(field_names)}", Qgis.Warning)
                self.marker_tool.debug_print(f"ERROR: Attribute '{filter_field}' not found in layer")
                return False
            
            # Store all features in the layer - prevent thread blocking by using small chunks
            all_features = []
            chunk_size = 1000
            request = QgsFeatureRequest()
            iterator = layer.getFeatures(request)
            
            while True:
                chunk = []
                for i in range(chunk_size):
                    feature = next(iterator, None)
                    if feature is None:
                        break
                    chunk.append(feature)
                if not chunk:
                    break
                all_features.extend(chunk)
                # Allow UI to process events between chunks
                iface.mainWindow().repaint()
            
            self.marker_tool.debug_print(f"Loaded {len(all_features)} features from layer")
                    
            # Store features that don't have values in filter_list (unprocessed)
            self.unprocessed_features = [
                feature for feature in all_features
                if feature[filter_field] not in filter_list
            ]
            self.marker_tool.debug_print(f"Found {len(self.unprocessed_features)} unprocessed features")
            
            # Filter features that have values in the filter_list
            self.filtered_features = [
                feature for feature in all_features
                if feature[filter_field] in filter_list
            ]
            self.marker_tool.debug_print(f"Found {len(self.filtered_features)} processed features")
            
            # Total number of features in the layer
            self.total_feature_count = len(all_features)
            
            # Count occurrences of each value in filter_list in the layer
            self.filter_counts = {value: 0 for value in filter_list}
            for feature in all_features:
                attr_value = feature[filter_field]
                if attr_value in self.filter_counts:
                    self.filter_counts[attr_value] += 1
            
            # Update UI with new counts
            if hasattr(self.marker_tool, 'ui_manager') and hasattr(self.marker_tool.ui_manager, 'update_progress'):
                self.marker_tool.ui_manager.update_progress()
            else:
                self.marker_tool.debug_print("WARNING: UI manager not available for progress update")
            
            # Only zoom if auto_zoom is enabled and NOT in initialization mode
            load_zoom = (self._auto_zoom and not hasattr(self.marker_tool, 'initializing') and 
                         not self.marker_tool.initializing if hasattr(self.marker_tool, 'initializing') else self._auto_zoom)

            if self.unprocessed_features and load_zoom:
                QTimer.singleShot(10, self._delayed_zoom_to_first)
            else:
                # Restore the extent we stored before loading features
                if hasattr(self, '_pre_load_extent'):
                    self.marker_tool.canvas.setExtent(self._pre_load_extent)
                    self.marker_tool.canvas.refresh()
                    self.marker_tool.debug_print(f"Restored extent after feature loading")
                
                if not self.unprocessed_features:
                    self.marker_tool.debug_print("No unprocessed features found!")
                    self._show_message("No unprocessed features found!", Qgis.Info)
                elif not load_zoom:
                    self.marker_tool.debug_print("Auto-zooming disabled, skipping zoom to first feature")
            
            self.marker_tool.debug_print(f"Feature loading completed: {len(all_features)} total, {len(self.unprocessed_features)} unprocessed")
            return True
            
        except Exception as e:
            self._show_message(f"Error loading features: {str(e)}", Qgis.Critical)
            self.marker_tool.debug_print(f"ERROR in _load_features_impl: {str(e)}")
            # Add additional debug output
            import traceback
            self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")
            return False
    
    def _delayed_zoom_to_first(self):
        """Delayed zooming to first feature to avoid threading issues."""
        success = self.zoom_to_first_unprocessed_feature()
        if not success:
            self.marker_tool.debug_print("WARNING: Failed to zoom to first unprocessed feature")
    
    def zoom_to_first_unprocessed_feature(self):
        """Zoom to the first feature that doesn't have a value in filter_list."""
        if not self.unprocessed_features:
            self._show_message("No unprocessed features found!", Qgis.Warning)
            return False
          # Find the first unprocessed feature
        feature = self.unprocessed_features[0]
        self.set_current_feature_with_history(feature.id())
        
        # Clear any existing selection before zooming
        layer_name = self.settings["layer_settings"]["layer_name"]
        layer = QgsProject.instance().mapLayersByName(layer_name)[0]
        layer.removeSelection()
        
        # Zoom to the feature
        self.zoom_to_feature(feature)
        self.marker_tool.debug_print(f"Zoomed to first unprocessed feature ID: {feature.id()}, selection cleared")
        return True
    
    def process_feature(self, marker):
        """Process a feature with the given marker configuration."""
        if not self.unprocessed_features:
            self._show_message("No unprocessed features found!", Qgis.Warning)
            return
        
        self.marker_tool.debug_print(f"Processing feature with marker: {marker['key']} -> {marker.get('field_1', '')}")
        
        # Get the layer feature
        layer_name = self.settings["layer_settings"]["layer_name"]
        layer = QgsProject.instance().mapLayersByName(layer_name)[0]
          # Get the current feature
        current_feature = None
        for feature in self.unprocessed_features:
            if feature.id() == self.current_feature_id:
                current_feature = feature
                break
        
        if not current_feature:
            # If current feature not found, get the first unprocessed feature
            if self.unprocessed_features:
                current_feature = self.unprocessed_features[0]
                self.set_current_feature_with_history(current_feature.id())
            else:
                self._show_message("No unprocessed features available!", Qgis.Warning)
                return
        
        # Handle field_2 value based on marker configuration
        notes = None
        field_2_value = marker.get("field_2")
        
        # Parse field_2 if it's a JSON string that looks like a list
        if isinstance(field_2_value, str) and field_2_value.startswith('[') and field_2_value.endswith(']'):
            try:
                import json
                field_2_value = json.loads(field_2_value)
            except (json.JSONDecodeError, ValueError):
                # If parsing fails, keep it as a string
                pass
        
        if field_2_value == "user_input":
            notes = self.marker_tool.ui_manager.prompt_for_notes()
            if notes is None:  # User cancelled the input dialog
                return
        elif isinstance(field_2_value, list):
            notes = self.marker_tool.ui_manager.select_predefined_notes(field_2_value)
            if notes is None:  # User cancelled the selection dialog
                return
        elif field_2_value:
            # If field_2 has a direct value, use it
            notes = field_2_value
        
        # Get the field names
        field_1 = self.settings["layer_settings"]["field_1"]
        field_2 = self.settings["layer_settings"]["field_2"]
        filter_field = self.settings["layer_settings"]["filter_field"]
        
        old_value = current_feature[field_1]
        new_value = marker.get("field_1", "")
        
        # Update attributes
        self._update_feature_attribute(layer, current_feature, field_1, new_value)
        if notes and field_2:
            self._update_notes(layer, current_feature, field_2, notes)
        
        # Update counts using filter_field
        if old_value in self.filter_counts:
            self.filter_counts[old_value] -= 1
        if new_value in self.filter_counts:
            self.filter_counts[new_value] += 1
        
        # Mark as processed and remove from unprocessed list
        self.processed_features.add(current_feature.id())
        self.unprocessed_features = [f for f in self.unprocessed_features if f.id() != current_feature.id()]
        
        # Update progress UI
        self.marker_tool.ui_manager.update_progress()
        
        # Clear the highlight rubber band
        self.highlight_rubber_band.reset(QgsWkbTypes.PolygonGeometry)
        
        # Move to next unprocessed feature
        if self.unprocessed_features:
            next_feature = self.unprocessed_features[0]
            self.current_feature_id = next_feature.id()
            self.zoom_to_feature(next_feature)
            self.marker_tool.debug_print(f"Moved to next unprocessed feature: ID {next_feature.id()}")
        else:
            self._show_message("All features have been processed!", Qgis.Info)
            self.marker_tool.debug_print("All features processed!")
        
        # Refresh canvas after processing to ensure changes are visible
        self.marker_tool.canvas.refresh()
        
        # Ensure the map canvas keeps focus for subsequent key events
        self.marker_tool.canvas.setFocus()
    
    def go_to_previous_feature(self):
        """Go back to the previous feature in viewing history."""
        self.marker_tool.debug_print("Navigating to previous viewed feature")
        return self.go_to_previous_viewed_feature()
    
    def go_to_next_feature(self):
        """Go to the next feature in viewing history."""
        self.marker_tool.debug_print("Navigating to next viewed feature")
        return self.go_to_next_viewed_feature()
    
    def zoom_to_feature(self, feature):
        """Zoom to a specific feature."""
        # Use a timer with a small delay to ensure this runs in the main thread
        # This helps avoid threading issues with QgsProject
        self._zoom_feature = feature  # Store the feature to be used in the delayed function
        QTimer.singleShot(0, lambda: self._zoom_to_feature_impl(feature))
        return True
    
    def _zoom_to_feature_impl(self, feature):
        """Implementation of zoom_to_feature that runs in the main thread."""
        try:
            # Get required settings
            layer_name = self.settings["layer_settings"]["layer_name"]
            zoom_scale = self.settings["tool_settings"]["zoom_scale"]
            
            # Find the layer - use the more robust methods we implemented earlier
            all_layers = QgsProject.instance().mapLayers().values()
            layers = QgsProject.instance().mapLayersByName(layer_name)
            # Try case-insensitive match if exact match fails
            if not layers:
                self.marker_tool.debug_print(f"Exact layer name '{layer_name}' not found, trying case-insensitive match")
                layer_name_lower = layer_name.lower()
                for layer_item in all_layers: # Renamed to avoid conflict
                    if layer_item.name().lower() == layer_name_lower:
                        layers = [layer_item]
                        self.marker_tool.debug_print(f"Found case-insensitive match: '{layer_item.name()}'")
                        break
            if not layers:
                self._show_message(f"Layer '{layer_name}' not found!", Qgis.Warning)
                self.marker_tool.debug_print(f"ERROR: Cannot zoom - layer '{layer_name}' not found")
                return False
            
            layer = layers[0]
            
            # Get the geometry
            geom = feature.geometry()
            if geom is None or geom.isNull():
                self._show_message("Feature geometry is null!", Qgis.Warning)
                self.marker_tool.debug_print(f"ERROR: Cannot zoom - feature ID {feature.id()} has null geometry")
                return False
            
            # IMPORTANT: Make a copy of the geometry to avoid modifying the original
            geom = QgsGeometry(geom)
            
            # Get layer and canvas CRS
            layer_crs = layer.crs()
            canvas_crs = self.marker_tool.canvas.mapSettings().destinationCrs()
            # ENHANCED CRS HANDLING: Always transform if CRSs differ, even slightly
            # Log detailed CRS information
            self.marker_tool.debug_print(f"Layer CRS: {layer_crs.authid()} - {layer_crs.description()}")
            self.marker_tool.debug_print(f"Canvas CRS: {canvas_crs.authid()} - {canvas_crs.description()}")
            
            # Create a geometry in the correct CRS for zooming
            geom_for_zoom = QgsGeometry(geom)
            
            # ENHANCED CRS HANDLING: Always transform if CRSs differ, even slightly
            if layer_crs.authid() != canvas_crs.authid():
                self.marker_tool.debug_print(f"CRS mismatch - transforming from {layer_crs.authid()} to {canvas_crs.authid()}")
                try:
                    # Use explicit project transformation context
                    transform_context = QgsProject.instance().transformContext()
                    transform = QgsCoordinateTransform(layer_crs, canvas_crs, transform_context)
                    # Transform the geometry copy
                    transform_successful = geom_for_zoom.transform(transform) # Check success
                    
                    # Log the transformation results
                    bbox_before = geom.boundingBox()
                    bbox_after = geom_for_zoom.boundingBox()
                    self.marker_tool.debug_print(f"Transform successful: {transform_successful}")
                    self.marker_tool.debug_print(f"Before transformation: {bbox_before.toString()}")
                    self.marker_tool.debug_print(f"After transformation: {bbox_after.toString()}")
                    
                    # Check if transformation actually changed anything
                    if not transform_successful or bbox_before.toString() == bbox_after.toString():
                         self.marker_tool.debug_print("WARNING: Transform didn't change geometry or failed - verify CRS settings")
                except Exception as e:
                    # If transform fails, log and use original geometry
                    self.marker_tool.debug_print(f"Error transforming geometry: {str(e)}")
                    # Import traceback for better error info
                    import traceback
                    self.marker_tool.debug_print(f"Transform error details: {traceback.format_exc()}")
            
            # Get feature bounding box from the transformed geometry
            bbox = geom_for_zoom.boundingBox()
            if bbox.isEmpty():
                self._show_message("Feature bounding box is empty!", Qgis.Warning)
                self.marker_tool.debug_print(f"ERROR: Cannot zoom - feature ID {feature.id()} has empty bounding box")
                return False
            
            # Expand the bounding box slightly for better context
            expansion_factor = 0.2  # 20% expansion
            width_expansion = bbox.width() * expansion_factor
            height_expansion = bbox.height() * expansion_factor
            bbox.grow(max(width_expansion, height_expansion))  # Use the larger value for consistent expansion
            
            # Set the canvas extent using the transformed bounding box
            self.marker_tool.debug_print(f"Setting canvas extent to: {bbox.toString()}")
            # CRITICAL: Use setExtent with transformed bbox
            self.marker_tool.canvas.setExtent(bbox)
            self.marker_tool.canvas.zoomScale(float(zoom_scale))
            
            # Debug the final canvas extent after zooming
            self.marker_tool.debug_print(f"Final canvas extent: {self.marker_tool.canvas.extent().toString()}")
            
            # Check if highlighting is enabled using polygon_highlight_style
            highlight_style = self.settings.get("polygon_highlight_style", {})
            highlight_enabled = highlight_style.get("enabled", 
                self.settings.get("tool_settings", {}).get("highlight", True))
            
            # Apply highlighting only if enabled in settings
            if highlight_enabled:
                self.marker_tool.debug_print("Highlighting feature (enabled in settings)")
                # Apply highlight style from settings
                self._apply_highlight_style()
                # Reset and add the geometry with correct CRS
                self.highlight_rubber_band.reset(QgsWkbTypes.PolygonGeometry)
                # Ensure geom_for_zoom is valid before adding
                if geom_for_zoom and not geom_for_zoom.isNull():
                    self.highlight_rubber_band.addGeometry(geom_for_zoom, canvas_crs) 
                else:
                    self.marker_tool.debug_print("WARNING: geom_for_zoom is null or invalid, cannot highlight.")
                # Set a timer to clear the highlight after 1 second
                QTimer.singleShot(1000, lambda: self.highlight_rubber_band.reset(QgsWkbTypes.PolygonGeometry))
            else:
                # Clear any existing highlight
                self.marker_tool.debug_print("Feature highlighting disabled in settings")
                self.highlight_rubber_band.reset(QgsWkbTypes.PolygonGeometry)
            
            # Force a refresh to clear the highlight after 1 second
            self.marker_tool.canvas.refresh()
            
            # REMOVED: Don't clear the selection - keep it until a new feature is selected
            # layer.selectByIds([])
            
            self.marker_tool.debug_print(f"Successfully zoomed to feature ID {feature.id()}")
            return True
        except Exception as e:
            self._show_message(f"Error zooming to feature: {str(e)}", Qgis.Critical)
            self.marker_tool.debug_print(f"ERROR: Exception while zooming to feature: {str(e)}")
            # Add additional debug output
            import traceback
            self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")
            return False
    
    def _apply_highlight_style(self):
        """Apply highlight style settings from configuration to the rubber band."""
        try:
            # Get highlight style directly from polygon_highlight_style
            highlight_style = self.settings.get("polygon_highlight_style", {})
            
            # Check if highlighting is enabled - use enabled property from polygon_highlight_style
            highlight_enabled = highlight_style.get("enabled", 
                self.settings.get("tool_settings", {}).get("highlight", True))
            
            # If highlighting is disabled, don't apply any styles
            if not highlight_enabled:
                self.marker_tool.debug_print("Highlighting disabled in settings")
                return
            
            # Apply available styles if present
            if "color" in highlight_style and isinstance(highlight_style["color"], list) and len(highlight_style["color"]) >= 4:
                stroke_color = QColor(
                    highlight_style["color"][0],
                    highlight_style["color"][1], 
                    highlight_style["color"][2], 
                    highlight_style["color"][3]
                )
                self.highlight_rubber_band.setStrokeColor(stroke_color)
            if "fill_color" in highlight_style and isinstance(highlight_style["fill_color"], list) and len(highlight_style["fill_color"]) >= 4:
                fill_color = QColor(
                    highlight_style["fill_color"][0],
                    highlight_style["fill_color"][1],
                    highlight_style["fill_color"][2],
                    highlight_style["fill_color"][3]
                )
                self.highlight_rubber_band.setFillColor(fill_color)
            if "line_width" in highlight_style:
                self.highlight_rubber_band.setWidth(highlight_style["line_width"])
            
            if "line_style" in highlight_style:
                line_style_str = highlight_style["line_style"].lower()
                # Ensure Qt is imported and available
                # from qgis.PyQt.QtCore import Qt # Already imported at the top
                
                line_style = Qt.SolidLine  # default
                if line_style_str == "dash":
                    line_style = Qt.DashLine
                elif line_style_str == "dot":
                    line_style = Qt.DotLine
                elif line_style_str == "dashdot":
                    line_style = Qt.DashDotLine
                # Set line style if the rubber band supports it
                # QgsRubberBand uses setPenStyle, not setLineStyle
                self.highlight_rubber_band.setPenStyle(line_style)
            self.marker_tool.debug_print(f"Applied highlight style from settings: {highlight_style}")
        except Exception as e:
            self.marker_tool.debug_print(f"Error applying highlight style: {str(e)}")
    
    def _is_otf_projection_enabled(self):
        """Check if on-the-fly projection is enabled in the project."""
        # Updated to use the correct method for checking OTF
        return self.marker_tool.canvas.mapSettings().hasCrsTransformEnabled()

    
    def _update_feature_attribute(self, layer, feature, attribute_name, new_value):
        """Update a feature's attribute."""
        self._ensure_layer_is_editable(layer)
        # It's safer to get the index by name each time, in case fields change
        attr_index = layer.fields().indexOf(attribute_name)
        if attr_index == -1:
            self.marker_tool.debug_print(f"Attribute '{attribute_name}' not found in layer.")
            return False # Indicate failure
        
        success = layer.changeAttributeValue(feature.id(), attr_index, new_value)
        if not success:
            self.marker_tool.debug_print(f"Failed to update feature {feature.id()} attribute '{attribute_name}'")
        # layer.commitChanges() # Commit should be handled at a higher level or after all changes
        return success # Return success status

    def _update_notes(self, layer, feature, notes_column, new_note):
        """Update a feature's notes."""
        self._ensure_layer_is_editable(layer)
        notes_index = layer.fields().indexOf(notes_column)
        if notes_index == -1:
            self.marker_tool.debug_print(f"Notes column '{notes_column}' not found.")
            return False

        current_notes = feature[notes_column] if feature[notes_column] else ""
        updated_notes = f"{current_notes} | {new_note}" if current_notes else f"{new_note}"
        success = layer.changeAttributeValue(feature.id(), notes_index, updated_notes)
        if not success:
            self.marker_tool.debug_print(f"Failed to update notes for feature {feature.id()}")
        # layer.commitChanges() # Commit should be handled at a higher level
        return success
    
    def _ensure_layer_is_editable(self, layer):
        """Ensure a layer is editable."""
        if not layer.isEditable():
            if not layer.startEditing():
                self.marker_tool.debug_print(f"Failed to start editing on layer {layer.name()}")
                # Optionally, raise an exception or show a message
                self._show_message(f"Could not start editing layer: {layer.name()}", Qgis.Critical)
                return False
        return True
    
    def _show_message(self, message, level=Qgis.Info, duration=3): # Added duration default
        """Show a message in the QGIS message bar."""
        iface.messageBar().pushMessage("Marker Tool", message, level, duration=duration)
    
    def get_unprocessed_feature_count(self):
        """Return the count of unprocessed features."""
        if hasattr(self, 'unprocessed_features'):
            return len(self.unprocessed_features)
        return 0
    
    def reset_processed_state(self):
        """Reset the processed state for all features to allow reprocessing."""
        try:
            layer = self.get_target_layer()
            if not layer:
                self._show_message("Target layer not found for resetting state.", Qgis.Warning)
                return False
            
            # Get the field used to track processed state (filter_field)
            filter_field = self.settings["layer_settings"]["filter_field"]
            if not filter_field or filter_field not in layer.fields().names():
                self._show_message(f"Filter field '{filter_field}' not found in layer.", Qgis.Warning)
                return False
            
            # Start editing if not already editing
            was_editing = layer.isEditable()
            if not was_editing:
                if not layer.startEditing():
                    self._show_message(f"Could not start editing layer: {layer.name()}", Qgis.Critical)
                    return False
            
            # Update all features to an empty string in the filter_field
            # This effectively makes them "unprocessed" according to load_features logic
            field_idx = layer.fields().indexFromName(filter_field)
            for feature in layer.getFeatures():
                layer.changeAttributeValue(feature.id(), field_idx, None) # Set to NULL or empty
            
            # Commit changes if we started editing
            if not was_editing:
                if not layer.commitChanges():
                    self._show_message(f"Could not commit changes to layer: {layer.name()}", Qgis.Critical)
                    # Attempt to rollback if commit fails
                    layer.rollBack() 
                    return False
            
            # Reload features to update internal lists
            self.load_features(auto_zoom=False) # auto_zoom false to prevent unexpected map movement
            
            self.marker_tool.debug_print("Processed state reset for all features.")
            self._show_message("All features reset to unprocessed.", Qgis.Info)
            return True
        except Exception as e:
            self.marker_tool.debug_print(f"Error resetting processed state: {str(e)}")
            import traceback
            self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")
            self._show_message(f"Error resetting processed state: {str(e)}", Qgis.Critical)
            # Attempt to rollback if an error occurs during editing
            if layer and layer.isEditable() and not was_editing:
                layer.rollBack()
            return False
    
    def get_target_layer(self):
        """Get the target layer specified in settings."""
        try:
            layer_name = self.settings["layer_settings"]["layer_name"]
            self.marker_tool.debug_print(f"Looking for target layer: '{layer_name}'")
            
            # Try exact name match first
            layers = QgsProject.instance().mapLayersByName(layer_name)
            
            # If no exact match, try case-insensitive match
            if not layers:
                self.marker_tool.debug_print(f"Exact layer name '{layer_name}' not found, trying case-insensitive match")
                # Try a case-insensitive match
                layer_name_lower = layer_name.lower()
                all_layers_map = QgsProject.instance().mapLayers().values() # Use a different var name
                for layer_item in all_layers_map:
                    if layer_item.name().lower() == layer_name_lower:
                        layers = [layer_item]
                        self.marker_tool.debug_print(f"Found case-insensitive match: '{layer_item.name()}'")
                        break
            
            # As last resort, try partial name match
            if not layers:
                self.marker_tool.debug_print(f"No case-insensitive match found, trying partial match")
                all_layers_map = QgsProject.instance().mapLayers().values() # Use a different var name
                for layer_item in all_layers_map:
                    if layer_name.lower() in layer_item.name().lower() or layer_item.name().lower() in layer_name.lower():
                        layers = [layer_item]
                        self.marker_tool.debug_print(f"Found partial name match: '{layer_item.name()}'")
                        break
            if not layers:
                self.marker_tool.debug_print(f"ERROR: Layer '{layer_name}' not found")
                return None
            
            return layers[0]
        except Exception as e:
            self.marker_tool.debug_print(f"Error getting target layer: {str(e)}")
            return None
    
    def get_feature_by_id(self, feature_id):
        """Get a feature by its ID."""
        try:
            layer = self.get_target_layer()
            if not layer:
                return None
            
            # QgsFeatureRequest can take an iterator of FIDs
            request = QgsFeatureRequest().setFilterFids([feature_id]) 
            # getFeatures returns an iterator, convert to list and get first if exists
            features_iter = layer.getFeatures(request)
            try:
                feature = next(features_iter)
                # Ensure no more features are returned for this FID
                try:
                    next(features_iter)
                    # This case should ideally not happen for a unique FID request
                    self.marker_tool.debug_print(f"Warning: Multiple features found for FID {feature_id}")
                except StopIteration:
                    pass # Expected
                return feature
            except StopIteration:
                return None # No feature found
        except Exception as e:
            self.marker_tool.debug_print(f"Error getting feature by ID {feature_id}: {str(e)}")
            return None
    
    def get_current_feature(self):
        """Get the current feature being processed."""
        if self.current_feature_id is None:
            return None
        return self.get_feature_by_id(self.current_feature_id)
    
    def zoom_to_feature_at_scale(self, feature, scale):
        """Zoom to a feature at a specific scale."""
        try:
            # Store current scale
            # current_scale = self.marker_tool.canvas.scale() # Not strictly needed here
            
            # First zoom to the feature using the standard method
            if not self.zoom_to_feature(feature): # This is already asynchronous
                return False
            
            # Then set the specific scale using a QTimer.singleShot to ensure it runs after zoom_to_feature_impl
            # This is because zoom_to_feature itself uses a QTimer.singleShot
            QTimer.singleShot(10, lambda: self.marker_tool.canvas.zoomScale(float(scale))) # Small delay
            
            self.marker_tool.debug_print(f"Scheduled zoom to feature ID {feature.id()} at scale 1:{scale}")
            return True
        except Exception as e:
            self.marker_tool.debug_print(f"Error zooming to feature at scale: {str(e)}")
            return False
    
    def zoom_to_default_scale(self):
        """Zoom the current feature to the default scale."""
        try:
            current_feature = self.get_current_feature()
            if not current_feature:
                self._show_message("No current feature to zoom to.", Qgis.Warning)
                return False
            
            # Get default zoom scale from settings
            zoom_scale = self.settings["tool_settings"]["zoom_scale"]
                    
            # Zoom to the feature at the specified scale
            self.marker_tool.debug_print(f"Zooming to current feature ID {current_feature.id()} at default scale {zoom_scale}")
            return self.zoom_to_feature_at_scale(current_feature, zoom_scale)
        except Exception as e:
            self.marker_tool.debug_print(f"Error zooming to default scale: {str(e)}")
            import traceback
            self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")
            return False
    
    def highlight_current_feature(self):
        """Highlight the current feature."""
        current_feature = self.get_current_feature()
        if not current_feature:
            self.highlight_rubber_band.reset(QgsWkbTypes.PolygonGeometry) # Clear if no current feature
            return False

        # Check if highlighting is enabled using polygon_highlight_style
        highlight_style_settings = self.settings.get("polygon_highlight_style", {})
        highlight_enabled = highlight_style_settings.get("enabled", 
            self.settings.get("tool_settings", {}).get("highlight", True))
        
        if not highlight_enabled:
            self.highlight_rubber_band.reset(QgsWkbTypes.PolygonGeometry)
            self.marker_tool.debug_print("Feature highlighting disabled in settings")
            return False
        
        # Apply highlight style from settings
        self._apply_highlight_style()
                
        # Get the feature geometry and highlight it
        geom = current_feature.geometry()
        if geom and not geom.isNull():
            # Transform geometry to canvas CRS before highlighting
            layer = self.get_target_layer()
            if not layer: return False # Should not happen if current_feature exists

            layer_crs = layer.crs()
            canvas_crs = self.marker_tool.canvas.mapSettings().destinationCrs()
            geom_for_highlight = QgsGeometry(geom) # Work with a copy

            if layer_crs.authid() != canvas_crs.authid():
                transform_context = QgsProject.instance().transformContext()
                transform = QgsCoordinateTransform(layer_crs, canvas_crs, transform_context)
                geom_for_highlight.transform(transform)

            self.highlight_rubber_band.reset(QgsWkbTypes.PolygonGeometry)
            if not geom_for_highlight.isNull():
                 self.highlight_rubber_band.addGeometry(geom_for_highlight, canvas_crs) # Use canvas_crs with transformed geom
            self.marker_tool.canvas.refresh() # Refresh to show highlight
            return True
        else:
            self.highlight_rubber_band.reset(QgsWkbTypes.PolygonGeometry) # Clear if geometry is null
        return False
    
    def refresh_feature_counts(self):
        """Refresh the count of features based on the filter_field and filter_list."""
        try:
            layer = self.get_target_layer()
            if not layer:
                self.marker_tool.debug_print("Target layer not found for refreshing counts.")
                return False
            
            filter_field = self.settings["layer_settings"]["filter_field"]
            filter_list = self.settings.get("filter_list", []) # Values indicating "processed"
            
            if not filter_field:
                self.marker_tool.debug_print("Filter field not set for refreshing counts.")
                return False

            # Reset counts for values in filter_list
            self.filter_counts = {value: 0 for value in filter_list}
            
            # Recalculate unprocessed_features and filtered_features
            all_features_from_layer = list(layer.getFeatures()) # Get all features once
            
            self.unprocessed_features = [
                f for f in all_features_from_layer
                if f[filter_field] not in filter_list
            ]
            self.filtered_features = [
                f for f in all_features_from_layer
                if f[filter_field] in filter_list
            ]
            
            # Update counts for each value in filter_list
            for feature in self.filtered_features: # Iterate only over filtered (processed) features
                attr_value = feature[filter_field]
                if attr_value in self.filter_counts: # Should always be true by definition of filtered_features
                    self.filter_counts[attr_value] += 1
            
            self.total_feature_count = len(all_features_from_layer)
            
            self.marker_tool.debug_print(f"Refreshed feature counts: {self.filter_counts}")
            self.marker_tool.debug_print(f"Unprocessed: {len(self.unprocessed_features)}, Processed: {len(self.filtered_features)}")
            
            # Update UI
            if hasattr(self.marker_tool, 'ui_manager') and hasattr(self.marker_tool.ui_manager, 'update_progress'):
                self.marker_tool.ui_manager.update_progress()
            return True
        except Exception as e:
            self.marker_tool.debug_print(f"Error refreshing feature counts: {self.marker_tool.debug_print(str(e))}")
            import traceback
            self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")
            return False

    def init_layer(self):
        """Initialize the layer to work with based on settings."""
        try:
            # Store the current map extent before processing
            # Use a flag to indicate if extent should be restored, useful if auto_zoom happens
            self._should_restore_extent_after_init = True 
            if hasattr(self.marker_tool, 'canvas') and self.marker_tool.canvas:
                 self._init_pre_load_extent = self.marker_tool.canvas.extent()
            else:
                self._init_pre_load_extent = None

            # Access settings via the marker_tool reference
            layer_name = self.marker_tool.settings.get("layer_settings", {}).get("layer_name", "")
            
            # Log what we're doing
            self.marker_tool.debug_print(f"Initializing layer: {layer_name}")
            
            # Reset internal state before loading new features
            self.reset() 

            # Load features from the layer - auto_zoom is handled by load_features
            # but we set initializing flag to override it if needed.
            self.marker_tool.initializing = True # Signal that we are in init phase
            self.load_features(auto_zoom=self.settings.get("tool_settings",{}).get("auto_zoom_on_load",True))
            
            # After load_features (which is async), we need to handle extent restoration
            # load_features calls _load_features_impl via QTimer.singleShot.
            # The extent restoration should happen after _load_features_impl completes.
            # We can use another QTimer.singleShot for this.
            
            def finalize_init():
                self.marker_tool.initializing = False # Clear initializing flag
                if self._should_restore_extent_after_init and self._init_pre_load_extent:
                    # Only restore if auto_zoom didn't happen or was disabled during init
                    # Check if current extent is significantly different from pre-load extent
                    # This is a bit tricky because auto_zoom might have already changed it.
                    # A simpler approach: if auto_zoom was false during load_features, restore.
                    auto_zoom_during_load = self.settings.get("tool_settings",{}).get("auto_zoom_on_load",True)
                    if not auto_zoom_during_load:
                        self.marker_tool.canvas.setExtent(self._init_pre_load_extent)
                        self.marker_tool.canvas.refresh()
                        self.marker_tool.debug_print("Map extent restored after layer initialization (auto-zoom was off).")
                    else:
                         self.marker_tool.debug_print("Auto-zoom was on during init, extent not manually restored here.")
                
                self.marker_tool.debug_print(f"Layer initialization complete. Total features: {self.total_feature_count}, Unprocessed: {len(self.unprocessed_features)}")

            # Schedule finalize_init to run after _load_features_impl has likely completed.
            # A small delay should be sufficient.
            QTimer.singleShot(100, finalize_init) 

        except Exception as e:
            self.marker_tool.initializing = False # Ensure flag is cleared on error
            self.marker_tool.debug_print(f"Error initializing layer: {str(e)}")
            import traceback
            self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")

    def get_feature_at_point(self, point_xy): # Renamed arg for clarity
        """Find a feature at the given map point (canvas coordinates).
        
        Args:
            point_xy (QgsPointXY): The map point in canvas CRS to check.
        
        Returns:
            QgsFeature or None: The feature at the point, or None if not found.
        """
        try:
            layer = self.get_target_layer()
            if not layer:
                self.marker_tool.debug_print("Layer not found for point query")
                return None
            
            canvas = self.marker_tool.canvas
            
            # Transform point from canvas CRS to layer CRS
            # The input `point_xy` is assumed to be in canvas CRS if coming from mouse events.
            # If it's already map coordinates, this transform might be redundant or incorrect.
            # Assuming point_xy is from canvas.mouseLastXY() or similar, which are pixel coords.
            # It needs to be converted to map coordinates first using canvas.getCoordinateTransform().toMapCoordinates()
            # However, the original code passes `map_point` to this function, which should already be in map CRS.
            # Let's assume `point_xy` is ALREADY in map coordinates (canvas CRS).
            
            map_point_canvas_crs = QgsPointXY(point_xy) # Input point is in canvas map CRS
            layer_crs = layer.crs()
            canvas_crs = self.marker_tool.canvas.mapSettings().destinationCrs() # This is the map CRS

            search_point_layer_crs = QgsPointXY(map_point_canvas_crs) # Start with a copy

            if canvas_crs.authid() != layer_crs.authid():
                self.marker_tool.debug_print(f"Transforming point from Canvas CRS {canvas_crs.authid()} to Layer CRS {layer_crs.authid()}")
                transform = QgsCoordinateTransform(canvas_crs, layer_crs, QgsProject.instance().transformContext())
                search_point_layer_crs = transform.transform(map_point_canvas_crs)
                self.marker_tool.debug_print(f"Original point (Canvas CRS): {map_point_canvas_crs.x()}, {map_point_canvas_crs.y()}")
                self.marker_tool.debug_print(f"Transformed point (Layer CRS): {search_point_layer_crs.x()}, {search_point_layer_crs.y()}")

            # Create a small search rectangle around the point in LAYER CRS
            # Tolerance should be in map units of the layer's CRS
            # Let's define tolerance in pixels and convert, as it's more intuitive for clicking
            pixel_tolerance = self.settings.get("tool_settings", {}).get("click_tolerance_pixels", 10) # Default 10 pixels
            
            # To convert pixel tolerance to layer's map units, we need mapUnitsPerPixel for the layer's scale.
            # This is complex if the view is transformed. A simpler approach is to use a fixed map unit tolerance
            # or ensure the search rectangle is created in layer CRS correctly.
            
            # Let's use a map unit tolerance directly, assuming the layer isn't extremely scaled.
            # This might need adjustment based on typical data scales.
            # Or, create the rectangle in canvas CRS map units, then transform the rectangle.
            
            # Method: Create search rect in Canvas CRS map units, then transform to Layer CRS for query
            map_units_per_pixel = canvas.mapUnitsPerPixel()
            tolerance_canvas_map_units = pixel_tolerance * map_units_per_pixel
            
            rect_canvas_crs = QgsRectangle(
                map_point_canvas_crs.x() - tolerance_canvas_map_units,
                map_point_canvas_crs.y() - tolerance_canvas_map_units,
                map_point_canvas_crs.x() + tolerance_canvas_map_units,
                map_point_canvas_crs.y() + tolerance_canvas_map_units
            )
            self.marker_tool.debug_print(f"Search rectangle (Canvas CRS): {rect_canvas_crs.toString()}")

            search_geom_layer_crs = QgsGeometry.fromPointXY(search_point_layer_crs) # Point in layer CRS
            
            # The request should use a rectangle in the layer's CRS
            request = QgsFeatureRequest()
            if canvas_crs.authid() != layer_crs.authid():
                # Transform the search rectangle to layer CRS
                transform_to_layer = QgsCoordinateTransform(canvas_crs, layer_crs, QgsProject.instance().transformContext())
                search_rect_layer_crs = transform_to_layer.transformBoundingBox(rect_canvas_crs)
                request.setFilterRect(search_rect_layer_crs)
                self.marker_tool.debug_print(f"Search rectangle (Layer CRS): {search_rect_layer_crs.toString()}")
            else:
                request.setFilterRect(rect_canvas_crs) # CRS are the same
                self.marker_tool.debug_print(f"Search rectangle (Layer CRS - same as Canvas): {rect_canvas_crs.toString()}")

            # Set a spatial relationship filter for more precise selection (intersects)
            request.setFlags(QgsFeatureRequest.ExactIntersect)

            found_features = []
            for feature in layer.getFeatures(request):
                # Further check: does the actual geometry (not just bbox) intersect our search point?
                # This is important for non-rectangular features within the bounding box.
                if feature.geometry().intersects(search_geom_layer_crs): # Check intersection with point in layer CRS
                    self.marker_tool.debug_print(f"Found feature ID {feature.id()} intersecting the point")
                    found_features.append(feature)
            
            if found_features:
                # If multiple features found, we might need a strategy (e.g., smallest area, topmost)
                # For now, take the first one.
                selected_feature = found_features[0]
                self.marker_tool.debug_print(f"Using feature ID {selected_feature.id()}")
                
                # Select the feature in the layer for attribute table integration and visual feedback
                layer.selectByIds([selected_feature.id()])
                self.set_current_feature_with_history(selected_feature.id()) # Update current feature
                self.highlight_current_feature() # Highlight it
                return selected_feature # Return the full feature object

            self.marker_tool.debug_print("No feature found at point")
            layer.removeSelection() # Clear selection if no feature found
            return None
        except Exception as e:
            self.marker_tool.debug_print(f"Error finding feature at point: {str(e)}")
            import traceback
            self.marker_tool.debug_print(traceback.format_exc())
            if layer: layer.removeSelection()
            return None

    def _find_and_go_to_next_unprocessed(self, starting_fid=None):
        """Finds the next unprocessed feature and navigates to it.
        
        Args:
            starting_fid (int, optional): The FID to start searching from (exclusive). 
                                          If None, starts from the current_feature_id or beginning.
        Returns:
            bool: True if an unprocessed feature was found and navigated to, False otherwise.
        """
        self.marker_tool.debug_print(f"Attempting to find and go to next unprocessed feature. Starting FID: {starting_fid}")
        layer = self.get_target_layer()
        if not layer:
            self._show_message("Target layer not found for navigation.", Qgis.Warning)
            return False

        filter_field = self.settings["layer_settings"]["filter_field"]
        filter_list = self.settings.get("filter_list", []) # Values indicating "processed"

        # Determine the actual starting FID for the search loop
        search_start_fid = -1 
        if starting_fid is not None:
            search_start_fid = starting_fid
        elif self.current_feature_id is not None:
            search_start_fid = self.current_feature_id
        
        self.marker_tool.debug_print(f"Effective search_start_fid for loop: {search_start_fid}")

        # Iterate through all features to find the next unprocessed one
        # We need a reliable way to iterate through features, possibly by FID order.
        # QgsFeatureRequest().setOrderBy() could be useful if FIDs are not strictly sequential.
        # For now, assume FIDs are somewhat ordered or iterate all and check.

        all_fids_sorted = sorted([f.id() for f in layer.getFeatures()])
        if not all_fids_sorted:
            self._show_message("No features in the layer.", Qgis.Info)
            return False
        
        self.marker_tool.debug_print(f"Total FIDs in layer: {len(all_fids_sorted)}. Min: {all_fids_sorted[0]}, Max: {all_fids_sorted[-1]}")

        # Find the index of search_start_fid in the sorted list
        try:
            start_index = all_fids_sorted.index(search_start_fid) if search_start_fid != -1 else -1
        except ValueError:
            # If search_start_fid is not in the list (e.g., deleted feature), start from beginning
            self.marker_tool.debug_print(f"Starting FID {search_start_fid} not found in layer FIDs, starting search from beginning.")
            start_index = -1 
        
        # Loop through sorted FIDs, wrapping around
        num_fids = len(all_fids_sorted)
        for i in range(num_fids):
            current_check_index = (start_index + 1 + i) % num_fids # Start from FID after search_start_fid
            fid_to_check = all_fids_sorted[current_check_index]

            # Skip if it's the same as the initial starting_fid to avoid getting stuck if it was the only one
            if starting_fid is not None and fid_to_check == starting_fid and num_fids > 1:
                 # This condition is mainly to ensure we move if starting_fid was provided.
                 # If num_fids is 1, this loop runs once, and we check that single feature.
                 pass


            feature_to_check = self.get_feature_by_id(fid_to_check)
            if feature_to_check:
                filter_value = feature_to_check[filter_field]
                # Ensure filter_value is string for comparison if filter_list contains strings
                if isinstance(filter_value, (int, float)): 
                    filter_value_str = str(filter_value)
                else:
                    filter_value_str = str(filter_value) if filter_value is not None else ""


                is_processed = filter_value_str in filter_list or \
                               (filter_value is None and "" in filter_list) or \
                               (filter_value == "" and "" in filter_list)
                
                # Debugging the check
                # self.marker_tool.debug_print(f"Checking FID {fid_to_check}: Value='{filter_value_str}', Processed='{is_processed}' (Filter list: {filter_list})")

                if not is_processed:
                    self.marker_tool.debug_print(f"Found next unprocessed feature: FID {fid_to_check}, Value: '{filter_value_str}'")
                    self.set_current_feature_with_history(fid_to_check)
                    self.zoom_to_feature(feature_to_check) # zoom_to_feature handles selection and highlight
                    self.select_feature_by_id(fid_to_check) # Ensure selection and highlight
                    return True
            else:
                self.marker_tool.debug_print(f"Could not retrieve feature for FID {fid_to_check} during search.")
        
        self.marker_tool.debug_print("No unprocessed features found after checking all features.")
        self._show_message("All features appear to be processed.", Qgis.Info)
        # If no unprocessed found, current_feature_id might remain on the last processed one.
        # Or, we could clear it: self.current_feature_id = None
        return False


    def process_feature_at_point(self, map_point, marker_config): # Renamed args
        """Process a feature at a specific map point with the given marker configuration.
        
        Args:
            map_point (QgsPointXY): The map point (Canvas CRS) to find the feature.
            marker_config (dict): The marker configuration to apply.
        
        Returns:
            bool: True if successful, False otherwise.
        """
        # Find the feature at the point
        feature = self.get_feature_at_point(map_point) # This now sets current_feature_id and highlights
        if not feature:
            self._show_message("No feature found at this location to process.", Qgis.Warning)
            return False
        
        # current_feature_id is now set by get_feature_at_point
        self.marker_tool.debug_print(f"Processing feature at point, FID: {self.current_feature_id}")
        
        # Process the identified feature
        success = self.process_specific_feature(feature, marker_config)
        
        if success:
            # If the action was 'mark_text_next', then find the next unprocessed feature
            action_type = marker_config.get("action", "")
            if action_type == "mark_text_next":
                self.marker_tool.debug_print(f"Action is 'mark_text_next', finding next unprocessed from FID {feature.id()}.")
                return self._find_and_go_to_next_unprocessed(starting_fid=feature.id())
            # For other actions, processing the specific feature is enough
        return success

    def process_specific_feature(self, feature, marker_config): # Renamed arg
        """Process a specific feature with the given marker configuration.
        Commits changes immediately after updating attributes.
        
        Args:
            feature (QgsFeature): The feature to process.
            marker_config (dict): The marker configuration to apply.
        
        Returns:
            bool: True if successful, False otherwise.
        """
        if not feature:
            self._show_message("No feature provided to process.", Qgis.Warning)
            return False
        
        fid = feature.id() # Store FID for messages
        self.marker_tool.debug_print(f"Processing specific feature ID {fid} with marker: {marker_config}")
        
        layer = self.get_target_layer()
        if not layer:
            self._show_message(f"Layer '{self.settings['layer_settings']['layer_name']}' not found!", Qgis.Warning)
            return False

        # Ensure layer is editable
        was_editing = layer.isEditable()
        if not was_editing:
            if not layer.startEditing():
                self._show_message(f"Could not start editing layer: {layer.name()}", Qgis.Critical)
                return False
        
        transaction_successful = False
        try:            # Handle field_2 (notes) value based on marker configuration
            notes_value = None
            field_2_setting = marker_config.get("field_2")
            
            # Parse field_2 if it's a JSON string that looks like a list
            if isinstance(field_2_setting, str) and field_2_setting.startswith('[') and field_2_setting.endswith(']'):
                try:
                    import json
                    field_2_setting = json.loads(field_2_setting)
                except (json.JSONDecodeError, ValueError):
                    # If parsing fails, keep it as a string
                    pass

            if field_2_setting == "user_input":
                notes_value = self.marker_tool.ui_manager.prompt_for_notes()
                if notes_value is None:  # User cancelled
                    if not was_editing: layer.rollBack() # Rollback if we started editing
                    return False 
            elif isinstance(field_2_setting, list): # Predefined list
                notes_value = self.marker_tool.ui_manager.select_predefined_notes(field_2_setting)
                if notes_value is None:  # User cancelled
                    if not was_editing: layer.rollBack()
                    return False
            elif field_2_setting: # Direct value
                notes_value = str(field_2_setting)

            # Get the field names from settings
            field_1_name = self.settings["layer_settings"]["field_1"]
            field_2_name = self.settings["layer_settings"]["field_2"] # Notes field
            # filter_field_name = self.settings["layer_settings"]["filter_field"] # Used for processed status

            # Update primary field (field_1)
            field_1_value_from_marker = marker_config.get("field_1", "")
            update_success_f1 = self._update_feature_attribute(layer, feature, field_1_name, field_1_value_from_marker)
            if not update_success_f1:
                self.marker_tool.debug_print(f"Failed to update '{field_1_name}' for FID {fid}.")
                # No immediate rollback, try notes field if applicable

            # Update notes field (field_2) if a value was determined
            if notes_value is not None and field_2_name:
                update_success_f2 = self._update_notes(layer, feature, field_2_name, notes_value)
                if not update_success_f2:
                     self.marker_tool.debug_print(f"Failed to update notes '{field_2_name}' for FID {fid}.")
            
            # Commit changes if layer was not originally editing
            if not was_editing:
                if layer.commitChanges():
                    self.marker_tool.debug_print(f"Committed changes for FID {fid}.")
                    transaction_successful = True
                else:
                    self.marker_tool.debug_print(f"Failed to commit changes for FID {fid}.")
                    self._show_message(f"Failed to save changes for feature {fid}.", Qgis.Critical)
                    layer.rollBack() # Rollback on commit failure
                    return False # Critical failure
            else:
                # Layer was already editing, changes are staged but not committed by this function
                self.marker_tool.debug_print(f"Changes for FID {fid} staged (layer was already in edit mode).")
                transaction_successful = True # Staging is a success for this function's scope

            if transaction_successful:
                # Refresh the feature object to get updated values, especially if committed
                updated_feature = self.get_feature_by_id(fid)
                if updated_feature:
                    feature = updated_feature # Use the latest version

                # Update internal tracking (processed_features, unprocessed_features, counts)
                # This should reflect the new state of filter_field after update.
                self.refresh_feature_counts() # This will re-evaluate all lists and counts

                self.current_feature_id = fid # Ensure current ID is set
                
                # Update progress UI
                if hasattr(self.marker_tool, 'ui_manager'):
                    self.marker_tool.ui_manager.update_progress()
                
                self.marker_tool.canvas.refresh() # Refresh canvas
                self.marker_tool.canvas.setFocus() # Keep focus
                
                self.marker_tool.debug_print(f"Successfully processed feature ID {fid}.")
                return True
            else: # Should have been caught by commit failure
                return False

        except Exception as e:
            self.marker_tool.debug_print(f"Exception during process_specific_feature for FID {fid}: {e}")
            import traceback
            self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")
            if not was_editing and layer.isEditable(): # If we started editing, rollback
                layer.rollBack()
            return False

    def go_to_relative_feature(self, direction): # Removed point argument
        """Navigate to a feature relative to the current_feature_id.
        
        Args:
            direction (int): 1 for next, -1 for previous.
        
        Returns:
            bool: True if successful, False otherwise.
        """
        try:
            if self.current_feature_id is None:
                # If no current feature, try to go to the first (if direction is next) or last (if direction is prev)
                # Or, load features if none are loaded. For now, let's try to find first/last from existing lists.
                self.marker_tool.debug_print("No current feature. Attempting to go to first/last.")
                if not (self.filtered_features or self.unprocessed_features):
                    self.load_features(auto_zoom=True) # Load if nothing is there, will auto_zoom to first unprocessed
                    # load_features is async, so direct return might be needed or a callback.
                    # For simplicity, let's assume after this, there might be a current_feature_id.
                    # This part needs careful handling of async nature.
                    # A better approach might be to ensure features are loaded before calling this.
                    # For now, if current_feature_id is still None after a brief moment, show message.
                    QTimer.singleShot(100, lambda: self._check_and_proceed_relative(direction))
                    return True # Indicate attempt initiated
                else:
                    # If features exist but no current_id, pick first/last based on direction
                    all_features_sorted = sorted(self.filtered_features + self.unprocessed_features, key=lambda f: f.id())
                    if not all_features_sorted:
                        self._show_message("No features available to navigate to.", Qgis.Warning)
                        return False
                    target_feature = all_features_sorted[0] if direction == 1 else all_features_sorted[-1]
                    self.current_feature_id = target_feature.id()
                    self.zoom_to_feature(target_feature)
                    self.select_feature_by_id(target_feature.id())
                    self.marker_tool.debug_print(f"No current feature, navigated to {'first' if direction == 1 else 'last'} feature ID: {target_feature.id()}")
                    return True


            # Get all features sorted by ID (assuming FIDs are good for ordering)
            # Consider if a different sort order is ever needed for "next/previous"
            all_features_sorted = sorted(self.filtered_features + self.unprocessed_features, key=lambda f: f.id())
            if not all_features_sorted:
                self._show_message("No features available to navigate to.", Qgis.Warning)
                return False
            
            # Find the index of the current feature
            try:
                current_index = [f.id() for f in all_features_sorted].index(self.current_feature_id)
            except ValueError:
                self.marker_tool.debug_print(f"Current feature ID {self.current_feature_id} not found in sorted list. Reloading.")
                # This case implies inconsistency, try reloading and finding again.
                # For now, let's just show a message and fail.
                self._show_message("Current feature not found in lists. Please reload.", Qgis.Warning)
                return False
            
            # Calculate the new index
            new_index = current_index + direction
            
            # Handle wrapping around at list boundaries
            if new_index < 0:
                new_index = len(all_features_sorted) - 1
            elif new_index >= len(all_features_sorted):
                new_index = 0
            
            # Get the target feature and update current ID
            target_feature = all_features_sorted[new_index]
            self.current_feature_id = target_feature.id()
            
            # Zoom to the feature and select it
            self.zoom_to_feature(target_feature)
            self.select_feature_by_id(target_feature.id()) # Ensures selection and highlight
            self.marker_tool.debug_print(f"Navigated from FID {all_features_sorted[current_index].id()} to {target_feature.id()}")
            return True
        except Exception as e:
            self.marker_tool.debug_print(f"Error navigating relative features: {str(e)}")
            import traceback
            self.marker_tool.debug_print(traceback.format_exc())
            return False

    def _check_and_proceed_relative(self, direction):
        """Helper for go_to_relative_feature after a potential async load."""
        if self.current_feature_id is None: # If still no current feature
             all_features_sorted = sorted(self.filtered_features + self.unprocessed_features, key=lambda f: f.id())
             if not all_features_sorted:
                self._show_message("No features available to navigate to.", Qgis.Warning)
                return
             target_feature = all_features_sorted[0] if direction == 1 else all_features_sorted[-1]
             self.current_feature_id = target_feature.id()
             self.zoom_to_feature(target_feature)
             self.select_feature_by_id(target_feature.id())
             self.marker_tool.debug_print(f"No current feature, navigated to {'first' if direction == 1 else 'last'} feature ID: {target_feature.id()}")
        else:
            # current_feature_id was set by load_features (e.g. auto_zoom to first unprocessed)
            # Now call go_to_relative_feature again, it should work
            self.go_to_relative_feature(direction)


    def mark_text_next(self, value_to_apply): # Renamed arg
        """Mark the current feature with the provided value and move to the next UNPROCESSED feature.
        
        Args:
            value_to_apply (str): The text value to apply to the feature's primary field.
        
        Returns:
            bool: True if marking was successful (navigation result separate).
        """
        self.marker_tool.debug_print(f"Processing mark_text_next with value: '{value_to_apply}'")
        
        current_feature_before_mark = self.get_current_feature()
        if not current_feature_before_mark:
            self._show_message("No feature selected to mark.", Qgis.Warning)
            return False # Cannot mark if no current feature

        fid_before_mark = current_feature_before_mark.id()

        # Create a marker configuration for this operation
        # This will apply 'value_to_apply' to 'field_1'
        marker_config = {
            "field_1": value_to_apply,
            # "field_2": None, # Or handle notes if needed for this action
            "action": "mark_text_next" # For logging or specific handling if any
        }
        
        # Process (mark) the current feature
        # process_specific_feature handles edit session and commit
        success_marking = self.process_specific_feature(current_feature_before_mark, marker_config)
        
        if success_marking:
            self.marker_tool.debug_print(f"Successfully marked FID {fid_before_mark}. Now finding next unprocessed.")
            # After successful marking, find and go to the next unprocessed feature
            # _find_and_go_to_next_unprocessed will start search from fid_before_mark + 1 (effectively)
            nav_success = self._find_and_go_to_next_unprocessed(starting_fid=fid_before_mark)
            if not nav_success:
                self.marker_tool.debug_print("Marking successful, but could not navigate to a new unprocessed feature (or all are processed).")
            return True # Mark operation itself was successful
        else:
            self.marker_tool.debug_print(f"Failed to mark feature FID {fid_before_mark}, not navigating.")
            return False
    
    def go_to_next_feature_by_fid(self, current_fid_val): # Renamed arg
        """Go to the feature with FID = current_fid_val + 1.
        
        Args:
            current_fid_val (int): The current feature ID.
        
        Returns:
            bool: True if successful, False otherwise.
        """
        self.marker_tool.debug_print(f"Attempting to navigate to FID numerically after: {current_fid_val}")
        
        next_fid_to_try = current_fid_val + 1
        
        feature = self.get_feature_by_id(next_fid_to_try)
        
        if feature:
            self.current_feature_id = feature.id() # Should be next_fid_to_try
            self.zoom_to_feature(feature)
            self.select_feature_by_id(feature.id()) # Ensure selection and highlight
            self.marker_tool.debug_print(f"Moved to next feature by FID: {feature.id()}")
            return True
        else:
            # Fallback: if direct FID+1 doesn't exist, try to find the smallest FID > current_fid_val
            self.marker_tool.debug_print(f"No feature found with FID {next_fid_to_try}. Trying to find next available FID.")
            layer = self.get_target_layer()
            if not layer:
                self._show_message("Target layer not found for FID navigation.", Qgis.Warning)
                return False

            all_fids_sorted = sorted([f.id() for f in layer.getFeatures()])
            
            found_next_available_fid = None
            for fid_in_layer in all_fids_sorted:
                if fid_in_layer > current_fid_val:
                    found_next_available_fid = fid_in_layer
                    break
            
            if found_next_available_fid is not None:
                next_available_feature = self.get_feature_by_id(found_next_available_fid)
                if next_available_feature:
                    self.current_feature_id = next_available_feature.id()
                    self.zoom_to_feature(next_available_feature)
                    self.select_feature_by_id(next_available_feature.id())
                    self.marker_tool.debug_print(f"Moved to next available feature by FID: {next_available_feature.id()}")
                    return True

            self.marker_tool.debug_print(f"No feature found with FID numerically greater than {current_fid_val}.")
            self._show_message(f"No feature found with ID greater than {current_fid_val}.", Qgis.Info)
            return False
    
    def mark_feature(self, value_to_apply): # Renamed arg
        """Mark the current feature with the provided value (simple mark, no navigation).
        
        Args:
            value_to_apply (str): The text value to apply to the feature's primary field.
        
        Returns:
            bool: True if successful, False otherwise.
        """
        self.marker_tool.debug_print(f"Marking current feature with value: '{value_to_apply}'")
        
        current_feature_obj = self.get_current_feature()
        if not current_feature_obj:
            self._show_message("No feature selected to mark.", Qgis.Warning)
            return False
        
        # Create a marker configuration for this operation
        marker_config = {
            "field_1": value_to_apply,
            "action": "mark_text_only" # Distinguish from mark_text_next
        }
        
        # Process the feature using the robust process_specific_feature method
        success = self.process_specific_feature(current_feature_obj, marker_config)
        
        if success:
            self.marker_tool.debug_print(f"Successfully marked feature {current_feature_obj.id()} with value: '{value_to_apply}'.")
        else:
            self.marker_tool.debug_print(f"Failed to mark feature {current_feature_obj.id()}.")
        
        return success
    
    def select_feature_by_id(self, feature_id_to_select): # Renamed arg
        """Select a feature by ID, make it the current feature, zoom and highlight.
        
        Args:
            feature_id_to_select (int): The ID of the feature to select.
        
        Returns:
            bool: True if successful, False otherwise.
        """
        try:
            layer = self.get_target_layer()
            if not layer:
                self.marker_tool.debug_print("Target layer not found for selection by ID.")
                return False
            
            feature = self.get_feature_by_id(feature_id_to_select) # Use existing robust getter
            
            if feature:
                self.set_current_feature_with_history(feature.id()) # Should be feature_id_to_select
                
                # Select the feature in the layer (for attribute table etc.)
                layer.selectByIds([feature.id()]) 
                self.marker_tool.debug_print(f"Selected feature ID: {feature.id()} in layer.")
                
                # Zoom to the feature (zoom_to_feature is async and handles its own highlight logic)
                self.zoom_to_feature(feature) 
                
                # Explicitly call highlight_current_feature to ensure our standard highlight is applied
                # QTimer.singleShot(10, self.highlight_current_feature) # Slight delay after zoom starts
                # zoom_to_feature already handles highlighting if enabled.
                # If a different/persistent highlight is needed upon selection, it can be done here.
                # For now, rely on zoom_to_feature's highlight.                return True
            else:
                self.marker_tool.debug_print(f"Feature ID {feature_id_to_select} not found in layer.")
                # self._show_message(f"Feature ID {feature_id_to_select} not found.", Qgis.Warning) # Optional message
                return False
        except Exception as e:
            self.marker_tool.debug_print(f"Error in select_feature_by_id for FID {feature_id_to_select}: {str(e)}")
            import traceback
            self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")
            return False
    
    # === VIEWING HISTORY MANAGEMENT ===
    
    def add_to_viewing_history(self, feature_id):
        """Add a feature ID to the viewing history.
        
        Args:
            feature_id (int): The feature ID to add to history.
        """
        if feature_id is None:
            return
            
        # Allow duplicates in history - this enables proper back/forward navigation
        # even when the same feature is visited multiple times
        
        # Add to the end of the history
        self.viewed_features_history.append(feature_id)
        
        # Limit history size
        if len(self.viewed_features_history) > self.max_history_size:
            self.viewed_features_history.pop(0)  # Remove oldest entry
        
        # Update current position in history to the last item
        self.history_index = len(self.viewed_features_history) - 1
        
        self.marker_tool.debug_print(f"Added feature {feature_id} to viewing history. History size: {len(self.viewed_features_history)}, Index: {self.history_index}")
        self.marker_tool.debug_print(f"History: {self.viewed_features_history[-10:]}")  # Show last 10 entries for debugging
    
    def go_to_previous_viewed_feature(self):
        """Navigate to the previous feature in viewing history."""
        if not self.viewed_features_history:
            self._show_message("No viewing history available.", Qgis.Info)
            return False
        
        self.marker_tool.debug_print(f"BEFORE previous nav: history_index={self.history_index}, history_length={len(self.viewed_features_history)}")
        self.marker_tool.debug_print(f"History: {self.viewed_features_history}")
        
        if self.history_index <= 0:
            self._show_message("Already at the oldest viewed feature.", Qgis.Info)
            return False
        
        # Move to previous in history
        self.history_index -= 1
        previous_feature_id = self.viewed_features_history[self.history_index]
        
        self.marker_tool.debug_print(f"AFTER previous nav: history_index={self.history_index}, navigating to feature {previous_feature_id}")
        
        # Get the feature and navigate to it
        feature = self.get_feature_by_id(previous_feature_id)
        if feature:
            self.current_feature_id = previous_feature_id
            # Don't add to history since we're navigating through history
            self._navigate_to_feature_without_history(feature)
            self.marker_tool.debug_print(f"Successfully navigated to previous viewed feature ID: {previous_feature_id} (history index: {self.history_index})")
            return True
        else:            # Feature not found, remove from history and try again
            self.marker_tool.debug_print(f"Feature {previous_feature_id} not found, removing from history")
            self.viewed_features_history.pop(self.history_index)
            if self.history_index >= len(self.viewed_features_history):
                self.history_index = len(self.viewed_features_history) - 1
            return self.go_to_previous_viewed_feature()  # Recursive call to try next
    
    def go_to_next_viewed_feature(self):
        """Navigate to the next feature in viewing history."""
        if not self.viewed_features_history:
            self._show_message("No viewing history available.", Qgis.Info)
            return False
        
        self.marker_tool.debug_print(f"BEFORE next nav: history_index={self.history_index}, history_length={len(self.viewed_features_history)}")
        self.marker_tool.debug_print(f"History: {self.viewed_features_history}")
        
        if self.history_index >= len(self.viewed_features_history) - 1:
            self._show_message("Already at the newest viewed feature.", Qgis.Info)
            return False
        
        # Move to next in history
        self.history_index += 1
        next_feature_id = self.viewed_features_history[self.history_index]
        
        self.marker_tool.debug_print(f"AFTER next nav: history_index={self.history_index}, navigating to feature {next_feature_id}")
        
        # Get the feature and navigate to it
        feature = self.get_feature_by_id(next_feature_id)
        if feature:
            self.current_feature_id = next_feature_id
            # Don't add to history since we're navigating through history
            self._navigate_to_feature_without_history(feature)
            self.marker_tool.debug_print(f"Successfully navigated to next viewed feature ID: {next_feature_id} (history index: {self.history_index})")
            return True
        else:
            # Feature not found, remove from history and try again
            self.marker_tool.debug_print(f"Feature {next_feature_id} not found, removing from history")
            self.viewed_features_history.pop(self.history_index)
            self.history_index -= 1  # Adjust index since we removed an item
            return self.go_to_next_viewed_feature()  # Recursive call to try nextemoving from history")
            self.viewed_features_history.pop(self.history_index)
            self.history_index -= 1  # Adjust index since we removed an item
            return self.go_to_next_viewed_feature()  # Recursive call to try next
    
    def _navigate_to_feature_without_history(self, feature):
        """Navigate to a feature without adding it to viewing history.
        
        Args:
            feature: The QgsFeature to navigate to.
        """
        self.zoom_to_feature(feature)
        self.select_feature_by_id(feature.id())
    
    # === END VIEWING HISTORY MANAGEMENT ===

    def set_current_feature_with_history(self, feature_id):
        """Set the current feature and add it to viewing history.
        
        Args:
            feature_id (int): The feature ID to set as current.
        """
        self.current_feature_id = feature_id
        self.add_to_viewing_history(feature_id)