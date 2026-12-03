# -------------------------------------------------------------
# build_json.py
#
# This script uses a configuration file to define layer patterns and properties
# -------------------------------------------------------------

import argparse
import glob
import json
import os
import re
import fnmatch
from pathlib import Path
import platform

# Import the debug logger if available
try:
    from .debug_window import debug_logger
except ImportError:
    try:
        from debug_window import debug_logger
    except ImportError:
        # Create a minimal fallback logger
        class FallbackLogger:
            def __init__(self):
                self.enabled = False
            def enable(self, status=True): self.enabled = status
            def is_enabled(self): return self.enabled
            def log(self, *args, **kwargs): pass
            def info(self, *args, **kwargs): pass
            def warning(self, *args, **kwargs): pass
            def error(self, *args, **kwargs): pass
            def pattern_match(self, *args, **kwargs): pass
            def exclusion_match(self, *args, **kwargs): pass
        debug_logger = FallbackLogger()

# Import the path utilities
try:
    from .path_utils import normalize_path, convert_to_platform_path
except ImportError:
    try:
        from path_utils import normalize_path, convert_to_platform_path
    except ImportError:
        # Fallback implementations if path_utils module is not available
        def normalize_path(path):
            if not path:
                return path
            expanded_path = os.path.expandvars(path)
            if not os.path.isabs(expanded_path):
                plugin_dir = os.path.dirname(os.path.abspath(__file__))
                expanded_path = os.path.join(plugin_dir, expanded_path)
            return os.path.normpath(expanded_path)

        def convert_to_platform_path(path):
            return path.replace('/', os.sep) if os.sep == '\\' else path

def replace_variables(pattern, code=None, era=None):
    """Replace [code] and [era] variables in pattern string if provided"""
    result = pattern
    if code is not None and '[code]' in result:
        result = result.replace('[code]', code)
    elif '[code]' in result:
        result = result.replace('[code]', '*')  # Use wildcard if code not provided
    
    if era is not None and '[era]' in result:
        result = result.replace('[era]', era)
    elif '[era]' in result:
        result = result.replace('[era]', '*')  # Use wildcard if era not provided
    
    return result

def expand_path(path):
    """
    Expand any environment variables in a path and return the absolute path.
    Useful for converting %appdata% to the actual path on Windows.
    """
    return normalize_path(path)

def main():
    parser = argparse.ArgumentParser(description="Build JSON for layers with group names.")
    parser.add_argument("--folder", required=True, help="Folder with input data & QML files")
    parser.add_argument("--code", help="Code pattern, e.g. t55hfc (optional)")
    parser.add_argument("--era", help="Era pattern, e.g. 2425 (optional)")
    parser.add_argument("--output", required=False, help="Path to output JSON file (defaults to folder/layer_list.json)")
    parser.add_argument("--config", help="Path to layer configuration JSON file")
    parser.add_argument("--debug", action="store_true", help="Enable debug output")
    args = parser.parse_args()

    # Enable debug logger if requested
    debug_logger.enable(args.debug)
    
    # Process paths to expand environment variables
    folder_path = expand_path(args.folder)
    
    # Set default output path if not provided
    if not args.output:
        output_json = os.path.join(folder_path, "layer_list.json")
        debug_logger.info(f"No output path provided, defaulting to: {output_json}")
    else:
        output_json = expand_path(args.output)
        
        # If output doesn't include directory path, put it in the data folder
        if os.path.dirname(output_json) == '':
            output_json = os.path.join(folder_path, output_json)
            debug_logger.info(f"Output path has no directory, using data folder: {output_json}")
    
    config_path = expand_path(args.config) if args.config else None
    
    # Print command line arguments for verification
    if args.debug:
        debug_logger.info("Command line arguments:")
        debug_logger.info(f"  folder: {folder_path} (original: {args.folder})")
        debug_logger.info(f"  code: {args.code if args.code else '(not provided, using wildcards)'}")
        debug_logger.info(f"  era: {args.era if args.era else '(not provided, using wildcards)'}")
        debug_logger.info(f"  output: {output_json} (original: {args.output or 'not provided, using default'})")
        debug_logger.info(f"  config: {config_path} (original: {args.config})")
        debug_logger.info(f"  debug: {args.debug}")

    # Use expanded paths for the rest of the function
    code = args.code
    era = args.era
    
    # Add a visual separator to make it easier to see where processing starts
    debug_logger.info("===================================================")
    debug_logger.info("-------------- Layer Generation Started --------------")
    debug_logger.info("===================================================")
    debug_logger.info(f"Data folder: {folder_path}")
    debug_logger.info(f"Code: {code if code else '(not provided, using wildcards)'}")
    debug_logger.info(f"Era: {era if era else '(not provided, using wildcards)'}")
    debug_logger.info(f"Output JSON: {output_json}")
    
    # If config file is not provided, use default from plugin directory
    if not args.config:
        # Get the directory where this script is located
        script_dir = os.path.dirname(os.path.abspath(__file__))
        config_file = os.path.join(script_dir, "layer_config.json")
    else:
        config_file = args.config
    
    debug_logger.info(f"Using configuration file: {config_file}")
    
    # Check if config file exists
    if not os.path.exists(config_file):
        debug_logger.error(f"Configuration file not found: {config_file}")
        print(f"Error: Configuration file not found: {config_file}")
        return

    # Check if data folder exists
    if not os.path.exists(folder_path):
        debug_logger.error(f"Data folder does not exist: {folder_path}")
        print(f"Error: Data folder does not exist: {folder_path}")
        return
    
    # List contents of data folder for debugging with more details
    if debug_logger.is_enabled():
        debug_logger.info("Data folder contents (showing first 10 items):")
        try:
            files_in_folder = os.listdir(folder_path)
            debug_logger.info(f"Total items in folder: {len(files_in_folder)}")
            
            for i, item in enumerate(files_in_folder[:10], 1):
                item_path = os.path.join(folder_path, item)
                item_type = "Folder" if os.path.isdir(item_path) else "File"
                size = ""
                if os.path.isfile(item_path):
                    try:
                        size = f" ({os.path.getsize(item_path) / (1024*1024):.2f} MB)"
                    except:
                        pass
                debug_logger.info(f"  {i}. {item} ({item_type}{size})")
            if len(files_in_folder) > 10:
                debug_logger.info(f"  ... and {len(files_in_folder) - 10} more items")
                
            # Group files by extension to help with debugging
            extensions = {}
            for item in files_in_folder:
                if os.path.isfile(os.path.join(folder_path, item)):
                    ext = os.path.splitext(item)[1].lower() or "(no extension)"
                    if ext not in extensions:
                        extensions[ext] = 0
                    extensions[ext] += 1
            
            if extensions:
                debug_logger.info("File types in folder:")
                for ext, count in sorted(extensions.items()):
                    debug_logger.info(f"  {ext}: {count} files")
                    
        except Exception as e:
            debug_logger.error(f"Error listing folder contents: {str(e)}")

    # Load configuration with better error handling
    try:
        with open(config_file, 'r') as f:
            config_content = f.read()
            try:
                config = json.loads(config_content)
                debug_logger.info(f"Configuration loaded successfully from {config_file}")
            except json.JSONDecodeError as je:
                # Improved error message with line and column information
                error_msg = f"JSON syntax error in configuration file ({config_file}):\n"
                error_msg += f"Error at line {je.lineno}, column {je.colno}: {je.msg}"
                
                # Try to display the problematic line with a pointer to the error
                lines = config_content.splitlines()
                if 0 <= je.lineno-1 < len(lines):
                    error_line = lines[je.lineno-1]
                    error_msg += f"\n\nProblematic line:\n{error_line}\n"
                    error_msg += " " * (je.colno-1) + "^"
                
                debug_logger.error(error_msg)
                print(f"Error: {error_msg}")
                return
    except Exception as e:
        error_msg = f"Error loading configuration file: {str(e)}"
        debug_logger.error(error_msg)
        print(error_msg)
        return
    
    # Ensure layer_configs key exists
    if "layer_configs" not in config:
        error_msg = "Configuration file does not contain 'layer_configs' key"
        debug_logger.error(error_msg)
        print(f"Error: {error_msg}")
        return
    
    debug_logger.info(f"Found {len(config['layer_configs'])} layer configurations")
    
    layers_list = []

    def add_layer(data_file, qml_file, layer_name, group_name):
        """
        Appends one layer entry with group_name (comma-separated for nested groups).
        """
        # Convert paths to platform-specific format for correct file access
        data_file = convert_to_platform_path(data_file)
        if qml_file:
            qml_file = convert_to_platform_path(qml_file)
            
        layers_list.append({
            "data_file": data_file,
            "qml_file": qml_file if qml_file else None,
            "layer_name": layer_name,
            "group_name": group_name
        })
        debug_logger.info(f"Added layer: {layer_name} from {os.path.basename(data_file)}")

    # Process each layer configuration
    for idx, layer_config in enumerate(config["layer_configs"], 1):
        try:
            debug_logger.info(f"Processing layer config #{idx}")
            
            # Get configuration properties with defaults if not specified
            pattern = layer_config.get("pattern", "")
            if not pattern:
                debug_logger.warning(f"Layer config #{idx} has no pattern, skipping")
                continue
                
            # Process pattern
            original_pattern = pattern
            pattern = replace_variables(pattern, code, era)
            qml = layer_config.get("qml")
            layer_name = layer_config.get("layer_name", os.path.basename(pattern))
            group_name = layer_config.get("group_name", "")
            take_first = layer_config.get("take_first", False)
            exclusions = layer_config.get("exclusions", [])
            
            debug_logger.info(f"Layer '{layer_name}', Pattern: '{pattern}'")
            debug_logger.info(f"Original pattern: {original_pattern}")
            debug_logger.info(f"Variables: code={code if code else '(not provided)'}, era={era if era else '(not provided)'}")
            
            # Remove the unreplaced variables check since we now replace them with wildcards
            # No need to skip layer configurations anymore
            
            if qml:
                debug_logger.info(f"QML style: {qml}")
            if group_name:
                debug_logger.info(f"Group: {group_name}")
            if take_first:
                debug_logger.info("Mode: Take first match only")
            
            # Replace variables in exclusion patterns
            original_exclusions = exclusions.copy()
            exclusions = [replace_variables(excl, code, era) for excl in exclusions]
            if exclusions:
                debug_logger.info(f"Exclusions: {', '.join(exclusions)}")
                for i, (orig, expanded) in enumerate(zip(original_exclusions, exclusions)):
                    if orig != expanded:
                        debug_logger.info(f"  Original exclusion {i+1}: {orig} -> {expanded}")
            
            # Prepare QML path
            qml_path = os.path.join(folder_path, qml) if qml else None
            if qml_path:
                if os.path.exists(qml_path):
                    debug_logger.info(f"QML exists: {qml_path}")
                else:
                    debug_logger.warning(f"QML does not exist: {qml_path}")
            
            # Find matching files
            pattern_path = os.path.join(folder_path, pattern)
            debug_logger.info(f"Searching for: {pattern_path}")
            matching_files = glob.glob(pattern_path)
            
            # Log pattern match results with enhanced debug info
            debug_logger.pattern_match(pattern, matching_files, folder_path, original_pattern)
            
            # Filter out excluded files
            filtered_files = []
            for f in matching_files:
                excluded = False
                basename = os.path.basename(f)
                for excl in exclusions:
                    if fnmatch.fnmatch(basename.lower(), excl.lower()):
                        excluded = True
                        debug_logger.exclusion_match(f, excl, True)
                        break
                if not excluded:
                    filtered_files.append(f)
                    if debug_logger.is_enabled():
                        debug_logger.exclusion_match(f, "all exclusions", False)
            
            # Sort files
            filtered_files.sort()
            
            debug_logger.info(f"Found {len(filtered_files)} matching files after exclusions")
            
            # Handle date extraction pattern for sentinel images
            if "date_extraction" in layer_config and filtered_files:
                date_config = layer_config["date_extraction"]
                regex_pattern = replace_variables(date_config["regex"], code, era)
                sort_order = date_config.get("sort", "desc")
                first_name = date_config.get("first_name", "Current_Image")
                others_name = date_config.get("others_name", "Old_Image")
                use_numbering = date_config.get("use_numbering", True)
                
                debug_logger.info(f"Date extraction: regex={regex_pattern}, sort={sort_order}")
                debug_logger.info(f"First name: {first_name}, Others name: {others_name}")
                
                # Extract dates and sort
                dated_files = []
                for f in filtered_files:
                    basename = os.path.basename(f)
                    m = re.search(regex_pattern, basename, re.IGNORECASE)
                    if m:
                        date_val = int(m.group(1))
                        dated_files.append((f, date_val))
                        debug_logger.info(f"Date extracted: {basename} -> {date_val}")
                    else:
                        debug_logger.warning(f"Date extraction failed for: {basename}")
                
                # Sort by date
                if sort_order.lower() == "desc":
                    dated_files.sort(key=lambda x: x[1], reverse=True)
                else:
                    dated_files.sort(key=lambda x: x[1])
                
                # Add layers with appropriate names
                if dated_files:
                    # First file
                    debug_logger.info(f"Adding first dated file as: {first_name}")
                    add_layer(dated_files[0][0], qml_path, first_name, group_name)
                    
                    # Remaining files
                    for idx, (file_path, date_val) in enumerate(dated_files[1:], start=1):
                        # Use numbering only if specified in the config
                        if use_numbering:
                            layer_name = f"{others_name}{idx}"
                        else:
                            layer_name = others_name
                        debug_logger.info(f"Adding dated file {idx} as: {layer_name}")
                        add_layer(file_path, qml_path, layer_name, group_name)
                else:
                    debug_logger.warning("No files after date extraction")
                        
            # Handle normal layer configurations
            elif take_first and filtered_files:
                # Only take first file
                debug_logger.info(f"Taking first file: {os.path.basename(filtered_files[0])}")
                add_layer(filtered_files[0], qml_path, layer_name, group_name)
                if len(filtered_files) > 1:
                    debug_logger.info(f"Ignored {len(filtered_files) - 1} additional matches")
            else:
                # Add all matching files
                for idx, f in enumerate(filtered_files, 1):
                    debug_logger.info(f"Adding file {idx}/{len(filtered_files)}: {os.path.basename(f)}")
                    
                    # Additional debug for raster files
                    ext = os.path.splitext(f)[1].lower()
                    if ext in ['.img', '.tif', '.tiff', '.png', '.jpg']:
                        debug_logger.info(f"Detected RASTER file: {f} with extension {ext}")
                    
                    add_layer(f, qml_path, layer_name, group_name)
                    
        except Exception as e:
            error_msg = f"Error processing layer configuration: {str(e)}"
            debug_logger.error(error_msg)
            print(error_msg)
            import traceback
            debug_logger.error(traceback.format_exc())

    # Write JSON
    debug_logger.info(f"Writing JSON with {len(layers_list)} layers to: {output_json}")
    
    # Before writing the JSON, do a final check on what layers were found
    if layers_list:
        debug_logger.info("Final layer list contains:")
        for i, layer in enumerate(layers_list):
            file_ext = os.path.splitext(layer['data_file'])[1].lower()
            debug_logger.info(f"  {i+1}. {os.path.basename(layer['data_file'])} ({file_ext}) - {layer['layer_name']}")
    else:
        debug_logger.warning("No layers were added to the final list!")

    # Make sure the output directory exists
    output_dir = os.path.dirname(output_json)
    if not os.path.exists(output_dir):
        try:
            os.makedirs(output_dir)
            debug_logger.info(f"Created output directory: {output_dir}")
        except Exception as e:
            debug_logger.error(f"Failed to create output directory: {str(e)}")
            print(f"Error: Failed to create output directory: {str(e)}")
            return
    
    output_data = {"layers": layers_list}
    try:
        with open(output_json, 'w') as out:
            json.dump(output_data, out, indent=2)
        debug_logger.info(f"JSON written successfully to: {output_json}")
        # Print an extra-obvious message about where the file was saved
        print(f"\nJSON SAVED TO: {output_json}\n")
    except Exception as e:
        debug_logger.error(f"Error writing JSON: {str(e)}")
    
    debug_logger.info("Layer list generation completed")
    if layers_list:
        layer_names = [l['layer_name'] for l in layers_list]
        debug_logger.info(f"Found {len(layers_list)} layers: {', '.join(layer_names)}")
    else:
        debug_logger.warning("No layers were found!")
    
    print(f"JSON written to: {output_json}")
    if layers_list:
        print(f"Found {len(layers_list)} layers: {', '.join([l['layer_name'] for l in layers_list])}")
    else:
        print("Warning: No layers were found!")
    debug_logger.info("-------------- Layer Generation Finished --------------")

if __name__ == "__main__":
    main()
