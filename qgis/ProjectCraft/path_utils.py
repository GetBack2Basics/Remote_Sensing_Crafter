"""
Path utilities for cross-platform path handling
"""

import os
import platform
import re
from pathlib import Path

def normalize_path(path):
    """
    Normalize a path to the current platform's preferred format.
    This handles:
    1. Converting backslashes to forward slashes (or vice versa based on platform)
    2. Expanding environment variables
    3. Converting to absolute path if needed
    
    Args:
        path (str): Path to normalize
        
    Returns:
        str: Normalized path
    """
    if not path:
        return path
    
    # First expand any environment variables
    path = os.path.expandvars(path)
    
    # Handle ~/ expansion for home directory
    if path.startswith("~"):
        path = os.path.expanduser(path)
    
    # Use pathlib for robust path handling
    path_obj = Path(path)
    
    # Convert to absolute path if it's not already
    if not path_obj.is_absolute():
        # Get plugin directory as base for relative paths
        plugin_dir = os.path.dirname(os.path.abspath(__file__))
        path_obj = Path(plugin_dir) / path_obj
    
    # Convert to platform-specific format
    return str(path_obj)

def convert_to_platform_path(path):
    """
    Convert a path to the current platform's preferred format.
    Windows: C:\\Users\\name\\file.txt
    Unix: /home/name/file.txt
    
    Args:
        path (str): Path to convert
        
    Returns:
        str: Platform-appropriate path
    """
    if not path:
        return path
        
    # Use os.sep to get platform-specific separator
    normalized = path.replace('\\', '/') # First normalize to forward slashes
    
    # Only convert if platform uses backslashes (Windows)
    if os.sep == '\\':
        normalized = normalized.replace('/', '\\')
        
    return normalized

def make_portable_path(path):
    """
    Make a path more portable by:
    1. Converting to forward slashes (works on all platforms)
    2. Using environment variables when possible
    3. Making it relative to plugin directory when appropriate
    
    Args:
        path (str): Path to convert
        
    Returns:
        str: More portable path
    """
    if not path:
        return path
        
    # Always use forward slashes for JSON
    portable_path = path.replace('\\', '/')
    
    # Replace common path prefixes with environment variables
    system = platform.system()
    if system == 'Windows':
        # Windows environment variables
        userprofile = os.path.expandvars('%USERPROFILE%').replace('\\', '/')
        appdata = os.path.expandvars('%APPDATA%').replace('\\', '/')
        
        if portable_path.startswith(userprofile):
            portable_path = portable_path.replace(userprofile, '%USERPROFILE%')
        elif portable_path.startswith(appdata):
            portable_path = portable_path.replace(appdata, '%APPDATA%')
    else:
        # Unix-like environment variables
        home = os.path.expandvars('$HOME').replace('\\', '/')
        
        if portable_path.startswith(home):
            portable_path = portable_path.replace(home, '$HOME')
    
    return portable_path

def get_platform_info():
    """
    Get information about the current platform.
    
    Returns:
        dict: Platform information
    """
    return {
        'system': platform.system(),
        'path_separator': os.sep,
        'line_separator': os.linesep,
        'case_sensitive': (platform.system() != 'Windows')
    }
