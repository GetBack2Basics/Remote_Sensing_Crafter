"""
Simple script to open the debug window from QGIS Python console

Usage (from the QGIS Python console):
import sys
sys.path.append(r"<QGIS profile>/python/plugins/ProjectCraft")
from show_debug import show_debug_window
debug_window = show_debug_window()
"""

def show_debug_window():
    """Show the debug window and return its instance"""
    try:
        from debug_window import DebugWindow, debug_logger
        
        # Enable the logger
        debug_logger.enable(True)
        
        # Create and show a non-modal debug window
        debug_window = DebugWindow()
        debug_window.setModal(False)  
        debug_window.show()
        
        print("Debug window opened successfully")
        return debug_window
    except Exception as e:
        print(f"Error opening debug window: {str(e)}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    # Run when executed directly
    show_debug_window()
