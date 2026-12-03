from qgis.PyQt.QtCore import Qt, QEvent, QTimer
from qgis.PyQt.QtWidgets import QApplication, QMessageBox
from qgis.PyQt.QtGui import QColor
from qgis.gui import QgsMapTool, QgsMapCanvas, QgsRubberBand
from qgis.utils import iface
from qgis.core import QgsGeometry, QgsPointXY, QgsWkbTypes, QgsRectangle, QgsProject, Qgis

class MarkerMapTool(QgsMapTool):
    """
    Custom map tool that handles keyboard and mouse events for the marker tool.
    This is the class that takes control of the map window and captures events.
    """
    
    def __init__(self, canvas, marker_tool):
        super().__init__(canvas)
        self.canvas = canvas
        self.marker_tool = marker_tool
        
        # Store initial extent to prevent zooming
        self.previous_extent = None
        
        # Get settings
        settings = marker_tool.settings
        
        # Track key states with better precision - separate alt+key from regular key
        self.pressed_keys = set()  # Track all pressed keys by keycode
        self.active_modifiers = set()  # Track active modifiers (alt, ctrl)
        self.pressed_key_chars = set()  # Track character representations
        
        # Remember the last key combination attempted
        self.last_key_combo = None
        self.last_key_char = None
        self.last_time = 0  # For timing
        
        # Track pending actions that require mouse clicks
        self.pending_click_action = None
        self.pending_click_marker = None
        self.pending_action_time = 0
        
        # Use values from settings or defaults
        self.click_action_timeout = settings.get("tool_settings", {}).get("click_action_timeout", 5000)  # 5 seconds timeout
        
        # Flag to track if we're handling a key press from a left click
        self._from_left_click = False
        
        # Add highlight timer for temporary highlighting
        self.highlight_timer = QTimer()
        self.highlight_timer.setSingleShot(True)
        self.highlight_timer.timeout.connect(self._clear_highlight)
        self.highlight_duration = settings.get("tool_settings", {}).get("highlight_duration", 1000)  # 1 second duration
        
        # Create a rubber band to show active state
        self.rubber_band = QgsRubberBand(self.canvas, QgsWkbTypes.PolygonGeometry)
        self.rubber_band.setColor(QColor(255, 0, 0, 50))  # Semi-transparent red
        self.rubber_band.setWidth(2)
        
        # Important! For QGIS to recognize this as the active tool
        self.setCursor(Qt.CrossCursor)
        
        # Build a dictionary of key combinations to their actions
        self.key_mapping = self._build_key_mapping()
        
        # Create a reverse mapping from action types to key combinations
        self.action_to_key = self._build_action_mapping()
        
        # Print all available key combinations for debugging
        self._print_available_keys()
        
        self.marker_tool.debug_print("MarkerMapTool initialized")
        
        # Add a timer for keyboard state cleanup
        self.key_timeout = settings.get("tool_settings", {}).get("key_timeout", 2000)  # 2 seconds in milliseconds
        self.key_timer = QTimer()
        self.key_timer.setSingleShot(True)
        self.key_timer.timeout.connect(self._clear_key_states)
        
        # Add a timer to check for expired pending actions
        self.pending_action_timer = QTimer()
        self.pending_action_timer.setInterval(1000)  # Check every second
        self.pending_action_timer.timeout.connect(self._check_pending_action_timeout)
        self.pending_action_timer.start()
        
        # Add a timer to delay extent restoration to ensure it runs after any implicit zoom
        self.extent_restoration_timer = QTimer()
        self.extent_restoration_timer.setSingleShot(True)
        self.extent_restoration_timer.timeout.connect(self._restore_extent)
        
    def refresh_key_mappings(self):
        """Refresh key mappings from current settings."""
        self.marker_tool.debug_print("Refreshing key mappings - current count: " + str(len(self.key_mapping or {})))
        self.key_mapping = self._build_key_mapping()
        self.action_to_key = self._build_action_mapping()
        self._print_available_keys()
        self.marker_tool.debug_print("Key mappings refreshed - new count: " + str(len(self.key_mapping or {})))
    
    def _print_available_keys(self):
        """Print all available key combinations for debugging."""
        if not hasattr(self.marker_tool, 'debug_print'):
            print("Debug print not available")
            return
            
        self.marker_tool.debug_print("Available key combinations:")
        if hasattr(self, 'key_mapping') and self.key_mapping:
            for key, value in self.key_mapping.items():
                if 'marker' in value and isinstance(value['marker'], dict):
                    action = value['marker'].get('action', 'N/A')
                    key_value = value['marker'].get('value', '')
                    self.marker_tool.debug_print(f"  {key}: action={action}, value={key_value}")
                else:
                    self.marker_tool.debug_print(f"  {key}: incomplete mapping")
        else:
            self.marker_tool.debug_print("  No key mappings defined!")
    
    def _build_key_mapping(self):
        """Build a mapping of key combinations to their actions."""
        key_map = {}
        if not hasattr(self.marker_tool, 'settings'):
            self.marker_tool.debug_print("ERROR: marker_tool has no settings attribute")
            return key_map
            
        # Get settings directly from marker_tool to ensure they're always fresh
        settings = self.marker_tool.settings
        
        try:
            # Debug the settings structure
            if not settings:
                self.marker_tool.debug_print("ERROR: settings is None or empty")
                return key_map
                
            # Check if key_bindings exists in settings
            if "key_bindings" in settings:
                key_bindings = settings["key_bindings"]
                
                # Log what we found
                binding_count = len(key_bindings) if isinstance(key_bindings, dict) else 0
                self.marker_tool.debug_print(f"Found {binding_count} key bindings in settings")
                  # Process each binding
                for key_combo, binding in key_bindings.items():
                    # Check if binding has a modifier property
                    binding_modifier = binding.get("modifier")
                    
                    # Extract key parts (modifier and key)
                    if "+" in key_combo:
                        # Format: "modifier+key" (e.g., alt+y, ctrl+z)
                        key_parts = key_combo.split("+")
                        if len(key_parts) >= 2:
                            modifier = key_parts[0].lower()
                            key_char = key_parts[1].lower()
                        else:
                            self.marker_tool.debug_print(f"Invalid key combo format: {key_combo}")
                            continue
                    else:
                        # Single key, check if there's a modifier in binding
                        if binding_modifier:
                            modifier = binding_modifier.lower()
                            key_char = key_combo.lower()
                        else:
                            modifier = None
                            key_char = key_combo.lower()
                    
                    # Create a composite key for lookup
                    if modifier:
                        composite_key = f"{modifier}+{key_char}"
                    else:
                        composite_key = key_char
                    
                    # Get the Qt key code for this key char (try uppercase first)
                    key_code = getattr(Qt, f"Key_{key_char.upper()}", None)
                    
                    # Create marker-like structure from binding
                    marker = {
                        "key": key_combo,
                        "action": binding.get("action", "mark_text"),
                        "field_1": binding.get("field_1", ""),
                        "field_2": binding.get("field_2", ""),
                        "instruction": binding.get("instruction", "")
                    }
                    
                    # Add any additional properties from binding
                    for k, v in binding.items():
                        if k not in ["action", "field_1", "field_2", "instruction"]:
                            marker[k] = v
                    
                    key_map[composite_key] = {
                        "key_code": key_code,
                        "marker": marker,
                        "modifier": modifier,
                        "key_char": key_char
                    }
                    
                    action_type = binding.get("action", "mark_text")
                    self.marker_tool.debug_print(f"Mapped key combination: {composite_key} to action: {action_type}")
            else:
                self.marker_tool.debug_print("WARNING: No key_bindings found in settings")
                
            # If we have no key mappings, log the settings structure to help diagnose
            if not key_map:
                self.marker_tool.debug_print("No key mappings could be created. Settings keys: " 
                                            + str(list(settings.keys())))
            
        except Exception as e:
            self.marker_tool.debug_print(f"Error building key mapping: {str(e)}")
            import traceback
            self.marker_tool.debug_print(f"Traceback: {traceback.format_exc()}")
                
        return key_map
    
    def _build_action_mapping(self):
        """Build a mapping of action types to their key combinations."""
        action_map = {}
        for key, value in self.key_mapping.items():
            marker = value["marker"]
            if "action" in marker:
                action_type = marker["action"]
                action_map[action_type] = key
        
        self.marker_tool.debug_print(f"Action to key mapping: {action_map}")
        return action_map
    
    def _get_action_requiring_click(self, composite_key):
        """Check if the key combination requires a click to complete."""
        if (composite_key not in self.key_mapping):
            return None
            
        marker = self.key_mapping[composite_key]["marker"]
        
        # Check if this action is marked as standalone (doesn't require click)
        if marker.get("standalone", False):
            return None
        
        # Currently only "capture_mgrs" action requires a click
        if "action" in marker and marker["action"] == "capture_mgrs":
            return marker["action"]
            
        return None
        
    def _check_pending_action_timeout(self):
        """Check if pending action has timed out."""
        if self.pending_click_action:
            current_time = self._get_current_time()
            if current_time - self.pending_action_time > self.click_action_timeout:
                self.marker_tool.debug_print(f"Pending action '{self.pending_click_action}' timed out")
                self._clear_pending_action()
                # Reset rubber band color
                self.rubber_band.setColor(QColor(255, 0, 0, 50))
                self.canvas.refresh()
    
    def _set_pending_action(self, action_type, marker):
        """Set a pending action that requires a click."""
        self.pending_click_action = action_type
        self.pending_click_marker = marker
        self.pending_action_time = self._get_current_time()
        
        # Get highlight colors from settings or use defaults
        settings = self.marker_tool.settings
        highlight_colors = settings.get("tool_settings", {}).get("highlight_colors", {})
        
        # Visual indication based on action type
        if action_type == "capture_mgrs":
            # Make the visual indication more prominent for MGRS capture
            mgrs_color = highlight_colors.get("mgrs", [255, 0, 255, 100])  # Default to magenta if not specified
            self.rubber_band.setColor(QColor(*mgrs_color))  # Brighter purple for MGRS capture
            self.canvas.refresh()
            
            # Show user message
            iface.messageBar().pushMessage(
                "MGRS Capture Ready", 
                "Click on the map to capture coordinate at click location", 
                level=Qgis.Info, 
                duration=5
            )
        else:
            # Generic message for other action types
            iface.messageBar().pushMessage(
                "Action Ready", 
                f"Click on the map to complete '{action_type}' action", 
                level=Qgis.Info, 
                duration=5
            )
        
        self.marker_tool.debug_print(f"Set pending click action: {action_type}")
    
    def _clear_pending_action(self):
        """Clear any pending click action."""
        old_action = self.pending_click_action
        self.pending_click_action = None
        self.pending_click_marker = None
        self.marker_tool.debug_print(f"Cleared pending click action: {old_action}")

    def _get_current_time(self):
        """Get current time in milliseconds."""
        import time
        return int(time.time() * 1000)
    
    def _clear_key_states(self):
        """Clear any lingering key states to prevent 'stuck' keys."""
        self.marker_tool.debug_print("Clearing key states due to timeout or explicit reset")
        self.pressed_keys.clear()
        self.active_modifiers.clear()
        self.pressed_key_chars.clear()
        self.last_key_combo = None
        self.last_key_char = None
        
        # Note: Don't clear pending actions here - they have their own timeout
        
        # Reset rubber band color if no pending action
        if not self.pending_click_action:
            self.rubber_band.setColor(QColor(255, 0, 0, 50))  # Back to red
            self.canvas.refresh()
    
    def keyPressEvent(self, event):    
        """Handle key press events using settings from JSON."""
        if not self.marker_tool.is_active:
            return
            
        try:
            # Get key code and safe character representation
            key_code = event.key()
            key_text = event.text().lower()
            
            # Store all pressed keys
            self.pressed_keys.add(key_code)
            
            # Enhanced logging for all key press events to help diagnose issues
            self.marker_tool.debug_print(f"Key press detected - code: {key_code}, text: '{key_text}'")
            
            # Get key char more reliably
            key_char = None
            if key_text and len(key_text) == 1:
                key_char = key_text
                self.pressed_key_chars.add(key_char)
            elif 65 <= key_code <= 90:  # A-Z range
                key_char = chr(key_code + 32)  # Convert to lowercase
                self.pressed_key_chars.add(key_char)
            
            # Get current mouse position for feature operations
            cursor_pos = self.canvas.mouseLastXY()
            map_point = self.canvas.getCoordinateTransform().toMapCoordinates(cursor_pos)
            self.marker_tool.debug_print(f"Current mouse position: {map_point.x()}, {map_point.y()}")
            
            # --- MODIFICATION START ---
            # Determine if the current key press could lead to a defined action,
            # and only highlight if so.
            is_potentially_bound_key = False
            if key_char:
                current_event_modifiers = event.modifiers()
                # Check for Alt + key
                if current_event_modifiers & Qt.AltModifier and f"alt+{key_char}" in self.key_mapping:
                    is_potentially_bound_key = True
                # Check for Ctrl + key
                elif current_event_modifiers & Qt.ControlModifier and f"ctrl+{key_char}" in self.key_mapping:
                    is_potentially_bound_key = True
                # Check for plain key (no common modifiers like Alt, Ctrl, Shift)
                elif not (current_event_modifiers & (Qt.AltModifier | Qt.ControlModifier | Qt.ShiftModifier)):
                    if key_char in self.key_mapping and self.key_mapping[key_char].get("modifier") is None:
                        is_potentially_bound_key = True
            
            if is_potentially_bound_key:
                # Try to find a feature at the current mouse position (for visual feedback only)
                feature = self.marker_tool.feature_manager.get_feature_at_point(map_point)
                if feature:
                    self.marker_tool.debug_print(f"Found feature ID {feature.id()} at mouse position")
                    # Store this as the current feature for highlighting
                    self.current_feature = feature
                    # Highlight feature with temporary display
                    self.highlight_feature(feature)
                else:
                    self.marker_tool.debug_print("No feature found at current mouse position")
            # --- MODIFICATION END ---
            
            # Only register the key for later use with mouse click or Alt modifier
            # IMPORTANT: Don't execute any actions here for normal key presses
            if key_char:
                self.marker_tool.debug_print(f"Recording key press for: {key_char} - ready for Alt or left click")
                self.last_key_char = key_char
                import time
                self.last_time = time.time()
                # Start the key timeout timer
                self.key_timer.start(self.key_timeout)
            
            # Track modifiers more explicitly and process actions ONLY if Alt is pressed
            modifiers = event.modifiers()
            if modifiers & Qt.AltModifier:
                self.active_modifiers.add('alt')
                # Visual feedback for Alt modifier
                if not self.pending_click_action:  # Don't override pending action color
                    self.rubber_band.setColor(QColor(0, 255, 0, 70))  # Green for Alt
                
                # Check for Alt+key combinations - these are processed immediately
                if key_char:
                    combo = f"alt+{key_char}"
                    if combo in self.key_mapping:
                        self.marker_tool.debug_print(f"Found Alt+key binding: {combo}")
                        self.last_key_combo = combo
                        # Check if this action requires a mouse click
                        action_type = self._get_action_requiring_click(combo)
                        if action_type:
                            # Set pending action instead of executing immediately
                            self._set_pending_action(action_type, self.key_mapping[combo]["marker"])
                        else:
                            # Process the action immediately for Alt+key combinations
                            self.handle_key_event(combo)
                        
                        return
            if modifiers & Qt.ControlModifier:
                self.active_modifiers.add('ctrl')
                # Visual feedback for Ctrl modifier
                if not self.pending_click_action:  # Don't override pending action color
                    self.rubber_band.setColor(QColor(0, 0, 255, 70))  # Blue for Ctrl
                
                # Check for Ctrl+key combinations
                if key_char:
                    combo = f"ctrl+{key_char}"
                    if combo in self.key_mapping:
                        self.marker_tool.debug_print(f"Found Ctrl+key binding: {combo}")
                        self.last_key_combo = combo
                        
                        # Alt is required, so we don't process Ctrl+key immediately
                        # unless it's a "require click" action
                        action_type = self._get_action_requiring_click(combo)
                        if action_type:
                            # Set pending action instead of executing immediately
                            self._set_pending_action(action_type, self.key_mapping[combo]["marker"])
                        
                        return
            # Force canvas refresh to show modifier change
            self.canvas.refresh()
            
            # Log what keys are being pressed
            self.marker_tool.debug_print(f"Key pressed: code={key_code}, char='{key_char}', modifiers={self.active_modifiers}")
            
        except Exception as e:
            self.marker_tool.debug_print(f"Error in keyPressEvent: {str(e)}")
            import traceback
            self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")
    
    def keyReleaseEvent(self, event):        
        """Handle key release events."""
        try:
            key_code = event.key()
            key_text = event.text().lower()
            
            # Log the key release with more detail
            self.marker_tool.debug_print(f"Key release - code: {key_code}, text: '{key_text}'")
            
            # Remove from pressed keys
            if key_code in self.pressed_keys:
                self.pressed_keys.remove(key_code)
            
            # Remove from pressed key chars
            key_char = None
            if key_text and len(key_text) == 1 and key_text.isalpha():
                key_char = key_text
                if key_char in self.pressed_key_chars:
                    self.pressed_key_chars.remove(key_char)
            elif 65 <= key_code <= 90:  # A-Z range
                key_char = chr(key_code + 32)  # Convert to lowercase
                if key_char in self.pressed_key_chars:
                    self.pressed_key_chars.remove(key_char)
            elif 97 <= key_code <= 122:  # a-z range
                key_char = chr(key_code)
                if key_char in self.pressed_key_chars:
                    self.pressed_key_chars.remove(key_char)
            
            # Check specifically for modifier keys
            if key_code == Qt.Key_Alt:
                self.active_modifiers.discard('alt')
                self.marker_tool.debug_print("Alt key released")
                
                # Don't clear the combo if there's a pending action
                if not self.pending_click_action:
                    if self.last_key_combo and self.last_key_combo.startswith('alt+'):
                        self.last_key_combo = None
            if key_code == Qt.Key_Control:
                self.active_modifiers.discard('ctrl')
                self.marker_tool.debug_print("Ctrl key released")
                
                # Don't clear the combo if there's a pending action
                if not self.pending_click_action:
                    if self.last_key_combo and self.last_key_combo.startswith('ctrl+'):
                        self.last_key_combo = None
            
            # Reset rubber band color when all modifiers are released
            if not self.active_modifiers and not self.pending_click_action:
                self.rubber_band.setColor(QColor(255, 0, 0, 50))  # Back to red
                self.canvas.refresh()
            
            # Start cleanup timer to ensure key states aren't stuck
            self.key_timer.start(self.key_timeout)
            
            self.marker_tool.debug_print(f"Key released: {key_code}, active keys: {self.pressed_keys}, chars: {self.pressed_key_chars}")
            
        except Exception as e:
            self.marker_tool.debug_print(f"Error in keyReleaseEvent: {str(e)}")
            import traceback
            self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")
    
    def canvasReleaseEvent(self, event):            
        """Handle canvas release events."""
        # Check if the marker tool is active, with a safety check for the attribute
        if not hasattr(self.marker_tool, 'is_active') or not self.marker_tool.is_active:
            # Tool is not active, don't process clicks
            return
        
        self.marker_tool.debug_print("========== CANVAS RELEASE EVENT ==========")
        self.marker_tool.debug_print(f"Current key mappings: {list(self.key_mapping.keys())}")
        self.marker_tool.debug_print(f"Last key combo: {self.last_key_combo}")
        self.marker_tool.debug_print(f"Last key char: {self.last_key_char}")
        self.marker_tool.debug_print(f"Pressed key chars: {self.pressed_key_chars}")
        self.marker_tool.debug_print("=======================================")
        
        try:
            # Get the map point where the user clicked
            clicked_point = self.toMapCoordinates(event.pos())
            self.marker_tool.debug_print(f"Canvas click at coordinates: {clicked_point.x()}, {clicked_point.y()}")
            
            # Store current extent before any processing
            current_extent = self.canvas.extent()
            
            # Left click only
            if event.button() == Qt.LeftButton:
                # Check for a key that was pressed recently or is currently being pressed
                key_to_check = None
                # First check currently pressed keys
                if len(self.pressed_key_chars) > 0:
                    key_to_check = list(self.pressed_key_chars)[0] 
                    self.marker_tool.debug_print(f"Using currently pressed key: {key_to_check}")
                # Then check recently pressed key
                elif self.last_key_char:
                    import time
                    # Check if key was pressed recently (within last 2 seconds)
                    elapsed = time.time() - self.last_time
                    if elapsed < 2.0:  # 2 second threshold
                        key_to_check = self.last_key_char
                        self.marker_tool.debug_print(f"Using recently pressed key: {key_to_check}, elapsed: {elapsed:.2f}s")
                
                # If no key is being pressed, don't process the click (unless it's a pending action)
                if not key_to_check and not self.pending_click_action:
                    self.marker_tool.debug_print("Left click without any key pressed - ignoring")
                    return
                
                # Special case for 'g' key to maintain backward compatibility
                if key_to_check == 'g':
                    self.marker_tool.debug_print(f"'G' key + click detected, sending to Google Earth")
                    
                    # Import the send2ge module and use it directly
                    import send2ge
                    
                    # Get source CRS
                    canvas_crs = self.canvas.mapSettings().destinationCrs()
                    
                    # Send coordinates to Google Earth
                    success = send2ge.send_to_google_earth(
                        clicked_point.x(),
                        clicked_point.y(),
                        canvas_crs.authid()
                    )
                    
                    if success:
                        self.marker_tool.debug_print("Successfully sent coordinates to Google Earth")
                    else:
                        self.marker_tool.debug_print("Failed to send coordinates to Google Earth")
                    
                    # Clear key states
                    self._clear_key_states()
                    return
                
                # Process a key+click combination if we have a key
                if key_to_check:
                    self.marker_tool.debug_print(f"Processing key+click action for key: {key_to_check}")
                    processed = False
                    
                    # IMPORTANT: Set flag to indicate this is from a left click (for handle_key_event)
                    self._from_left_click = True
                    
                    # Check key_bindings format (new format)
                    if key_to_check in self.key_mapping:
                        mapping = self.key_mapping[key_to_check]
                        marker = mapping["marker"]
                        self.marker_tool.debug_print(f"Found key binding: {key_to_check} -> {marker}")
                        
                        # Extract action from marker before using it
                        action = marker.get("action", "")
                        self.marker_tool.debug_print(f"Action from key binding: {action}")
                        
                        # Handle different action types using mouse position for feature operations
                        if action == "mark_text":
                            self.marker_tool.debug_print(f"Processing mark_text action at click position")
                            self.marker_tool.feature_manager.process_feature_at_point(clicked_point, marker)
                            processed = True
                        elif action == "mark_text_next":
                            self.marker_tool.debug_print(f"Processing mark_text_next action at click position")
                            # The improved process_feature_at_point in feature_manager will handle
                            # both marking and navigating to next FIDs
                            self.marker_tool.feature_manager.process_feature_at_point(clicked_point, marker)
                            processed = True
                        elif action == "capture_mgrs":
                            self.marker_tool.debug_print("Capturing MGRS coordinate")
                            # Use the MarkerTool instance from MarkerCraftPlugin
                            if hasattr(self.marker_tool, 'marker_tool_instance'):
                                self.marker_tool.marker_tool_instance.capture_mgrs_coordinate(clicked_point)
                            else:
                                self.marker_tool.debug_print("ERROR: marker_tool_instance not found on MarkerCraftPlugin")
                            processed = True
                        elif action == "open_web_url":
                            # Open web URL
                            self.marker_tool.debug_print("Opening web URL")
                            # Fix: Pass the field_1 value as the web_page_key parameter
                            web_page_key = marker.get('field_1', '')
                            self.marker_tool.open_web_page(web_page_key=web_page_key, map_point=clicked_point)
                            processed = True
                        elif action == "prev_feature" or action == "previous_feature":
                            self.marker_tool.debug_print("Going to previous feature")
                            self.marker_tool.feature_manager.go_to_previous_feature()
                            processed = True
                        elif action == "next_feature":
                            self.marker_tool.debug_print("Going to next feature")
                            self.marker_tool.feature_manager.go_to_next_feature()
                            processed = True
                        elif action == "zoom_default":
                            # Find feature at click position and zoom to it at default scale
                            feature = self.marker_tool.feature_manager.get_feature_at_point(clicked_point)
                            if feature:
                                self.marker_tool.debug_print(f"Zooming feature at click position to default scale")
                                zoom_scale = self.marker_tool.settings["tool_settings"]["zoom_scale"]
                                self.marker_tool.feature_manager.zoom_to_feature_at_scale(feature, zoom_scale)
                                processed = True
                            else:
                                self.marker_tool.debug_print("No feature found at click position for zoom")
                    # If we processed a click action, clear key states and return
                    if processed:
                        self._from_left_click = False  # Reset flag
                        self.marker_tool.debug_print("Key+click action processed successfully")
                        QTimer.singleShot(50, self._clear_key_states)
                        return
                    else:
                        self._from_left_click = False  # Reset flag
                        self.marker_tool.debug_print(f"No action found for key: {key_to_check} - continuing with other checks")
                
                # Rest of the existing code for pending click actions...
                if self.pending_click_action:
                    current_state_msg = (
                        f"Current state - pending action: {self.pending_click_action}, "
                        f"pressed keys: {self.pressed_keys}, "
                        f"active modifiers: {self.active_modifiers}"
                    )
                    self.marker_tool.debug_print(current_state_msg)
                    
                    self.marker_tool.debug_print(f"Executing pending action: {self.pending_click_action}")
                    
                    if self.pending_click_action == "capture_mgrs":
                        # Execute MGRS capture
                        self.marker_tool.debug_print("Executing MGRS capture with clicked point")
                        result = self.marker_tool.capture_mgrs_coordinate(clicked_point)
                        self.marker_tool.debug_print(f"MGRS capture result: {result}")
                    
                    # Clear the pending action
                    self._clear_pending_action()
                    
                    # Reset rubber band color
                    self.rubber_band.setColor(QColor(255, 0, 0, 50))  # Back to red
                    self.canvas.refresh()
                    return
                
                # Enhanced logging with more detail about the current state
                self.marker_tool.debug_print(f"Current state - pressed keys: {self.pressed_keys}")
                self.marker_tool.debug_print(f"Last key combo: {self.last_key_combo}")
                self.marker_tool.debug_print(f"Last key char: {self.last_key_char}")
                
                # Check if any keys are physically held down during the click
                has_active_keys = len(self.pressed_keys) > 0 or len(self.pressed_key_chars) > 0
                
                # Check for specific key combinations for processing
                processed = False
                
                # Check for recently pressed key + click combinations
                if not processed:
                    recently_pressed = False
                    if self.last_key_char:
                        import time
                        # Check if key was pressed recently (within last 2 seconds)
                        elapsed = time.time() - self.last_time
                        if elapsed < 2.0:  # 2 second threshold
                            recently_pressed = True
                            self.marker_tool.debug_print(f"Recent key press detected: {self.last_key_char}, elapsed: {elapsed:.2f}s")
                
                    # Complete the check for key+click combinations
                    key_to_check = None
                    
                    # First priority: check for currently pressed keys
                    if has_active_keys and len(self.pressed_key_chars) > 0:
                        # Get the last pressed key char (any of them)
                        key_to_check = list(self.pressed_key_chars)[0]
                        self.marker_tool.debug_print(f"Checking key+click for currently pressed key: {key_to_check}")
                    # Second priority: check for recently pressed key
                    elif recently_pressed and self.last_key_char:
                        key_to_check = self.last_key_char
                        self.marker_tool.debug_print(f"Checking key+click for recently pressed key: {key_to_check}")
                    
                    if key_to_check:
                        # Check if this key matches any defined Alt+key action
                        for composite_key, mapping in self.key_mapping.items():  # Fixed: items() not items
                            if composite_key.endswith(key_to_check) and mapping['modifier'] == 'alt':
                                # Process as if this was an Alt+key combination
                                action_key = composite_key  # The full alt+key combo
                                self.marker_tool.debug_print(f"Processing key+click as '{action_key}' action")
                                
                                # Check if this action requires a click
                                action_type = self._get_action_requiring_click(action_key)
                                if action_type:
                                    # Execute directly since we already have the click
                                    if action_type == "capture_mgrs":
                                        result = self.marker_tool.capture_mgrs_coordinate(clicked_point)
                                        self.marker_tool.debug_print(f"MGRS capture result (from key+click): {result}")
                                else:
                                    self.handle_key_event(action_key)
                                
                                processed = True
                                break
                    # If we still have a last_key_combo from Alt+key that wasn't cleared, use it ONCE
                    if not processed and self.last_key_combo and self.last_key_combo in self.key_mapping:
                        self.marker_tool.debug_print(f"Using last key combo: {self.last_key_combo}")
                        
                        # Check if this action requires a click
                        action_type = self._get_action_requiring_click(self.last_key_combo)
                        if action_type:
                            # Execute directly since we already have the click
                            if action_type == "capture_mgrs":
                                result = self.marker_tool.capture_mgrs_coordinate(clicked_point)
                                self.marker_tool.debug_print(f"MGRS capture result (from last combo): {result}")
                        else:
                            self.handle_key_event(self.last_key_combo)
                        
                        processed = True
                
                # If an action was processed, force clearing of key states to prevent sticky actions
                if processed:
                    self.marker_tool.debug_print("Action processed - clearing key states")
                    # Clear after a very short delay to ensure the action completes
                    QTimer.singleShot(50, self._clear_key_states)
                else:
                    # No key handling matched, just report click
                    self.marker_tool.debug_print("Mouse click without matching key combination")
                    # Clear any lingering key state that might still be active
                    if self.last_key_char or self.last_key_combo:
                        self.marker_tool.debug_print("Clearing any lingering key states")
                        QTimer.singleShot(50, self._clear_key_states)
            
            # Restore the extent at the end
            self.canvas.setExtent(current_extent)
            self.canvas.refresh()
            
        except Exception as e:
            self.marker_tool.debug_print(f"Error in canvasReleaseEvent: {str(e)}")
            import traceback        
            self.marker_tool.debug_print(f"Traceback: {traceback.format_exc()}")
            # Make sure to clean up key states even on error
            QTimer.singleShot(50, self._clear_key_states)
    
    def handle_key_event(self, composite_key):
        """Handle key combinations based on settings."""
        if not self.marker_tool.is_active:
            return
        
        try:
            self.marker_tool.debug_print(f"Processing key event for: {composite_key}")
              # Store current extent before any processing
            current_extent = self.canvas.extent()
            
            # Process all Alt+key combinations immediately (no click required)
            if composite_key.startswith("alt+"):
                self.marker_tool.debug_print(f"Processing Alt+key combination: {composite_key}")
            # Also process events in response to left click for non-Alt combinations
            elif not self._from_left_click:
                self.marker_tool.debug_print(f"Ignoring non-Alt key event without left click: {composite_key}")
                return
            
            # If coming from left click, update the flag
            if hasattr(self, '_from_left_click'):
                self._from_left_click = False
            
            # Get current mouse position for feature operations
            cursor_pos = self.canvas.mouseLastXY()
            map_point = self.canvas.getCoordinateTransform().toMapCoordinates(cursor_pos)
            self.marker_tool.debug_print(f"Mouse position: {map_point.x()}, {map_point.y()}")
            
            # Find the marker configuration for this composite key
            if composite_key in self.key_mapping:
                marker = self.key_mapping[composite_key]["marker"]
                self.marker_tool.debug_print(f"Found marker config: {marker}")
                  # Check if this is a special action
                if "action" in marker:
                    action_type = marker["action"]
                    self.marker_tool.debug_print(f"Executing action: {action_type}")
                    
                    # Handle navigation actions that don't require mouse position
                    if action_type == "prev_feature" or action_type == "previous_feature":
                        self.marker_tool.debug_print("Going to previous feature")
                        self.marker_tool.feature_manager.go_to_previous_feature()
                    elif action_type == "next_feature":
                        self.marker_tool.debug_print("Going to next feature")
                        self.marker_tool.feature_manager.go_to_next_feature()
                    # Handle actions that require mouse position
                    elif action_type == "zoom_default":
                        self.marker_tool.debug_print("Zooming to feature at mouse position")
                        self.marker_tool.feature_manager.zoom_to_default_scale()
                    elif action_type == "open_web_url":
                        # Always use field_1 for the web_page_key
                        web_page_key = marker.get("field_1", "wayback")
                        self.marker_tool.debug_print(f"Opening web page with key: {web_page_key}")
                        self.marker_tool.open_web_page(web_page_key, map_point)
                    # For MGRS capture, show clear instructions and set pending action
                    elif action_type == "capture_mgrs":
                        self.marker_tool.debug_print("Setting up MGRS capture action")
                        self._set_pending_action("capture_mgrs", marker)
                    # Handle mark_text - use the feature at mouse position
                    elif action_type == "mark_text":
                        self.marker_tool.debug_print(f"Processing mark_text with field_1: {marker.get('field_1')}")
                        self.marker_tool.feature_manager.process_feature_at_point(map_point, marker)
                    # Special case for mark_text_next - process feature and move to next
                    elif action_type == "mark_text_next":
                        self.marker_tool.debug_print(f"Processing mark_text_next with field_1: {marker.get('field_1')}")
                        # First get the feature at the point
                        feature = self.marker_tool.feature_manager.get_feature_at_point(map_point)
                        if feature:
                            # First mark the feature
                            result = self.marker_tool.feature_manager.process_specific_feature(feature, marker)
                            if result:
                                # Then explicitly navigate to the next feature
                                self.marker_tool.debug_print("Mark successful, moving to next feature")
                                self.marker_tool.feature_manager.go_to_next_feature()
                        else:
                            self.marker_tool.debug_print("No feature found at point for mark_text_next")
                    else:
                        self.marker_tool.debug_print(f"Unknown action type: {action_type}")
                else:
                    # Process the feature with this marker configuration (standard behavior)
                    self.marker_tool.debug_print(f"Processing feature with marker: {marker}")
                    self.marker_tool.feature_manager.process_feature_at_point(map_point, marker)
                
                # Don't reset key state for actions that need a click
                if not self.pending_click_action:
                    # Reset key state for other actions
                    self.marker_tool.debug_print("Resetting key state after handling action")
                    self.last_key_combo = None
                    self.last_key_char = None
                    # Force key state cleanup after action
                    QTimer.singleShot(100, self._clear_key_states)
            else:
                self.marker_tool.debug_print(f"No marker config found for key: {composite_key}")
                
            # --- MODIFICATION START ---
            # Restore the extent at the end unless the action is one that should zoom
            action_type_for_extent_check = ""
            if composite_key in self.key_mapping and "action" in self.key_mapping[composite_key]["marker"]:
                action_type_for_extent_check = self.key_mapping[composite_key]["marker"]["action"]
            
            zoom_actions = {"zoom_default", "mark_text_next", "prev_feature", "previous_feature", "next_feature"}
            
            if action_type_for_extent_check not in zoom_actions:
                self.marker_tool.debug_print(f"Action '{action_type_for_extent_check}' is not a zoom action. Restoring extent.")
                self.canvas.setExtent(current_extent)
                self.canvas.refresh()
            else:
                self.marker_tool.debug_print(f"Action '{action_type_for_extent_check}' is a zoom action. Extent not restored.")
            # --- MODIFICATION END ---
                
        except Exception as e:
            self.marker_tool.debug_print(f"Error processing key event: {str(e)}")
            import traceback
            self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")
            # Make sure to clean up key states even on error
            QTimer.singleShot(100, self._clear_key_states)

    def highlight_feature(self, feature):
        """Highlight the given feature on the map for a temporary period."""
        # Get highlight style directly from settings file
        highlight_style = self.marker_tool.settings.get("polygon_highlight_style", {})
        
        # Check if highlighting is enabled using polygon_highlight_style 
        highlight_enabled = highlight_style.get("enabled", 
            self.marker_tool.settings.get("tool_settings", {}).get("highlight", True))
        
        if not highlight_enabled:
            # Clear any existing highlight and return
            if hasattr(self, 'rubber_band'):
                self.rubber_band.reset(Qgis.GeometryType.Polygon)
                self.marker_tool.debug_print("Feature highlighting disabled in settings")
            return
        
        # Create rubber band if it doesn't exist
        if not hasattr(self, 'rubber_band'):
            self.rubber_band = QgsRubberBand(self.canvas, Qgis.GeometryType.Polygon)
        
        # Reset rubber band
        self.rubber_band.reset(Qgis.GeometryType.Polygon)
        
        # Apply settings only if present in the configuration
        if "color" in highlight_style and isinstance(highlight_style["color"], list) and len(highlight_style["color"]) >= 4:
            stroke_color = QColor(
                highlight_style["color"][0],
                highlight_style["color"][1],
                highlight_style["color"][2],
                highlight_style["color"][3]
            )
            self.rubber_band.setStrokeColor(stroke_color)
            
        if "fill_color" in highlight_style and isinstance(highlight_style["fill_color"], list) and len(highlight_style["fill_color"]) >= 4:
            fill_color = QColor(
                highlight_style["fill_color"][0],
                highlight_style["fill_color"][1],
                highlight_style["fill_color"][2],
                highlight_style["fill_color"][3]
            )
            self.rubber_band.setFillColor(fill_color)
        
        if "line_width" in highlight_style:
            self.rubber_band.setWidth(highlight_style["line_width"])
        
        if "line_style" in highlight_style:
            line_style_str = highlight_style["line_style"].lower()
            line_style = Qt.SolidLine
            if line_style_str == "dash":
                line_style = Qt.DashLine
            elif line_style_str == "dot":
                line_style = Qt.DotLine
            elif line_style_str == "dashdot":
                line_style = Qt.DashDotLine
            # Set line style if the rubber band supports it
            if hasattr(self.rubber_band, 'setLineStyle'):
                self.rubber_band.setLineStyle(line_style)
        
        # Add the feature geometry to the rubber band
        self.rubber_band.addGeometry(feature.geometry())
        self.rubber_band.show()
        
        # Start/restart the highlight timer for temporary display
        self.highlight_timer.start(self.highlight_duration)        
        self.marker_tool.debug_print(f"Feature highlighted with style for {self.highlight_duration}ms")

    def _clear_highlight(self):        
        """Clear any feature highlighting after the highlight timer expires."""
        if hasattr(self, 'rubber_band'):
            self.marker_tool.debug_print("Clearing feature highlight (timer expired)")
            self.rubber_band.reset(QgsWkbTypes.PolygonGeometry)
            self.canvas.refresh()
    def refresh_highlights(self):
        """Refresh the current highlight based on latest settings."""
        if hasattr(self, 'current_feature') and self.current_feature:
            self.highlight_feature(self.current_feature)

    # ... existing showKeyCombinationsHelp method ...
    
    def activate(self):
        """Called when the map tool is activated."""
        # Store current map extent before ANY processing
        self.previous_extent = self.canvas.extent()
        self.marker_tool.debug_print(f"Saving original extent before activation: {self.previous_extent.toString()}")
          # Call the parent's activate method
        super().activate()
        
        # NOTE: Status updates are now handled by plugin_main.py via the map tool change signal
        
        # Immediately restore the extent to prevent even momentary changes
        self.canvas.setExtent(self.previous_extent)
        self.canvas.refresh()
        
        # Also schedule a delayed restoration as a backup        self.extent_restoration_timer.start(100)  # Short delay to ensure this runs after any implicit zoom
        
        # And another even more delayed restoration as final backup
        QTimer.singleShot(200, self._restore_extent)        
        self.marker_tool.debug_print("Map tool activated")

    def _restore_extent(self):
        """Restore the saved extent after map tool activation."""
        if self.previous_extent:
            self.canvas.setExtent(self.previous_extent)
            self.canvas.refresh()
            self.marker_tool.debug_print(f"Map extent restored to: {self.previous_extent.toString()}")

    def deactivate(self):
        """Called when the map tool is deactivated."""
        # Call the parent's deactivate method
        super().deactivate()
        
        # NOTE: Status updates are now handled by plugin_main.py via the map tool change signal
            
        self.marker_tool.debug_print("Map tool deactivated")