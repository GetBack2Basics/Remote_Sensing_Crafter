from qgis.PyQt.QtWidgets import (QAction, QMenu, QVBoxLayout, QWidget, QDockWidget, QLabel, QLineEdit, 
                                QHBoxLayout, QDoubleSpinBox, QPushButton, QGroupBox, QRadioButton,
                                QListWidget, QListWidgetItem, QAbstractItemView, QSizePolicy)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QIcon
import os

class MenuManager:
    """Class for managing plugin menu actions"""
    
    def __init__(self, iface, plugin_instance, menu_group="Plugins"):
        """Initialize the menu manager
        
        Args:
            iface: QGIS interface
            plugin_instance: Instance of the plugin
            menu_group: Menu group to place plugin in
        """
        self.iface = iface
        self.plugin = plugin_instance
        self.menu_group = menu_group
        self.actions = []
        self.menu = None
        self.debug_actions = []  # Store debug actions separately
        self.debug_buttons = []  # Store debug buttons
        self.submenu = None      # Store reference to submenu
        
    def add_action(self, name, callback, tooltip="", icon_path=None, is_checkable=False, parent=None, add_to_main_menu=False):
        """Add an action to the plugin menu
        
        Args:
            name: Name to display in the menu
            callback: Function to call when the action is triggered
            tooltip: Text to show when hovering over the menu item
            icon_path: Path to the icon
            is_checkable: Whether the menu item can be checked
            parent: Parent widget for the action
            add_to_main_menu: Whether to add to main menu or submenu
            
        Returns:
            The created action
        """
        # Create the action
        action = QAction(name, parent or self.iface.mainWindow())
        
        # Set icon if provided
        if icon_path and os.path.exists(icon_path):
            action.setIcon(QIcon(icon_path))
            
        # Set whether the action is checkable
        action.setCheckable(is_checkable)
        
        # Set tooltip
        if tooltip:
            action.setToolTip(tooltip)
            
        # Connect the action to the callback
        action.triggered.connect(callback)
        
        # Add the action to the appropriate menu
        if parent is None:
            if add_to_main_menu:
                self.iface.addPluginToMenu(self.menu_group, action)
            elif self.submenu:
                self.submenu.addAction(action)
            else:
                # Fallback to main menu if submenu doesn't exist
                self.iface.addPluginToMenu(self.menu_group, action)
        
        # Store the action for later cleanup
        self.actions.append(action)
        
        return action
        
    def create_menu(self):
        """Create the plugin menu with all actions"""
        # Get the icon path
        plugin_dir = os.path.dirname(os.path.dirname(__file__))
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'icon.png')
        
        # Add only the main action to main menu - removed About button
        self.add_action(
            name="FlickerCraft", 
            callback=self.plugin.run,
            tooltip="Start the flicker tool",
            icon_path=icon_path,
            add_to_main_menu=True
        )
    
    def update_debug_visibility(self, show_debug):
        """Update the visibility of debug actions - now a no-op since no debug actions"""
        pass
    
    def toggle_debug_buttons(self, show_debug):
        """Toggle visibility of debug buttons in the UI - now a no-op"""
        pass
        
    def show_about(self):
        """Show information about the plugin"""
        self.plugin.show_about_dialog()
    
    def create_toolbar_actions(self, toolbar):
        """Add actions to a toolbar
        
        Args:
            toolbar: Toolbar to add actions to
        """
        # Add main action to toolbar
        plugin_dir = os.path.dirname(os.path.abspath(__file__))
        icon_path = os.path.join(plugin_dir, 'icon.png')
        
        flicker_action = QAction("FlickerCraft", self.iface.mainWindow())
        if os.path.exists(icon_path):
            flicker_action.setIcon(QIcon(icon_path))
        flicker_action.triggered.connect(self.plugin.run)
        flicker_action.setToolTip("Start the flicker tool")
        toolbar.addAction(flicker_action)
        self.actions.append(flicker_action)
    
    
    def create_button(self, text, tooltip="", callback=None):
        """Create a button with proper sizing and tooltip
        
        Args:
            text: Text to display on button
            tooltip: Tooltip text
            callback: Function to call when clicked
            
        Returns:
            QPushButton: The created button
        """
        # Create button with text
        button = QPushButton(text)
        
        # Set minimum width to accommodate at least 3 characters
        button.setMinimumWidth(30)  # Approximate width for 3 characters
        
        # Make button auto-adjust its width based on content
        button.setSizePolicy(
            QSizePolicy.Minimum,  # horizontal: minimum size based on content
            QSizePolicy.Fixed     # vertical: fixed size
        )
        
        # Set tooltip if available
        if tooltip:
            button.setToolTip(tooltip)
            
        # Connect callback if provided
        if callback:
            button.clicked.connect(callback)
            
        return button
    
    def create_dock_widget(self):
        """Creates the dock widget with flickering controls.
        
        This sets up all the UI elements and connects signals to the plugin's methods.
        The UI elements are stored as attributes on the plugin instance.
        
        Returns:
            The created dock widget
        """
        # Create dock widget
        dock_widget = QDockWidget(f"FlickerCraft v{self.plugin.version}", self.iface.mainWindow())
        dock_widget.setObjectName("FlickerCraftLayer")
        control_widget = QWidget()
        layout = QVBoxLayout(control_widget)

        # Create the detailed settings container
        detailed_settings_container = QWidget()
        detailed_layout = QVBoxLayout(detailed_settings_container)
        
        # Now start with layer type selection
        layer_type_group = QGroupBox("Layer Types")
        layer_type_layout = QHBoxLayout()
        
        # Make sure only one can be selected at a time by creating a button group
        from qgis.PyQt.QtWidgets import QButtonGroup
        type_button_group = QButtonGroup(layer_type_group)
        
        self.plugin.raster_checkbox = QRadioButton("Raster Only")
        self.plugin.vector_checkbox = QRadioButton("Vector Only")
        self.plugin.groups_checkbox = QRadioButton("Groups Only")
        self.plugin.themes_checkbox = QRadioButton("Themes Only")
        self.plugin.all_layers_checkbox = QRadioButton("All Items")
        self.plugin.all_layers_checkbox.setChecked(True)
        
        # Add buttons to group
        type_button_group.addButton(self.plugin.raster_checkbox)
        type_button_group.addButton(self.plugin.vector_checkbox)
        type_button_group.addButton(self.plugin.groups_checkbox)
        type_button_group.addButton(self.plugin.themes_checkbox)
        type_button_group.addButton(self.plugin.all_layers_checkbox)
        
        layer_type_layout.addWidget(self.plugin.raster_checkbox)
        layer_type_layout.addWidget(self.plugin.vector_checkbox)
        layer_type_layout.addWidget(self.plugin.groups_checkbox)
        layer_type_layout.addWidget(self.plugin.themes_checkbox)
        layer_type_layout.addWidget(self.plugin.all_layers_checkbox)
        
        layer_type_group.setLayout(layer_type_layout)
        detailed_layout.addWidget(layer_type_group)
        
        # Connect layer type checkboxes
        self.plugin.raster_checkbox.toggled.connect(self.plugin.list_layers_and_select)
        self.plugin.vector_checkbox.toggled.connect(self.plugin.list_layers_and_select)
        self.plugin.groups_checkbox.toggled.connect(self.plugin.list_layers_and_select)
        self.plugin.themes_checkbox.toggled.connect(self.plugin.list_layers_and_select)
        self.plugin.all_layers_checkbox.toggled.connect(self.plugin.list_layers_and_select)

        # Add a filter status label that will show how many layers match the filter
        self.plugin.filter_status_label = QLabel("Filter: All items")
        self.plugin.filter_status_label.setStyleSheet("font-style: italic; color: #666666;")
        detailed_layout.addWidget(self.plugin.filter_status_label)

        # Layer filter text field
        self.plugin.layer_filter_edit = QLineEdit()
        self.plugin.layer_filter_edit.setPlaceholderText("Enter part of the layer name to filter by:")
        self.plugin.layer_filter_edit.textChanged.connect(self.plugin.list_layers_and_select)
        self.plugin.layer_filter_edit.setToolTip(self.plugin.metadata.get_tooltip('layer_filter'))
        detailed_layout.addWidget(self.plugin.layer_filter_edit)

        # Available layers list for multiple layer selection
        self.plugin.available_layers_list = QListWidget()
        self.plugin.available_layers_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.plugin.available_layers_list.setMinimumHeight(200)
        self.plugin.available_layers_list.setSizePolicy(
            QSizePolicy.Expanding, 
            QSizePolicy.Expanding
        )
        
        # Add test item to verify widget is working
        test_item = QListWidgetItem("TEST ITEM - If you can see this, the list is working")
        self.plugin.available_layers_list.addItem(test_item)
        
        # Add label with explicit styling
        label = QLabel("Available Layers:")
        label.setStyleSheet("font-weight: bold; color: #003366;")
        detailed_layout.addWidget(label)
        detailed_layout.addWidget(self.plugin.available_layers_list)

        # Add double-click functionality to quickly add layers
        self.plugin.available_layers_list.itemDoubleClicked.connect(
            lambda item: self.plugin.add_selected_layers()
        )
        
        # Buttons to add/remove layers
        add_remove_layout = QHBoxLayout()
        
        add_button = QPushButton("Add to Flicker Sequence →")
        add_button.clicked.connect(self.plugin.add_selected_layers)
        add_button.setToolTip(self.plugin.metadata.get_tooltip('add_layers'))
        add_remove_layout.addWidget(add_button)
        
        remove_button = QPushButton("← Remove from Flicker")
        remove_button.clicked.connect(self.plugin.remove_selected_layers)
        remove_button.setToolTip(self.plugin.metadata.get_tooltip('remove_layers'))
        add_remove_layout.addWidget(remove_button)
        
        detailed_layout.addLayout(add_remove_layout)
        
        # Selected layers in order list
        detailed_layout.addWidget(QLabel("Flicker Sequence (in order):"))
        self.plugin.layer_list = QListWidget()
        detailed_layout.addWidget(self.plugin.layer_list)
        
        # Buttons to change the order
        order_layout = QHBoxLayout()
        
        move_up_button = QPushButton("Move Up")
        move_up_button.clicked.connect(self.plugin.move_layer_up)
        move_up_button.setToolTip(self.plugin.metadata.get_tooltip('move_up'))
        order_layout.addWidget(move_up_button)
        
        move_down_button = QPushButton("Move Down")
        move_down_button.clicked.connect(self.plugin.move_layer_down)
        move_down_button.setToolTip(self.plugin.metadata.get_tooltip('move_down'))
        order_layout.addWidget(move_down_button)
        
        detailed_layout.addLayout(order_layout)

        # Refresh button
        refresh_button = QPushButton("Refresh Layer List")
        refresh_button.clicked.connect(self.plugin.list_layers_and_select)
        refresh_button.setToolTip(self.plugin.metadata.get_tooltip('refresh_layers'))
        detailed_layout.addWidget(refresh_button)

        # Interval spinner
        interval_layout = QHBoxLayout()
        interval_label = QLabel("Flicker Interval (seconds):")
        self.plugin.interval_spinner = QDoubleSpinBox()
        self.plugin.interval_spinner.setRange(0.1, 10.0)
        self.plugin.interval_spinner.setSingleStep(0.1)
        self.plugin.interval_spinner.setValue(self.plugin.toggle_interval)
        self.plugin.interval_spinner.valueChanged.connect(self.plugin.update_interval)
        self.plugin.interval_spinner.setToolTip(self.plugin.metadata.get_tooltip('interval'))
        interval_layout.addWidget(interval_label)
        interval_layout.addWidget(self.plugin.interval_spinner)
        detailed_layout.addLayout(interval_layout)
        
        # Store reference to detailed settings container but don't add to layout
        self.plugin.detailed_settings_container = detailed_settings_container
            
        # Add a label showing currently loaded settings
        if hasattr(self.plugin, 'selected_layers'):
            layer_count = len(self.plugin.selected_layers) if self.plugin.selected_layers else 0
            settings_info = QLabel(f"Current config: {layer_count} layers, {self.plugin.toggle_interval}s interval")
            settings_info.setStyleSheet("font-style: italic; color: #666666;")
            layout.addWidget(settings_info)
        else:
            settings_info = QLabel("No layers configured. Use Settings to add layers.")
            settings_info.setStyleSheet("font-style: italic; color: #666666;")
            layout.addWidget(settings_info)

        # Create simplified button layout with just the requested buttons
        buttons_layout = QHBoxLayout()
        
        # Start/Stop button - Use the new create_button method
        self.plugin.flicker_button = self.create_button(
            "Start Flickering",
            self.plugin.metadata.get_tooltip('flicker_button'),
            self.plugin.toggle_flickering
        )
        buttons_layout.addWidget(self.plugin.flicker_button)
        
        # Settings button - Use the new create_button method
        self.plugin.settings_button = self.create_button(
            "Settings",
            "Configure layer selection and flicker settings",
            self.plugin.show_settings_dialog
        )
        buttons_layout.addWidget(self.plugin.settings_button)

        # Save button - Use the new create_button method
        self.plugin.save_button = self.create_button(
            "Save",
            self.plugin.metadata.get_tooltip('save_button'),
            self.plugin.io_handler.save_to_json
        )
        buttons_layout.addWidget(self.plugin.save_button)
        
        # Load button - Use the new create_button method
        self.plugin.load_button = self.create_button(
            "Load",
            self.plugin.metadata.get_tooltip('load_button'),
            self.plugin.io_handler.load_from_json
        )
        buttons_layout.addWidget(self.plugin.load_button)
        
        layout.addLayout(buttons_layout)

        # Set the layout to the control widget
        control_widget.setLayout(layout)
        dock_widget.setWidget(control_widget)
        
        # Add to the QGIS interface
        self.iface.addDockWidget(Qt.RightDockWidgetArea, dock_widget)
        dock_widget.show()
        
        # Connect the close event handler
        dock_widget.closeEvent = lambda event: self.plugin.handle_dock_close(event)
        
        # Ensure the layer list is populated when the dock is created
        # Use a shorter delay to make it more responsive
        from qgis.PyQt.QtCore import QTimer
        QTimer.singleShot(100, self._delayed_init)
        
        return dock_widget

    def _delayed_init(self):
        """Called after a short delay to ensure UI is ready before populating layers"""
        try:
            # First check if the UI is visible and ready
            if self.plugin.dock_widget and self.plugin.available_layers_list:
                # Force refresh
                self.plugin.list_layers_and_select()
        except Exception as e:
            # Show any errors
            from qgis.PyQt.QtWidgets import QMessageBox
            QMessageBox.critical(
                self.iface.mainWindow(),
                "Initialization Error",
                f"Error during initialization: {str(e)}"
            )
        
    def unload(self):
        """Clean up the menu when the plugin is unloaded"""
        # Remove all actions from the menu
        for action in list(self.actions):  # Create a copy of the list to safely iterate
            try:
                # Check if the action is still valid before removing
                if action and action.isEnabled() is not None:  # Will raise exception if object deleted
                    self.iface.removePluginMenu(self.menu_group, action)
                    action.deleteLater()
            except (RuntimeError, ReferenceError, Exception):
                # Action was already deleted, just continue
                pass
        
        # Clear the actions list
        self.actions = []
        self.debug_actions = []
        self.submenu = None
