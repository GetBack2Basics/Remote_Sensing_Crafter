"""
Helper module for reading metadata information for the GridCraft plugin.
"""
import os
import configparser

def get_metadata_path():
    """Return the path to the metadata.txt file"""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "metadata.txt")

def read_metadata():
    """Read and return the metadata as a ConfigParser object"""
    metadata_path = get_metadata_path()
    config = configparser.ConfigParser()
    
    if os.path.exists(metadata_path):
        config.read(metadata_path)
    
    return config

def get_version():
    """Get plugin version from metadata"""
    config = read_metadata()
    try:
        return config.get('general', 'version')
    except (configparser.NoSectionError, configparser.NoOptionError):
        return "1.0"

def get_description():
    """Get plugin description from metadata"""
    config = read_metadata()
    try:
        return config.get('general', 'description')
    except (configparser.NoSectionError, configparser.NoOptionError):
        return "Create a reference grid from a raster layer"

def get_help_text(key, default=""):
    """Get help text for specific UI elements from metadata.txt"""
    config = read_metadata()
    try:
        return config.get('help', key)
    except (configparser.NoSectionError, configparser.NoOptionError):
        return default

def get_plugin_name():
    """Get plugin name from metadata"""
    config = read_metadata()
    try:
        return config.get('general', 'name')
    except (configparser.NoSectionError, configparser.NoOptionError):
        return "GridCraft"
