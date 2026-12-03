# -*- coding: utf-8 -*-
"""
Layer manager GUI and functionality for the ProjectCraft plugin
"""

import os
import json
import subprocess
import sys
from pathlib import Path
import platform
from qgis.PyQt.QtWidgets import (QDialog, QPushButton, QVBoxLayout, QHBoxLayout, 
                                QLabel, QLineEdit, QFileDialog, QMessageBox, 
                                QCheckBox, QGroupBox, QFormLayout)
from qgis.PyQt.QtGui import QIcon, QDesktopServices
from qgis.PyQt.QtCore import QSettings, QUrl, QProcess
from qgis.utils import iface
from qgis.core import QgsProject

# Import the module for adding layers
from .add_layers_to_project import add_layers_to_project, set_debug_mode
# Import the map theme manager
from .theme_manager import MapThemeManager, standalone_save_themes, standalone_load_themes, standalone_view_themes
# Import debug window
from .debug_window import DebugWindow, debug_logger

def expand_path(path):
    """
    Expand any environment variables in a path and return the absolute path.
    Useful for converting %appdata% to the actual path on Windows.
    """
    if not path:
        return path
        
    # Expand environment variables like %appdata%
    expanded_path = os.path.expandvars(path)
    
    # Convert to absolute path
    if not os.path.isabs(expanded_path):
        # If it's a relative path, make it relative to the plugin directory
        plugin_dir = os.path.dirname(os.path.abspath(__file__))
        expanded_path = os.path.join(plugin_dir, expanded_path)
        
    return os.path.normpath(expanded_path)

def compress_path(path):
    """
    Replace user-specific portions of paths with environment variables
    to make paths more portable. For example, replace the user's home
    directory with %userprofile% on Windows.
    """
    if not path:
        return path
        
    # Get common environment paths
    env_paths = {
        'APPDATA': os.environ.get('APPDATA', ''),
        'USERPROFILE': os.environ.get('USERPROFILE', ''),
        'HOME': os.environ.get('HOME', ''),
    }
    
    # Normalize the path for comparison
    norm_path = os.path.normpath(path)
    
    # Replace environment paths with variables
    for env_name, env_path in env_paths.items():
        if env_path and norm_path.startswith(env_path):
            # Replace the environment path with the variable
            rel_path = norm_path[len(env_path):].lstrip("\\/")
            return f"%{env_name}%/{rel_path}".replace('\\', '/')
            
    return path  # Return original path if no substitution was made

class LayerManagerDialog(QDialog):
    """Dialog for selecting files and options for loading layers"""
    
    def __init__(self, parent=None, settings_file=None, iface=None):
        super().__init__(parent)
        self.iface = iface
        self.settings_file = settings_file or os.path.join(
            os.path.dirname(__file__), 
            "plugin_settings.json"
        )
        self.settings = self.load_settings()
        
        # Load tooltips from metadata file
        self.tooltips = self.load_tooltips()
        
        # Load example values from metadata file
        self.examples = self.load_examples()
        
        self.setup_ui()
        
        # Connect data folder field to update JSON path when it changes
        self.folder_edit.textChanged.connect(self.update_json_path_from_folder)
    
    def load_tooltips(self):
        """Load tooltips from metadata file"""
        tooltips = {
            "json_selection": "Select a JSON configuration file that defines layers, styles, and groups to be loaded",
            "browse_folder": "Select the folder containing data files",
            "generate_json": "Generate a JSON file based on the folder content",
            "load_layers": "Load layers defined in the JSON file into the project",
            "view_file": "Open the file in the default text editor",
            "config_file": "Select a configuration file for layer settings",
            "close": "Close this dialog",
            "save_themes": "Save all current map themes to a file",
            "load_themes": "Load map themes from a file",
            "view_themes": "View map theme file in text editor",
            "debug_mode": "Enable detailed debug information while loading layers",
            "data_list_field": "Enter the path to the data list configuration file",
            "layer_list_field": "Enter the path to the layer list configuration file",
            "data_folder_field": "Enter the path to the data folder",
            "key1_field": "Enter the first key (e.g., code)",
            "key2_field": "Enter the second key (e.g., era)"
        }
        
        # Try to load tooltips from metadata.txt
        metadata_file = os.path.join(os.path.dirname(__file__), "metadata.txt")
        if os.path.exists(metadata_file):
            try:
                import configparser
                config = configparser.ConfigParser()
                config.read(metadata_file)
                if "tooltips" in config:
                    for key, value in config["tooltips"].items():
                        tooltips[key] = value
            except Exception:
                pass
        
        return tooltips
    
    def load_examples(self):
        """Load example values from metadata file"""
        examples = {
            "data_folder": "C:/Data/Project/Landsat",
            "code": "t55hfc",
            "era": "2425",
            "config_file": "layer_config.json",
            "json_path": "layers.json"
        }
        
        # Try to load examples from metadata.txt
        metadata_file = os.path.join(os.path.dirname(__file__), "metadata.txt")
        if os.path.exists(metadata_file):
            try:
                import configparser
                config = configparser.ConfigParser()
                config.read(metadata_file)
                if "examples" in config:
                    for key, value in config["examples"].items():
                        examples[key] = value
            except Exception:
                pass
        
        return examples
    
    def setup_ui(self):
        """Setup the dialog UI"""
        self.setWindowTitle("ProjectCraft")
        self.resize(600, 400)  # Slightly reduced height since we're consolidating
        
        # Main layout
        layout = QVBoxLayout()
        self.setLayout(layout)
        
        # Configuration group - containing all inputs
        config_group = QGroupBox("Configuration")
        config_layout = QFormLayout()
        config_group.setLayout(config_layout)
        
        # Data list config (was config_file)
        self.config_edit = QLineEdit(self.settings.get("config_file", self.examples.get('config_file', '')))
        self.config_edit.setPlaceholderText(f"Example: {self.examples.get('config_file')}")
        self.config_edit.setToolTip(self.tooltips.get("data_list_field"))
        config_button = QPushButton("Browse")
        config_button.clicked.connect(lambda: self.browse_file("config"))
        config_button.setToolTip(self.tooltips.get("config_file"))
        config_view_button = QPushButton("View")
        config_view_button.clicked.connect(lambda: self.view_file(self.config_edit.text()))
        config_view_button.setToolTip(self.tooltips.get("view_file"))
        data_list_layout = QHBoxLayout()
        data_list_layout.addWidget(self.config_edit, 1)  # 1 gives it stretch priority
        data_list_layout.addWidget(config_button)
        data_list_layout.addWidget(config_view_button)
        config_layout.addRow("Data list:", data_list_layout)
        
        # Data folder (MOVED BEFORE Layer list)
        self.folder_edit = QLineEdit(self.settings.get("data_folder", self.examples.get('data_folder', '')))
        self.folder_edit.setPlaceholderText(f"Example: {self.examples.get('data_folder')}")
        self.folder_edit.setToolTip(self.tooltips.get("data_folder_field"))
        folder_button = QPushButton("Browse")
        folder_button.clicked.connect(self.browse_folder)
        folder_button.setToolTip(self.tooltips.get("browse_folder"))
        folder_layout = QHBoxLayout()
        folder_layout.addWidget(self.folder_edit, 1)  # 1 gives it stretch priority
        folder_layout.addWidget(folder_button)
        config_layout.addRow("Data Folder:", folder_layout)
        
        # Layer list config (was json_path) - MOVED AFTER Data folder
        self.json_edit = QLineEdit(self.settings.get("json_path", ""))
        # Update placeholder to show it will be in the data folder by default
        self.json_edit.setPlaceholderText("Default: <data_folder>/layer_list.json")
        self.json_edit.setToolTip(self.tooltips.get("layer_list_field") + " (defaults to data_folder/layer_list.json)")
        json_button = QPushButton("Browse")
        json_button.clicked.connect(lambda: self.browse_file("json"))
        json_button.setToolTip(self.tooltips.get("json_selection"))
        json_view_button = QPushButton("View")
        json_view_button.clicked.connect(lambda: self.view_file(self.json_edit.text()))
        json_view_button.setToolTip(self.tooltips.get("view_file"))
        layer_list_layout = QHBoxLayout()
        layer_list_layout.addWidget(self.json_edit, 1)  # 1 gives it stretch priority
        layer_list_layout.addWidget(json_button)
        layer_list_layout.addWidget(json_view_button)
        config_layout.addRow("Layer list:", layer_list_layout)
        
        # Keys (moved from Input Data) - Now optional
        self.code_edit = QLineEdit(self.settings.get("code", self.examples.get('code', '')))
        self.code_edit.setPlaceholderText(f"Optional - Example: {self.examples.get('code')}")
        self.code_edit.setToolTip(self.tooltips.get("key1_field") + " (Optional - will use wildcards if not provided)")
        config_layout.addRow("Key 1 (optional):", self.code_edit)
        
        self.era_edit = QLineEdit(self.settings.get("era", self.examples.get('era', '')))
        self.era_edit.setPlaceholderText(f"Optional - Example: {self.examples.get('era')}")
        self.era_edit.setToolTip(self.tooltips.get("key2_field") + " (Optional - will use wildcards if not provided)")
        config_layout.addRow("Key 2 (optional):", self.era_edit)
        
        # Add configuration group to main layout
        layout.addWidget(config_group)
        
        # Main actions buttons row
        main_buttons_layout = QHBoxLayout()
        
        # Generate Layer List button
        self.generate_button = QPushButton("Generate Layer List")
        self.generate_button.clicked.connect(self.generate_json)
        self.generate_button.setToolTip(self.tooltips.get("generate_json"))
        main_buttons_layout.addWidget(self.generate_button)
        
        # Load Layers button
        self.load_button = QPushButton("Load Layers")
        self.load_button.clicked.connect(self.load_layers)
        self.load_button.setToolTip(self.tooltips.get("load_layers"))
        main_buttons_layout.addWidget(self.load_button)
        
        # Add main buttons to layout
        layout.addLayout(main_buttons_layout)
        
        # Map Themes group with simplified horizontal buttons
        theme_group = QGroupBox("Map Themes")
        theme_layout = QHBoxLayout()  # Changed to horizontal layout
        theme_group.setLayout(theme_layout)
        
        # Theme buttons directly in main UI, horizontally arranged
        theme_save_button = QPushButton("Save")
        theme_save_button.clicked.connect(self.save_themes)
        theme_save_button.setToolTip(self.tooltips.get("save_themes"))
        theme_layout.addWidget(theme_save_button)
        
        theme_load_button = QPushButton("Load")
        theme_load_button.clicked.connect(self.load_themes)
        theme_load_button.setToolTip(self.tooltips.get("load_themes"))
        theme_layout.addWidget(theme_load_button)
        
        theme_view_button = QPushButton("View")
        theme_view_button.clicked.connect(self.view_themes)
        theme_view_button.setToolTip(self.tooltips.get("view_themes"))
        theme_layout.addWidget(theme_view_button)
        
        # Add theme group to main layout
        layout.addWidget(theme_group)
        
        # Add debug mode checkbox at the bottom
        self.debug_checkbox = QCheckBox("Debug Mode")
        self.debug_checkbox.setChecked(self.settings.get("debug_mode", True))
        self.debug_checkbox.setToolTip(self.tooltips.get("debug_mode"))
        layout.addWidget(self.debug_checkbox)
        
        # Add debug window button
        self.debug_window_button = QPushButton("Open Debug Window")
        self.debug_window_button.clicked.connect(self.open_debug_window)
        layout.addWidget(self.debug_window_button)
        
        # Add spacer at the bottom to push everything up
        layout.addStretch()

    def get_default_json_path(self):
        """Get default JSON path based on data folder"""
        data_folder = expand_path(self.folder_edit.text())
        if not data_folder:
            return ""
        return os.path.join(data_folder, "layer_list.json")

    def update_json_path_from_folder(self):
        """Update JSON path when folder changes (if JSON path is empty)"""
        if not self.json_edit.text():
            # Only set default JSON path if the current one is empty
            default_json = self.get_default_json_path()
            if default_json:
                self.json_edit.setPlaceholderText(f"Default: {os.path.basename(default_json)}")

    def browse_folder(self):
        """Open file dialog to select a folder"""
        start_folder = expand_path(self.folder_edit.text()) or os.path.expanduser("~")
        
        folder = QFileDialog.getExistingDirectory(
            self,
            "Select Data Folder",
            start_folder
        )
        if folder:
            self.folder_edit.setText(compress_path(folder))
            # If JSON path is empty, update the placeholder to show new default
            if not self.json_edit.text():
                self.json_edit.setPlaceholderText(f"Default: {os.path.basename(self.get_default_json_path())}")
    
    def browse_file(self, file_type):
        """Open file dialog to select a file"""
        if file_type == "json":
            json_path = expand_path(self.json_edit.text())
            folder_path = expand_path(self.folder_edit.text())
            
            # If no JSON path is set, default to data_folder/layer_list.json
            default_json_path = json_path or os.path.join(folder_path or os.path.expanduser("~"), "layer_list.json")
            
            # Always use getSaveFileName for layer list since it can be a new file
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                "Select Layer List Configuration File",
                default_json_path,
                "JSON Files (*.json)"
            )
            if file_path:
                self.json_edit.setText(compress_path(file_path))
        elif file_type == "config":
            config_path = expand_path(self.config_edit.text())
            plugin_dir = os.path.dirname(os.path.abspath(__file__))
            
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "Select Data List Configuration File",
                config_path or os.path.join(plugin_dir, self.examples.get('config_file', 'layer_config.json')),
                "JSON Files (*.json)"
            )
            if file_path:
                self.config_edit.setText(compress_path(file_path))
    
    def view_file(self, file_path):
        """Open file in default text editor"""
        # Expand the path to handle environment variables
        expanded_path = expand_path(file_path)
        
        # Check if path is empty
        if not expanded_path:
            QMessageBox.warning(self, "Warning", 
                "Please enter a file path first before viewing.")
            return
        
        # Check if file exists
        if not os.path.exists(expanded_path):
            # Provide more helpful message, especially for JSON files
            if expanded_path.endswith('.json'):
                # If this is likely the output JSON file
                if self.folder_edit.text() and expanded_path.startswith(expand_path(self.folder_edit.text())):
                    QMessageBox.warning(self, "Warning", 
                        f"File does not exist yet:\n{expanded_path}\n\nYou need to generate the layer list first.")
                else:
                    QMessageBox.warning(self, "Warning", 
                        f"File does not exist yet:\n{expanded_path}")
            else:
                QMessageBox.warning(self, "Warning", 
                    f"File does not exist yet:\n{expanded_path}")
            return
        
        # Open file in default text editor
        QDesktopServices.openUrl(QUrl.fromLocalFile(expanded_path))
        debug_logger.info(f"Opened file in external viewer: {expanded_path}")

    def generate_json(self):
        """Generate JSON file using build_json.py"""
        try:
            # Save settings first
            self.save_settings()
            
            # Enable debug logging based on checkbox, but don't auto-open window
            debug_enabled = self.debug_checkbox.isChecked()
            debug_logger.enable(debug_enabled)
            
            # Get values and expand environment variables in paths
            folder = expand_path(self.folder_edit.text())
            code = self.code_edit.text()  # Now optional
            era = self.era_edit.text()    # Now optional
            json_path = expand_path(self.json_edit.text() or self.get_default_json_path())
            config_file = expand_path(self.config_edit.text())
            
            # Validate inputs - only folder is required now
            if not folder or not os.path.isdir(folder):
                QMessageBox.warning(self, "Error", "Please select a valid data folder")
                return
                
            # Make sure json_path has a valid directory
            if not json_path:
                json_path = os.path.join(folder, "layer_list.json")
                self.json_edit.setText(compress_path(json_path))
            
            # Check if debug window is already open, and clear it if it is
            if hasattr(self, 'debug_window') and self.debug_window.isVisible():
                self.debug_window.clear_logs()
            
            # Log start of process (will only appear in window if it's open)
            debug_logger.info("-------------- Starting Layer List Generation --------------")
            debug_logger.info(f"Data folder: {folder}")
            debug_logger.info(f"Code: {code or '(not provided - using wildcards)'}")
            debug_logger.info(f"Era: {era or '(not provided - using wildcards)'}")
            debug_logger.info(f"Output JSON: {json_path}")
            debug_logger.info(f"Config file: {config_file or 'using default'}")
            
            # Prepare command
            script_path = os.path.join(os.path.dirname(__file__), "build_json.py")
            
            # Use either subprocess or direct import based on context
            if self.iface:  # Running as plugin
                from .build_json import main as build_json_main
                # Set up debug mode in sys.argv
                sys.argv = [
                    "build_json.py",
                    "--folder", folder,
                    "--output", json_path
                ]
                
                # Only add code and era if provided
                if code:
                    sys.argv.extend(["--code", code])
                if era:
                    sys.argv.extend(["--era", era])
                
                if config_file:
                    sys.argv.extend(["--config", config_file])
                
                if debug_enabled:
                    sys.argv.append("--debug")
                
                # Run the function
                debug_logger.info("Starting layer list generation...")
                build_json_main()
                debug_logger.info("Layer list generation completed")
                QMessageBox.information(self, "Success", f"JSON file generated at:\n{json_path}")
            else:  # Running as standalone
                cmd = [
                    sys.executable,
                    script_path,
                    "--folder", folder,
                    "--output", json_path
                ]
                
                # Only add code and era if provided
                if code:
                    cmd.extend(["--code", code])
                if era:
                    cmd.extend(["--era", era])
                
                if config_file:
                    cmd.extend(["--config", config_file])
                
                if debug_enabled:
                    cmd.append("--debug")
                    
                debug_logger.info(f"Running command: {' '.join(cmd)}")
                
                # Run process and capture output
                process = subprocess.run(cmd, capture_output=True, text=True)
                
                # Log output if debug is enabled and window is open
                if debug_enabled:
                    if process.stdout:
                        for line in process.stdout.splitlines():
                            debug_logger.info(f"Output: {line}")
                    
                    if process.stderr:
                        for line in process.stderr.splitlines():
                            debug_logger.error(f"Error: {line}")
                
                # Show results
                if process.returncode == 0:
                    debug_logger.info("JSON generation completed successfully")
                    QMessageBox.information(self, "Success", f"JSON file generated at:\n{json_path}")
                    
                    # Try to load and display the JSON content for verification if debug enabled
                    if debug_enabled:
                        try:
                            if os.path.exists(json_path):
                                with open(json_path, 'r') as f:
                                    json_data = json.load(f)
                                    layer_count = len(json_data.get("layers", []))
                                    debug_logger.info(f"Generated JSON contains {layer_count} layers")
                                    
                                    if layer_count == 0:
                                        debug_logger.warning("No layers were found! Check your patterns and folder path.")
                        except Exception as e:
                            debug_logger.error(f"Failed to read generated JSON: {str(e)}")
                else:
                    debug_logger.error(f"JSON generation failed with return code: {process.returncode}")
                    QMessageBox.critical(self, "Error", f"Failed to generate JSON:\n{process.stderr}")
            
        except Exception as e:
            debug_logger.error(f"Error generating JSON: {str(e)}")
            QMessageBox.critical(self, "Error", f"An error occurred:\n{str(e)}")
            import traceback
            debug_logger.error(traceback.format_exc())

    def load_layers(self):
        """Load layers using add_layers_to_project.py"""
        try:
            # Save settings first
            self.save_settings()
            
            # Get debug setting
            debug_enabled = self.debug_checkbox.isChecked()
            debug_logger.enable(debug_enabled)
            
            # Get json path with environment variables expanded - use default if empty
            json_path = expand_path(self.json_edit.text() or self.get_default_json_path())
            
            # Check if debug window is already open, and clear it if it is
            if hasattr(self, 'debug_window') and self.debug_window.isVisible():
                self.debug_window.clear_logs()
            
            # Validate JSON path
            if not json_path or not os.path.exists(json_path):
                QMessageBox.warning(self, "Error", "JSON file does not exist. Generate it first.")
                return
                    
            # Set debug mode for the layer-loading module
            set_debug_mode(debug_enabled)
            
            # Load layers
            debug_logger.info("-------------- Starting to Load Layers --------------")
            add_layers_to_project(json_path)
            debug_logger.info("Layers loaded successfully!")
            QMessageBox.information(self, "Success", "Layers loaded successfully!")
            
        except Exception as e:
            debug_logger.error(f"Failed to load layers: {str(e)}")
            QMessageBox.critical(self, "Error", f"Failed to load layers:\n{str(e)}")
            import traceback
            debug_logger.error(traceback.format_exc())

    def load_settings(self):
        """Load settings from JSON file"""
        try:
            if os.path.exists(self.settings_file):
                with open(self.settings_file, 'r') as f:
                    return json.load(f)
            return {}
        except Exception:
            return {}
    
    def save_settings(self):
        """Save settings to JSON file"""
        settings = {
            "data_folder": self.folder_edit.text(),
            "code": self.code_edit.text(),
            "era": self.era_edit.text(),
            "json_path": self.json_edit.text(),
            "config_file": self.config_edit.text(),
            "debug_mode": self.debug_checkbox.isChecked()
        }
        
        try:
            with open(self.settings_file, 'w') as f:
                json.dump(settings, f, indent=2)
        except Exception as e:
            print(f"Error saving settings: {str(e)}")

    def save_themes(self):
        """Save themes to a file"""
        try:
            # Enable debug logger based on checkbox
            debug_enabled = self.debug_checkbox.isChecked()
            debug_logger.enable(debug_enabled)
            
            # Log action to debug window
            debug_logger.info("-------------- Starting to Save Map Themes --------------")
            
            # Call the standalone function
            success, message = standalone_save_themes(self)
            
            # Log result
            if success:
                debug_logger.info("Map themes saved successfully")
            else:
                debug_logger.error(f"Failed to save map themes: {message}")
        except Exception as e:
            debug_logger.error(f"Failed to save themes: {str(e)}")
            QMessageBox.critical(self, "Error", f"Failed to save themes: {str(e)}")
            import traceback
            debug_logger.error(traceback.format_exc())

    def load_themes(self):
        """Load themes from a file"""
        try:
            # Enable debug logger based on checkbox
            debug_enabled = self.debug_checkbox.isChecked()
            debug_logger.enable(debug_enabled)
            
            # Log action to debug window
            debug_logger.info("-------------- Starting to Load Map Themes --------------")
            
            # Call the standalone function
            success, message = standalone_load_themes(self)
            
            # Log result
            if success:
                debug_logger.info("Map themes loaded successfully")
            else:
                debug_logger.error(f"Failed to load map themes: {message}")
        except Exception as e:
            debug_logger.error(f"Failed to load themes: {str(e)}")
            QMessageBox.critical(self, "Error", f"Failed to load themes: {str(e)}")
            import traceback
            debug_logger.error(traceback.format_exc())

    def view_themes(self):
        """View theme file"""
        try:
            # Enable debug logger based on checkbox
            debug_enabled = self.debug_checkbox.isChecked()
            debug_logger.enable(debug_enabled)
            
            # Log action to debug window
            debug_logger.info("-------------- Opening Map Theme File --------------")
            
            # Call the standalone function
            success, message = standalone_view_themes(self)
            
            # Log result
            if not success:
                debug_logger.error(f"Failed to view theme file: {message}")
        except Exception as e:
            debug_logger.error(f"Failed to view theme file: {str(e)}")
            QMessageBox.critical(self, "Error", f"Failed to view theme file: {str(e)}")
            import traceback
            debug_logger.error(traceback.format_exc())
    
    def open_debug_window(self):
        """Open the debug window"""
        # Create as attribute if it doesn't exist
        if not hasattr(self, 'debug_window') or not self.debug_window.isVisible():
            self.debug_window = DebugWindow(self)
            # Show as non-modal window
            self.debug_window.setModal(False)
            self.debug_window.show()
            
            # Make sure window is visible and on top
            self.debug_window.activateWindow()
            self.debug_window.raise_()
            
            # Connect logger if not already connected
            try:
                debug_logger.log_message.disconnect(self.debug_window.add_log_message)
            except:
                pass
            debug_logger.log_message.connect(self.debug_window.add_log_message)
            
            # If debug mode is enabled, show any existing messages that might be in buffer
            if self.debug_checkbox.isChecked() and debug_logger.get_buffer():
                for message, level in debug_logger.get_buffer():
                    self.debug_window.add_log_message(message, level)
        else:
            # If window exists, bring it to front
            self.debug_window.activateWindow()
            self.debug_window.raise_()
            
        return self.debug_window


class LayerManager:
    """Main class for the Layer Manager"""
    
    def __init__(self, iface=None):
        self.iface = iface
        self.dialog = None
        self.settings_file = os.path.join(os.path.dirname(__file__), "plugin_settings.json")
    
    def run(self):
        """Run the layer manager dialog"""
        self.dialog = LayerManagerDialog(iface=self.iface, settings_file=self.settings_file)
        self.dialog.exec_()


def run_dialog():
    """Run the Layer Manager dialog directly (for use in scripts)"""
    dialog = LayerManagerDialog()
    return dialog.exec_()


# If run directly, show the dialog
if __name__ == "__main__":
    # This allows running the module directly for testing
    from qgis.PyQt.QtWidgets import QApplication
    app = QApplication(sys.argv)
    dialog = LayerManagerDialog()
    dialog.show()
    sys.exit(app.exec_())
