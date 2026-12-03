import os
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QDockWidget, QLabel, QVBoxLayout, 
    QWidget, QInputDialog, QPushButton, QHBoxLayout,
    QFrame, QFileDialog, QDialog, QTextEdit, QCheckBox, QSizePolicy, QToolBar
)
from qgis.utils import iface
from qgis.PyQt.QtGui import QCursor, QColor, QIcon
from configparser import ConfigParser
import json
from qgis.core import Qgis, QgsProject
from .settings_ui import SettingsDialog
from .settings_manager import SettingsManager # Ensure SettingsManager is imported

class UIManager:
    """Manages the UI components for the marker tool."""
    
    def __init__(self, marker_tool):
        """Initialize the UI manager with a reference to the marker tool."""
        self.marker_tool = marker_tool
        # self.settings = marker_tool.settings # This will now be managed by self.settings_manager
        
        # Initialize SettingsManager here if it's not already part of marker_tool
        # Assuming marker_tool already has a settings_manager instance
        if hasattr(marker_tool, 'settings_manager') and marker_tool.settings_manager is not None:
            self.settings_manager = marker_tool.settings_manager
        else:
            # Fallback or error, UIManager depends on a SettingsManager instance
            self.marker_tool.debug_print("ERROR: UIManager initialized without a valid SettingsManager on marker_tool!")
            # Potentially create one if appropriate for your plugin structure:
            # self.settings_manager = SettingsManager(marker_tool.plugin_dir)
            # self.marker_tool.settings_manager = self.settings_manager 
            # For now, let's assume it's provided

        # Load current settings through the manager
        self.settings = self.settings_manager.get_settings()
        
        # Add debug print to verify plugin directory path
        if hasattr(self.marker_tool, 'debug_print') and hasattr(self.marker_tool, 'plugin_dir'):
            self.marker_tool.debug_print(f"Plugin directory: {self.marker_tool.plugin_dir}")
        
        # Load tooltips and button text from metadata.txt file
        self.tooltips = self._load_tooltips()
        self.button_text = self._load_button_text()
        
        # Force debug mode on for troubleshooting
        if hasattr(self.marker_tool, 'debug_mode'):
            self.marker_tool.debug_mode = True
            self.marker_tool.debug_print(f"Debug mode forced ON during UIManager initialization")
        
        # Initialize total count tracking
        self.total_counts = self._load_total_counts()
        
        # We'll create UI components in setup_ui instead of here
        # This prevents UI elements from being created before QGIS is fully loaded
        self.dock_widget = None
        self.progress_widget = None
        self.progress_layout = None
        self.progress_label = None
        self.counts_label = None
        self.status_indicator = None
        self.save_button = None
        self.load_button = None
        self.settings_button = None
        self.help_button = None
        self.debug_button = None  # Adding the debug_button attribute
        
        # Add tracking for tool active state
        self._tool_active = False
    
    def _load_total_counts(self):
        """Load total counts from project or settings."""
        try:
            # Try to load counts from QgsProject
            project = QgsProject.instance()
            total_counts_str = project.readEntry("Marker", "total_counts", "{}")[0]
            return json.loads(total_counts_str)
        except Exception as e:
            # If loading fails, return empty counts dictionary
            self.marker_tool.debug_print(f"Failed to load total counts: {str(e)}")
            return {}
            
    def _save_total_counts(self):
        """Save total counts to project."""
        try:
            # Save counts to QgsProject
            project = QgsProject.instance()
            project.writeEntry("Marker", "total_counts", json.dumps(self.total_counts))
            self.marker_tool.debug_print(f"Saved counts to project: {self.total_counts}")
        except Exception as e:
            self.marker_tool.debug_print(f"Failed to save total counts: {str(e)}")
            
    def get_direct_feature_counts(self):
        """
        Get counts directly from the layer without relying on feature_manager's filter_counts.
        This ensures we have accurate counts of all features at any time.
        """
        counts = {}
        if hasattr(self.marker_tool, 'feature_manager'):
            try:
                feature_manager = self.marker_tool.feature_manager
                
                # Log feature manager state for debugging
                self.marker_tool.debug_print(f"Feature manager state: has layer? {hasattr(feature_manager, 'layer')}")
                if hasattr(feature_manager, 'layer') and feature_manager.layer:
                    self.marker_tool.debug_print(f"Layer valid: {not feature_manager.layer.isValid() is False}, layer name: {feature_manager.layer.name()}")
                
                # Check if feature_manager has the required attributes
                if not hasattr(feature_manager, 'layer') or not feature_manager.layer:
                    self.marker_tool.debug_print("No layer available in feature_manager")
                    
                    # Try to get layer from QGIS project using settings
                    if 'layer_settings' in self.settings and 'layer_name' in self.settings['layer_settings']:
                        layer_name = self.settings['layer_settings']['layer_name']
                        self.marker_tool.debug_print(f"Trying to get layer '{layer_name}' from project")
                        layers = QgsProject.instance().mapLayersByName(layer_name)
                        if layers:
                            layer = layers[0]
                            self.marker_tool.debug_print(f"Found layer: {layer.name()} with {layer.featureCount()} features")
                        else:
                            self.marker_tool.debug_print(f"Layer '{layer_name}' not found in project")
                            return counts
                    else:
                        self.marker_tool.debug_print("No layer name in settings")
                        return counts
                else:
                    layer = feature_manager.layer
                
                # Get the filter field - check multiple places
                filter_field = None
                if hasattr(feature_manager, 'get_filter_field'):
                    filter_field = feature_manager.get_filter_field()
                elif hasattr(feature_manager, 'filter_field'):
                    filter_field = feature_manager.filter_field
                elif 'layer_settings' in self.settings and 'filter_field' in self.settings['layer_settings']:
                    filter_field = self.settings['layer_settings']['filter_field']
                
                if not filter_field:
                    self.marker_tool.debug_print("No filter field available")
                    return counts
                    
                self.marker_tool.debug_print(f"Scanning layer '{layer.name()}' with field '{filter_field}'")
                
                # Verify the field exists
                fields = layer.fields()
                if filter_field not in [field.name() for field in fields]:
                    self.marker_tool.debug_print(f"Field '{filter_field}' not found in layer. Available fields: {[field.name() for field in fields]}")
                    return counts
                    
                # Count all features with their current values
                feature_count = 0
                for feature in layer.getFeatures():
                    feature_count += 1
                    value = str(feature.attribute(filter_field))
                    if value:
                        if value in counts:
                            counts[value] += 1
                        else:
                            counts[value] = 1
                            

                self.marker_tool.debug_print(f"Scanned {feature_count} features. Found counts: {counts}")
            except Exception as e:
                self.marker_tool.debug_print(f"Error getting direct feature counts: {str(e)}")
                import traceback
                self.marker_tool.debug_print(traceback.format_exc())
        else:
            self.marker_tool.debug_print("No feature_manager attribute in marker_tool")
        
        return counts

    def initialize_total_counts(self):
        """Initialize total counts by scanning the actual layer for all feature values."""
        # Get counts directly from the layer
        counts = self.get_direct_feature_counts()
        
        if counts:
            # Store these counts
            self.total_counts = counts
            # Save the counts
            self._save_total_counts()
            # Update the display immediately
            self.update_counts_display_only()
            self.marker_tool.debug_print(f"Initialized counts directly from layer: {self.total_counts}")
        else:
            self.marker_tool.debug_print("Could not initialize counts - no counts found")

    def update_counts_display_only(self):
        """Update the counts display without modifying the totals."""
        if self.counts_label is None:
            self.marker_tool.debug_print("Cannot update counts display - counts_label is None")
            return
        
        # Build the display text with the counts
        counts_text = "Counts: "
        if self.total_counts:
            counts_str = ", ".join([f"{k}: {v}" for k, v in sorted(self.total_counts.items())])
            counts_text += counts_str
        else:
            counts_text += "None"
            self.marker_tool.debug_print("Warning: total_counts is empty")
            
        self.counts_label.setText(counts_text)
        self.marker_tool.debug_print(f"Updated counts display: {counts_text}")

    def update_counts_display(self, current_counts):
        """
        Update the counts display when feature values change.
        This should reflect new classifications from the current operation.
        """
        if self.counts_label is None:
            return
        
        # Use update_progress to ensure consistency
        self.update_progress()

    def setup_ui(self):
        """Set up the UI components."""
        try:
            # Store the current map extent before creating UI components
            canvas = iface.mapCanvas()
            current_extent = canvas.extent()

            # Get version and name for panel title
            version = self._get_plugin_version()
            plugin_name = self._get_plugin_name()
            # Add module name (directory name) to the panel title
            # module_name = os.path.basename(os.path.dirname(os.path.abspath(__file__))) # No longer needed for title
            panel_title = f"{plugin_name} v{version}"

            # Create the dock widget and other UI components, passing panel_title
            self._create_dock_widget(panel_title=panel_title)

            # Initialize counts from feature_manager if available
            self.initialize_total_counts()

            # Initially hide the dock widget until the tool is activated
            if self.dock_widget:
                self.dock_widget.setVisible(False)            # Restore the original map extent to prevent automatic zooming
            canvas.setExtent(current_extent)
            canvas.refresh()            # Initialize map tool monitoring
            # NOTE: Map tool monitoring is now handled by plugin_main.py to avoid duplicate connections
            # self.init_map_tool_monitoring()

            self.marker_tool.debug_print(f"UI components initialized in setup_ui with panel title: {panel_title}")
        except Exception as e:
            self.marker_tool.debug_print(f"Error setting up UI components: {str(e)}")
            import traceback
            self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")
            # Re-raise to allow parent to handle
            raise
    
    def cleanup(self):
        """Clean up UI resources when the plugin is unloaded."""
        self.remove_ui_components()
    
    def _load_tooltips(self):
        """Load tooltips from metadata.txt file."""
        tooltips = {}
        
        # Get path to metadata.txt
        plugin_dir = self.marker_tool.plugin_dir
        metadata_path = os.path.join(plugin_dir, 'metadata.txt')
        
        # Verify that plugin_dir includes Marker directory
        if not plugin_dir.endswith('Marker'):
            self.marker_tool.debug_print(f"WARNING: Plugin directory doesn't end with 'Marker': {plugin_dir}")
        
        # Check if metadata.txt exists
        if (os.path.exists(metadata_path)):
            try:
                parser = ConfigParser()
                parser.read(metadata_path)
                
                # Look for tooltips section
                if parser.has_section('tooltips'):
                    # Extract all tooltip entries
                    for key, value in parser.items('tooltips'):
                        tooltips[key] = value
                else:
                    self.marker_tool.debug_print("No tooltips section found in metadata.txt")
            except Exception as e:
                self.marker_tool.debug_print(f"Error reading tooltips from metadata.txt: {str(e)}")
        else:
            # Make sure the error message shows the full path including "Marker"
            full_path = metadata_path if 'Marker' in metadata_path else os.path.join(os.path.dirname(plugin_dir), 'Marker', 'metadata.txt')
            self.marker_tool.debug_print(f"Metadata file not found at {full_path}")
            
        # Return tooltips (empty if none found)
        return tooltips
    
    def _get_plugin_name(self):
        """Get the plugin name from metadata.txt."""
        plugin_name = "Marker"  # Default name if metadata.txt is not found
        
        # Get path to metadata.txt
        plugin_dir = self.marker_tool.plugin_dir
        metadata_path = os.path.join(plugin_dir, 'metadata.txt')
        
        # Check if metadata.txt exists
        if os.path.exists(metadata_path):
            try:
                parser = ConfigParser()
                parser.read(metadata_path)
                # Get name from general section        
                if parser.has_section('general'):
                    plugin_name = parser.get('general', 'name', fallback=plugin_name)
                    self.marker_tool.debug_print(f"Found plugin name in metadata.txt: {plugin_name}")
            except Exception as e:
                self.marker_tool.debug_print(f"Error reading plugin name from metadata.txt: {str(e)}")
        else:
            self.marker_tool.debug_print(f"Metadata file not found at {metadata_path}")
        return plugin_name
    
    def _get_plugin_version(self):
        """Get the plugin version from metadata.txt."""
        version = "0.0"  # Default version if metadata.txt is not found
        
        # Get path to metadata.txt
        plugin_dir = self.marker_tool.plugin_dir
        metadata_path = os.path.join(plugin_dir, 'metadata.txt')
        
        # Check if metadata.txt exists
        if os.path.exists(metadata_path):
            try:
                parser = ConfigParser()
                parser.read(metadata_path)
                # Get version from general section
                if parser.has_section('general'):
                    version = parser.get('general', 'version', fallback=version)
                    self.marker_tool.debug_print(f"Found plugin version in metadata.txt: {version}")
            except Exception as e:
                self.marker_tool.debug_print(f"Error reading plugin version from metadata.txt: {str(e)}")
        else:
            self.marker_tool.debug_print(f"Metadata file not found at {metadata_path}")
        return version
    
    def _load_button_text(self):
        """Load button text from metadata.txt file."""
        button_text = {}
        
        # Get path to metadata.txt
        plugin_dir = self.marker_tool.plugin_dir
        metadata_path = os.path.join(plugin_dir, 'metadata.txt')
        
        # Check if metadata.txt exists
        if os.path.exists(metadata_path):  # Removed extra parenthesis here
            try:
                parser = ConfigParser()
                parser.read(metadata_path)
                
                # Look for button_text section
                if parser.has_section('button_text'):
                    # Extract all button text entries
                    for key, value in parser.items('button_text'):
                        button_text[key] = value
                else:
                    self.marker_tool.debug_print("No button_text section found in metadata.txt")
            except Exception as e:
                self.marker_tool.debug_print(f"Error reading button_text from metadata.txt: {str(e)}")
        else:
            self.marker_tool.debug_print(f"Metadata file not found at {metadata_path}")
            
        return button_text
    
    def _shorten_button_text(self, text):
        """Shorten button text to at most 3 characters."""
        if len(text) > 3:
            return text[:3]
        return text
    
    def create_button(self, default_text, tooltip_key, callback=None, parent=None):
        """Create a button with text from metadata.txt or default text, and tooltip from metadata."""
        # Get text from metadata.txt if available, otherwise use default
        button_key = tooltip_key.replace('_button', '') if tooltip_key.endswith('_button') else tooltip_key
        text = self.button_text.get(button_key, default_text)
        
        # Create button with text
        button = QPushButton(text, parent)
        # Set minimum width to accommodate at least 3 characters
        button.setMinimumWidth(30)  # Approximate width for 3 characters
        
        # Make button auto-adjust its width based on content
        button.setSizePolicy(
            QSizePolicy.Minimum,  # horizontal: minimum size based on content
            QSizePolicy.Fixed      # vertical: fixed size
        )
          # Set tooltip if available
        if self.tooltips and tooltip_key in self.tooltips:
            button.setToolTip(self.tooltips[tooltip_key])
            
        # Connect callback if provided
        if callback:
            button.clicked.connect(callback)
            
        return button
    
    def _create_dock_widget(self, panel_title=None):
        """Create the dockable widget for tool information. Accepts an optional panel_title argument."""
        if panel_title is None:
            # Fallback to default if not provided
            plugin_name = self._get_plugin_name()
            plugin_version = self._get_plugin_version()
            panel_title = f"{plugin_name} v{plugin_version}"
        self.dock_widget = QDockWidget(panel_title, iface.mainWindow())
        self.dock_widget.setObjectName(f"{panel_title.replace(' ', '').replace('.', '')}DockWidget")  # Set a unique objectName
        self.dock_widget.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.dock_widget.setToolTip(self.tooltips.get('dock_widget', ''))
        
        # Create content widget and layout
        self.progress_widget = QWidget()
        self.progress_layout = QVBoxLayout()
        
        # Create progress labels
        self.progress_label = QLabel("Progress: 0/0 (0%)")
        self.progress_label.setToolTip(self.tooltips.get('progress_label', ''))
        
        self.counts_label = QLabel("Counts: y: 0, n: 0, u: 0")
        self.counts_label.setToolTip(self.tooltips.get('counts_label', ''))
        
        # Create button bar layout
        button_bar = QHBoxLayout()
        
        # Create status indicator (just a colored label)
        self.status_indicator = QLabel("●")  # Unicode dot character
        self.status_indicator.setStyleSheet("color: red; font-size: 16px;")  # Red dot = inactive
        self.status_indicator.setToolTip(self.tooltips.get('status_indicator', ''))
        self.status_indicator.setCursor(QCursor(Qt.PointingHandCursor))
        self.status_indicator.mouseReleaseEvent = self._on_status_indicator_clicked
        
        # Create action buttons
        self.save_button = self.create_button("Save", 'save_button', self._on_save_clicked)
        self.load_button = self.create_button("Load", 'load_button', self._on_load_clicked)
        self.settings_button = self.create_button("Settings", 'settings_button', self._on_settings_clicked)
        self.help_button = self.create_button("Help", 'help_button', self._show_key_combinations_help)
        
        # Add items to button bar - Debug button removed
        button_bar.addWidget(self.status_indicator)
        button_bar.addWidget(self.save_button)
        button_bar.addWidget(self.load_button)
        button_bar.addWidget(self.settings_button)
        button_bar.addWidget(self.help_button)
        
        # Add components to layout
        self.progress_layout.addLayout(button_bar)
        self.progress_layout.addWidget(self.progress_label)
        self.progress_layout.addWidget(self.counts_label)
        
        # Set layout to widget
        self.progress_widget.setLayout(self.progress_layout)
        self.dock_widget.setWidget(self.progress_widget)
        
        # Add dock widget to QGIS
        iface.addDockWidget(Qt.RightDockWidgetArea, self.dock_widget)
        
        # Initially hide the dock widget until the tool is activated
        self.dock_widget.setVisible(False)
    
    def restore_dock_position(self, dock_area):
        """Restore dock widget to a specific dock area."""
        if hasattr(self, 'dock_widget') and self.dock_widget:
            # First check if the dock widget is already in this area
            current_area = iface.mainWindow().dockWidgetArea(self.dock_widget)
            if (current_area != dock_area):
                # Remove from current location and add to the saved location
                iface.removeDockWidget(self.dock_widget)
                iface.addDockWidget(dock_area, self.dock_widget)
            # Make sure it's visible
            self.dock_widget.setVisible(True)
            self.marker_tool.debug_print(f"Dock widget restored to area: {dock_area}")
    
    def _toggle_debug_mode(self):
        """Toggle debug mode on/off."""
        try:
            # Toggle the debug mode
            self.marker_tool.debug_mode = not self.marker_tool.debug_mode
            
            # Update button text
            self.debug_button.setText("Debug: " + ("ON" if self.marker_tool.debug_mode else "OFF"))
            
            # Update button style    
            self._update_debug_button_style()
            
            # Update the settings
            if hasattr(self.marker_tool, 'settings') and 'tool_settings' in self.marker_tool.settings:
                self.marker_tool.settings['tool_settings']['debug_mode'] = self.marker_tool.debug_mode
                # Save to settings file
                if hasattr(self.marker_tool, 'settings_manager'):
                    self.marker_tool.settings_manager.save_settings(self.marker_tool.settings)
            
            # Show a message
            debug_state = "enabled" if self.marker_tool.debug_mode else "disabled"
            iface.messageBar().pushMessage(
                "Debug Mode",
                f"Debug mode {debug_state}. Check QGIS log for details.",
                level=Qgis.Info,
                duration=3
            )
            
            # Print a debug message to confirm logging works
            self.marker_tool.debug_print(f"Debug mode toggled: {self.marker_tool.debug_mode}")
            
            # If debug is now enabled, also refresh the counts
            if self.marker_tool.debug_mode:
                self.marker_tool.debug_print("Debug mode enabled - refreshing counts")
                self.initialize_total_counts()
        except Exception as e:
            # Show error in message bar since debug logging might not work
            iface.messageBar().pushMessage(
                "Error",
                f"Failed to toggle debug mode: {str(e)}",
                level=Qgis.Critical,
                duration=5
            )
            self.marker_tool.debug_print(f"Error toggling debug mode: {str(e)}")
            import traceback
            self.marker_tool.debug_print(traceback.format_exc())
    
    def _update_debug_button_style(self):
        """Update the debug button style based on the current debug mode."""
        if self.debug_button:  # Check if the debug_button exists
            if self.marker_tool.debug_mode:
                self.debug_button.setStyleSheet("background-color: #8cff8c;")  # Light green for ON
            else:
                self.debug_button.setStyleSheet("background-color: #ffcccb;")  # Light red for OFF
        else:
            # Optionally log that the button isn't found, if debug mode is on
            if hasattr(self.marker_tool, 'debug_print') and getattr(self.marker_tool, 'debug_mode', False):
                self.marker_tool.debug_print("Debug button UI element not found, cannot update style.")
    
    def _on_status_indicator_clicked(self, event):
        """Handle clicks on the status indicator."""
        # Toggle tool on/off instead of just showing the dock widget
        self._toggle_tool()
        self.marker_tool.debug_print("Tool status toggled via status indicator click")
    
    def _on_save_clicked(self):
        """Save current settings to a JSON file."""
        file_path, _ = QFileDialog.getSaveFileName(
            iface.mainWindow(),
            "Save Settings",
            os.path.dirname(self.marker_tool.settings_manager.get_settings_file_path()),
            "JSON Files (*.json)"
        )
        if file_path:
            try:
                # Save the current settings to the selected file
                with open(file_path, 'w') as f:
                    json.dump(self.marker_tool.settings, f, indent=2)
                iface.messageBar().pushMessage("Success", f"Settings saved to {file_path}", level=0, duration=3)
                self.marker_tool.debug_print(f"Settings saved to {file_path}")
            except Exception as e:
                iface.messageBar().pushMessage("Error", f"Failed to save settings: {str(e)}", level=2, duration=5)
                self.marker_tool.debug_print(f"Error saving settings: {str(e)}")
    
    def _on_load_clicked(self):
        """Load settings from a JSON file and overwrite settings.json."""
        file_path, _ = QFileDialog.getOpenFileName(
            iface.mainWindow(),
            "Load Settings",
            os.path.dirname(self.settings_manager.get_settings_file_path()), # Use manager for path
            "JSON Files (*.json)"
        )
        if file_path:
            try:
                was_active = self.marker_tool.is_active
                if was_active:
                    self.marker_tool.deactivate_tool()

                with open(file_path, 'r') as f:
                    json_content = f.read()
                    try:
                        new_settings = json.loads(json_content)
                    except json.JSONDecodeError as json_error:
                        error_msg = f"Invalid JSON file: {json_error}"
                        self.marker_tool.debug_print(error_msg)
                        iface.messageBar().pushMessage("Error", error_msg, level=Qgis.Critical, duration=5)
                        return
                
                self.marker_tool.debug_print(f"Loaded new settings from {file_path}")
                
                # CRITICAL CHANGE: Save the loaded settings to settings.json via SettingsManager
                # This is the step that overwrites settings.json
                self.settings_manager.save_settings(new_settings) 
                # The line above ensures settings.json is updated.
                # Now, reload settings in all components to reflect the change.
                self.settings_manager.reload_settings() # Reloads into the manager's instance
                self.settings = self.settings_manager.get_settings() # Update UIManager's copy
                self.marker_tool.settings = self.settings # Update marker_tool's copy

                if hasattr(self.marker_tool, 'feature_manager'):
                    self.marker_tool.feature_manager.settings = self.settings
                    self.marker_tool.feature_manager.reset()
                    self.marker_tool.debug_print("Feature manager updated with new settings")
                
                if 'tool_settings' in self.settings and 'debug_mode' in self.settings['tool_settings']:
                    self.marker_tool.debug_mode = self.settings['tool_settings']['debug_mode']
                    self._update_debug_button_style()
                    self.marker_tool.debug_print(f"Debug mode updated to: {self.marker_tool.debug_mode}")
                
                if hasattr(self.marker_tool, 'map_tool') and self.marker_tool.map_tool:
                    self.marker_tool.debug_print("Rebuilding key mappings for map tool")
                    self.marker_tool.map_tool.key_mapping = self.marker_tool.map_tool._build_key_mapping()
                    self.marker_tool.map_tool._print_available_keys()
                
                layer_name = self.settings.get("layer_settings", {}).get("layer_name", "")
                layers = QgsProject.instance().mapLayersByName(layer_name)
                if layers:
                    self.marker_tool.debug_print(f"Found target layer: {layer_name} with {layers[0].featureCount()} features")
                else:
                    self.marker_tool.debug_print(f"WARNING: Target layer '{layer_name}' not found in project!")
                
                if hasattr(self.marker_tool, 'feature_manager'):
                    self.marker_tool.debug_print("Loading features with new settings")
                    self.marker_tool.feature_manager.load_features()
                
                self.update_progress()
                
                if was_active:
                    self.marker_tool.debug_print("Reactivating tool with new settings")
                    self.marker_tool.toggle_tool()
                
                iface.messageBar().pushMessage("Success", f"Settings loaded from {file_path} and applied.", level=Qgis.Info, duration=3)
                self.marker_tool.debug_print(f"Settings loaded from {file_path}, settings.json overwritten, and changes applied.")

            except Exception as e:
                iface.messageBar().pushMessage("Error", f"Failed to load settings: {str(e)}", level=Qgis.Critical, duration=5)
                self.marker_tool.debug_print(f"Error loading settings: {str(e)}")
                import traceback
                self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")
    
    def _on_settings_clicked(self):
        """Open the settings dialog, passing the shared SettingsManager instance."""
        try:
            # Pass the UIManager's SettingsManager instance to the dialog
            settings_dialog = SettingsDialog(self.settings_manager, iface.mainWindow())
            
            result = settings_dialog.exec_()
            
            if result == QDialog.Accepted:
                # SettingsDialog's accept() method now calls its own save_settings(),
                # which uses the shared settings_manager to save to settings.json.
                # So, settings.json is already updated by the dialog itself.

                # We still need to reload the settings in UIManager and MarkerTool 
                # to reflect any changes made and saved by the dialog.
                self.settings_manager.reload_settings() # Reload from the (potentially updated) settings.json
                updated_settings = self.settings_manager.get_settings()
                
                self.settings = updated_settings
                self.marker_tool.settings = updated_settings
                
                self.marker_tool.debug_print(f"Settings updated from dialog. Key bindings: {updated_settings.get('key_bindings', {}).keys()}")

                if hasattr(self.marker_tool, 'feature_manager'):
                    self.marker_tool.feature_manager.settings = updated_settings
                
                if 'tool_settings' in updated_settings and 'debug_mode' in updated_settings['tool_settings']:
                    self.marker_tool.debug_mode = updated_settings['tool_settings']['debug_mode']
                    self._update_debug_button_style()
                
                if hasattr(self.marker_tool, 'map_tool') and self.marker_tool.map_tool:
                    self.marker_tool.debug_print("Using refresh_key_mappings to rebuild key bindings")
                    if hasattr(self.marker_tool.map_tool, 'refresh_key_mappings'):
                        self.marker_tool.map_tool.refresh_key_mappings()
                    else:
                        self.marker_tool.debug_print("ERROR: map_tool has no refresh_key_mappings method")
                
                self.update_progress()
                
                iface.messageBar().pushMessage(
                    "Settings",
                    "Settings updated successfully.",
                    level=Qgis.Info,
                    duration=3
                )
                self.marker_tool.debug_print("Settings updated from dialog and reloaded.")
            else:
                self.marker_tool.debug_print("Settings dialog cancelled")
                
        except Exception as e:
            iface.messageBar().pushMessage(
                "Error",
                f"Failed to open settings dialog: {str(e)}",
                level=Qgis.Critical,
                duration=5
            )
            self.marker_tool.debug_print(f"Error opening settings dialog: {str(e)}")
            import traceback
            self.marker_tool.debug_print(f"Stack trace: {traceback.format_exc()}")
    
    def _show_key_combinations_help(self):
        """Show help by opening the readme.md file."""
        try:
            # Get path to readme.md - FIX: Use correct path calculation (just current directory)
            plugin_dir = os.path.dirname(os.path.abspath(__file__))
            
            # Try both uppercase and lowercase variants
            readme_paths = [
                os.path.join(plugin_dir, 'README.md'),  # Try uppercase first
                os.path.join(plugin_dir, 'readme.md')   # Try lowercase second
            ]
            # Debug output showing which paths we're checking
            self.marker_tool.debug_print(f"Looking for readme files at: {readme_paths}")
            import subprocess
            # Try each path and use the first one that exists
            readme_found = False
            for readme_path in readme_paths:
                if os.path.exists(readme_path):
                    readme_found = True
                    self.marker_tool.debug_print(f"Opening readme file at: {readme_path}")
                    # Open file with default application based on OS
                    import subprocess
                    import platform
                    if platform.system() == 'Windows':
                        os.startfile(readme_path)
                    elif platform.system() == 'Darwin':  # macOS
                        subprocess.run(['open', readme_path])
                    else:  # Linux and other Unix-like
                        subprocess.run(['xdg-open', readme_path])
                        
                    # Show a confirmation message
                    iface.messageBar().pushMessage(
                        "Help",
                        f"Opening {os.path.basename(readme_path)} with system default application.",
                        level=Qgis.Info,
                        duration=3
                    )
                    break
            # If no readme file found, show a helpful message
            if not readme_found:
                msg = (f"README file not found in the plugin directory.\n"
                       f"Checked paths:\n- {readme_paths[0]}\n- {readme_paths[1]}")
                
                iface.messageBar().pushMessage(
                    "Help",
                    msg,
                    level=Qgis.Warning,
                    duration=5
                )
                self.marker_tool.debug_print(msg)
                
        except Exception as e:
            iface.messageBar().pushMessage(
                "Error",
                f"Failed to open readme file: {str(e)}",
                level=Qgis.Critical,
                duration=5
            )
            self.marker_tool.debug_print(f"Error opening readme file: {str(e)}")
    
    def update_ui_active(self):
        """Update UI for active state."""        
        # Get colors from settings or use defaults
        active_color = self.settings.get("ui_settings", {}).get("active_color", "green")
        font_size = self.settings.get("ui_settings", {}).get("status_font_size", 16)
        
        # Update status indicator
        self.status_indicator.setStyleSheet(f"color: {active_color}; font-size: {font_size}px;")  # Green dot = active
        
        # Refresh UI
        if hasattr(self, 'progress_widget'):
            self.progress_widget.update()
        self.marker_tool.debug_print("UI updated to active state")

    def update_ui_inactive(self):
        """Update UI for inactive state."""        
        # Get colors from settings or use defaults
        inactive_color = self.settings.get("ui_settings", {}).get("inactive_color", "red")
        font_size = self.settings.get("ui_settings", {}).get("status_font_size", 16)
        
        # Update status indicator        self.status_indicator.setStyleSheet(f"color: {inactive_color}; font-size: {font_size}px;")  # Red dot = inactive
          # Refresh UI
        if hasattr(self, 'progress_widget'):
            self.progress_widget.update()
        self.marker_tool.debug_print("UI updated to inactive state")
    
    def remove_ui_components(self):
        """Remove all UI components and clean up resources."""
        try:
            # NOTE: Map tool monitoring is handled by plugin_main.py, so no disconnection needed here
            
            # Remove dock widget
            if hasattr(self, 'dock_widget') and self.dock_widget:
                iface.removeDockWidget(self.dock_widget)
                self.dock_widget.deleteLater()
                self.dock_widget = None
            self.marker_tool.debug_print("UI components removed successfully")
        except Exception as e:
            self.marker_tool.debug_print(f"Error removing UI components: {str(e)}")
    
    def update_progress(self):
        """Update progress and counts in the UI."""
        feature_manager = self.marker_tool.feature_manager
        processed_count = sum(feature_manager.filter_counts.values())
        total_count = feature_manager.total_feature_count
        
        # Calculate percentage
        if total_count > 0:
            percentage = processed_count / total_count * 100
        else:
            percentage = 0
        
        # Update progress label
        self.progress_label.setText(f"Progress: {processed_count}/{total_count} ({percentage:.1f}%)")
        
        # Call our dedicated counts update method
        self.refresh_counts_display()
    
    def refresh_counts_display(self):
        """Get and display the most current counts from the layer."""
        try:
            if self.counts_label is None:
                self.marker_tool.debug_print("Cannot update counts - counts_label is None")
                return
                
            feature_manager = self.marker_tool.feature_manager
            if not feature_manager:
                self.marker_tool.debug_print("Cannot update counts - feature_manager is None")
                self.counts_label.setText("Counts: No feature manager available")
                return
                
            # Get directly from feature_manager's counts first - this is most reliable
            if hasattr(feature_manager, 'filter_counts') and feature_manager.filter_counts:
                counts_dict = feature_manager.filter_counts
                self.marker_tool.debug_print(f"Using filter_counts from feature_manager: {counts_dict}")
                
                if hasattr(feature_manager, 'filter_list') and feature_manager.filter_list:
                    # Only show counts for values in filter_list
                    filtered_counts = {k: counts_dict.get(k, 0) for k in feature_manager.filter_list}
                    counts_text = "Counts: " + ", ".join([f"{k}: {v}" for k, v in sorted(filtered_counts.items())])
                else:
                    # Show all counts
                    counts_text = "Counts: " + ", ".join([f"{k}: {v}" for k, v in sorted(counts_dict.items())])
                    
                # Set the label text and update immediately
                self.counts_label.setText(counts_text)
                self.counts_label.repaint()  # Force immediate repaint
                self.marker_tool.debug_print(f"Updated counts display: {counts_text}")
                return
                
            # If feature_manager's counts not available, try to get directly from layer
            if not hasattr(feature_manager, 'layer') or not feature_manager.layer:
                self.marker_tool.debug_print("No layer available in feature_manager")
                self.counts_label.setText("Counts: No layer available")
                return
                
            # Get filter field
            filter_field = None
            if hasattr(feature_manager, 'filter_field'):
                filter_field = feature_manager.filter_field
            elif 'layer_settings' in self.settings and 'filter_field' in self.settings['layer_settings']:
                filter_field = self.settings['layer_settings']['filter_field']
                
            if not filter_field:
                self.marker_tool.debug_print("No filter field defined")
                self.counts_label.setText("Counts: No filter field defined")
                return
                
            # Get the current counts directly from the layer
            layer = feature_manager.layer
            counts = {}
            
            self.marker_tool.debug_print(f"Counting features with filter field: {filter_field}")
            
            # Count all features with their current values
            feature_count = 0
            for feature in layer.getFeatures():
                feature_count += 1
                value = str(feature.attribute(filter_field))
                if value:
                    if value in counts:
                        counts[value] += 1
                    else:
                        counts[value] = 1
            
            self.marker_tool.debug_print(f"Counted {feature_count} features with field {filter_field}, found values: {counts}")
                
            # Format and display counts
            if hasattr(feature_manager, 'filter_list') and feature_manager.filter_list:
                self.marker_tool.debug_print(f"Filtering by filter_list: {feature_manager.filter_list}")
                filtered_counts = {k: counts.get(k, 0) for k in feature_manager.filter_list}
                counts_text = "Counts: " + ", ".join([f"{k}: {v}" for k, v in sorted(filtered_counts.items())])
            else:
                self.marker_tool.debug_print("No filter_list available, showing all counts")
                counts_text = "Counts: " + ", ".join([f"{k}: {v}" for k, v in sorted(counts.items())])
                
            self.counts_label.setText(counts_text)
            self.counts_label.repaint()  # Force immediate repaint
            self.marker_tool.debug_print(f"Set counts label: {counts_text}")
                
        except Exception as e:
            self.marker_tool.debug_print(f"Error refreshing counts: {str(e)}")
            import traceback
            self.marker_tool.debug_print(traceback.format_exc())
            self.counts_label.setText(f"Counts: Error ({str(e)})")

    def update_feature_state(self, feature, value):
        """Update a feature's state and refresh the counts display.
        
        Args:
            feature: The feature being updated
            value: The new value for the feature
        """
        if hasattr(self.marker_tool, 'feature_manager') and self.marker_tool.feature_manager:
            # Let the feature manager update the feature
            feature_manager = self.marker_tool.feature_manager
            feature_manager.update_feature_state(feature, value)
            
            # Refresh the progress display to show new counts
            self.update_progress()
            
            # Also immediately refresh counts to ensure they're current
            self.refresh_counts_display()
            self.marker_tool.debug_print(f"Updated feature state to {value} and refreshed counts")

    def prompt_for_notes(self):
        """Prompt the user to enter notes."""
        notes, ok = QInputDialog.getText(iface.mainWindow(), "Enter Notes", "Notes:")
        return notes if ok else None
    
    def select_predefined_notes(self, predefined_notes):
        """Present a dropdown of predefined notes."""
        notes, ok = QInputDialog.getItem(
            iface.mainWindow(),
            "Select Notes",
            "Choose a note:",
            predefined_notes,
            editable=False
        )
        return notes if ok else None
    
    # Keep the handlers for keyboard actions, but they're no longer connected to UI buttons
    # These methods might be called programmatically or from other classes
    def _on_prev_clicked(self):
        """Go back to the last feature (Z key functionality)."""
        if hasattr(self.marker_tool, 'go_to_previous_feature'):
            self.marker_tool.go_to_previous_feature()
            self.marker_tool.debug_print("Going to previous feature")
    
    def _on_next_clicked(self):
        """Go to the next feature (X key functionality)."""
        if hasattr(self.marker_tool, 'go_to_next_feature'):
            self.marker_tool.go_to_next_feature()
            self.marker_tool.debug_print("Going to next feature")
    
    def _on_mgrs_clicked(self):
        """Capture MGRS coordinate of current mouse position (m key functionality)."""
        if hasattr(self.marker_tool, 'capture_mgrs_coordinate'):
            self.marker_tool.capture_mgrs_coordinate()
            self.marker_tool.debug_print("Capturing MGRS coordinate")
    
    def _on_zoom_clicked(self):
        """Zoom current feature to default scale (b key functionality)."""
        if hasattr(self.marker_tool, 'zoom_to_default_scale'):
            self.marker_tool.zoom_to_default_scale()
            self.marker_tool.debug_print("Zooming to default scale")
    
    def _on_toggle_tool(self):
        """Explicitly toggle the tool activation state instead of using the status indicator."""
        if hasattr(self.marker_tool, 'toggle_active'):
            self.marker_tool.toggle_active()
            is_active = getattr(self.marker_tool, 'is_active', False)
            status_text = "activated" if is_active else "deactivated"
            self.marker_tool.debug_print(f"Tool {status_text}")
            # Update any UI elements that need to reflect the tool state
            if hasattr(self, 'toggle_button'):
                self.toggle_button.setText("Deactivate Tool" if is_active else "Activate Tool")
    
    def _activate_tool(self):
        """Activate the marker tool."""
        try:
            # Set the tool as the active map tool
            iface.mapCanvas().setMapTool(self.marker_tool.map_tool)
            
            # Update the status indicator - use color property to match update_ui_active
            self.status_indicator.setStyleSheet("color: green; font-size: 16px;")
            
            # Update tool state
            if hasattr(self.marker_tool, 'is_active'):
                self.marker_tool.is_active = True
            self.marker_tool.debug_print("Tool activated")
        except Exception as e:
            self.marker_tool.debug_print(f"Error activating tool: {str(e)}")
    
    def _deactivate_tool(self):
        """Deactivate the marker tool."""
        try:
            # Reset to the default map tool (usually the pan tool)
            iface.mapCanvas().unsetMapTool(self.marker_tool.map_tool)
            
            # Update the status indicator - use color property to match update_ui_inactive
            self.status_indicator.setStyleSheet("color: red; font-size: 16px;")
            
            # Update tool state
            if hasattr(self.marker_tool, 'is_active'):
                self.marker_tool.is_active = False
            self.marker_tool.debug_print("Tool deactivated")
        except Exception as e:
            self.marker_tool.debug_print(f"Error deactivating tool: {str(e)}")
    
    def _toggle_tool(self):
        """Toggle the tool on/off when status indicator is clicked."""
        # Store current map extent before toggling
        current_extent = iface.mapCanvas().extent()
        
        # Check if tool is currently active
        current_tool = iface.mapCanvas().mapTool()
        is_active = (current_tool == self.marker_tool.map_tool)
        
        if (is_active):
            self._deactivate_tool()
            # Also call the more comprehensive UI update
            self.update_ui_inactive()
        else:
            self._activate_tool()
            # Also call the more comprehensive UI update  
            self.update_ui_active()
            
            # Force reload features when activating to ensure we have unprocessed features
            if hasattr(self.marker_tool, 'feature_manager'):
                self.marker_tool.debug_print("Forcing feature reload after tool activation")
                self.marker_tool.feature_manager.load_features()
                
                # IMPORTANT: Make sure the feature manager has calculated its counts
                if hasattr(self.marker_tool.feature_manager, 'calculate_filter_counts'):
                    self.marker_tool.debug_print("Calculating filter counts")
                    self.marker_tool.feature_manager.calculate_filter_counts()
                
                # Update the display AFTER calculating counts
                self.update_progress()
                
        # Restore the original map extent to prevent automatic zooming
        iface.mapCanvas().setExtent(current_extent)
        iface.mapCanvas().refresh()
        self.marker_tool.debug_print("Map extent restored after tool toggle")

    def show_dock_widget_and_activate(self):
        """Show the dock widget and activate the tool when menu icon is clicked."""
        # Store current map extent before showing dock widget
        current_extent = iface.mapCanvas().extent()
        
        # Show the dock widget
        if hasattr(self, 'dock_widget') and self.dock_widget:
            self.dock_widget.show()
            self.dock_widget.raise_()
            # Activate the tool
            self._activate_tool()
            # Ensure UI is updated
            self.update_ui_active()
        else:
            self.marker_tool.debug_print("Warning: dock_widget not available when trying to show and activate")        
        # Restore the original map extent to prevent automatic zooming
        iface.mapCanvas().setExtent(current_extent)
        iface.mapCanvas().refresh()
        self.marker_tool.debug_print("Map extent restored after showing dock widget")
    
    def open_settings_dialog(self):
        """Open the settings dialog"""
        # Create and show settings dialog
        self.settings_dialog = SettingsDialog(self.settings_manager, iface.mainWindow())
        result = self.settings_dialog.exec_()
          # If user clicked Save (accepted), reload settings
        if result == SettingsDialog.Accepted:
            self.marker_tool.settings_manager.reload_settings()
            # Update UI with new settings if needed
            if hasattr(self, 'help_label') and self.help_label:
                help_text = self.marker_tool.settings_manager.get_tool_setting("help_text", "Use the plugin to mark features")
                self.help_label.setText(help_text)
                self.update_ui_from_settings()    
    def update_ui_from_settings(self):
        """Update UI elements based on current settings"""
        if hasattr(self, 'help_label') and self.help_label:
            help_text = self.marker_tool.settings_manager.get_tool_setting("help_text", "Use the plugin to mark features")
            self.help_label.setText(help_text)
            
    def init_map_tool_monitoring(self):
        """Set up monitoring of active map tool changes"""
        try:
            # Disconnect any existing connection first to avoid duplicate connections
            try:
                iface.mapCanvas().mapToolSet.disconnect(self.on_map_tool_changed)
                self.marker_tool.debug_print("Disconnected existing map tool monitoring")
            except TypeError:
                # No existing connection, which is fine
                pass
            
            # Connect to map tool change signal            iface.mapCanvas().mapToolSet.connect(self.on_map_tool_changed)
            self.marker_tool.debug_print("Map tool monitoring initialized successfully")
            
            # Test the connection by getting the current tool
            current_tool = iface.mapCanvas().mapTool()
            self.marker_tool.debug_print(f"Current map tool: {type(current_tool).__name__ if current_tool else 'None'}")
            
        except Exception as e:
            self.marker_tool.debug_print(f"Failed to initialize map tool monitoring: {str(e)}")
            import traceback
            self.marker_tool.debug_print(traceback.format_exc())
            
    def on_map_tool_changed(self, new_tool):
        """Handle map tool change events - DEPRECATED
        
        This method is kept for compatibility but is no longer used.
        Map tool monitoring is now handled by plugin_main.py to avoid duplicate connections.
        
        :param new_tool: The newly activated map tool
        :type new_tool: QgsMapTool
        """
        # This method is now handled by plugin_main.py
        pass

    def keyPressEvent(self, event):
        """Handle key press events.
        
        :param event: The key press event
        :type event: QKeyEvent
        """
        key = event.key()
        if key == Qt.Key_Y:  # 'y' key
            if self.plugin.handle_key_action('mark_text_next'):
                event.accept()
                return
        
        # Handle other key bindings from settings
        key_char = chr(key).lower()
        if key_char in self.settings.get('key_bindings', {}):
            action = self.settings['key_bindings'][key_char]['action']
            if self.plugin.handle_key_action(action):
                event.accept()
                return
        
        # Pass event to parent if not handled
        super().keyPressEvent(event)
    
    def reset_counts(self):
        """Reset the counts."""
        self.total_counts = {}
        self._save_total_counts()
        if self.counts_label:
            self.counts_label.setText("Counts: None")
    
    def reinitialize_map_tool_monitoring(self):
        """Reinitialize map tool monitoring - useful for troubleshooting"""
        self.marker_tool.debug_print("Reinitializing map tool monitoring...")
        self.init_map_tool_monitoring()
        
        # Trigger a manual check to see if it's working
        current_tool = iface.mapCanvas().mapTool()
        is_our_tool_active = (current_tool == self.marker_tool.map_tool)
        self.marker_tool.debug_print(f"Manual tool check - current: {type(current_tool).__name__ if current_tool else 'None'}, is ours: {is_our_tool_active}")
        
        # Manually trigger the status update
        self.on_map_tool_changed(current_tool)
