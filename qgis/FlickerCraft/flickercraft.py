from qgis.core import QgsProject, QgsMapLayer, QgsLayerTreeGroup
from qgis.PyQt.QtWidgets import QAction, QMessageBox, QListWidgetItem, QLabel, QPushButton
from qgis.PyQt.QtCore import QTimer, Qt, QSettings, QCoreApplication, QEvent
from qgis.PyQt.QtGui import QKeySequence, QShortcut
from qgis.utils import iface
from .utils import MetadataReader, get_layer_tree_groups, is_group, get_shortcut_key, get_shortcut_display
from .menu import MenuManager
from .io_handler import IOHandler
import os
from .layer_widget_initializer import initialize_available_layers_list, populate_available_layers_list

class FlickerCraft:
    def __init__(self, iface):
        """Constructor."""
        self.iface = iface
        self.timer = QTimer()
        self.dock_widget = None
        
        # UI elements - will be set by MenuManager
        self.layer_list = None
        self.interval_spinner = None
        self.layer_filter_edit = None
        self.available_layers_list = None
        self.flicker_button = None
        self.save_button = None
        self.load_button = None
        self.raster_checkbox = None
        self.vector_checkbox = None
        self.all_layers_checkbox = None
        self.layer_count_label = None
        self.start_button = None
        self.stop_button = None
        
        # Data and state
        self.selected_items = []  # List to store selected layers/groups in order
        self.selected_layers = []  # For backwards compatibility
        self.shortcut_items = []   # List to store layers/groups for shortcuts only
        self.toggle_interval = 2.0  # Default interval in seconds
        self.is_flickering = False
        self.current_item_index = 0  # Index of the currently visible layer/group
        self.is_paused = False      # Flag to indicate if flickering is paused
        
        # Keyboard shortcuts
        self.shortcuts = []
        
        # Settings
        self.settings = QSettings()
        
        # Get metadata
        self.metadata = MetadataReader()
        self.version = self.metadata.get_version()
        self.menu_group = self.metadata.get_menu_group()
        
        # Initialize managers
        self.menu_manager = MenuManager(self.iface, self, self.menu_group)
        self.io_handler = IOHandler(self)
        
        # Debug mode - always set to False
        self.debug_mode = False

    def initGui(self):
        """Create the menu entries and toolbar icons inside the QGIS GUI."""
        # Use the menu manager to create menus
        self.menu_manager.create_menu()

        # Create the dock widget through the menu manager
        self.dock_widget = self.menu_manager.create_dock_widget()
        
        # Initialize the available layers list
        initialize_available_layers_list(self)
        
        # Connect the stop flickering button to show settings dialog
        if hasattr(self, 'stop_button') and self.stop_button:
            self.stop_button.clicked.connect(self.stop_flickering_and_show_settings)
        
        # Check if this is the first run
        from .settings_manager import SettingsManager
        self.is_first_run = SettingsManager.is_first_run()
        
        # Set up keyboard shortcuts
        self.setup_shortcuts()

    def unload(self):
        """Removes the plugin menu item and icon from QGIS GUI."""
        try:
            # First save settings while UI is still valid
            self.save_settings()
            
            # Save settings via SettingsManager
            from .settings_manager import SettingsManager
            SettingsManager.save_settings(self)
            
            # Clean up deleted layers
            self.clean_deleted_layers()
            
            # Use the menu manager to unload menus
            if self.menu_manager:
                self.menu_manager.unload()
            
            # Remove dock widget if it still exists
            if self.dock_widget:
                # Make the widget invisible first
                self.dock_widget.setVisible(False)
                self.iface.mainWindow().removeDockWidget(self.dock_widget)
                self.dock_widget = None
                
            # Clear references to UI elements
            self.layer_list = None
            self.interval_spinner = None
            self.layer_filter_edit = None
            self.available_layers_list = None
            self.flicker_button = None
            self.save_button = None
            self.load_button = None
            self.raster_checkbox = None
            self.vector_checkbox = None
            self.all_layers_checkbox = None
            self.layer_count_label = None
            self.start_button = None
            self.stop_button = None
            
            # Clean up shortcuts
            self.cleanup_shortcuts()
            
        except Exception as e:
            # Log any errors during unloading but don't crash
            import traceback
            details = traceback.format_exc()
            print(f"Error during FlickerCraft plugin unload: {str(e)}\n{details}")

    def run(self):
        """Run method that performs all the real work."""
        if not self.dock_widget:
            # Create the dock widget if it doesn't exist
            self.dock_widget = self.menu_manager.create_dock_widget()
        
        # Make the dock widget visible if it's hidden
        self.dock_widget.setVisible(True)
        
        # Load settings when the plugin is actually opened
        self.load_settings()
        
        # Show the settings dialog automatically if this is the first run
        if hasattr(self, 'is_first_run') and self.is_first_run:
            self.is_first_run = False  # Only do this once
            # Use QTimer to ensure UI is fully initialized before showing dialog
            from qgis.PyQt.QtCore import QTimer
            QTimer.singleShot(500, self.show_settings_dialog)
            # Show a welcome message
            self.iface.messageBar().pushMessage(
                "FlickerCraft",
                "Welcome to FlickerCraft! The settings dialog will open automatically.",
                level=0,
                duration=5
            )
        
        # Show a message if no layers are configured
        elif not self.selected_layers:
            self.iface.messageBar().pushMessage(
                "FlickerCraft",
                "No layers configured for flickering. Use Settings to select layers.",
                level=0,
                duration=5
            )

    def show_about_dialog(self):
        """Show information about the plugin"""
        QMessageBox.information(
            self.iface.mainWindow(),
            "About FlickerCraft",
            f"Version: {self.version}\n\n"
            "A plugin for QGIS that allows you to flicker between layers to compare them.\n\n"
            "Developed by: George Corea\n"
            "Email: georgec@environment.nsw.gov.au"
        )

    def add_selected_layers(self):
        """Add selected layers/groups from available layers list to the flicker sequence"""
        selected_items = self.available_layers_list.selectedItems()
        
        # Debug message if no items are selected
        if not selected_items:
            QMessageBox.information(
                self.iface.mainWindow(),
                "No Selection",
                "No items selected. Please click on a layer or group in the Available Items list first."
            )
            return
        
        for item in selected_items:
            item_name = item.text()
            item_id = item.data(Qt.UserRole)
            item_type = item.data(Qt.UserRole + 1)  # "layer" or "group"
            
            # Check if already in the list
            existing_items = self.layer_list.findItems(item_name, Qt.MatchExactly)
            if not existing_items:
                new_item = QListWidgetItem(item_name)
                new_item.setData(Qt.UserRole, item_id)
                new_item.setData(Qt.UserRole + 1, item_type)
                
                # Add keyboard shortcut indicator if applicable
                shortcut_idx = self.layer_list.count()
                shortcut = get_shortcut_display(shortcut_idx)
                if shortcut:
                    new_item.setText(f"{item_name} [{shortcut}]")
                
                self.layer_list.addItem(new_item)
                
                # Add to selected_items list
                if item_type == "layer":
                    layer = QgsProject.instance().mapLayer(item_id)
                    if layer and layer not in self.selected_items:
                        self.selected_items.append(layer)
                        # Add to selected_layers for backward compatibility
                        self.selected_layers.append(layer)
                elif item_type == "group":
                    root = QgsProject.instance().layerTreeRoot()
                    group = None
                    
                    # Find the group by name
                    for g in get_layer_tree_groups():
                        if g.name() == item_name:
                            group = g
                            break
                            
                    if group and group not in self.selected_items:
                        self.selected_items.append(group)

    def remove_selected_layers(self):
        """Remove selected layers from the flicker sequence"""
        selected_items = self.layer_list.selectedItems()
        
        for item in selected_items:
            layer_id = item.data(Qt.UserRole)
            row = self.layer_list.row(item)
            self.layer_list.takeItem(row)
            
            # Remove from selected_layers list
            layer = QgsProject.instance().mapLayer(layer_id)
            if layer in self.selected_layers:
                self.selected_layers.remove(layer)

    def move_layer_up(self):
        """Move the selected layer up in the flicker sequence"""
        selected_items = self.layer_list.selectedItems()
        if not selected_items:
            return
            
        # Handle one item at a time for simplicity
        item = selected_items[0]
        row = self.layer_list.row(item)
        
        if row > 0:
            # Move in list widget
            self.layer_list.takeItem(row)
            self.layer_list.insertItem(row - 1, item)
            self.layer_list.setCurrentItem(item)
            
            # Move in selected_layers list
            layer_id = item.data(Qt.UserRole)
            layer = QgsProject.instance().mapLayer(layer_id)
            idx = self.selected_layers.index(layer)
            if idx > 0:
                self.selected_layers[idx], self.selected_layers[idx - 1] = self.selected_layers[idx - 1], self.selected_layers[idx]

    def move_layer_down(self):
        """Move the selected layer down in the flicker sequence"""
        selected_items = self.layer_list.selectedItems()
        if not selected_items:
            return
            
        # Handle one item at a time for simplicity
        item = selected_items[0]
        row = self.layer_list.row(item)
        
        if row < self.layer_list.count() - 1:
            # Move in list widget
            self.layer_list.takeItem(row)
            self.layer_list.insertItem(row + 1, item)
            self.layer_list.setCurrentItem(item)
            
            # Move in selected_layers list
            layer_id = item.data(Qt.UserRole)
            layer = QgsProject.instance().mapLayer(layer_id)
            idx = self.selected_layers.index(layer)
            if idx < len(self.selected_layers) - 1:
                self.selected_layers[idx], self.selected_layers[idx + 1] = self.selected_layers[idx + 1], self.selected_layers[idx]

    def update_interval(self, interval):
        """Updates the flicker interval based on the spinner value."""
        self.toggle_interval = interval
        if self.is_flickering:
            self.stop_flickering()
            self.start_flickering()

    def hide_all_map_layers(self):
        """Hide ALL layers in the map, not just the ones in our flicker sequence."""
        root = QgsProject.instance().layerTreeRoot()
        
        for layer in QgsProject.instance().mapLayers().values():
            layer_node = root.findLayer(layer.id())
            if layer_node:
                layer_node.setItemVisibilityChecked(False)

    def store_layer_visibility_states(self):
        """Store the original visibility state of only the items in our sequence."""
        self.original_visibility = {}
        root = QgsProject.instance().layerTreeRoot()
        
        # Store the current theme if there is one
        # We can't directly check if a theme is applied, so we'll just store the name of each theme
        # to restore later if needed (we don't need to check if it's currently applied)
        theme_collection = QgsProject.instance().mapThemeCollection()
        map_themes = theme_collection.mapThemes()
        if map_themes:
            # Just store all themes so they can be restored if needed
            self.original_visibility["__map_themes__"] = map_themes
        
        # Store states for items in our flicker sequence
        for item in self.selected_items:
            if isinstance(item, QgsMapLayer):
                # It's a layer
                layer_node = root.findLayer(item.id())
                if layer_node:
                    self.original_visibility[item.id()] = layer_node.itemVisibilityChecked()
            elif isinstance(item, QgsLayerTreeGroup):
                # It's a group
                group_node = root.findGroup(item.name())
                if group_node:
                    self.original_visibility[item.name()] = group_node.itemVisibilityChecked()

    def restore_layer_visibility_states(self):
        """Restore the original visibility state of all map layers/groups."""
        if not hasattr(self, 'original_visibility'):
            # No stored states to restore
            return
            
        root = QgsProject.instance().layerTreeRoot()
        
        # Check if we need to restore map themes
        if "__map_themes__" in self.original_visibility:
            # We don't need to restore any specific theme, as we're not checking which one was applied
            # We'll just restore the original visibility state for individual layers/groups
            pass
        
        # Process all other visibility states (skip special keys)
        for item_id, was_visible in self.original_visibility.items():
            # Skip special keys
            if item_id.startswith("__"):
                continue
                
            # Try as layer ID first
            layer_node = root.findLayer(item_id)
            if layer_node:
                layer_node.setItemVisibilityChecked(was_visible)
            else:
                # Try as group name
                group_node = root.findGroup(item_id)
                if group_node:
                    group_node.setItemVisibilityChecked(was_visible)
        
        # Clear the stored states
        self.original_visibility = {}

    def start_flickering(self):
        """Starts the flickering effect."""
        # Don't start if there are no layers to flicker
        if not self.selected_items:
            QMessageBox.warning(
                self.iface.mainWindow(),
                "No Items Selected",
                "Please select at least one layer or group to use for flickering."
            )
            return

        # Store original layer visibility states
        self.store_layer_visibility_states()

        # Set state variables for flickering
        self.is_flickering = True
        self.is_paused = False
        if hasattr(self, 'flicker_button') and self.flicker_button:
            self.flicker_button.setText("Stop Flickering")
        self.set_ui_state(False)
        
        # Initialize variables for single-layer mode
        self.single_item_visible = True
        
        # Connect timer for all cases
        self.timer.timeout.connect(self.cycle_layers)
        self.timer.start(int(self.toggle_interval * 1000))  # Convert seconds to milliseconds
        
        # Start flickering sequence
        # First hide all selected layers/groups
        self.hide_all_selected_items()
        
        # Then show only the first layer/group in our sequence
        self.current_item_index = 0
        self.show_current_item()
        
        # Set up keyboard shortcuts
        self.setup_shortcuts()
        
        # Log message about mode
        if len(self.selected_items) == 1:
            self.iface.messageBar().pushMessage(
                "FlickerCraft", 
                "Single item mode - item will toggle between visible and hidden. Press Alt+1 to toggle.", 
                level=0, 
                duration=3
            )
        else:
            self.iface.messageBar().pushMessage(
                "FlickerCraft", 
                f"Cycling through {len(self.selected_items)} items in sequence. Use Alt+1-{min(9, len(self.selected_items))} to toggle.", 
                level=0, 
                duration=3
            )

    def stop_flickering(self):
        """Stops the flickering and cleans up."""
        # If timer is running, stop it
        if self.timer.isActive():
            self.timer.stop()
            self.timer.disconnect()
        
        self.is_flickering = False
        self.is_paused = False
        if hasattr(self, 'flicker_button') and self.flicker_button:
            self.flicker_button.setText("Start Flickering")
        self.set_ui_state(True)
        
        # Restore original layer visibility states
        self.restore_layer_visibility_states()

    def list_layers_and_select(self):
        """List available layers according to filter and type selection."""
        # Use the new safer population method
        if not populate_available_layers_list(self):
            # Fall back to direct fix as a last resort
            from .flicker_fix import fix_layer_display
            fix_layer_display(self)

    def show_layer_dialog(self):
        """Show a simple dialog listing all layers"""
        from .flicker_dialog import LayerViewDialog
        dialog = LayerViewDialog(self.iface.mainWindow())
        dialog.exec_()
        
        # After viewing layers, offer to apply the fix
        from qgis.PyQt.QtWidgets import QMessageBox
        result = QMessageBox.question(
            self.iface.mainWindow(),
            "Apply Fix",
            "Do you want to apply the direct fix to populate the Available Layers list?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if result == QMessageBox.Yes:
            from .flicker_fix import fix_layer_display
            fix_layer_display(self)

    def hide_all_items(self):
        """Hide ALL layers/groups in both the flicker sequence and shortcut items.
        
        This ensures only the current item will be visible when showing it.
        """
        root = QgsProject.instance().layerTreeRoot()
        
        # Hide selected sequence items
        for item in self.selected_items:
            if isinstance(item, QgsMapLayer):
                # It's a layer
                layer_node = root.findLayer(item.id())
                if layer_node:
                    layer_node.setItemVisibilityChecked(False)
            elif isinstance(item, QgsLayerTreeGroup):
                # It's a group
                group_node = root.findGroup(item.name())
                if group_node:
                    group_node.setItemVisibilityChecked(False)
            # No need to handle themes here, they're applied when needed
        
        # Also hide shortcut items if they're not already in selected_items
        for item in self.shortcut_items:
            if item not in self.selected_items:  # Avoid redundant operation
                if isinstance(item, QgsMapLayer):
                    layer_node = root.findLayer(item.id())
                    if layer_node:
                        layer_node.setItemVisibilityChecked(False)
                elif isinstance(item, QgsLayerTreeGroup):
                    group_node = root.findGroup(item.name())
                    if group_node:
                        group_node.setItemVisibilityChecked(False)
                # No need to handle themes here, they're applied when needed

    def hide_flicker_sequence_items(self):
        """Hide ONLY layers/groups in the flicker sequence (not shortcut items).
        
        This ensures proper separation between flicker sequence and shortcut items.
        """
        root = QgsProject.instance().layerTreeRoot()
        
        # Hide only selected sequence items
        for item in self.selected_items:
            if isinstance(item, QgsMapLayer):
                # It's a layer
                layer_node = root.findLayer(item.id())
                if layer_node:
                    layer_node.setItemVisibilityChecked(False)
            elif isinstance(item, QgsLayerTreeGroup):
                # It's a group
                group_node = root.findGroup(item.name())
                if group_node:
                    group_node.setItemVisibilityChecked(False)
            # Note: For themes, we don't need to do anything here - themes are applied when needed

    def hide_all_selected_items(self):
        """Hide all layers/groups in the flicker sequence."""
        # Use the flicker sequence specific method for better separation from shortcuts
        self.hide_flicker_sequence_items()

    def cycle_layers(self):
        """Cycles through the selected layers/groups in order, showing only one at a time."""
        if not self.selected_items:
            self.stop_flickering()
            return
        
        # For single item, use special cycling logic
        if len(self.selected_items) == 1:
            # Toggle between showing and hiding the only item
            if not hasattr(self, 'single_item_visible') or self.single_item_visible:
                # First half - hide the item
                self.hide_flicker_sequence_items()  # Only affect flicker sequence items
                self.single_item_visible = False
            else:
                # Second half - show the item
                self.hide_flicker_sequence_items()  # Only affect flicker sequence items
                self.show_current_item()
                self.single_item_visible = True
            return
        
        # Multiple items - always follow this sequence:
        # 1. Hide flicker sequence items (not shortcut items)
        # 2. Move to the next item in sequence
        # 3. Show ONLY the current item
        
        # Step 1: Hide flicker sequence items
        self.hide_flicker_sequence_items()
        
        # Step 2: Move to next item
        self.current_item_index = (self.current_item_index + 1) % len(self.selected_items)
        
        # Step 3: Show only the current item
        self.show_current_item()

    def show_current_item(self):
        """Shows the current layer or group in the sequence."""
        if not self.selected_items or self.current_item_index >= len(self.selected_items):
            return
            
        current_item = self.selected_items[self.current_item_index]
        root = QgsProject.instance().layerTreeRoot()
        
        if isinstance(current_item, QgsMapLayer):
            # It's a layer
            layer_node = root.findLayer(current_item.id())
            if layer_node:
                layer_node.setItemVisibilityChecked(True)
        elif isinstance(current_item, QgsLayerTreeGroup):
            # It's a group
            group_node = root.findGroup(current_item.name())
            if group_node:
                group_node.setItemVisibilityChecked(True)
        elif isinstance(current_item, str):
            # It's a theme name - check if it exists before trying to apply it
            theme_collection = QgsProject.instance().mapThemeCollection()
            if theme_collection.hasMapTheme(current_item):
                try:
                    # Try different signature approaches for different QGIS versions
                    try:
                        # Approach 1: Use apply method with current item, root and empty record
                        record = theme_collection.mapThemeState(current_item)
                        theme_collection.applyTheme(current_item, root, record)
                    except (TypeError, AttributeError):
                        try:
                            # Approach 2: Use apply method with current item and root
                            theme_collection.applyTheme(current_item, root)
                        except (TypeError, AttributeError):
                            # Approach 3: Use apply method with just the current item
                            theme_collection.applyTheme(current_item)
                except Exception as e:
                    # Log error but continue
                    print(f"Error applying theme: {str(e)}")
                    
                self.iface.mapCanvas().refresh()

    def toggle_shortcut_item(self, index):
        """Toggle a specific item in the shortcut sequence
        
        Args:
            index: The 0-based index in the shortcut_items list
        """
        if not self.shortcut_items or index >= len(self.shortcut_items):
            return
        
        # Get the selected item
        item = self.shortcut_items[index]
        root = QgsProject.instance().layerTreeRoot()
        
        if isinstance(item, QgsMapLayer):
            # It's a layer
            layer_node = root.findLayer(item.id())
            if layer_node:
                # Toggle visibility - turn it on if off, or off if on
                current_state = layer_node.itemVisibilityChecked()
                
                # If turning on, first hide ALL other items from both lists
                if not current_state:
                    self.hide_all_items()
                
                # Then toggle this item's state
                layer_node.setItemVisibilityChecked(not current_state)
                
        elif isinstance(item, QgsLayerTreeGroup):
            # It's a group
            group_node = root.findGroup(item.name())
            if group_node:
                # Toggle visibility
                current_state = group_node.itemVisibilityChecked()
                
                # If turning on, first hide ALL other items from both lists
                if not current_state:
                    self.hide_all_items()
                
                # Then toggle this item's state
                group_node.setItemVisibilityChecked(not current_state)
        elif isinstance(item, str):
            # It's a theme - apply the theme when clicked
            theme_collection = QgsProject.instance().mapThemeCollection()
            if theme_collection.hasMapTheme(item):
                try:
                    # Try different signature approaches for different QGIS versions
                    try:
                        # Approach 1: Use apply method with item, root and empty record
                        record = theme_collection.mapThemeState(item)
                        theme_collection.applyTheme(item, root, record)
                    except (TypeError, AttributeError):
                        try:
                            # Approach 2: Use apply method with item and root
                            theme_collection.applyTheme(item, root)
                        except (TypeError, AttributeError):
                            # Approach 3: Use apply method with just the item
                            theme_collection.applyTheme(item)
                except Exception as e:
                    # Log error but continue
                    print(f"Error applying theme: {str(e)}")
                    
                self.iface.mapCanvas().refresh()
        
        # Update UI to reflect changes
        self.iface.mapCanvas().refresh()
        
        # Add message to show which key was pressed
        item_name = item.name() if hasattr(item, 'name') else item if isinstance(item, str) else "Unknown"
        key = str(index + 1)
        new_state = "APPLIED" if isinstance(item, str) else "ON" if (isinstance(item, QgsMapLayer) and root.findLayer(item.id()).itemVisibilityChecked()) or \
                          (isinstance(item, QgsLayerTreeGroup) and root.findGroup(item.name()).itemVisibilityChecked()) else "OFF"
        self.iface.messageBar().pushMessage(
            "FlickerCraft", 
            f"Toggled shortcut item {index+1}: {item_name} {new_state} with Alt+{key}", 
            level=0, 
            duration=2
        )

    def toggle_flickering(self):
        """Toggles flickering on or off."""
        if self.is_flickering:
            if self.is_paused:
                # If paused, resume flickering
                self.resume_flickering()
            else:
                # If running, stop flickering
                # Update button text immediately for better user feedback
                if hasattr(self, 'flicker_button') and self.flicker_button:
                    self.flicker_button.setText("Start Flickering")
                    self.flicker_button.repaint()  # Force button to update visually
                self.stop_flickering()
                # Make sure all layers are visible after stopping
                for item in self.selected_items:
                    try:
                        root = QgsProject.instance().layerTreeRoot()
                        if isinstance(item, QgsMapLayer):
                            layer_node = root.findLayer(item.id())
                            if layer_node:
                                layer_node.setItemVisibilityChecked(True)
                        elif isinstance(item, QgsLayerTreeGroup):
                            group_node = root.findGroup(item.name())
                            if group_node:
                                group_node.setItemVisibilityChecked(True)
                    except:
                        # Ignore any errors with individual layers/groups
                        pass
        else:
            # If no layers/groups are selected, show settings dialog instead of starting flickering
            if not self.selected_items:
                self.iface.messageBar().pushMessage(
                    "FlickerCraft",
                    "No items selected for flickering. Opening settings dialog...",
                    level=0,
                    duration=3
                )
                self.show_settings_dialog()
                return
                
            # Update button text immediately for better user feedback
            if hasattr(self, 'flicker_button') and self.flicker_button:
                self.flicker_button.setText("Stop Flickering")
                self.flicker_button.repaint()  # Force button to update visually
            self.start_flickering()

    def set_ui_state(self, enabled):
        """Enables or disables the UI elements based on the state."""
        if hasattr(self, 'layer_filter_edit') and self.layer_filter_edit:
            self.layer_filter_edit.setEnabled(enabled)
        if hasattr(self, 'available_layers_list') and self.available_layers_list:
            self.available_layers_list.setEnabled(enabled)
        if hasattr(self, 'layer_list') and self.layer_list:
            self.layer_list.setEnabled(enabled)
        if hasattr(self, 'interval_spinner') and self.interval_spinner:
            self.interval_spinner.setEnabled(enabled)
        
        # Ensure these buttons are always enabled if they exist
        if hasattr(self, 'save_button') and self.save_button:
            self.save_button.setEnabled(True)
        if hasattr(self, 'load_button') and self.load_button:
            self.load_button.setEnabled(True)

    def save_settings(self):
        """Save current settings to QSettings."""
        self.settings.setValue("toggle_interval", self.toggle_interval)
        
        # Clean up deleted layers before saving
        self.clean_deleted_layers()
        
        # Save layer IDs (only valid ones)
        try:
            layer_ids = []
            for layer in self.selected_layers:
                try:
                    # Check if layer is still valid
                    if layer and layer.isValid():
                        layer_ids.append(layer.id())
                except RuntimeError:
                    # Skip this layer if it causes a RuntimeError (already deleted)
                    pass
            
            self.settings.setValue("selected_layer_ids", layer_ids)
            
            # Save layer filter settings
            if hasattr(self, 'all_layers_checkbox') and self.all_layers_checkbox:
                self.settings.setValue("all_layers_checked", self.all_layers_checkbox.isChecked())
            if hasattr(self, 'vector_checkbox') and self.vector_checkbox:
                self.settings.setValue("vector_checked", self.vector_checkbox.isChecked())
            if hasattr(self, 'raster_checkbox') and self.raster_checkbox:
                self.settings.setValue("raster_checked", self.raster_checkbox.isChecked())
                
        except Exception as e:
            # Log error but continue
            self.iface.messageBar().pushMessage(
                "Warning", 
                f"Error saving layer IDs: {str(e)}", 
                level=1, 
                duration=5
            )
        
        # Save last JSON file
        if hasattr(self.io_handler, 'last_json_file') and self.io_handler.last_json_file:
            self.settings.setValue("last_json_file", self.io_handler.last_json_file)
            
        # Save settings via SettingsManager - now handles all UI state
        from .settings_manager import SettingsManager
        SettingsManager.save_settings(self)

    def clean_deleted_layers(self):
        """Remove any deleted layers from our selected layers list"""
        valid_layers = []
        for layer in self.selected_layers:
            try:
                if layer and layer.isValid():
                    valid_layers.append(layer)
            except RuntimeError:
                # Layer was deleted, skip it
                continue
        
        # Update our list with only valid layers
        self.selected_layers = valid_layers
        
        # Also update UI if needed
        if hasattr(self, 'layer_list') and self.layer_list:
            # Remove any items that reference deleted layers
            for i in range(self.layer_list.count() - 1, -1, -1):  # Iterate in reverse
                item = self.layer_list.item(i)
                layer_id = item.data(Qt.UserRole)
                layer = QgsProject.instance().mapLayer(layer_id)
                if not layer:
                    self.layer_list.takeItem(i)

    def load_settings(self):
        """Load saved settings from QSettings."""
        toggle_interval = self.settings.value("toggle_interval", type=float)
        if toggle_interval is not None:
            self.toggle_interval = toggle_interval
            if hasattr(self, 'interval_spinner') and self.interval_spinner:
                self.interval_spinner.setValue(toggle_interval)
        
        # Load layer IDs
        layer_ids = self.settings.value("selected_layer_ids", [])
        if layer_ids:
            self.selected_layers = []
            if hasattr(self, 'layer_list') and self.layer_list:
                self.layer_list.clear()
            
            for layer_id in layer_ids:
                layer = QgsProject.instance().mapLayer(layer_id)
                if layer:
                    self.selected_layers.append(layer)
                    # Add to UI list if widget exists
                    if hasattr(self, 'layer_list') and self.layer_list:
                        item = QListWidgetItem(layer.name())
                        item.setData(Qt.UserRole, layer.id())
                        self.layer_list.addItem(item)
        
        # Load last JSON filename
        last_json_file = self.settings.value("last_json_file", "")
        if last_json_file and hasattr(self, 'io_handler'):
            self.io_handler.set_last_file(last_json_file)
            
        # Load layer filter settings
        if hasattr(self, 'all_layers_checkbox') and self.all_layers_checkbox:
            all_checked = self.settings.value("all_layers_checked", True, type=bool)
            self.all_layers_checkbox.setChecked(all_checked)
        
        if hasattr(self, 'vector_checkbox') and self.vector_checkbox:
            vector_checked = self.settings.value("vector_checked", False, type=bool)
            self.vector_checkbox.setChecked(vector_checked)
            
        if hasattr(self, 'raster_checkbox') and self.raster_checkbox:
            raster_checked = self.settings.value("raster_checked", False, type=bool)
            self.raster_checkbox.setChecked(raster_checked)
            
        # Set debug mode to False
        self.debug_mode = False
        
        # Update UI based on loaded settings
        self.update_ui_from_layers()
        
        # Also try loading from settings file
        from .settings_manager import SettingsManager
        SettingsManager.load_settings(self)

    def debug_layer_list(self):
        """Debug function to show layer information"""
        project = QgsProject.instance()
        all_layers = list(project.mapLayers().values())
        raster_count = 0
        vector_count = 0
        other_count = 0
        
        for layer in all_layers:
            if layer.type() == QgsMapLayer.RasterLayer:
                raster_count += 1
            elif layer.type() == QgsMapLayer.VectorLayer:
                vector_count += 1
            else:
                other_count += 1
        
        message = (
            f"Total layers in project: {len(all_layers)}\n"
            f"Raster layers: {raster_count}\n"
            f"Vector layers: {vector_count}\n"
            f"Other layers: {other_count}\n\n"
        )
        
        # Only show layer names if there aren't too many
        if len(all_layers) <= 10:
            message += "Layer names:\n"
            for i, layer in enumerate(all_layers, 1):
                layer_type = "Raster" if layer.type() == QgsMapLayer.RasterLayer else "Vector" if layer.type() == QgsMapLayer.VectorLayer else "Other"
                message += f"{i}. {layer.name()} ({layer_type})\n"
        
        QMessageBox.information(
            self.iface.mainWindow(),
            "Layer Information",
            message
        )

    def verify_widget(self):
        """Verify widget state using the debugging tool"""
        from .flicker_fix import verify_widget_state
        verify_widget_state(self)

    def stop_flickering_and_show_settings(self):
        """Stop flickering and show settings dialog"""
        # First stop the flickering
        if self.is_flickering:
            self.stop_flickering()
        
        # Then show settings dialog
        from .layer_settings_dialog import LayerSettingsDialog
        dialog = LayerSettingsDialog(self, self.iface.mainWindow())
        dialog.settingsApplied.connect(self.settings_applied)
        dialog.exec_()

    def settings_applied(self):
        """Handle when settings are applied in the dialog"""
        # Update the UI to reflect any changes
        self.update_ui_from_layers()
        
        # If we have selected layers, enable the buttons
        if hasattr(self, 'start_button') and self.start_button:
            self.start_button.setEnabled(bool(self.selected_layers))
        if hasattr(self, 'save_button') and self.save_button:
            self.save_button.setEnabled(bool(self.selected_layers))
        
        # Check if we should update the main UI (switch to simplified mode)
        self.update_main_ui()

    def update_ui_from_layers(self):
        """Update UI components based on selected layers"""
        # Update layer count label if it exists
        if hasattr(self, 'layer_count_label') and self.layer_count_label:
            count = len(self.selected_layers)
            self.layer_count_label.setText(f"Layers in sequence: {count}")

    def show_settings_dialog(self):
        """Show the layer settings dialog"""
        # Stop flickering if it's active when opening the settings dialog
        if self.is_flickering:
            self.stop_flickering()
        
        from .layer_settings_dialog import LayerSettingsDialog
        dialog = LayerSettingsDialog(self, self.iface.mainWindow())
        dialog.settingsApplied.connect(self.settings_applied)
        result = dialog.exec_()
        
        # After settings dialog closes, check if we need to update the UI
        if result == dialog.Accepted or hasattr(dialog, 'settings_changed') and dialog.settings_changed:
            self.update_main_ui()
            
            # Also update the settings info label if it exists
            if hasattr(self, 'dock_widget') and self.dock_widget:
                for child in self.dock_widget.findChildren(QLabel):
                    if "Current config:" in child.text():
                        layer_count = len(self.selected_layers) if self.selected_layers else 0
                        child.setText(f"Current config: {layer_count} layers, {self.toggle_interval}s interval")
                        break

    def save_current_settings(self):
        """Save current settings to file"""
        from .settings_manager import SettingsManager
        success = SettingsManager.save_settings(self)
        if success:
            self.iface.messageBar().pushMessage(
                "FlickerCraft",
                "Settings saved successfully",
                level=0,
                duration=3
            )
            
            # Update the settings info label if it exists
            if hasattr(self, 'dock_widget') and self.dock_widget:
                for child in self.dock_widget.findChildren(QLabel):
                    if "Current config:" in child.text():
                        layer_count = len(self.selected_layers) if self.selected_layers else 0
                        child.setText(f"Current config: {layer_count} layers, {self.toggle_interval}s interval")
                        break

    def set_menu_group(self):
        """Set the menu group name"""
        # This is a placeholder method if needed
        pass

    def has_valid_settings(self):
        """Check if we have valid settings that would allow us to use the simplified UI"""
        # Use the SettingsManager implementation instead
        from .settings_manager import SettingsManager
        return SettingsManager.has_valid_settings(self)

    def update_main_ui(self):
        """Update the main UI based on whether we have valid settings"""
        has_valid = self.has_valid_settings()
        
        # If we now have valid settings and the detailed settings are in the layout, we need to rebuild UI
        if has_valid and hasattr(self, 'dock_widget') and self.dock_widget:
            # Tell the user we're updating the UI
            self.iface.messageBar().pushMessage(
                "FlickerCraft",
                "Settings applied. Updating interface to simplified mode.",
                level=0,
                duration=3
            )
            
            # Recreate dock widget with simplified UI
            if self.dock_widget:
                self.dock_widget.setVisible(False)
                self.iface.mainWindow().removeDockWidget(self.dock_widget)
                self.dock_widget = None
            
            # Create new dock widget through menu manager
            self.dock_widget = self.menu_manager.create_dock_widget()
        
        # Update the layer count and other info
        self.update_ui_from_layers()

    def handle_dock_close(self, event):
        """Handle the dock widget being closed by the user."""
        # Stop flickering if active
        if self.is_flickering:
            self.stop_flickering()
        
        # Save current settings
        self.save_settings()
        
        # Hide the dock widget instead of closing it
        if self.dock_widget:
            self.dock_widget.setVisible(False)
            
            # Accept the close event
            event.accept()

    def setup_shortcuts(self):
        """Set up keyboard shortcuts for toggling layers"""
        # First clean up any existing shortcuts
        self.cleanup_shortcuts()
        
        # Create shortcuts for the shortcut sequence items (Alt+1-9)
        for i in range(min(9, len(self.shortcut_items))):
            key = str(i + 1)  # 1-9
            shortcut = QShortcut(QKeySequence(f"Alt+{key}"), self.iface.mainWindow())
            # Connect directly to toggle_shortcut_item method
            shortcut.activated.connect(lambda idx=i: self.toggle_shortcut_item(idx))
            self.shortcuts.append(shortcut)
        
        # Add navigation shortcuts for manual cycling through flicker sequence
        # Alt+Left to go to previous item
        prev_shortcut = QShortcut(QKeySequence("Alt+Left"), self.iface.mainWindow())
        prev_shortcut.activated.connect(self.go_to_previous_item)
        self.shortcuts.append(prev_shortcut)
        
        # Alt+Right to go to next item
        next_shortcut = QShortcut(QKeySequence("Alt+Right"), self.iface.mainWindow())
        next_shortcut.activated.connect(self.go_to_next_item)
        self.shortcuts.append(next_shortcut)
        
        # Get custom shortcuts from settings
        from .settings_manager import SettingsManager
        keyboard_shortcuts = SettingsManager.get_keyboard_shortcuts()
        
        # Add pause shortcut (Default: Alt+P)
        pause_key = keyboard_shortcuts.get("pause", "Alt+P")
        pause_shortcut = QShortcut(QKeySequence(pause_key), self.iface.mainWindow())
        pause_shortcut.activated.connect(self.pause_flickering)
        self.shortcuts.append(pause_shortcut)
        
        # Add resume shortcut (Default: Alt+R)
        resume_key = keyboard_shortcuts.get("resume", "Alt+R")
        resume_shortcut = QShortcut(QKeySequence(resume_key), self.iface.mainWindow())
        resume_shortcut.activated.connect(self.resume_flickering)
        self.shortcuts.append(resume_shortcut)
        
        # Also register the old Alt+< and Alt+> shortcuts for backward compatibility
        try:
            less_shortcut = QShortcut(QKeySequence("Alt+<"), self.iface.mainWindow())
            less_shortcut.activated.connect(self.go_to_previous_item)
            self.shortcuts.append(less_shortcut)
            
            greater_shortcut = QShortcut(QKeySequence("Alt+>"), self.iface.mainWindow())
            greater_shortcut.activated.connect(self.go_to_next_item)
            self.shortcuts.append(greater_shortcut)
        except Exception:
            # If old-style shortcuts don't work, we still have Alt+Left/Right
            pass
        
        # Log a message about available shortcuts
        navigation_message = f"Use Alt+Left/Right arrows to navigate manually, {pause_key} to pause, {resume_key} to resume"
        if len(self.shortcut_items) > 0:
            self.iface.messageBar().pushMessage(
                "FlickerCraft",
                f"Keyboard shortcuts ready: Alt+1 to Alt+{min(9, len(self.shortcut_items))}, {navigation_message}",
                level=0,
                duration=3
            )

    def cleanup_shortcuts(self):
        """Clean up keyboard shortcuts"""
        for shortcut in self.shortcuts:
            try:
                shortcut.deleteLater()
            except Exception:
                pass  # Ignore errors during cleanup
        self.shortcuts = []

    def toggle_item_by_index(self, index):
        """Toggle a specific layer/group by index
        
        Args:
            index: The 0-based index in the selected_items list
        """
        if not self.selected_items or index >= len(self.selected_items):
            return
            
        # Pause flickering if active
        was_flickering = self.is_flickering and not self.is_paused
        if was_flickering:
            self.pause_flickering()
        
        # Toggle the visibility of the selected item
        item = self.selected_items[index]
        
        # Get the layer tree
        root = QgsProject.instance().layerTreeRoot()
        
        # Check if it's a group or layer
        if isinstance(item, QgsMapLayer):
            # It's a layer
            layer_node = root.findLayer(item.id())
            if layer_node:
                # Toggle visibility
                is_visible = layer_node.itemVisibilityChecked()
                layer_node.setItemVisibilityChecked(not is_visible)
        elif isinstance(item, QgsLayerTreeGroup):
            # It's a group
            group_node = root.findGroup(item.name())
            if group_node:
                # Toggle visibility
                is_visible = group_node.itemVisibilityChecked()
                group_node.setItemVisibilityChecked(not is_visible)
                
        # Update UI to reflect changes
        self.iface.mapCanvas().refresh()
        
        # Add message to show which key was pressed
        key = str(index + 1)  # 1-9
        item_name = item.name() if hasattr(item, 'name') else "Unknown"
        self.iface.messageBar().pushMessage(
            "FlickerCraft", 
            f"Toggled item {index+1}: {item_name} with Alt+{key}", 
            level=0, 
            duration=2
        )

    def pause_flickering(self):
        """Pause the flickering process"""
        if self.is_flickering and not self.is_paused:
            self.is_paused = True
            
            # Pause the timer
            if self.timer.isActive():
                self.timer.stop()
            
            # Update button text if available
            if hasattr(self, 'flicker_button') and self.flicker_button:
                self.flicker_button.setText("Resume Flickering")
                
            self.iface.messageBar().pushMessage(
                "FlickerCraft", 
                "Flickering paused - use Alt+1-9 to toggle layers or press Resume", 
                level=0, 
                duration=3
            )

    def resume_flickering(self):
        """Resume the flickering process"""
        if self.is_flickering and self.is_paused:
            self.is_paused = False
            
            # Restart the timer
            self.timer.start(int(self.toggle_interval * 1000))
            
            # Update button text if available
            if hasattr(self, 'flicker_button') and self.flicker_button:
                self.flicker_button.setText("Pause Flickering")
                
            self.iface.messageBar().pushMessage(
                "FlickerCraft", 
                "Flickering resumed", 
                level=0, 
                duration=2
            )

    def go_to_previous_item(self):
        """Go to the previous item in the flicker sequence"""
        if not self.selected_items:
            return
        
        # Stop automatic flickering if active
        if self.is_flickering and not self.is_paused:
            # Just pause instead of fully stopping - allows easier resuming
            self.pause_flickering()
        
        # Move to the previous item in the sequence
        prev_index = (self.current_item_index - 1) % len(self.selected_items)
        self.current_item_index = prev_index
        
        # Hide flicker sequence items only (not shortcut items)
        self.hide_flicker_sequence_items()
        
        # Then show only the current item
        self.show_current_item()
        
        # Update UI to reflect changes
        self.iface.mapCanvas().refresh()
        
        # Display message
        current_item = self.selected_items[self.current_item_index]
        item_name = current_item.name() if hasattr(current_item, 'name') else current_item if isinstance(current_item, str) else "Unknown"
        self.iface.messageBar().pushMessage(
            "FlickerCraft", 
            f"Moved to previous item: {item_name} (item {self.current_item_index + 1} of {len(self.selected_items)}) - Alt+Left",
            level=0, 
            duration=1
        )

    def go_to_next_item(self):
        """Go to the next item in the flicker sequence"""
        if not self.selected_items:
            return
        
        # Stop automatic flickering if active
        if self.is_flickering and not self.is_paused:
            # Just pause instead of fully stopping - allows easier resuming
            self.pause_flickering()
        
        # Move to the next item in the sequence
        next_index = (self.current_item_index + 1) % len(self.selected_items)
        self.current_item_index = next_index
        
        # Hide flicker sequence items only (not shortcut items)
        self.hide_flicker_sequence_items()
        
        # Then show only the current item
        self.show_current_item()
        
        # Update UI to reflect changes
        self.iface.mapCanvas().refresh()
        
        # Display message
        current_item = self.selected_items[self.current_item_index]
        item_name = current_item.name() if hasattr(current_item, 'name') else current_item if isinstance(current_item, str) else "Unknown"
        self.iface.messageBar().pushMessage(
            "FlickerCraft", 
            f"Moved to next item: {item_name} (item {self.current_item_index + 1} of {len(self.selected_items)}) - Alt+Right",
            level=0, 
            duration=1
        )

    def get_current_theme(self):
        """
        Try to determine if any theme is currently applied by checking layer visibility.
        This is not perfect, but it's a good approximation.
        
        Returns:
            str: Name of the currently applied theme, or None if no theme matches
        """
        # Get all themes
        theme_collection = QgsProject.instance().mapThemeCollection()
        map_themes = theme_collection.mapThemes()
        
        if not map_themes:
            return None
        
        # For now, just return None as we can't reliably detect the current theme
        # without the isAppliedTheme method
        return None
