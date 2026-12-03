from qgis.PyQt.QtWidgets import QDialog, QVBoxLayout, QListWidget, QListWidgetItem, QPushButton, QLabel
from qgis.PyQt.QtCore import Qt
from qgis.core import QgsProject, QgsMapLayer

class LayerViewDialog(QDialog):
    """A simple dialog to view available layers"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Available Layers in Project")
        self.setMinimumSize(400, 400)
        
        layout = QVBoxLayout()
        
        # Create list widget
        self.layer_list = QListWidget()
        self.layer_list.setAlternatingRowColors(True)
        
        # Add count label
        self.count_label = QLabel("Layer count: 0")
        layout.addWidget(self.count_label)
        
        # Add list to layout
        layout.addWidget(self.layer_list)
        
        # Add close button
        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)
        layout.addWidget(close_button)
        
        self.setLayout(layout)
        
        # Populate the layer list
        self.populate_layers()
    
    def populate_layers(self):
        """Populate the list with all available layers"""
        project = QgsProject.instance()
        all_layers = list(project.mapLayers().values())
        
        # Display stats in label
        raster_count = sum(1 for layer in all_layers if layer.type() == QgsMapLayer.RasterLayer)
        vector_count = sum(1 for layer in all_layers if layer.type() == QgsMapLayer.VectorLayer)
        self.count_label.setText(f"Layer count: {len(all_layers)} (Raster: {raster_count}, Vector: {vector_count})")
        
        # Clear and populate list
        self.layer_list.clear()
        
        # Add layers to list
        for layer in all_layers:
            layer_type = "Raster" if layer.type() == QgsMapLayer.RasterLayer else "Vector"
            item = QListWidgetItem(f"{layer.name()} [{layer_type}]")
            item.setData(Qt.UserRole, layer.id())
            self.layer_list.addItem(item)
