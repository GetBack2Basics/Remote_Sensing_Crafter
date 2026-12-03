import os
import json
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, 
                             QLabel, QLineEdit, QPushButton, QTabWidget, 
                             QWidget, QTableWidget, QTableWidgetItem, QHeaderView,
                             QComboBox, QDialogButtonBox, QFileDialog, QMessageBox,
                             QCheckBox, QSpinBox, QDoubleSpinBox, QGroupBox,
                             QListWidget, QListWidgetItem, QInputDialog, QColorDialog)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from qgis.utils import iface
from qgis.core import QgsProject, QgsMapLayerType, QgsMapLayer
from configparser import ConfigParser
from .settings_manager import SettingsManager # Add this import

class SettingsDialog(QDialog):
    def __init__(self, settings_manager, parent=None): # Modified signature
        super(SettingsDialog, self).__init__(parent)
        self.setWindowTitle("MarkerCraft Settings")
        self.resize(700, 600)
        
        self.settings_manager = settings_manager # Store the passed-in settings_manager
        self.settings_file = self.settings_manager.get_settings_file_path() # Get path from settings_manager
        
        # Initialize settings as empty dict first as safety fallback
        self.settings = {}
        
        # print(f"Settings file path: {self.settings_file}") # Keep for debugging if needed
        # print(f"Settings file exists: {os.path.exists(self.settings_file)}") # Keep for debugging
        
        # Get the plugin directory from settings_manager if possible, or fallback
        if hasattr(self.settings_manager, 'plugin_dir'):
            self.plugin_dir = self.settings_manager.plugin_dir
        else:
            self.plugin_dir = os.path.dirname(os.path.abspath(__file__))
            
        # Load tooltips from metadata.txt
        self.tooltips = self._load_tooltips()
        if self.tooltips is None:
            self.tooltips = {}  # Ensure tooltips is never None
        print(f"Final tooltips assignment: {type(self.tooltips)}, {len(self.tooltips)} entries")
        
        # Available actions for key bindings - UPDATED to include mark_text and remove specific mark actions
        self.available_actions = [
            "mark_text",  # Generic action to just update a column with text
            "mark_text_next",  # Mark a feature and automatically move to next feature
            "prev_feature", 
            "next_feature", 
            "zoom_default",            "capture_mgrs", 
            "open_google_earth",
            "open_web_url",  # New action to open a URL from web_urls list
            "add_note"
        ]
        
        # Load settings first, before initializing any UI components
        try:
            self.settings = self.load_settings()
            print(f"Successfully loaded settings: {self.settings}")
        except Exception as e:
            print(f"Error in load_settings(): {e}")
            # Fallback to the empty dict we initialized earlier
            print(f"Using fallback settings: {self.settings}")
        
        # Ensure settings is never None or missing
        if not hasattr(self, 'settings') or self.settings is None:
            print("ERROR: self.settings is None or missing, using emergency fallback")
            self.settings = {
                "layer_settings": {},
                "tool_settings": {},
                "key_bindings": {},
                "filter_list": [],
                "polygon_highlight_style": {},                "ui_settings": {}
            }
        
        print(f"Final settings state: {type(self.settings)}, keys: {list(self.settings.keys()) if isinstance(self.settings, dict) else 'NOT A DICT'}")
        print(f"Key bindings: {self.settings.get('key_bindings', {})}")
        print(f"Web URLs: {self.settings.get('tool_settings', {}).get('web_urls', {})}")
          # Create UI
        self.setup_ui()
    
    def _load_tooltips(self):
        """Load tooltips from metadata.txt file."""
        tooltips = {}
        
        # Get path to metadata.txt
        metadata_path = os.path.join(self.plugin_dir, 'metadata.txt')
        
        # Check if metadata.txt exists
        if os.path.exists(metadata_path):
            try:
                parser = ConfigParser()
                parser.read(metadata_path)
                
                # Look for tooltips section
                if parser.has_section('tooltips'):
                    # Extract all tooltip entries
                    for key, value in parser.items('tooltips'):
                        tooltips[key] = value
                        print(f"Loaded tooltip: {key} -> {value}")
                else:
                    print("No tooltips section found in metadata.txt")
            except Exception as e:
                print(f"Error reading tooltips from metadata.txt: {str(e)}")
        else:
            print(f"Metadata file not found at {metadata_path}")
        
        # Always return tooltips dictionary, even if empty
        print(f"Returning tooltips dict with {len(tooltips)} entries")
        return tooltips
    
    def get_tooltip(self, key):
        """Safely get a tooltip value, returning None if not available."""
        if self.tooltips and isinstance(self.tooltips, dict) and key in self.tooltips:
            return self.tooltips[key]
        return None
    
    def load_settings(self):
        """Load settings directly from settings.json file, not from memory cache"""
        # Always read fresh from the file, ignore any cached settings in memory
        settings_file_path = self.settings_manager.get_settings_file_path()
        
        try:
            # Read directly from file to ensure we get the current file state
            with open(settings_file_path, 'r') as f:
                loaded_settings = json.load(f)
            print(f"Loaded settings directly from file: {settings_file_path}")
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"Could not read settings file {settings_file_path}: {e}. Using minimal defaults.")
            # Use minimal defaults only when file doesn't exist or is corrupted
            loaded_settings = {
                "layer_settings": {},
                "tool_settings": {},
                "key_bindings": {},
                "filter_list": [],
                "polygon_highlight_style": {},
                "ui_settings": {}
            }

        # Basic validation - ensure required sections exist as proper types
        if not isinstance(loaded_settings, dict):
            loaded_settings = {
                "layer_settings": {},
                "tool_settings": {},
                "key_bindings": {},
                "filter_list": [],
                "polygon_highlight_style": {},
                "ui_settings": {}
            }

        # Ensure filter_list is a list if it exists, otherwise use empty list
        # Don't merge with defaults - load exactly what's in the file        if "filter_list" not in loaded_settings:
            loaded_settings["filter_list"] = []
        elif not isinstance(loaded_settings["filter_list"], list):
            print(f"Warning: filter_list is not a list: {loaded_settings['filter_list']}. Using empty list.")
            loaded_settings["filter_list"] = []
        
        # No auto-saving of modified settings - load exactly what's in the file
        return loaded_settings
    
    def save_settings(self):
        """Save settings using the settings_manager."""
        try:
            # The self.settings dict should be up-to-date from update_settings_from_ui()
            # Pass self.settings to the manager's update_settings method
            # which will then handle saving to file.
            self.settings_manager.update_settings(self.settings)
            return True
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save settings via manager: {e}")
            return False
    
    def setup_ui(self):
        """Setup the settings dialog UI"""
        main_layout = QVBoxLayout()
        
        # Create tab widget
        self.tab_widget = QTabWidget()
        
        # Create tabs
        self.create_layer_settings_tab()
        self.create_tool_settings_tab()
        self.create_key_bindings_tab()
        self.create_ui_settings_tab()  # New UI settings tab
        
        main_layout.addWidget(self.tab_widget)
        
        # Add buttons
        button_box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)        
        self.setLayout(main_layout)
    
    def create_layer_settings_tab(self):
        """Create the layer settings tab"""
        tab = QWidget()
        layout = QFormLayout()
        
        # Get layer_settings from loaded settings - don't modify the settings dict
        layer_settings = self.settings.get("layer_settings", {})
        
        # Get filter list from settings - don't add defaults
        filter_list = self.settings.get("filter_list", [])
        
        # Get list of ONLY VECTOR layers in the project
        vector_layers = []
        for layer in QgsProject.instance().mapLayers().values():
            # Use try-except to handle different QGIS versions and potential errors
            try:
                # Check layer type - different ways depending on QGIS version
                if hasattr(QgsMapLayerType, 'VectorLayer'):
                    # QGIS 3.8+
                    is_vector = (layer.type() == QgsMapLayerType.VectorLayer)
                else:
                    # Older QGIS versions
                    is_vector = (layer.type() == QgsMapLayer.VectorLayer)
                
                # Add only vector layers
                if is_vector:
                    vector_layers.append(layer)
            except Exception as e:
                pass  # Skip problematic layers
        
        layer_names = [layer.name() for layer in vector_layers]
          # Layer name dropdown
        self.layer_combo = QComboBox()
        self.layer_combo.addItems(layer_names)
        current_layer = layer_settings.get("layer_name", "")
        if current_layer in layer_names:
            self.layer_combo.setCurrentText(current_layer)        # Don't modify settings - just display what's in the file
        self.layer_combo.currentTextChanged.connect(self.on_layer_changed)
        tooltip = self.get_tooltip("layer_settings_layer")
        if tooltip:
            self.layer_combo.setToolTip(tooltip)
        layout.addRow("Layer:", self.layer_combo)
          # Create checkboxes for optional fields
        self.field_1_enabled = QCheckBox("Enable Field 1")
        self.field_1_enabled.setChecked(layer_settings.get("field_1_enabled", True))
        tooltip = self.get_tooltip("layer_settings_field1_enabled")
        if tooltip:
            self.field_1_enabled.setToolTip(tooltip)
        
        self.field_2_enabled = QCheckBox("Enable Field 2")
        self.field_2_enabled.setChecked(layer_settings.get("field_2_enabled", True))
        tooltip = self.get_tooltip("layer_settings_field2_enabled")
        if tooltip:
            self.field_2_enabled.setToolTip(tooltip)
          # Fields for attribute selection with standardized labels
        self.field_1_combo = QComboBox()
        tooltip = self.get_tooltip("layer_settings_field1")
        if tooltip:
            self.field_1_combo.setToolTip(tooltip)
        
        self.field_2_combo = QComboBox()
        tooltip = self.get_tooltip("layer_settings_field2")
        if tooltip:
            self.field_2_combo.setToolTip(tooltip)
        
        self.filter_field_combo = QComboBox()
        tooltip = self.get_tooltip("layer_settings_filter")
        if tooltip:
            self.filter_field_combo.setToolTip(tooltip)
        
        # Populate field combos for the current layer
        self.populate_field_combos()
          # Create filter list section
        filter_group = QGroupBox("Filter Values")
        tooltip = self.get_tooltip("layer_settings_filter_values")
        if tooltip:
            filter_group.setToolTip(tooltip)
        filter_layout = QVBoxLayout()
        
        self.filter_list_widget = QListWidget()
        # Clear any existing items        self.filter_list_widget.clear()
        # Add existing filter values from file (don't modify settings)
        for value in filter_list:
            self.filter_list_widget.addItem(value)
        
        filter_btn_layout = QHBoxLayout()
        add_filter_btn = QPushButton("Add")
        add_filter_btn.clicked.connect(self.add_filter_value)
        tooltip = self.get_tooltip("layer_settings_add_filter")
        if tooltip:
            add_filter_btn.setToolTip(tooltip)
            
        remove_filter_btn = QPushButton("Remove")
        remove_filter_btn.clicked.connect(self.remove_filter_value)
        tooltip = self.get_tooltip("layer_settings_remove_filter")
        if tooltip:
            remove_filter_btn.setToolTip(tooltip)
            
        filter_btn_layout.addWidget(add_filter_btn)
        filter_btn_layout.addWidget(remove_filter_btn)
        filter_btn_layout.addStretch()
        
        filter_layout.addWidget(self.filter_list_widget)
        filter_layout.addLayout(filter_btn_layout)
        filter_group.setLayout(filter_layout)
        
        # Add all components to layout with Field 1 and Field 2 labels
        layout.addRow(self.field_1_enabled, self.field_1_combo)
        layout.addRow(self.field_2_enabled, self.field_2_combo)
        layout.addRow("Filter Field:", self.filter_field_combo)
        layout.addRow(filter_group)
        
        tab.setLayout(layout)
        self.tab_widget.addTab(tab, "Layer Settings")
          # Connect checkboxes to enable/disable field combos
        self.field_1_enabled.stateChanged.connect(self.update_field_enabled_states)
        self.field_2_enabled.stateChanged.connect(self.update_field_enabled_states)
        
        # Initialize field enabled states
        self.update_field_enabled_states()
    
    def update_field_enabled_states(self):
        """Update enabled states of fields based on checkboxes"""
        self.field_1_combo.setEnabled(self.field_1_enabled.isChecked())
        self.field_2_combo.setEnabled(self.field_2_enabled.isChecked())
    
    def on_layer_changed(self, layer_name):
        """Handle layer selection change - don't modify settings until save"""
        # Just update field dropdowns when layer changes, don't save to settings yet
        self.populate_field_combos()
    
    def populate_field_combos(self):
        """Populate field combos based on the selected layer"""
        try:
            layer_name = self.layer_combo.currentText()
            print(f"Attempting to populate fields for layer: {layer_name}")
            
            # Clear existing items
            self.field_1_combo.clear()
            self.field_2_combo.clear()
            self.filter_field_combo.clear()
            
            # Check if we have a layer name
            if not layer_name:
                print("No layer selected")
                return
                
            # Get the layer
            layers = QgsProject.instance().mapLayersByName(layer_name)
            if not layers:
                print(f"Layer '{layer_name}' not found in project")
                return
                
            layer = layers[0]
            
            # Safety check - make sure it's a vector layer with fields
            if not hasattr(layer, 'fields'):
                print(f"Layer '{layer_name}' has no fields attribute")
                return
                
            field_names = [field.name() for field in layer.fields()]
            if not field_names:
                print(f"Layer '{layer_name}' has no fields")
                QMessageBox.warning(self, "Warning", f"Layer '{layer_name}' has no fields.")
                return
                
            # Debug output
            print(f"Available fields: {field_names}")
                  # Populate the field combos
            self.field_1_combo.addItems(field_names)
            self.field_2_combo.addItems(field_names)
            self.filter_field_combo.addItems(field_names)
            
            # Get current values from settings without modifying them
            layer_settings = self.settings.get("layer_settings", {})
            field_1 = layer_settings.get("field_1", "")
            field_2 = layer_settings.get("field_2", "")
            filter_field = layer_settings.get("filter_field", "")
            
            print(f"Settings fields - field_1: {field_1}, field_2: {field_2}, filter: {filter_field}")
                
            # Set current values if they exist in the layer, don't modify settings
            if field_1 in field_names:
                self.field_1_combo.setCurrentText(field_1)
            # Don't auto-select anything if not found - let user choose
                
            if field_2 in field_names:
                self.field_2_combo.setCurrentText(field_2)
            # Don't auto-select anything if not found - let user choose
                
            if filter_field in field_names:
                self.filter_field_combo.setCurrentText(filter_field)
            # Don't auto-select anything if not found - let user choose
                
        except Exception as e:
            print(f"Error in populate_field_combos: {str(e)}")
            import traceback
            print(traceback.format_exc())
            QMessageBox.warning(self, "Error", f"Error accessing layer fields: {str(e)}")
    
    def add_filter_value(self):
        """Add a new filter value"""
        value, ok = QInputDialog.getText(self, "Add Filter Value", "Enter new filter value:")
        if ok and value:
            # Check for duplicates
            existing_items = [self.filter_list_widget.item(i).text() for i in range(self.filter_list_widget.count())]
            if value not in existing_items:                self.filter_list_widget.addItem(value)
            else:
                QMessageBox.warning(self, "Duplicate Value", f"Filter value '{value}' already exists.")
    
    def remove_filter_value(self):
        """Remove selected filter value(s)"""
        selected_items = self.filter_list_widget.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "No Selection", "Please select a filter value to remove.")
            return
        
        for item in selected_items:
            row = self.filter_list_widget.row(item)
            self.filter_list_widget.takeItem(row)
    
    def create_tool_settings_tab(self):
        """Create the tool settings tab"""
        tab = QWidget()
        layout = QVBoxLayout()
        
        # Get tool_settings from loaded settings without modifying them
        tool_settings = self.settings.get("tool_settings", {})
          # Get polygon highlight style settings
        polygon_style = self.settings.get("polygon_highlight_style", {})
        highlight_enabled = polygon_style.get("enabled", tool_settings.get("highlight", False))
        highlight_color = tool_settings.get("highlight_color", "#ff0000")  # Default red
        
        # Try to convert color from RGBA array to hex string
        if "color" in polygon_style and isinstance(polygon_style["color"], list) and len(polygon_style["color"]) >= 3:
            r, g, b = polygon_style["color"][0:3]
            highlight_color = f"#{r:02x}{g:02x}{b:02x}"
        elif "highlight_color" in tool_settings:
            highlight_color = tool_settings["highlight_color"]
        
        highlight_width = polygon_style.get("line_width", tool_settings.get("highlight_width", 1))
          # Zoom and highlight settings
        zoom_group = QGroupBox("Zoom & Highlight Settings")
        zoom_layout = QFormLayout()
        
        self.zoom_scale_spin = QSpinBox()
        self.zoom_scale_spin.setRange(100, 100000)
        self.zoom_scale_spin.setSingleStep(100)
        self.zoom_scale_spin.setValue(tool_settings.get("zoom_scale", 1000))
        zoom_layout.addRow("Zoom Scale:", self.zoom_scale_spin)
        
        self.highlight_check = QCheckBox("Highlight Selected Feature")
        self.highlight_check.setChecked(highlight_enabled)
        zoom_layout.addRow("", self.highlight_check)
        
        self.highlight_color = QLineEdit(highlight_color)
        color_layout = QHBoxLayout()
        color_layout.addWidget(self.highlight_color)
        
        # Add a color picker button
        color_btn = QPushButton("Pick...")
        color_btn.clicked.connect(lambda: self.pick_color(self.highlight_color))
        color_layout.addWidget(color_btn)
        zoom_layout.addRow("Highlight Color:", color_layout)
        
        self.highlight_width = QSpinBox()
        self.highlight_width.setRange(1, 10)
        self.highlight_width.setValue(highlight_width)
        zoom_layout.addRow("Highlight Width:", self.highlight_width)
          # Add fill color
        fill_color = "#000000"  # Default black if not in settings
        if "fill_color" in polygon_style and isinstance(polygon_style["fill_color"], list) and len(polygon_style["fill_color"]) >= 4:
            r, g, b, a = polygon_style["fill_color"]
            fill_color = f"#{r:02x}{g:02x}{b:02x}"
            
        self.fill_color = QLineEdit(fill_color)
        fill_color_layout = QHBoxLayout()
        fill_color_layout.addWidget(self.fill_color)
        
        # Add a color picker button for fill color
        fill_color_btn = QPushButton("Pick...")
        fill_color_btn.clicked.connect(lambda: self.pick_color(self.fill_color))
        fill_color_layout.addWidget(fill_color_btn)
        zoom_layout.addRow("Fill Color:", fill_color_layout)
        
        # Add fill opacity
        self.fill_opacity = QSpinBox()
        self.fill_opacity.setRange(0, 255)
        if "fill_color" in polygon_style and isinstance(polygon_style["fill_color"], list) and len(polygon_style["fill_color"]) >= 4:
            self.fill_opacity.setValue(polygon_style["fill_color"][3])
        else:
            self.fill_opacity.setValue(0)  # Default transparent
        zoom_layout.addRow("Fill Opacity:", self.fill_opacity)
        
        # Line style dropdown
        self.line_style = QComboBox()
        self.line_style.addItems(["solid", "dash", "dot", "dashdot"])
        if "line_style" in polygon_style:
            index = self.line_style.findText(polygon_style["line_style"].lower())
            if index >= 0:
                self.line_style.setCurrentIndex(index)
        zoom_layout.addRow("Line Style:", self.line_style)
        
        zoom_group.setLayout(zoom_layout)
        layout.addWidget(zoom_group)
        
        # Timing settings group
        timing_group = QGroupBox("Timing Settings")
        timing_layout = QFormLayout()
        
        self.key_timeout = QSpinBox()
        self.key_timeout.setRange(500, 10000)
        self.key_timeout.setSingleStep(100)
        self.key_timeout.setValue(tool_settings.get("key_timeout", 2000))
        timing_layout.addRow("Key Timeout (ms):", self.key_timeout)
        
        self.click_action_timeout = QSpinBox()
        self.click_action_timeout.setRange(1000, 20000)
        self.click_action_timeout.setSingleStep(1000)
        self.click_action_timeout.setValue(tool_settings.get("click_action_timeout", 5000))
        timing_layout.addRow("Click Action Timeout (ms):", self.click_action_timeout)
        
        self.highlight_duration = QSpinBox()
        self.highlight_duration.setRange(100, 10000)
        self.highlight_duration.setSingleStep(100)
        self.highlight_duration.setValue(tool_settings.get("highlight_duration", 1000))
        timing_layout.addRow("Highlight Duration (ms):", self.highlight_duration)
        
        timing_group.setLayout(timing_layout)
        layout.addWidget(timing_group)
        
        # Highlight Colors
        highlight_colors_group = QGroupBox("Highlight Colors")
        highlight_colors_layout = QFormLayout()
        
        highlight_colors = tool_settings.get("highlight_colors", {})
          # MGRS Highlight Color
        mgrs_color = highlight_colors.get("mgrs", [255, 0, 255, 100])  # Default purple if not in settings
        
        self.mgrs_color = QLineEdit(self.rgba_to_hex(mgrs_color))
        mgrs_color_layout = QHBoxLayout()
        mgrs_color_layout.addWidget(self.mgrs_color)
        
        mgrs_color_btn = QPushButton("Pick...")
        mgrs_color_btn.clicked.connect(lambda: self.pick_color(self.mgrs_color))
        mgrs_color_layout.addWidget(mgrs_color_btn)
        
        self.mgrs_opacity = QSpinBox()
        self.mgrs_opacity.setRange(0, 255)
        self.mgrs_opacity.setValue(mgrs_color[3] if len(mgrs_color) >= 4 else 100)
        mgrs_color_layout.addWidget(QLabel("Opacity:"))
        mgrs_color_layout.addWidget(self.mgrs_opacity)
        
        highlight_colors_layout.addRow("MGRS Color:", mgrs_color_layout)
          # Default Highlight Color
        default_color = highlight_colors.get("default", [255, 0, 0, 50])  # Default red if not in settings
        
        self.default_color = QLineEdit(self.rgba_to_hex(default_color))
        default_color_layout = QHBoxLayout()
        default_color_layout.addWidget(self.default_color)
        
        default_color_btn = QPushButton("Pick...")
        default_color_btn.clicked.connect(lambda: self.pick_color(self.default_color))
        default_color_layout.addWidget(default_color_btn)
        
        self.default_opacity = QSpinBox()
        self.default_opacity.setRange(0, 255)
        self.default_opacity.setValue(default_color[3] if len(default_color) >= 4 else 50)
        default_color_layout.addWidget(QLabel("Opacity:"))
        default_color_layout.addWidget(self.default_opacity)
        
        highlight_colors_layout.addRow("Default Color:", default_color_layout)
          # Alt Highlight Color
        alt_color = highlight_colors.get("alt", [0, 255, 0, 70])  # Default green if not in settings
        
        self.alt_color = QLineEdit(self.rgba_to_hex(alt_color))
        alt_color_layout = QHBoxLayout()
        alt_color_layout.addWidget(self.alt_color)
        
        alt_color_btn = QPushButton("Pick...")
        alt_color_btn.clicked.connect(lambda: self.pick_color(self.alt_color))
        alt_color_layout.addWidget(alt_color_btn)
        
        self.alt_opacity = QSpinBox()
        self.alt_opacity.setRange(0, 255)
        self.alt_opacity.setValue(alt_color[3] if len(alt_color) >= 4 else 70)
        alt_color_layout.addWidget(QLabel("Opacity:"))
        alt_color_layout.addWidget(self.alt_opacity)
        
        highlight_colors_layout.addRow("Alt Key Color:", alt_color_layout)
          # Ctrl Highlight Color
        ctrl_color = highlight_colors.get("ctrl", [0, 0, 255, 70])  # Default blue if not in settings
        
        self.ctrl_color = QLineEdit(self.rgba_to_hex(ctrl_color))
        ctrl_color_layout = QHBoxLayout()
        ctrl_color_layout.addWidget(self.ctrl_color)
        
        ctrl_color_btn = QPushButton("Pick...")
        ctrl_color_btn.clicked.connect(lambda: self.pick_color(self.ctrl_color))
        ctrl_color_layout.addWidget(ctrl_color_btn)
        
        self.ctrl_opacity = QSpinBox()
        self.ctrl_opacity.setRange(0, 255)
        self.ctrl_opacity.setValue(ctrl_color[3] if len(ctrl_color) >= 4 else 70)
        ctrl_color_layout.addWidget(QLabel("Opacity:"))
        ctrl_color_layout.addWidget(self.ctrl_opacity)
        
        highlight_colors_layout.addRow("Ctrl Key Color:", ctrl_color_layout)
        
        highlight_colors_group.setLayout(highlight_colors_layout)
        layout.addWidget(highlight_colors_group)
          # Other tool settings
        other_group = QGroupBox("Other Settings")
        other_layout = QFormLayout()
        
        self.reset_check = QCheckBox("Reset Processed Features When Empty")
        self.reset_check.setChecked(tool_settings.get("reset_when_empty", False))
        other_layout.addRow("", self.reset_check)

        self.debug_check = QCheckBox("Enable Debug Mode")
        self.debug_check.setChecked(tool_settings.get("debug_mode", False))
        other_layout.addRow("", self.debug_check)
        
        other_group.setLayout(other_layout)
        layout.addWidget(other_group)
        
        # Web URLs
        web_group = QGroupBox("Web URLs")
        web_layout = QVBoxLayout()
        
        self.web_urls_table = QTableWidget(0, 2)
        self.web_urls_table.setHorizontalHeaderLabels(["Name", "URL"])
        self.web_urls_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        
        # Add existing web URLs
        if "web_urls" in tool_settings and tool_settings["web_urls"]:
            for name, url in tool_settings["web_urls"].items():
                row_position = self.web_urls_table.rowCount()
                self.web_urls_table.insertRow(row_position)
                self.web_urls_table.setItem(row_position, 0, QTableWidgetItem(name))
                self.web_urls_table.setItem(row_position, 1, QTableWidgetItem(url))
        
        web_layout.addWidget(self.web_urls_table)
        
        # Buttons for add/remove URLs
        url_btn_layout = QHBoxLayout()
        add_url_btn = QPushButton("Add URL")
        add_url_btn.clicked.connect(self.add_web_url)
        remove_url_btn = QPushButton("Remove URL")
        remove_url_btn.clicked.connect(self.remove_web_url)
        
        url_btn_layout.addWidget(add_url_btn)
        url_btn_layout.addWidget(remove_url_btn)
        url_btn_layout.addStretch()
        
        web_layout.addLayout(url_btn_layout)
        web_group.setLayout(web_layout)
        layout.addWidget(web_group)
        
        tab.setLayout(layout)
        self.tab_widget.addTab(tab, "Tool Settings")
    
    def create_key_bindings_tab(self):
        """Create the key bindings tab"""
        tab = QWidget()
        layout = QVBoxLayout()
        
        # Key bindings table
        self.key_bindings_table = QTableWidget(0, 5)
        self.key_bindings_table.setHorizontalHeaderLabels(["Key", "Action", "Field 1", "Field 2", "Description"])
        self.key_bindings_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        
        # Populate table with existing key bindings
        key_bindings = self.settings.get("key_bindings", {})
        for key, binding in key_bindings.items():
            row_position = self.key_bindings_table.rowCount()
            self.key_bindings_table.insertRow(row_position)
            
            self.key_bindings_table.setItem(row_position, 0, QTableWidgetItem(key))
            
            action_combo = QComboBox()
            action_combo.addItems(self.available_actions)
            action_combo.setCurrentText(binding.get("action", ""))
            self.key_bindings_table.setCellWidget(row_position, 1, action_combo)
            
            self.key_bindings_table.setItem(row_position, 2, QTableWidgetItem(binding.get("field_1", "")))
            
            # Handle field_2 which could be a list, string, or other value
            field_2_value = binding.get("field_2", "")
            if isinstance(field_2_value, list):
                # Convert list to JSON string for display in the table
                import json
                field_2_display = json.dumps(field_2_value)
            else:
                field_2_display = str(field_2_value)
            self.key_bindings_table.setItem(row_position, 3, QTableWidgetItem(field_2_display))
            
            self.key_bindings_table.setItem(row_position, 4, QTableWidgetItem(binding.get("instruction", "")))
            
        layout.addWidget(self.key_bindings_table)
        
        # Add/remove buttons
        btn_layout = QHBoxLayout()
        add_key_binding_btn = QPushButton("Add Key Binding")
        add_key_binding_btn.clicked.connect(self.add_key_binding)
        btn_layout.addWidget(add_key_binding_btn)
        
        remove_key_binding_btn = QPushButton("Remove Key Binding")
        remove_key_binding_btn.clicked.connect(self.remove_key_binding)
        btn_layout.addWidget(remove_key_binding_btn)
        
        layout.addLayout(btn_layout)
        
        tab.setLayout(layout)
        self.tab_widget.addTab(tab, "Key Bindings")
    
    def create_ui_settings_tab(self):
        """Create the UI settings tab"""
        tab = QWidget()
        layout = QFormLayout()
        
        # Get ui_settings from loaded settings without modifying them
        ui_settings = self.settings.get("ui_settings", {})
        
        # Active color
        active_color_layout = QHBoxLayout()
        self.active_color = QLineEdit(ui_settings.get("active_color", "green"))
        active_color_layout.addWidget(self.active_color)
        
        active_color_btn = QPushButton("Pick...")
        active_color_btn.clicked.connect(lambda: self.pick_color(self.active_color))
        active_color_layout.addWidget(active_color_btn)
        
        layout.addRow("Active Status Color:", active_color_layout)
        
        # Inactive color
        inactive_color_layout = QHBoxLayout()
        self.inactive_color = QLineEdit(ui_settings.get("inactive_color", "red"))
        inactive_color_layout.addWidget(self.inactive_color)
        
        inactive_color_btn = QPushButton("Pick...")
        inactive_color_btn.clicked.connect(lambda: self.pick_color(self.inactive_color))
        inactive_color_layout.addWidget(inactive_color_btn)
        
        layout.addRow("Inactive Status Color:", inactive_color_layout)
        
        # Status font size
        self.status_font_size = QSpinBox()
        self.status_font_size.setRange(8, 32)
        self.status_font_size.setValue(ui_settings.get("status_font_size", 16))
        layout.addRow("Status Font Size:", self.status_font_size)
        
        # Message duration
        self.message_duration = QSpinBox()
        self.message_duration.setRange(1, 10)
        self.message_duration.setValue(ui_settings.get("message_duration", 3))
        layout.addRow("Message Duration (seconds):", self.message_duration)
        
        tab.setLayout(layout)
        self.tab_widget.addTab(tab, "UI Settings")

    def pick_color(self, line_edit):
        """Open a color picker and update the line edit with the selected color"""
        color = QColorDialog.getColor()
        if color.isValid():
            line_edit.setText(color.name())
    
    def add_key_binding(self):
        """Add a new key binding row"""
        row_position = self.key_bindings_table.rowCount()
        self.key_bindings_table.insertRow(row_position)
        
        # Set default values
        self.key_bindings_table.setItem(row_position, 0, QTableWidgetItem(""))
        action_combo = QComboBox()
        action_combo.addItems(self.available_actions)
        action_combo.setCurrentText("mark_text")  # Default action
        self.key_bindings_table.setCellWidget(row_position, 1, action_combo)
        self.key_bindings_table.setItem(row_position, 2, QTableWidgetItem(""))
        self.key_bindings_table.setItem(row_position, 3, QTableWidgetItem(""))
        self.key_bindings_table.setItem(row_position, 4, QTableWidgetItem(""))
    
    def remove_key_binding(self):
        """Remove the selected key binding row"""
        selected_rows = set()
        for item in self.key_bindings_table.selectedItems():
            selected_rows.add(item.row())
        
        for row in sorted(selected_rows, reverse=True):
            self.key_bindings_table.removeRow(row)
    
    def accept(self):
        """Override accept method to update settings before closing"""
        self.update_settings_from_ui()
        # Instead of self.save_settings(), we let the UIManager handle saving
        # through the main settings_manager instance after the dialog closes with Accepted.
        # However, the internal self.settings of this dialog IS updated.
        # The UIManager will take self.settings from this dialog and pass it to the main settings_manager.
        # For immediate persistence if desired from dialog itself:
        if not self.save_settings(): # This will use self.settings_manager.update_settings
             QMessageBox.warning(self, "Save Failed", "Could not save settings to settings.json.")             # Optionally, don't call super().accept() if save fails, to keep dialog open
             # return
        super(SettingsDialog, self).accept()
    
    def update_settings_from_ui(self):
        """Update settings dictionary from UI values"""
        # Ensure all required sections exist before updating them
        if "layer_settings" not in self.settings:
            self.settings["layer_settings"] = {}
        if "tool_settings" not in self.settings:
            self.settings["tool_settings"] = {}
        if "key_bindings" not in self.settings:
            self.settings["key_bindings"] = {}
        if "ui_settings" not in self.settings:
            self.settings["ui_settings"] = {}
        if "polygon_highlight_style" not in self.settings:
            self.settings["polygon_highlight_style"] = {}
            
        # Layer settings - updated with field enabled states and standardized naming
        self.settings["layer_settings"]["layer_name"] = self.layer_combo.currentText()
        self.settings["layer_settings"]["field_1_enabled"] = self.field_1_enabled.isChecked()
        self.settings["layer_settings"]["field_2_enabled"] = self.field_2_enabled.isChecked()
        self.settings["layer_settings"]["field_1"] = self.field_1_combo.currentText()
        self.settings["layer_settings"]["field_2"] = self.field_2_combo.currentText()
        self.settings["layer_settings"]["filter_field"] = self.filter_field_combo.currentText()
        
        # Update filter list from widget
        filter_values = []
        for i in range(self.filter_list_widget.count()):
            filter_values.append(self.filter_list_widget.item(i).text())
        self.settings["filter_list"] = filter_values
        
        # Tool settings
        self.settings["tool_settings"]["zoom_scale"] = self.zoom_scale_spin.value()
        self.settings["tool_settings"]["highlight"] = self.highlight_check.isChecked()
        self.settings["tool_settings"]["highlight_color"] = self.highlight_color.text()
        self.settings["tool_settings"]["highlight_width"] = self.highlight_width.value()
        self.settings["tool_settings"]["reset_when_empty"] = self.reset_check.isChecked()
        self.settings["tool_settings"]["debug_mode"] = self.debug_check.isChecked()
        
        # New timing settings
        self.settings["tool_settings"]["key_timeout"] = self.key_timeout.value()
        self.settings["tool_settings"]["click_action_timeout"] = self.click_action_timeout.value()
        self.settings["tool_settings"]["highlight_duration"] = self.highlight_duration.value()
          # Highlight colors - ensure highlight_colors section exists
        if "highlight_colors" not in self.settings["tool_settings"]:
            self.settings["tool_settings"]["highlight_colors"] = {}
            
        # MGRS color
        mgrs_rgb = self.hex_to_rgb(self.mgrs_color.text())
        mgrs_rgb.append(self.mgrs_opacity.value())  # Add opacity
        self.settings["tool_settings"]["highlight_colors"]["mgrs"] = mgrs_rgb
        
        # Default color
        default_rgb = self.hex_to_rgb(self.default_color.text())
        default_rgb.append(self.default_opacity.value())  # Add opacity
        self.settings["tool_settings"]["highlight_colors"]["default"] = default_rgb
        
        # Alt color
        alt_rgb = self.hex_to_rgb(self.alt_color.text())
        alt_rgb.append(self.alt_opacity.value())  # Add opacity
        self.settings["tool_settings"]["highlight_colors"]["alt"] = alt_rgb
        
        # Ctrl color
        ctrl_rgb = self.hex_to_rgb(self.ctrl_color.text())
        ctrl_rgb.append(self.ctrl_opacity.value())  # Add opacity
        self.settings["tool_settings"]["highlight_colors"]["ctrl"] = ctrl_rgb
          # Update polygon highlight style
        self.settings["polygon_highlight_style"]["enabled"] = self.highlight_check.isChecked()
        
        # Set color from UI
        stroke_rgb = self.hex_to_rgb(self.highlight_color.text())
        stroke_rgb.append(255)  # Full opacity for stroke
        self.settings["polygon_highlight_style"]["color"] = stroke_rgb
        
        # Set line width from UI
        self.settings["polygon_highlight_style"]["line_width"] = self.highlight_width.value()
        
        # Set line style
        self.settings["polygon_highlight_style"]["line_style"] = self.line_style.currentText()
        
        # Set fill color from UI
        fill_rgb = self.hex_to_rgb(self.fill_color.text())
        fill_rgb.append(self.fill_opacity.value())  # Add user-specified opacity
        self.settings["polygon_highlight_style"]["fill_color"] = fill_rgb
          # UI Settings
        self.settings["ui_settings"]["active_color"] = self.active_color.text()
        self.settings["ui_settings"]["inactive_color"] = self.inactive_color.text()
        self.settings["ui_settings"]["status_font_size"] = self.status_font_size.value()
        self.settings["ui_settings"]["message_duration"] = self.message_duration.value()
          # Web URLs - ensure web_urls section exists
        if "web_urls" not in self.settings["tool_settings"]:
            self.settings["tool_settings"]["web_urls"] = {}
        web_urls = {}
        for row in range(self.web_urls_table.rowCount()):
            name = self.web_urls_table.item(row, 0).text()
            url = self.web_urls_table.item(row, 1).text()
            if name and url:
                web_urls[name] = url
        self.settings["tool_settings"]["web_urls"] = web_urls
          # Key bindings - use consistent field naming
        key_bindings = {}
        for row in range(self.key_bindings_table.rowCount()):
            key = self.key_bindings_table.item(row, 0).text()
            action_combo = self.key_bindings_table.cellWidget(row, 1)
            action = action_combo.currentText() if action_combo else ""
            field1_value = self.key_bindings_table.item(row, 2).text()
            field2_value = self.key_bindings_table.item(row, 3).text()
            description = self.key_bindings_table.item(row, 4).text()
            
            # Parse field_2 if it's a JSON string that looks like a list
            if field2_value.startswith('[') and field2_value.endswith(']'):
                try:
                    import json
                    field2_value = json.loads(field2_value)
                except (json.JSONDecodeError, ValueError):
                    # If parsing fails, keep it as a string
                    pass
            
            if key and action:
                key_bindings[key] = {
                    "action": action,
                    "field_1": field1_value,
                    "field_2": field2_value,
                    "instruction": description
                }
        
        # Update key_bindings in settings
        self.settings["key_bindings"] = key_bindings
        
        # Remove legacy markers to prevent duplication (if it exists)
        if "markers" in self.settings:
            print("Removing legacy markers section to prevent duplication")
            del self.settings["markers"]
    
    def add_web_url(self):
        """Add a new web URL"""
        row_position = self.web_urls_table.rowCount()
        self.web_urls_table.insertRow(row_position)
        self.web_urls_table.setItem(row_position, 0, QTableWidgetItem("New URL"))
        self.web_urls_table.setItem(row_position, 1, QTableWidgetItem("https://"))

    def remove_web_url(self):
        """Remove the selected web URL"""
        selected_rows = set()
        for item in self.web_urls_table.selectedItems():
            selected_rows.add(item.row())
        
        for row in sorted(selected_rows, reverse=True):
            self.web_urls_table.removeRow(row)
    
    def rgba_to_hex(self, rgba):
        """Convert RGBA array to hex color string"""
        if len(rgba) >= 3:
            r, g, b = rgba[0:3]
            return f"#{r:02x}{g:02x}{b:02x}"
        return "#ff0000"  # Default red

    def hex_to_rgb(self, hex_color):
        """Convert hex color string to RGB array"""
        hex_color = hex_color.lstrip('#')
        return [int(hex_color[i:i+2], 16) for i in (0, 2, 4)]
