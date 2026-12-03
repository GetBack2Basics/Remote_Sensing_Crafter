import os
from qgis.PyQt.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton, 
                                QLabel, QGroupBox, QRadioButton, QCheckBox, 
                                QListWidget, QLineEdit, QWidget, QSplitter,
                                QToolButton, QDialogButtonBox, QDoubleSpinBox,
                                QFrame, QSizePolicy, QButtonGroup)
from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.core import QgsProject, QgsMapLayer

from .flicker_filter import get_filtered_layers, filter_by_category
from .layer_widget_initializer import initialize_available_layers_list, populate_available_layers_list
from .utils import get_layer_tree_groups, get_map_themes

class LayerSettingsDialog(QDialog):
    """Dialog for managing layer selection and flicker sequence"""
    
    # Signal to emit when changes are applied
    settingsApplied = pyqtSignal()
    
    def __init__(self, plugin_instance, parent=None):
        super().__init__(parent)
        self.plugin = plugin_instance
        self.setWindowTitle("FlickerCraft Layer Settings")
        self.setMinimumSize(800, 550)
        
        # Track settings changes
        self.settings_changed = False
        
        # Create main layout
        self.layout = QVBoxLayout()
        self.setLayout(self.layout)
        
        # Create splitter for left/right panels
        self.splitter = QSplitter(Qt.Horizontal)
        self.layout.addWidget(self.splitter)
        
        # Create left and right panels
        self.left_panel = QWidget()
        self.right_panel = QWidget()
        self.left_layout = QVBoxLayout(self.left_panel)
        self.right_layout = QVBoxLayout(self.right_panel)
        
        self.splitter.addWidget(self.left_panel)
        self.splitter.addWidget(self.right_panel)
        
        # Layer types group box
        self.create_layer_types_group()
        self.left_layout.addWidget(self.layer_types_group)
        
        # Available layers
        self.create_available_layers_group()
        self.left_layout.addWidget(self.available_layers_group)
        
        # Flicker sequence group
        self.create_flicker_sequence_group()
        self.right_layout.addWidget(self.flicker_sequence_group)
        
        # Add a separator
        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setFrameShadow(QFrame.Sunken)
        self.right_layout.addWidget(separator)
        
        # Shortcut keys section (now directly on main panel)
        self.create_shortcut_keys_group()
        self.right_layout.addWidget(self.shortcut_keys_group)
        
        # ---- DIALOG BUTTONS ----
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.Apply | QDialogButtonBox.Close
        )
        
        # Get the Apply button and connect to its clicked signal
        apply_button = self.button_box.button(QDialogButtonBox.Apply)
        apply_button.clicked.connect(self.apply_settings)
        
        # Connect Close button
        self.button_box.rejected.connect(self.reject)
        self.layout.addWidget(self.button_box)
        
        # Initialize with current settings
        self.load_current_settings()
    
    def _shorten_button_text(self, text):
        """Shorten button text to at most 3 characters if necessary."""
        if len(text) > 3:
            return text[:3]
        return text
    
    def create_button(self, text, tooltip="", callback=None):
        """Create a button with proper size policy."""
        button = QPushButton(text)
        
        # Set minimum width to accommodate at least 3 characters
        button.setMinimumWidth(30)
        
        # Set size policy to allow shrinking
        button.setSizePolicy(
            QSizePolicy.Minimum,  # horizontal: minimum size based on content
            QSizePolicy.Fixed      # vertical: fixed size
        )
        
        if tooltip:
            button.setToolTip(tooltip)
            
        if callback:
            button.clicked.connect(callback)
            
        return button

    def create_layer_types_group(self):
        """Create the Layer Types group"""
        self.layer_types_group = QGroupBox("Filter by Type")
        layout = QHBoxLayout()
        
        # Create a button group for the filter buttons
        self.filter_button_group = QButtonGroup(self.layer_types_group)
        
        # Create radio buttons for layer type filtering
        self.all_layers_checkbox = QRadioButton("All")
        self.vector_checkbox = QRadioButton("Vector")
        self.raster_checkbox = QRadioButton("Raster")
        self.groups_checkbox = QRadioButton("Groups")
        self.themes_checkbox = QRadioButton("Themes")
        
        # Add to button group
        self.filter_button_group.addButton(self.all_layers_checkbox)
        self.filter_button_group.addButton(self.vector_checkbox)
        self.filter_button_group.addButton(self.raster_checkbox)
        self.filter_button_group.addButton(self.groups_checkbox)
        self.filter_button_group.addButton(self.themes_checkbox)
        
        # Connect signals - but use clicked (one-time) instead of toggled (can trigger twice)
        # and do the connection directly to filter_layers method
        self.all_layers_checkbox.clicked.connect(self.filter_layers)
        self.vector_checkbox.clicked.connect(self.filter_layers)
        self.raster_checkbox.clicked.connect(self.filter_layers)
        self.groups_checkbox.clicked.connect(self.filter_layers)
        self.themes_checkbox.clicked.connect(self.filter_layers)
        
        # Add to layout
        layout.addWidget(self.all_layers_checkbox)
        layout.addWidget(self.vector_checkbox)
        layout.addWidget(self.raster_checkbox)
        layout.addWidget(self.groups_checkbox)
        layout.addWidget(self.themes_checkbox)
        layout.addStretch()
        
        self.layer_types_group.setLayout(layout)
    
    def create_available_layers_group(self):
        """Create the Available Layers group"""
        self.available_layers_group = QGroupBox("Available Layers")
        layout = QVBoxLayout()
        
        # Filter input
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Filter:"))
        self.layer_filter_edit = QLineEdit()
        self.layer_filter_edit.setPlaceholderText("Type to filter layers...")
        self.layer_filter_edit.textChanged.connect(self.filter_layers)
        filter_layout.addWidget(self.layer_filter_edit)
        
        # Refresh button - Update with new button creation method
        self.refresh_button = self.create_button(
            "Refresh List", 
            "Refresh the list of available layers", 
            self.refresh_layers
        )
        filter_layout.addWidget(self.refresh_button)
        
        layout.addLayout(filter_layout)
        
        # Status label
        self.filter_status_label = QLabel("Filter: All layers")
        layout.addWidget(self.filter_status_label)
        
        # Available layers list
        self.available_layers_list = QListWidget()
        self.available_layers_list.setAlternatingRowColors(True)
        self.available_layers_list.setSelectionMode(QListWidget.ExtendedSelection)
        layout.addWidget(self.available_layers_list)
        
        self.available_layers_group.setLayout(layout)

    def create_flicker_sequence_group(self):
        """Create the Flicker Sequence group"""
        self.flicker_sequence_group = QGroupBox("Flicker Sequence")
        layout = QVBoxLayout()
        
        # Add button to add selected layers (moved from available_layers_group)
        # Update with new button creation method
        self.add_button = self.create_button(
            "Add Selected >>", 
            "Add selected layers to the flicker sequence", 
            self.add_selected_layers
        )
        layout.addWidget(self.add_button)
        
        # Flicker sequence list
        self.layer_list = QListWidget()
        self.layer_list.setAlternatingRowColors(True)
        self.layer_list.setDragDropMode(QListWidget.InternalMove)
        layout.addWidget(self.layer_list)
        
        # Add flicker interval spinner
        interval_layout = QHBoxLayout()
        interval_label = QLabel("Flicker Interval (seconds):")
        self.interval_spinner = QDoubleSpinBox()
        self.interval_spinner.setRange(0.1, 10.0)
        self.interval_spinner.setSingleStep(0.1)
        self.interval_spinner.setValue(self.plugin.toggle_interval)
        self.interval_spinner.setToolTip("Control the speed of the flickering effect in seconds")
        interval_layout.addWidget(interval_label)
        interval_layout.addWidget(self.interval_spinner)
        layout.addLayout(interval_layout)
        
        # Control buttons
        btn_layout = QHBoxLayout()
        
        self.up_button = QToolButton()
        self.up_button.setText("↑")
        self.up_button.clicked.connect(self.move_layer_up)
        btn_layout.addWidget(self.up_button)
        
        self.down_button = QToolButton()
        self.down_button.setText("↓")
        self.down_button.clicked.connect(self.move_layer_down)
        btn_layout.addWidget(self.down_button)
        
        # Update with new button creation method
        self.remove_button = self.create_button(
            "Remove Selected", 
            "Remove selected layers from the flicker sequence", 
            self.remove_selected_layers
        )
        btn_layout.addWidget(self.remove_button)
        
        # Update with new button creation method
        self.clear_button = self.create_button(
            "Clear All", 
            "Remove all layers from the flicker sequence", 
            self.clear_layers
        )
        btn_layout.addWidget(self.clear_button)
        
        layout.addLayout(btn_layout)
        
        self.flicker_sequence_group.setLayout(layout)
        
    def create_shortcut_keys_group(self):
        """Create the Shortcut Keys group"""
        self.shortcut_keys_group = QGroupBox("Shortcut Keys (Alt+1 to Alt+9)")
        layout = QVBoxLayout()
        
        # Info label
        info_label = QLabel("These layers can be quickly toggled with Alt+1 through Alt+9.")
        info_label.setStyleSheet("font-style: italic;")
        layout.addWidget(info_label)
        
        # Additional hint about the first 9 items
        note_label = QLabel("Note: Only the first 9 items in this list will be assigned shortcuts Alt+1 through Alt+9 in order.")
        note_label.setStyleSheet("font-style: italic; color: #CC0000;")
        layout.addWidget(note_label)
        
        # Shortcut sequence list 
        self.shortcut_list = QListWidget()
        self.shortcut_list.setAlternatingRowColors(True)
        self.shortcut_list.setDragDropMode(QListWidget.InternalMove)
        self.shortcut_list.setMaximumHeight(120) # Limit height
        layout.addWidget(self.shortcut_list)
        
        # Control buttons
        btn_layout = QHBoxLayout()
        
        # Add from available layers - Update with new button creation method
        self.add_shortcut_button = self.create_button(
            "Add Selected Layer to Shortcuts", 
            "Add selected layer to shortcut list", 
            self.add_to_shortcut_list
        )
        btn_layout.addWidget(self.add_shortcut_button)
        
        # Update with new button creation method
        self.remove_shortcut_button = self.create_button(
            "Remove Selected", 
            "Remove selected layer from shortcut list", 
            self.remove_from_shortcut_list
        )
        btn_layout.addWidget(self.remove_shortcut_button)
        
        layout.addLayout(btn_layout)
        
        # Add Up/Down/Clear buttons - similar to Flicker Sequence
        reorder_layout = QHBoxLayout()
        
        self.shortcut_up_button = QToolButton()
        self.shortcut_up_button.setText("↑")
        self.shortcut_up_button.setToolTip("Move selected shortcut up (affects Alt+number assignment)")
        self.shortcut_up_button.clicked.connect(self.move_shortcut_up)
        reorder_layout.addWidget(self.shortcut_up_button)
        
        self.shortcut_down_button = QToolButton()
        self.shortcut_down_button.setText("↓")
        self.shortcut_down_button.setToolTip("Move selected shortcut down (affects Alt+number assignment)")
        self.shortcut_down_button.clicked.connect(self.move_shortcut_down)
        reorder_layout.addWidget(self.shortcut_down_button)
        
        # Add spacer to separate move buttons from clear button
        reorder_layout.addStretch()
        
        # Update with new button creation method
        self.clear_shortcuts_button = self.create_button(
            "Clear All Shortcuts", 
            "Remove all keyboard shortcuts", 
            self.clear_shortcut_list
        )
        reorder_layout.addWidget(self.clear_shortcuts_button)
        
        layout.addLayout(reorder_layout)
        
        # Set layout
        self.shortcut_keys_group.setLayout(layout)

    def move_shortcut_up(self):
        """Move selected shortcut up in the list (affects Alt+number assignment)"""
        current_row = self.shortcut_list.currentRow()
        if current_row > 0:
            item = self.shortcut_list.takeItem(current_row)
            self.shortcut_list.insertItem(current_row - 1, item)
            self.shortcut_list.setCurrentItem(item)
            self.settings_changed = True
    
    def move_shortcut_down(self):
        """Move selected shortcut down in the list (affects Alt+number assignment)"""
        current_row = self.shortcut_list.currentRow()
        if current_row < self.shortcut_list.count() - 1 and current_row >= 0:
            item = self.shortcut_list.takeItem(current_row)
            self.shortcut_list.insertItem(current_row + 1, item)
            self.shortcut_list.setCurrentItem(item)
            self.settings_changed = True
    
    def load_current_settings(self):
        """Load current settings from the plugin"""
        # Set layer type filter with safe defaults
        all_checked = True  # Default to All if nothing is set
        
        if hasattr(self.plugin, 'all_layers_checkbox') and self.plugin.all_layers_checkbox:
            try:
                if self.plugin.all_layers_checkbox.isChecked():
                    all_checked = True
                    self.all_layers_checkbox.setChecked(True)
            except (RuntimeError, AttributeError):
                pass
                
        if hasattr(self.plugin, 'vector_checkbox') and self.plugin.vector_checkbox:
            try:
                if self.plugin.vector_checkbox.isChecked():
                    all_checked = False
                    self.vector_checkbox.setChecked(True)
            except (RuntimeError, AttributeError):
                pass
                
        if hasattr(self.plugin, 'raster_checkbox') and self.plugin.raster_checkbox:
            try:
                if self.plugin.raster_checkbox.isChecked():
                    all_checked = False
                    self.raster_checkbox.setChecked(True)
            except (RuntimeError, AttributeError):
                pass
                
        if hasattr(self.plugin, 'groups_checkbox') and self.plugin.groups_checkbox:
            try:
                if self.plugin.groups_checkbox.isChecked():
                    all_checked = False
                    self.groups_checkbox.setChecked(True)
            except (RuntimeError, AttributeError):
                pass
                
        if hasattr(self.plugin, 'themes_checkbox') and self.plugin.themes_checkbox:
            try:
                if self.plugin.themes_checkbox.isChecked():
                    all_checked = False
                    self.themes_checkbox.setChecked(True)
            except (RuntimeError, AttributeError):
                pass
        
        # If nothing is checked, default to "All"
        if all_checked:
            self.all_layers_checkbox.setChecked(True)
        
        # Set interval spinner value
        if hasattr(self, 'interval_spinner') and self.plugin.toggle_interval:
            self.interval_spinner.setValue(self.plugin.toggle_interval)
        
        # Populate available layers
        self.refresh_layers()
        
        # Populate flicker sequence
        self.layer_list.clear()
        if hasattr(self.plugin, 'selected_layers') and self.plugin.selected_layers:
            from qgis.PyQt.QtWidgets import QListWidgetItem
            from qgis.PyQt.QtCore import Qt
            for layer in self.plugin.selected_layers:
                item = QListWidgetItem(layer.name())
                item.setData(Qt.UserRole, layer.id())
                self.layer_list.addItem(item)
        
        # Also populate shortcut items list
        self.shortcut_list.clear()
        if hasattr(self.plugin, 'shortcut_items') and self.plugin.shortcut_items:
            from qgis.PyQt.QtWidgets import QListWidgetItem
            from qgis.PyQt.QtCore import Qt
            for item in self.plugin.shortcut_items:
                # Check if it's a layer, group or theme
                if isinstance(item, QgsMapLayer):
                    # It's a layer
                    list_item = QListWidgetItem(f"{item.name()}")
                    list_item.setData(Qt.UserRole, item.id())
                    list_item.setData(Qt.UserRole + 1, "layer")
                    self.shortcut_list.addItem(list_item)
                elif hasattr(item, 'name'):
                    # It's likely a group
                    list_item = QListWidgetItem(f"[GROUP] {item.name()}")
                    list_item.setData(Qt.UserRole, item.name())
                    list_item.setData(Qt.UserRole + 1, "group")
                    self.shortcut_list.addItem(list_item)
                elif isinstance(item, str):  # For theme names
                    # It's a theme
                    list_item = QListWidgetItem(f"[THEME] {item}")
                    list_item.setData(Qt.UserRole, item)
                    list_item.setData(Qt.UserRole + 1, "theme")
                    self.shortcut_list.addItem(list_item)
    
    def filter_layers(self):
        """Filter the available layers based on type and text criteria"""
        # Get filtered layers, groups, and themes
        filtered_result = get_filtered_layers(self)
        
        # Handle returned tuple
        if len(filtered_result) == 3:
            filtered_layers, filtered_groups, filtered_themes = filtered_result
        elif len(filtered_result) == 2:
            filtered_layers, filtered_groups = filtered_result
            filtered_themes = []
        else:
            # For backward compatibility with older implementations
            filtered_layers = filtered_result
            filtered_groups = []
            filtered_themes = []
        
        # Clear and update the list
        self.available_layers_list.clear()
        
        # Add themes first
        for theme in filtered_themes:
            from qgis.PyQt.QtWidgets import QListWidgetItem
            from qgis.PyQt.QtCore import Qt
            item = QListWidgetItem(f"[THEME] {theme}")
            item.setData(Qt.UserRole, theme)  # Store theme name as ID
            item.setData(Qt.UserRole + 1, "theme")   # Store item type
            self.available_layers_list.addItem(item)
        
        # Add groups next
        for group in filtered_groups:
            from qgis.PyQt.QtWidgets import QListWidgetItem
            from qgis.PyQt.QtCore import Qt
            item = QListWidgetItem(f"[GROUP] {group.name()}")
            item.setData(Qt.UserRole, group.name())  # Store group name as ID
            item.setData(Qt.UserRole + 1, "group")   # Store item type
            self.available_layers_list.addItem(item)
        
        # Add layers
        for layer in filtered_layers:
            from qgis.PyQt.QtWidgets import QListWidgetItem
            from qgis.PyQt.QtCore import Qt
            item = QListWidgetItem(layer.name())
            item.setData(Qt.UserRole, layer.id())
            item.setData(Qt.UserRole + 1, "layer")  # Store item type
            self.available_layers_list.addItem(item)
    
    def refresh_layers(self):
        """Refresh the available layers list"""
        self.filter_layers()
    
    def add_selected_layers(self):
        """Add selected layers from available list to flicker sequence"""
        from qgis.PyQt.QtWidgets import QListWidgetItem
        from qgis.PyQt.QtCore import Qt
        
        project = QgsProject.instance()
        
        # Get selected items
        for item in self.available_layers_list.selectedItems():
            item_name = item.text()
            item_id = item.data(Qt.UserRole)
            item_type = item.data(Qt.UserRole + 1)  # "layer", "group", or "theme"
            
            # Check if this item is already in the sequence
            existing = False
            for i in range(self.layer_list.count()):
                if self.layer_list.item(i).data(Qt.UserRole) == item_id:
                    existing = True
                    break
            
            if not existing:
                new_item = QListWidgetItem(item_name)
                new_item.setData(Qt.UserRole, item_id)
                new_item.setData(Qt.UserRole + 1, item_type)
                self.layer_list.addItem(new_item)
    
    def move_layer_up(self):
        """Move selected layer up in the sequence"""
        current_row = self.layer_list.currentRow()
        if current_row > 0:
            item = self.layer_list.takeItem(current_row)
            self.layer_list.insertItem(current_row - 1, item)
            self.layer_list.setCurrentItem(item)
    
    def move_layer_down(self):
        """Move selected layer down in the sequence"""
        current_row = self.layer_list.currentRow()
        if current_row < self.layer_list.count() - 1 and current_row >= 0:
            item = self.layer_list.takeItem(current_row)
            self.layer_list.insertItem(current_row + 1, item)
            self.layer_list.setCurrentItem(item)
    
    def remove_selected_layers(self):
        """Remove selected layers from flicker sequence"""
        for item in self.layer_list.selectedItems():
            row = self.layer_list.row(item)
            self.layer_list.takeItem(row)
    
    def clear_layers(self):
        """Clear all layers from flicker sequence"""
        self.layer_list.clear()
    
    def add_to_shortcut_list(self):
        """Add selected items from available layers to shortcut list"""
        from qgis.PyQt.QtWidgets import QListWidgetItem
        from qgis.PyQt.QtCore import Qt
        
        project = QgsProject.instance()
        
        # Get selected items
        for item in self.available_layers_list.selectedItems():
            item_name = item.text()
            item_id = item.data(Qt.UserRole)
            item_type = item.data(Qt.UserRole + 1)  # "layer", "group", or "theme"
            
            # Check if already in the list
            existing = False
            for i in range(self.shortcut_list.count()):
                existing_item = self.shortcut_list.item(i)
                if existing_item.data(Qt.UserRole) == item_id and existing_item.data(Qt.UserRole + 1) == item_type:
                    existing = True
                    break
            
            if not existing:
                new_item = QListWidgetItem(item_name)
                new_item.setData(Qt.UserRole, item_id)
                new_item.setData(Qt.UserRole + 1, item_type)
                self.shortcut_list.addItem(new_item)
    
    def remove_from_shortcut_list(self):
        """Remove selected items from shortcut list"""
        for item in self.shortcut_list.selectedItems():
            row = self.shortcut_list.row(item)
            self.shortcut_list.takeItem(row)
            
    def clear_shortcut_list(self):
        """Clear all items from shortcut list"""
        self.shortcut_list.clear()
    
    def apply_settings(self):
        """Apply the settings from dialog to plugin"""
        # Transfer the flicker sequence to the plugin
        from qgis.PyQt.QtCore import Qt
        
        # Update selected layers in plugin for main sequence
        project = QgsProject.instance()
        selected_layers = []
        selected_items = []  # Store layers, groups, and themes
        
        for i in range(self.layer_list.count()):
            item = self.layer_list.item(i)
            item_id = item.data(Qt.UserRole)
            item_type = item.data(Qt.UserRole + 1) if item.data(Qt.UserRole + 1) else "layer"  # Default to layer for compatibility
            
            if item_type == "layer":
                layer = project.mapLayer(item_id)
                if layer:
                    selected_layers.append(layer)
                    selected_items.append(layer)
            elif item_type == "group":
                # Find the group by name
                for group in get_layer_tree_groups():
                    if group.name() == item_id:
                        selected_items.append(group)
                        break
            elif item_type == "theme":
                # Add the theme name directly to selected_items
                if item_id in get_map_themes():
                    selected_items.append(item_id)
        
        # Update shortcut items - now with Alt+1-9 only, limited to 9 items
        shortcut_items = []
        
        for i in range(min(9, self.shortcut_list.count())):
            item = self.shortcut_list.item(i)
            item_id = item.data(Qt.UserRole)
            item_type = item.data(Qt.UserRole + 1) if item.data(Qt.UserRole + 1) else "layer"
            
            if item_type == "layer":
                layer = project.mapLayer(item_id)
                if layer and layer not in shortcut_items:
                    shortcut_items.append(layer)
            elif item_type == "group":
                # Find the group by name
                for group in get_layer_tree_groups():
                    if group.name() == item_id:
                        shortcut_items.append(group)
                        break
            elif item_type == "theme":
                # Add theme name to shortcut items if it exists in the project
                if item_id in get_map_themes() and item_id not in shortcut_items:
                    shortcut_items.append(item_id)
        
        # Update both lists in the plugin
        self.plugin.selected_layers = selected_layers
        self.plugin.selected_items = selected_items
        self.plugin.shortcut_items = shortcut_items
        
        # Update the layer list in plugin UI if it exists
        if hasattr(self.plugin, 'layer_list') and self.plugin.layer_list:
            self.plugin.layer_list.clear()
            for i in range(self.layer_list.count()):
                item = self.layer_list.item(i)
                from qgis.PyQt.QtWidgets import QListWidgetItem
                new_item = QListWidgetItem(item.text())
                new_item.setData(Qt.UserRole, item.data(Qt.UserRole))
                new_item.setData(Qt.UserRole + 1, item.data(Qt.UserRole + 1))
                self.plugin.layer_list.addItem(new_item)
        
        # Update interval setting
        if hasattr(self, 'interval_spinner'):
            new_interval = self.interval_spinner.value()
            self.plugin.toggle_interval = new_interval
            if hasattr(self.plugin, 'interval_spinner') and self.plugin.interval_spinner:
                self.plugin.interval_spinner.setValue(new_interval)
        
        # Mark settings as changed
        self.settings_changed = True
        
        # Signal that settings were applied
        self.settingsApplied.emit()
        
        # Close the dialog
        self.accept()
        
        # Update the button text BEFORE starting flickering
        if hasattr(self.plugin, 'flicker_button') and self.plugin.flicker_button:
            self.plugin.flicker_button.setText("Stop Flickering")
            
        # Start flickering with the new settings if we have items
        if hasattr(self.plugin, 'selected_items') and self.plugin.selected_items:
            self.plugin.start_flickering()
