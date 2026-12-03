import os
import configparser
import re

def get_portable_path(path):
    """Convert absolute path to portable path using environment variables"""
    # Common environment variables to check
    env_vars = {
        'APPDATA': os.environ.get('APPDATA', ''),
        'USERPROFILE': os.environ.get('USERPROFILE', ''),
        'HOMEDRIVE': os.environ.get('HOMEDRIVE', ''),
        'HOMEPATH': os.environ.get('HOMEPATH', ''),
        'ProgramFiles': os.environ.get('ProgramFiles', ''),
        'ProgramFiles(x86)': os.environ.get('ProgramFiles(x86)', ''),
        'ProgramData': os.environ.get('ProgramData', ''),
        'PUBLIC': os.environ.get('PUBLIC', ''),
        'TEMP': os.environ.get('TEMP', ''),
        'TMP': os.environ.get('TMP', '')
    }
    
    # Sort by length descending so longer paths are replaced first
    sorted_vars = sorted(env_vars.items(), key=lambda x: len(x[1]), reverse=True)
    
    result = path
    for var_name, var_value in sorted_vars:
        if var_value and path.startswith(var_value):
            result = path.replace(var_value, f"%{var_name}%")
            break
    
    return result

def expand_portable_path(path):
    """Expand a portable path with environment variables to an absolute path"""
    # First try the built-in expandvars method
    expanded_path = os.path.expandvars(path)
    
    # If path still contains environment variables (expandvars didn't resolve them),
    # try manual expansion for common problematic cases
    if "%" in expanded_path:
        # Handle any remaining environment variables manually
        pattern = r"%([^%]+)%"
        matches = re.findall(pattern, expanded_path)
        
        for var_name in matches:
            if var_name in os.environ:
                expanded_path = expanded_path.replace(f"%{var_name}%", os.environ[var_name])
    
    return expanded_path

def get_map_themes():
    """Get all map themes in the current project
    
    Returns:
        List of map theme names
    """
    from qgis.core import QgsProject
    
    # Get the map theme collection
    theme_collection = QgsProject.instance().mapThemeCollection()
    
    # Return list of theme names
    return theme_collection.mapThemes()

def get_layer_tree_groups(root_group=None):
    """Get all layer groups in the layer tree
    
    Args:
        root_group: The root group to start from. If None, uses project root.
        
    Returns:
        List of QgsLayerTreeGroup objects
    """
    from qgis.core import QgsProject, QgsLayerTreeGroup
    
    if root_group is None:
        root_group = QgsProject.instance().layerTreeRoot()
        
    groups = []
    
    # Add the current group if it's not the root
    if root_group != QgsProject.instance().layerTreeRoot():
        groups.append(root_group)
        
    # Recursively add all child groups
    for child in root_group.children():
        if isinstance(child, QgsLayerTreeGroup):
            groups.extend(get_layer_tree_groups(child))
            
    return groups

def is_group(item):
    """Check if an item is a layer group
    
    Args:
        item: The item to check
        
    Returns:
        bool: True if the item is a group, False otherwise
    """
    from qgis.core import QgsLayerTreeGroup
    return isinstance(item, QgsLayerTreeGroup)

def get_shortcut_key(index):
    """Get shortcut key for an index (1-9 only)
    
    Args:
        index: The 0-based index in the sequence
        
    Returns:
        str: The shortcut key (1-9) or None if index is out of range
    """
    # Only use numbers 1-9 for the first 9 indices
    if 0 <= index < 9:
        return str(index + 1)
    return None

def get_shortcut_display(index):
    """Get a display string for the shortcut
    
    Args:
        index: The 0-based index in the sequence
        
    Returns:
        str: The shortcut display string (e.g., "Alt+1")
    """
    key = get_shortcut_key(index)
    if key:
        return f"Alt+{key}"
    return ""

class MetadataReader:
    """Utility class to read metadata from metadata.txt file"""

    def __init__(self, plugin_dir=None):
        """Initialize with plugin directory path"""
        if plugin_dir is None:
            # Get the directory of the current file
            plugin_dir = os.path.dirname(os.path.abspath(__file__))
        
        self.metadata_file = os.path.join(plugin_dir, 'metadata.txt')
        self.config = configparser.ConfigParser()
        self.read_metadata()

    def read_metadata(self):
        """Read the metadata file"""
        self.config.read(self.metadata_file)
    
    def get_version(self):
        """Get plugin version"""
        return self.config.get('general', 'version', fallback='Unknown')
    
    def get_menu_group(self):
        """Get plugin menu group"""
        return self.config.get('general', 'plugin_menu_group', fallback='Plugins')
    
    def get_tooltip(self, key):
        """Get tooltip text by key"""
        if self.config.has_section('tooltips'):
            return self.config.get('tooltips', key, fallback='')
        return ''
