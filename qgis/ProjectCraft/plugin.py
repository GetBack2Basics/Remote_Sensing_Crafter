# -*- coding: utf-8 -*-
"""
Main plugin class for ProjectCraft
"""

import os
import configparser
from qgis.PyQt.QtWidgets import QAction, QMenu
from qgis.PyQt.QtGui import QIcon
from qgis.core import QgsProject, QgsApplication
from qgis.utils import iface  # Import iface for messageBar access

from .plugin_main import run_plugin, load_from_json

class ProjectCraftPlugin:
    """Main plugin class for ProjectCraft"""

    def __init__(self, iface):
        """Initialize the plugin instance"""
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        self.actions = []
        
        # Read menu group from metadata.txt with improved handling
        self.menu = self._read_menu_group_from_metadata()
        
        self.toolbar = self.iface.addToolBar("ProjectCraft")
        self.toolbar.setObjectName("ProjectCraft")

    def _read_menu_group_from_metadata(self):
        """Read the plugin_menu_group from metadata.txt"""
        metadata_file = os.path.join(self.plugin_dir, "metadata.txt")
        default_menu = "Remote Sensing Crafter"  # Default if not found
        
        if os.path.exists(metadata_file):
            try:
                # Use configparser with special handling for metadata.txt
                config = configparser.ConfigParser()
                config.read(metadata_file)
                
                # Check if general section exists and has plugin_menu_group
                if "general" in config and "plugin_menu_group" in config["general"]:
                    menu_group = config["general"]["plugin_menu_group"]
                    print(f"ProjectCraft: Using menu group '{menu_group}' from metadata.txt")
                    return menu_group
                else:
                    print(f"ProjectCraft: plugin_menu_group not found in metadata.txt, using '{default_menu}'")
            except Exception as e:
                print(f"ProjectCraft: Error reading metadata.txt: {str(e)}")
                if self.iface:
                    self.iface.messageBar().pushWarning(
                        "ProjectCraft", f"Error reading metadata.txt: {str(e)}"
                    )
        else:
            print(f"ProjectCraft: metadata.txt not found at {metadata_file}")
            
        return default_menu

    def add_action(self, icon_path, text, callback, enabled_flag=True, add_to_menu=True, add_to_toolbar=True, 
                   status_tip=None, whats_this=None, parent=None):
        """Add a toolbar icon to the toolbar"""
        icon = QIcon(icon_path) if icon_path else QIcon()
        action = QAction(icon, text, parent)
        action.triggered.connect(callback)
        action.setEnabled(enabled_flag)

        if status_tip is not None:
            action.setStatusTip(status_tip)

        if whats_this is not None:
            action.setWhatsThis(whats_this)

        if add_to_toolbar:
            self.toolbar.addAction(action)

        if add_to_menu:
            self.iface.addPluginToMenu(
                self.menu,
                action)

        self.actions.append(action)
        return action

    def initGui(self):
        """Create the menu entries and toolbar icons inside the QGIS GUI"""
        # Main action - show the plugin dialog
        icon_path = os.path.join(self.plugin_dir, 'icon.png')
        self.add_action(
            icon_path,
            text="ProjectCraft",
            callback=lambda: run_plugin(self.iface),
            parent=self.iface.mainWindow(),
            status_tip="Open ProjectCraft dialog")
        
        # Add help action with ? icon
        help_icon_path = os.path.join(self.plugin_dir, 'icon.png')
        self.add_action(
            help_icon_path,
            text="Help",
            callback=self.open_readme_editor,
            parent=self.iface.mainWindow(),
            status_tip="View/Edit plugin documentation",
            add_to_toolbar=True)  # Add to toolbar as well as menu

    def unload(self):
        """Removes the plugin menu item and icon from QGIS GUI"""
        for action in self.actions:
            self.iface.removePluginMenu(
                self.menu,
                action)
            self.iface.removeToolBarIcon(action)
        
        # Remove the toolbar
        del self.toolbar

    def run(self):
        """Run the plugin dialog"""
        run_plugin(self.iface)
        
    def open_readme_editor(self):
        """Open the README.md file in an editor window"""
        from .readme_editor import open_readme_editor
        open_readme_editor(self.iface)
