def classFactory(iface):
    """Load the MarkerCraft plugin.

    :param iface: A QGIS interface instance.
    :type iface: QgsInterface
    """
    from . import plugin_main
    return plugin_main.MarkerCraftPlugin(iface)
