"""
UI handling functionality for the GridCraft QGIS plugin.
Contains classes and functions for creating and managing the plugin UI.
"""
import os
from PyQt5.QtWidgets import (
    QVBoxLayout, QWidget, QDockWidget, QLabel, QLineEdit, QComboBox, 
    QPushButton, QGridLayout, QGroupBox, QFileDialog, QCheckBox
)
from PyQt5.QtCore import Qt
from qgis.gui import QgsProjectionSelectionWidget
from qgis.core import (
    QgsProject, QgsMapLayerProxyModel, 
    QgsVectorLayer, QgsWkbTypes, QgsCoordinateReferenceSystem
)

class GridUI:
    """Class handling the UI components of the GridCraft plugin"""
    
    def __init__(self, iface, parent_plugin):
        """Initialize the UI handler
        
        Args:
            iface: QGIS interface
            parent_plugin: The parent GridCraft plugin instance
        """
        self.iface = iface
        self.dock_widget = None
        self.parent = parent_plugin
        
        # Store UI components as attributes
        self.layer_combo = None
        self.scale_input = None
        self.grid_size_input = None
        self.map_info_label = None
        self.clip_layer_combo = None
        self.output_filename_input = None
        self.output_format_combo = None
        self.use_raster_crs_checkbox = None
        self.crs_selector = None
        self.create_grid_button = None
    
    def create_dock_widget(self, get_help_text, version, description, file_formats):
        """Create the main dock widget for the plugin
        
        Args:
            get_help_text: Function to get tooltip texts
            version: Plugin version
            description: Plugin description
            file_formats: Dictionary of supported file formats
            
        Returns:
            QDockWidget with all UI components
        """
        self.dock_widget = QDockWidget(f"GridCraft v{version}", self.iface.mainWindow())
        self.dock_widget.setObjectName("GridCraftControls")
        control_widget = QWidget()
        layout = QVBoxLayout(control_widget)

        # Input section
        # -------------
        # Raster layer selection
        self.layer_combo = QComboBox()
        self.populate_raster_layers()
        layout.addWidget(QLabel("Raster Layer:"))
        layout.addWidget(self.layer_combo)
        self.layer_combo.setToolTip(get_help_text("raster_layer", "Select a raster layer as the basis for grid creation"))

        # Scale input
        self.scale_input = QLineEdit("17857")
        layout.addWidget(QLabel("Scale (e.g., 25000 for 1:25000):"))
        layout.addWidget(self.scale_input)
        self.scale_input.setToolTip(get_help_text("scale", "Enter the map scale for grid size calculation"))

        # Information label
        self.map_info_label = QLabel()
        layout.addWidget(QLabel("Suggested:"))
        layout.addWidget(self.map_info_label)
        self.map_info_label.setToolTip(get_help_text("suggested", "Suggested grid size based on raster extent and scale"))

        # Grid size input
        self.grid_size_input = QLineEdit()
        layout.addWidget(QLabel("Grid Size (map units):"))
        layout.addWidget(self.grid_size_input)
        self.grid_size_input.setToolTip(get_help_text("grid_size", "Enter the size for each grid cell"))

        # Clip layer selection
        self.clip_layer_combo = QComboBox()
        self.clip_layer_combo.addItem("No clip")
        self.populate_vector_layers()
        layout.addWidget(QLabel("Clip Layer (optional):"))
        layout.addWidget(self.clip_layer_combo)
        self.clip_layer_combo.setToolTip(get_help_text("clip_layer", "Optionally select a polygon layer to clip the grid"))

        # Output options group
        # -------------------
        output_group = QGroupBox("Output Options")
        output_layout = QGridLayout()
        output_group.setLayout(output_layout)
        
        # Output filename
        self.output_filename_input = QLineEdit("grid")
        output_layout.addWidget(QLabel("Output filename:"), 0, 0)
        output_layout.addWidget(self.output_filename_input, 0, 1)
        self.output_filename_input.setToolTip(get_help_text("output_filename", "Base name for the output file (without extension)"))
        
        # Browse button
        self.browse_button = QPushButton("Browse...")
        self.browse_button.clicked.connect(self.browse_output_location)
        output_layout.addWidget(self.browse_button, 0, 2)
        self.browse_button.setToolTip(get_help_text("browse_button", "Select location and filename for the output file"))
        
        # Output format
        self.output_format_combo = QComboBox()
        self.output_format_combo.addItems(list(file_formats.keys()))
        output_layout.addWidget(QLabel("Output format:"), 1, 0)
        output_layout.addWidget(self.output_format_combo, 1, 1, 1, 2)
        self.output_format_combo.setToolTip(get_help_text("output_format", "Choose the file format for the output grid layer"))
        
        # Use raster CRS checkbox
        self.use_raster_crs_checkbox = QCheckBox("Use raster layer CRS")
        self.use_raster_crs_checkbox.setChecked(True)
        self.use_raster_crs_checkbox.stateChanged.connect(self.toggle_crs_selector)
        output_layout.addWidget(self.use_raster_crs_checkbox, 2, 0, 1, 3)
        self.use_raster_crs_checkbox.setToolTip(get_help_text("use_raster_crs", "When checked, the output will use the same CRS as the selected raster layer"))
        
        # Output CRS
        self.crs_selector = QgsProjectionSelectionWidget()
        default_crs = QgsCoordinateReferenceSystem("EPSG:4326")  # WGS 84
        self.crs_selector.setCrs(default_crs)
        output_layout.addWidget(QLabel("Output CRS:"), 3, 0)
        output_layout.addWidget(self.crs_selector, 3, 1, 1, 2)
        self.crs_selector.setToolTip(get_help_text("output_crs", "Select a custom coordinate reference system for the output if not using the raster layer's CRS"))
        self.crs_selector.setEnabled(False)  # Initially disabled as we use raster CRS by default
        
        layout.addWidget(output_group)

        # Create grid button
        self.create_grid_button = QPushButton("Create Grid")
        self.create_grid_button.clicked.connect(self.parent.create_grid)
        self.create_grid_button.setToolTip(get_help_text("create_button", description))
        layout.addWidget(self.create_grid_button)

        control_widget.setLayout(layout)
        self.dock_widget.setWidget(control_widget)
        
        # Connect signals
        self.layer_combo.currentIndexChanged.connect(self.parent.adjust_grid_size)
        self.layer_combo.currentIndexChanged.connect(self.parent.update_map_info)
        self.scale_input.textChanged.connect(self.parent.update_map_info)
        
        # Connect raster layer change to CRS update
        self.layer_combo.currentIndexChanged.connect(self.parent.update_crs_from_raster)
        
        # Return the created widget
        return self.dock_widget
    
    def populate_raster_layers(self):
        """Populate the raster layers dropdown with available layers"""
        layers = QgsProject.instance().mapLayers().values()
        self.layer_combo.addItems([layer.name() for layer in layers if layer.type() == QgsMapLayerProxyModel.RasterLayer])

    def populate_vector_layers(self):
        """Populate the vector layers dropdown with available polygon layers"""
        layers = QgsProject.instance().mapLayers().values()
        self.clip_layer_combo.addItems([layer.name() for layer in layers if 
                                        isinstance(layer, QgsVectorLayer) and 
                                        layer.geometryType() == QgsWkbTypes.PolygonGeometry])
    
    def toggle_crs_selector(self, state):
        """Enable/disable the CRS selector based on checkbox state"""
        self.crs_selector.setEnabled(not bool(state))
        if state:
            self.parent.update_crs_from_raster()
    
    def browse_output_location(self):
        """Open a file dialog to select output location and name"""
        current_format = self.output_format_combo.currentText()
        extension = self.parent.file_formats.get(current_format, "shp")
        
        # Get project path as starting directory
        project_dir = os.path.dirname(QgsProject.instance().fileName())
        if not project_dir or not os.path.exists(project_dir):
            project_dir = os.path.expanduser("~")
            
        file_path, _ = QFileDialog.getSaveFileName(
            self.dock_widget,
            "Save Grid Output As",
            os.path.join(project_dir, f"{self.output_filename_input.text()}.{extension}"),
            f"{current_format} (*.{extension})"
        )
        
        if file_path:
            # Remove extension for consistency in the UI
            base_name = os.path.splitext(os.path.basename(file_path))[0]
            self.output_filename_input.setText(base_name)
    
    def set_default_raster_layer(self):
        """Set the default raster layer if available"""
        for i in range(self.layer_combo.count()):
            if self.layer_combo.itemText(i) == "Change_Raster":
                self.layer_combo.setCurrentIndex(i)
                self.parent.adjust_grid_size()
                self.parent.update_map_info()
                break

    def set_default_clip_layer(self):
        """Set the default clip layer if available"""
        for i in range(self.clip_layer_combo.count()):
            if self.clip_layer_combo.itemText(i) == "NSW_Boundary":
                self.clip_layer_combo.setCurrentIndex(i)
                break
    
    def refresh_layers(self):
        """Refresh both raster and vector layer lists"""
        # Remember selected layers
        selected_raster = self.layer_combo.currentText()
        selected_clip = self.clip_layer_combo.currentText()
        
        # Clear and repopulate raster layers
        self.layer_combo.clear()
        self.populate_raster_layers()
        
        # Clear and repopulate vector layers
        self.clip_layer_combo.clear()
        self.clip_layer_combo.addItem("No clip")
        self.populate_vector_layers()
        
        # Try to restore previous selections
        self.restore_layer_selection(self.layer_combo, selected_raster)
        self.restore_layer_selection(self.clip_layer_combo, selected_clip)
    
    def restore_layer_selection(self, combo, layer_name):
        """Restore the previous selection in a combo box
        
        Args:
            combo: QComboBox to restore selection in
            layer_name: Name of layer to select
        """
        index = combo.findText(layer_name)
        if index >= 0:
            combo.setCurrentIndex(index)
