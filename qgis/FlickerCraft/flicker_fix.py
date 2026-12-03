"""Emergency helpers for the FlickerCraft available-layers list.

The original Flicker plugin shipped a separate ``flicker_fix`` module for
recovering from a blank or stale layer list. FlickerCraft keeps that entry
point so the existing dock buttons and menu actions continue to work.
"""

from __future__ import annotations

from qgis.core import QgsProject


def fix_layer_display(plugin_instance) -> bool:
    """Repopulate the available-layers list and refresh the canvas.

    Returns ``True`` when at least one item is available for display.
    """
    from .layer_widget_initializer import populate_available_layers_list

    populated = False
    try:
        populated = bool(populate_available_layers_list(plugin_instance))
    except Exception as exc:  # pragma: no cover - defensive QGIS guard
        print(f"FlickerCraft: layer-list refresh failed: {exc}")

    if not populated and getattr(plugin_instance, "available_layers_list", None):
        # Last-resort fallback: list the project's layers directly.
        try:
            plugin_instance.available_layers_list.clear()
            for layer in QgsProject.instance().mapLayers().values():
                plugin_instance.available_layers_list.addItem(layer.name())
            populated = plugin_instance.available_layers_list.count() > 0
        except Exception as exc:  # pragma: no cover - defensive QGIS guard
            print(f"FlickerCraft: fallback layer-list refresh failed: {exc}")

    if getattr(plugin_instance, "iface", None):
        canvas = plugin_instance.iface.mapCanvas()
        if canvas:
            canvas.refresh()

    return populated


def verify_widget_state(plugin_instance) -> bool:
    """Print a short diagnostic and return whether the widget looks usable."""
    widget = getattr(plugin_instance, "available_layers_list", None)
    if widget is None:
        print("FlickerCraft: available_layers_list is not initialized")
        return False

    count = widget.count()
    print(f"FlickerCraft: available_layers_list contains {count} item(s)")
    if count == 0:
        print("FlickerCraft: list is empty; run the layer refresh or check the project layers")
        return False
    return True
