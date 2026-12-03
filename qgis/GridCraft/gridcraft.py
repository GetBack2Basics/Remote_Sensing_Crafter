"""
GridCraft QGIS Plugin - Main plugin class
Creates a reference grid from raster layers with customizable options.
"""
import os
from PyQt5.QtWidgets import QAction
from PyQt5.QtGui import QIcon
from PyQt5.QtCore import Qt
from qgis.core import QgsProject
from qgis.utils import iface

# Import plugin modules
from .metadata_helper import get_version, get_description, get_help_text
from .settings_manager import SettingsManager
from .grid_creator import create_grid, clip_grid_layer, save_grid
from .grid_calculator import (
    calculate_optimal_grid_size, adjust_grid_size_from_raster, format_map_info
)
from .ui_handler import GridUI

class GridCraft:
    def __init__(self, iface):
        self.iface = iface
        self.dock_widget = None
        self.version = get_version()
        self.description = get_description()
        self.settings_manager = SettingsManager()
        
        # Initialize UI handler
        self.ui = GridUI(iface, self)
        
        # Available file formats
        self.file_formats = {
            "ESRI Shapefile": "shp",
            "GeoPackage": "gpkg",
            "GeoJSON": "geojson",
            "KML": "kml",
            "MapInfo File": "tab"
        }

    def initGui(self):
        """Initialize the plugin GUI"""
        self.action = QAction(QIcon(os.path.join(os.path.dirname(__file__), "icon.png")), 'GridCraft', self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.action.setToolTip(self.description)
        self.iface.addPluginToMenu("Remote Sensing Crafter", self.action)
        self.iface.addToolBarIcon(self.action)

        # Create the dock widget and load settings
        self.create_dock_widget()
        self.load_settings()

    def unload(self):
        """Unload the plugin and clean up"""
        self.iface.removePluginMenu("Remote Sensing Crafter", self.action)
        self.iface.removeToolBarIcon(self.action)
        self.action.deleteLater()
        if self.dock_widget:
            # Save settings before closing
            self.save_settings()
            self.iface.mainWindow().removeDockWidget(self.dock_widget)

    def run(self):
        """Run the plugin when activated"""
        if not self.dock_widget:
            self.create_dock_widget()
        self.ui.refresh_layers()
        self.dock_widget.show()

    def create_dock_widget(self):
        """Create the main dock widget"""
        self.dock_widget = self.ui.create_dock_widget(
            get_help_text, self.version, self.description, self.file_formats
        )
        self.iface.addDockWidget(Qt.RightDockWidgetArea, self.dock_widget)
        
        # After UI is created, set defaults
        self.ui.set_default_raster_layer()
        self.ui.set_default_clip_layer()
        self.update_map_info()

    def adjust_grid_size(self):
        """Adjust grid size based on selected raster layer"""
        raster_layer = self.get_current_layer()
        if raster_layer:
            adjusted_size = adjust_grid_size_from_raster(raster_layer)
            if adjusted_size:
                self.ui.grid_size_input.setText(str(adjusted_size))
                self.update_map_info()

    def update_map_info(self):
        """Update the map information display"""
        try:
            scale = float(self.ui.scale_input.text())
            raster_layer = self.get_current_layer()
            
            if raster_layer:
                result = calculate_optimal_grid_size(raster_layer, scale)
                if result:
                    suggested_grid_size, width, height = result
                    self.ui.map_info_label.setText(
                        format_map_info(suggested_grid_size, width, height)
                    )
                else:
                    self.ui.map_info_label.setText("Error calculating grid size.")
            else:
                self.ui.map_info_label.setText("Raster layer not selected.")
        except ValueError:
            self.ui.map_info_label.setText("Invalid scale value.")

    def update_crs_from_raster(self):
        """Update the CRS selector with the current raster layer's CRS"""
        if self.ui.use_raster_crs_checkbox.isChecked():
            raster_layer = self.get_current_layer()
            if raster_layer:
                self.ui.crs_selector.setCrs(raster_layer.crs())

    def create_grid(self):
        """Create the grid with current settings"""
        raster_layer = self.get_current_layer()
        if not raster_layer:
            self.iface.messageBar().pushMessage("Error", "Please select a raster layer.", level=3)
            return

        grid_size_text = self.ui.grid_size_input.text()
        if not grid_size_text:
            self.iface.messageBar().pushMessage("Error", "Grid size cannot be empty.", level=3)
            return

        try:
            grid_size = float(grid_size_text)
        except ValueError:
            self.iface.messageBar().pushMessage("Error", "Invalid grid size value.", level=3)
            return

        # Get CRS from raster layer for grid creation
        raster_crs = raster_layer.crs()
        layer_extent = raster_layer.extent()
        grid_layer = create_grid(layer_extent, grid_size, raster_crs.authid())

        # Check if clip layer is selected (not "No clip")
        clip_option = self.ui.clip_layer_combo.currentText()
        if clip_option != "No clip":
            clip_layer = self.get_clip_layer()
            if not clip_layer:
                self.iface.messageBar().pushMessage("Error", "Selected clip layer not found.", level=3)
                return

            # Clip the grid layer by the selected clip layer
            clipped_layer = clip_grid_layer(grid_layer, clip_layer)
            if not clipped_layer:
                self.iface.messageBar().pushMessage("Error", "Clipping failed.", level=3)
                return
            result_layer = clipped_layer
        else:
            # No clipping, use the grid layer as is
            result_layer = grid_layer

        # Get output filename, format and CRS
        output_filename = self.ui.output_filename_input.text()
        output_format = self.ui.output_format_combo.currentText()
        output_extension = self.file_formats.get(output_format, "shp")
        
        # Get the CRS - either from raster or from selector
        if self.ui.use_raster_crs_checkbox.isChecked():
            output_crs = raster_layer.crs()
        else:
            output_crs = self.ui.crs_selector.crs()
        
        # Save the result layer to the specified format and location
        project_dir = os.path.dirname(QgsProject.instance().fileName())
        if not project_dir:
            self.iface.messageBar().pushMessage("Error", "Project directory not found.", level=3)
            return

        save_path = os.path.join(project_dir, f"{output_filename}.{output_extension}")
        
        # Save the grid
        error, error_message = save_grid(
            result_layer, save_path, output_format, 
            output_crs, raster_crs
        )
        
        if error != 0:  # QgsVectorFileWriter.NoError
            self.iface.messageBar().pushMessage("Error", f"Failed to save output: {error_message}", level=3)
            return
        
        # Add the saved layer to the map
        grid_map_layer = self.iface.addVectorLayer(save_path, output_filename, "ogr")
        self.iface.messageBar().pushMessage("Success", "Grid created successfully.", level=0)
        
        # Save settings
        self.save_settings()
    
    def get_current_layer(self):
        """Get the currently selected raster layer"""
        layer_name = self.ui.layer_combo.currentText()
        layers = QgsProject.instance().mapLayers().values()
        return next((layer for layer in layers if layer.name() == layer_name), None)

    def get_clip_layer(self):
        """Get the currently selected clip layer"""
        layer_name = self.ui.clip_layer_combo.currentText()
        if layer_name == "No clip":
            return None
        layers = QgsProject.instance().mapLayers().values()
        return next((layer for layer in layers if layer.name() == layer_name), None)
    
    def load_settings(self):
        """Load settings from the settings manager"""
        # Get settings
        settings = self.settings_manager.get_all_settings()
        
        # Apply settings
        self.ui.restore_layer_selection(self.ui.layer_combo, settings.get("raster_layer", ""))
        self.ui.scale_input.setText(settings.get("scale_input", "17857"))
        self.ui.grid_size_input.setText(settings.get("grid_size_input", ""))
        self.ui.restore_layer_selection(self.ui.clip_layer_combo, settings.get("clip_layer", "No clip"))
        
        # Output settings
        self.ui.output_filename_input.setText(settings.get("output_filename", "grid"))
        self.ui.restore_layer_selection(self.ui.output_format_combo, settings.get("output_format", "ESRI Shapefile"))
        
        # CRS settings
        self.ui.use_raster_crs_checkbox.setChecked(settings.get("use_raster_crs", True))
        
        if not settings.get("use_raster_crs", True):
            crs_string = settings.get("output_crs", "EPSG:4326")
            from qgis.core import QgsCoordinateReferenceSystem
            selected_crs = QgsCoordinateReferenceSystem(crs_string)
            if selected_crs.isValid():
                self.ui.crs_selector.setCrs(selected_crs)
        else:
            # Update CRS from raster layer
            self.update_crs_from_raster()

    def save_settings(self):
        """Save settings to the settings manager"""
        settings = {
            "raster_layer": self.ui.layer_combo.currentText(),
            "scale_input": self.ui.scale_input.text(),
            "grid_size_input": self.ui.grid_size_input.text(),
            "clip_layer": self.ui.clip_layer_combo.currentText(),
            "output_filename": self.ui.output_filename_input.text(),
            "output_format": self.ui.output_format_combo.currentText(),
            "use_raster_crs": self.ui.use_raster_crs_checkbox.isChecked(),
            "output_crs": self.ui.crs_selector.crs().authid()
        }
        
        self.settings_manager.update_settings(settings)
