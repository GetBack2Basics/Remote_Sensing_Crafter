import os
import webbrowser
from PyQt5.QtWidgets import QAction, QInputDialog, QApplication, QPushButton, QShortcut
from PyQt5.QtCore import QSettings, QTranslator, qVersion, QCoreApplication, QTimer
from PyQt5.QtGui import QIcon, QKeySequence
from qgis.core import QgsProject, QgsMessageLog, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsPointXY, Qgis
from .settings_manager import SettingsManager
from .ui_manager import UIManager
from .feature_manager import FeatureManager
from .map_tool import MarkerMapTool
from .coordinate_utils import CoordinateUtils  # Import coordinate utils for existing functions
from .marker import MarkerTool  # Add this import if not present
from configparser import ConfigParser

class MarkerCraftPlugin:
    """Main plugin class"""
    
    def __init__(self, iface):
        """Constructor
        
        :param iface: An interface instance that will be passed to this class
            which provides the hook by which you can manipulate the QGIS
            application at run time.
        :type iface: QgsInterface
        """
        # Store initial map extent before doing anything else
        self.initial_extent = iface.mapCanvas().extent() if iface and iface.mapCanvas() else None
        
        self.iface = iface
        self.plugin_dir = os.path.dirname(os.path.abspath(__file__))
        self.actions = []
        
        # Add canvas reference that FeatureManager expects
        self.canvas = iface.mapCanvas()
        
        # Initialize managers
        self.settings_manager = SettingsManager(self.plugin_dir)
        self.settings = self.settings_manager.get_settings()  # Get settings reference
        self.debug_mode = self.settings.get("tool_settings", {}).get("debug_mode", False)
        
        # Add is_active flag to track tool activation state
        self.is_active = False
        
        # Use a flag to signal we're in initialization to prevent zooming
        self.initializing = True
        
        # Initialize feature manager with self reference
        self.feature_manager = FeatureManager(self)
        
        # Initialize coordinate utils
        self.coordinate_utils = CoordinateUtils(self)
        
        # Now initialize UI manager with self as the marker_tool parameter
        self.ui_manager = UIManager(self)
        
        self.map_tool = None
        self._tool_active = False  # Track if our tool is active
        self.tool_status_button = None  # Status indicator button
        
        # Define map tool attribute that was missing
        self.tool = None  # This will be initialized in initGui
        
        self.marker_tool_instance = MarkerTool(self.canvas)  # Add MarkerTool instance
    # Debug print helper - to be used by UIManager
    def debug_print(self, message):
        """Print debug message if debug mode is enabled"""
        if self.debug_mode:
            QgsMessageLog.logMessage(message, 'MarkerCraft', 0)
    
    def _get_metadata_value(self, section, key, default=None):
        """Get a value from metadata.txt.
        
        :param section: The section in metadata.txt
        :param key: The key to get
        :param default: Default value if key is not found
        :return: The value from metadata.txt or default
        """
        value = default
        metadata_path = os.path.join(self.plugin_dir, 'metadata.txt')
        
        if os.path.exists(metadata_path):
            try:
                from configparser import ConfigParser
                parser = ConfigParser()
                parser.read(metadata_path)
                
                if parser.has_section(section) and parser.has_option(section, key):
                    value = parser.get(section, key)
                    self.debug_print(f"Read {section}.{key} from metadata.txt: {value}")
            except Exception as e:
                self.debug_print(f"Error reading {section}.{key} from metadata.txt: {str(e)}")
        else:
            self.debug_print(f"Metadata file not found at {metadata_path}")
            
        return value
    
    def initGui(self):
        """Create the menu entries and toolbar icons inside the QGIS GUI"""
        # Store current map extent before any initialization
        current_extent = self.iface.mapCanvas().extent()
        
        # Block canvas signals temporarily to prevent automatic refreshes
        canvas = self.iface.mapCanvas()
        # Safely disconnect extentsChanged signal without checking receivers
        try:
            canvas.extentsChanged.disconnect()
        except TypeError:  # This exception is raised if no connections exist
            pass
        
        try:
            # Setup UI components
            self.ui_manager.setup_ui()
            
            # Create the map tool with correct arguments (canvas and reference to plugin)
            self.map_tool = MarkerMapTool(self.iface.mapCanvas(), self)
            
            # Create and add the plugin action
            icon_path = os.path.join(self.plugin_dir, 'icon.png')
            if not os.path.exists(icon_path):
                icon_path = None
                
            # Get plugin name from metadata.txt
            plugin_name = self._get_metadata_value('general', 'name', 'MarkerCraft')
            
            # Get version from metadata.txt
            version = self.get_version()
            # Get module name
            module_name = os.path.basename(self.plugin_dir)
            tool_name = f"{plugin_name} v{version} ({module_name})"
            
            action = QAction(
                QIcon(icon_path) if icon_path else QIcon(),
                tool_name,
                self.iface.mainWindow()
            )
            action.triggered.connect(self.run)
            action.setCheckable(True)
            
            # Get the plugin menu group from metadata.txt
            menu_group = self._get_metadata_value('general', 'plugin_menu_group', 'Plugins')
            
            # Add to QGIS toolbar and menu
            self.iface.addToolBarIcon(action)
            self.iface.addPluginToMenu(menu_group, action)
            
            self.actions.append(action)
            
            # Store the menu group for use in unload
            self.menu_group = menu_group
            
            # Connect to project signals
            QgsProject.instance().readProject.connect(self.on_project_read)
            
            # Load key bindings from settings
            previous_key = self.settings.get("key_bindings", {}).get("previous", "Alt+Left")
            next_key = self.settings.get("key_bindings", {}).get("next", "Alt+Right")
            # Use existing actions for Previous and Next
            for action in self.actions:
                if action.text() == "Previous":
                    action.setShortcut(previous_key)
                elif action.text() == "Next":
                    action.setShortcut(next_key)
            
            # Instead of monitoring all map tool changes globally, use a periodic check
            # This prevents interference with other plugins like PixelCraft
            self.status_check_timer = QTimer()
            self.status_check_timer.timeout.connect(self.check_tool_status)
            self.status_check_timer.start(1000)  # Check every second
            
            # Create status indicator button - but place it in the menu, not toolbar
            self.tool_status_button = QPushButton("●", self.iface.mainWindow())
            self.tool_status_button.setMaximumWidth(20)
            self.tool_status_button.clicked.connect(self.reactivate_marker_tool)
            self.update_tool_status_indicator(False)  # Initialize as inactive
            
            # Create global shortcuts for navigation (Alt+Z and Alt+X)
            self.shortcuts = []
            
            # Previous feature shortcut (Alt+Z)
            prev_shortcut = QShortcut(QKeySequence("Alt+Z"), self.iface.mainWindow())
            prev_shortcut.activated.connect(self._handle_prev_feature_shortcut)
            self.shortcuts.append(prev_shortcut)
            
            # Next feature shortcut (Alt+X)
            next_shortcut = QShortcut(QKeySequence("Alt+X"), self.iface.mainWindow())
            next_shortcut.activated.connect(self._handle_next_feature_shortcut)
            self.shortcuts.append(next_shortcut)
            
            self.debug_print("Global shortcuts registered: Alt+Z (prev), Alt+X (next)")
            self.debug_print("MarkerCraft plugin initialized with periodic status checking")
        
        finally:
            # Reconnect canvas signals
            canvas.extentsChanged.connect(canvas.update)
            # Restore the map extent (aggressively, multiple times)
            self._restore_extent(current_extent)
            
            # Use a timer with a slight delay to ensure the extent is restored after all initialization
            QTimer.singleShot(100, lambda: self._restore_extent(current_extent))
            QTimer.singleShot(500, lambda: self._restore_extent(current_extent))
            # We're done initializing
            self.initializing = False
            
            self.debug_print("Map extent preserved during plugin initialization")
    
    def unload(self):
        """Clean up when plugin is unloaded."""
        # Stop the status check timer
        if hasattr(self, 'status_check_timer') and self.status_check_timer:
            self.status_check_timer.stop()
            self.status_check_timer = None
        
        # Clean up shortcuts
        if hasattr(self, 'shortcuts'):
            for shortcut in self.shortcuts:
                shortcut.deleteLater()
            self.shortcuts = []
        
        # Remove the toolbar button and menu entry
        for action in self.actions:
            self.iface.removeToolBarIcon(action)
            self.iface.removePluginMenu(getattr(self, 'menu_group', 'Craft'), action)
            
        # Remove the status button if it exists
        if hasattr(self, 'tool_status_button') and self.tool_status_button:
            # The correct way to remove a widget from toolbar
            if self.tool_status_button.parent():
                self.tool_status_button.setParent(None)
            # Make sure to delete the button to avoid memory leaks
            self.tool_status_button.deleteLater()
            self.tool_status_button = None
        
        # Reset map tool if active
        if hasattr(self, 'canvas') and hasattr(self, 'map_tool') and self.canvas and self.map_tool:
            if self.canvas.mapTool() == self.map_tool:
                self.canvas.unsetMapTool(self.map_tool)
        
    def run(self):
        """Run method that is called when the plugin is clicked"""
        # Store current extent before running
        current_extent = self.iface.mapCanvas().extent()
        
        if self.iface.mapCanvas().mapTool() == self.map_tool:
            # If our tool is already active, deactivate it
            self.deactivate_tool()
            self.actions[0].setChecked(False)
        else:
            # Activate our tool
            self.activate_tool()
            self.actions[0].setChecked(True)
            
        # Restore the extent after running
        self._restore_extent(current_extent)
            
    def activate_tool(self):
        """Activate the marker tool"""
        # Store current extent before activation
        current_extent = self.iface.mapCanvas().extent()
        
        self.iface.mapCanvas().setMapTool(self.map_tool)
        self.is_active = True
        self._tool_active = True
        self.update_tool_status_indicator(True)
        
        # Restore extent to prevent zooming
        self.iface.mapCanvas().setExtent(current_extent)
        self.iface.mapCanvas().refresh()
        
        # Initialize the feature manager with current project
        if hasattr(self, 'feature_manager'):
            self.feature_manager.init_layer()
        
        # Update UI state if needed
        if hasattr(self.ui_manager, 'update_ui_active'):
            self.ui_manager.update_ui_active()
        
        self.debug_print("Marker tool activated")

    def deactivate_tool(self):
        """Deactivate the marker tool"""
        self.iface.mapCanvas().unsetMapTool(self.map_tool)
        self.is_active = False
        self._tool_active = False
        self.update_tool_status_indicator(False)
        
        # Update UI state if needed
        if hasattr(self.ui_manager, 'update_ui_inactive'):
            self.ui_manager.update_ui_inactive()
        
        self.debug_print("Marker tool deactivated")
            
    def toggle_tool(self):
        """Toggle the tool's active state"""
        # Store current extent before toggling
        current_extent = self.iface.mapCanvas().extent()
        
        if self.is_active:
            self.deactivate_tool()
            self.actions[0].setChecked(False)
        else:
            self.activate_tool()
            self.actions[0].setChecked(True)
            
        # Restore the extent after toggling with a short delay
        QTimer.singleShot(100, lambda: self._restore_extent(current_extent))
    
    def check_tool_status(self):
        """Periodically check if our tool is still the active map tool and update status accordingly."""
        try:
            if not hasattr(self, 'map_tool') or not self.map_tool:
                return
                
            # Check if our tool is currently active
            current_tool = self.iface.mapCanvas().mapTool()
            is_our_tool_active = current_tool == self.map_tool
            
            # Only update if the state actually changed
            if hasattr(self, '_tool_active') and self._tool_active != is_our_tool_active:
                self._tool_active = is_our_tool_active
                self.is_active = is_our_tool_active
                
                # Update the status indicator
                self.update_tool_status_indicator(is_our_tool_active)
                
                # Update UI manager status if available
                if hasattr(self, 'ui_manager') and self.ui_manager:
                    try:
                        if is_our_tool_active:
                            self.ui_manager.update_ui_active()
                        else:
                            self.ui_manager.update_ui_inactive()
                        self.debug_print(f"Status check - UI manager updated, active: {is_our_tool_active}")
                    except Exception as e:
                        self.debug_print(f"Error updating UI manager in status check: {str(e)}")
                
                self.debug_print(f"Status check - tool active state changed to: {is_our_tool_active}")
                
        except Exception as e:
            # Catch any errors to prevent crashing
            self.debug_print(f"Error in check_tool_status: {str(e)}")
            
    def _restore_extent(self, extent):
        """Helper to restore a saved extent."""
        self.iface.mapCanvas().setExtent(extent)
        self.iface.mapCanvas().refresh()
        self.debug_print("Map extent restored from plugin_main")
            
    def on_project_read(self):
        """Handle project load event"""
        # Reload settings in case we're using project-specific settings
        self.settings_manager.reload_settings()
        
        # Reset the feature manager
        self.feature_manager.reset()
        
    def update_tool_status_indicator(self, active):
        """Update the tool status indicator based on active state."""
        if not self.tool_status_button:
            return
            
        if active:
            self.tool_status_button.setStyleSheet("QPushButton { color: green; font-size: 10pt; font-weight: bold; padding: 0px; max-width: 20px; }")
            self.tool_status_button.setToolTip("Marker tool is active - Click to reactivate if needed")
            self.actions[0].setChecked(True)
        else:
            self.tool_status_button.setStyleSheet("QPushButton { color: red; font-size: 10pt; font-weight: bold; padding: 0px; max-width: 20px; }")
            self.tool_status_button.setToolTip("Marker tool is inactive - Click to activate")
            self.actions[0].setChecked(False)
            
    def reactivate_marker_tool(self):
        """Manually reactivate the marker tool."""
        if self.map_tool:
            self.iface.mapCanvas().setMapTool(self.map_tool)
            self._tool_active = True
            self.is_active = True
            self.update_tool_status_indicator(True)
            
            # Flash the status indicator briefly to give feedback
            self.tool_status_button.setStyleSheet("QPushButton { color: #00FF00; font-size: 10pt; font-weight: bold; padding: 0px; max-width: 20px; }")
            
            # Use a timer to reset the color after a brief flash
            QTimer.singleShot(500, lambda: self.update_tool_status_indicator(True))
            
    def get_version(self):
        """Get the version from metadata.txt"""
        return self._get_metadata_value('general', 'version', '0.0.1')
    
    def _handle_prev_feature_shortcut(self):
        """Handle previous feature shortcut key (Alt+Z)"""
        if self.feature_manager and hasattr(self.feature_manager, 'go_to_previous_feature'):
            self.feature_manager.go_to_previous_feature()
    
    def _handle_next_feature_shortcut(self):
        """Handle next feature shortcut key (Alt+X)"""
        if self.feature_manager and hasattr(self.feature_manager, 'go_to_next_feature'):
            self.feature_manager.go_to_next_feature()
