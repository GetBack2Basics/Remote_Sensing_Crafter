# -*- coding: utf-8 -*-
"""
ProjectCraft Plugin - Manages layers in QGIS projects based on configuration.
"""


def classFactory(iface):
    """Load the ProjectCraft plugin class.

    :param iface: A QGIS interface instance.
    :type iface: QgsInterface
    """
    from .plugin import ProjectCraftPlugin
    return ProjectCraftPlugin(iface)
