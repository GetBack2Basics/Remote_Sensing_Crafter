# -*- coding: utf-8 -*-
"""
Debug window for displaying detailed information during layer processing
"""

import os
import sys
from qgis.PyQt.QtWidgets import (QDialog, QTextEdit, QPushButton, QVBoxLayout, 
                                QHBoxLayout, QCheckBox, QFileDialog, QTabWidget,
                                QWidget, QLabel, QSplitter)
from qgis.PyQt.QtGui import QFont, QTextCursor
from qgis.PyQt.QtCore import Qt, pyqtSignal, QObject

class DebugLogger(QObject):
    """
    Logger object that emits signals when log messages are added
    Can be used across the application to send messages to the debug window
    """
    log_message = pyqtSignal(str, str)  # message, level
    
    def __init__(self):
        super().__init__()
        self.enabled = False
        self.buffer = []
        self.max_buffer = 10000  # Maximum number of messages to keep in memory
        self.receivers_count = 0  # Track if anyone is listening to signals
    
    def enable(self, status=True):
        """Enable or disable the debug logger"""
        self.enabled = status
        
        # If disabled, clear buffer to save memory
        if not status:
            self.buffer = []
    
    def is_enabled(self):
        """Check if debug logging is enabled"""
        return self.enabled
    
    def log(self, message, level="INFO"):
        """Log a message with the specified level"""
        if not self.enabled:
            return
            
        # Store the message in the buffer
        self.buffer.append((message, level))
        if len(self.buffer) > self.max_buffer:
            self.buffer.pop(0)  # Remove oldest message if buffer is full
            
        # Only emit the signal if someone is listening (window is open)
        if self.receivers(self.log_message) > 0:
            self.log_message.emit(message, level)
    
    def info(self, message):
        """Log an info message"""
        self.log(message, "INFO")
    
    def warning(self, message):
        """Log a warning message"""
        self.log(message, "WARNING")
    
    def error(self, message):
        """Log an error message"""
        self.log(message, "ERROR")
    
    def pattern_match(self, pattern, matched_files, folder="", original_pattern=""):
        """Log pattern matching results in detail"""
        if not self.enabled:
            return
            
        self.log(f"Pattern: {pattern}", "PATTERN")
        
        if original_pattern and original_pattern != pattern:
            self.log(f"  Original pattern: {original_pattern}", "PATTERN")
        
        if folder:
            self.log(f"  Search folder: {folder}", "PATTERN")
            
        if matched_files:
            self.log(f"  ✅ MATCH: Found {len(matched_files)} matching files:", "MATCH")
            for idx, file in enumerate(matched_files[:5], 1):
                self.log(f"    {idx}. {os.path.basename(file)}", "MATCH")
            if len(matched_files) > 5:
                self.log(f"    ... and {len(matched_files) - 5} more files", "MATCH")
        else:
            self.log(f"  ❌ NO MATCH: No files matched this pattern", "NOMATCH")
            
            # List some files from the folder to help debugging
            if folder and os.path.exists(folder):
                try:
                    files_in_dir = os.listdir(folder)[:10]
                    if files_in_dir:
                        self.log(f"  Files in directory (sample):", "INFO")
                        for idx, file in enumerate(files_in_dir, 1):
                            self.log(f"    {idx}. {file}", "INFO")
                        if len(os.listdir(folder)) > 10:
                            self.log(f"    ... and {len(os.listdir(folder)) - 10} more files", "INFO")
                except Exception as e:
                    self.log(f"  Error listing directory contents: {str(e)}", "ERROR")
    
    def exclusion_match(self, file, pattern, matched):
        """Log exclusion pattern matching results"""
        if not self.enabled:
            return
            
        status = "EXCLUDED" if matched else "KEPT"
        icon = "🚫" if matched else "✅"
        level = "NOMATCH" if matched else "MATCH"
        
        self.log(f"  {icon} {status}: {os.path.basename(file)} ({pattern})", level)
    
    def get_buffer(self):
        """Return the current message buffer"""
        return self.buffer

    def clear_buffer(self):
        """Clear the message buffer"""
        self.buffer = []


# Create a singleton instance of the logger
debug_logger = DebugLogger()


class DebugWindow(QDialog):
    """Window for displaying debug information during layer processing"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        # Set window flags to allow staying on top without being modal
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self.setup_ui()
        
        # Connect to the debug logger
        try:
            debug_logger.log_message.disconnect(self.add_log_message)
        except:
            pass
        debug_logger.log_message.connect(self.add_log_message)
        
        # Load all existing messages from buffer
        self.load_from_buffer()
    
    def setup_ui(self):
        """Setup the debug window UI"""
        self.setWindowTitle("Layer Processing Debug")
        self.resize(900, 700)
        
        layout = QVBoxLayout()
        self.setLayout(layout)
        
        # Create tab widget
        self.tab_widget = QTabWidget()
        layout.addWidget(self.tab_widget)
        
        # Main log tab
        log_tab = QWidget()
        log_layout = QVBoxLayout(log_tab)
        
        # Debug text area
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setToolTip("Full log of all operations and debug information")
        font = QFont("Courier New", 9)
        self.text_edit.setFont(font)
        log_layout.addWidget(self.text_edit)
        
        # Pattern matching tab
        pattern_tab = QWidget()
        pattern_layout = QVBoxLayout(pattern_tab)
        
        # Help info
        help_label = QLabel("This tab shows pattern matching details including:")
        help_label.setWordWrap(True)
        pattern_layout.addWidget(help_label)
        
        help_info = QLabel(
            "• Original patterns from layer_config.json\n"
            "• Patterns with variables like [code] and [era] replaced\n"
            "• Search folder paths\n"
            "• Whether files matched each pattern\n"
            "• Details of matched and excluded files"
        )
        help_info.setWordWrap(True)
        pattern_layout.addWidget(help_info)
        
        # Pattern matching text area
        self.pattern_text = QTextEdit()
        self.pattern_text.setReadOnly(True)
        self.pattern_text.setToolTip("Focused view of pattern matching operations and results")
        self.pattern_text.setFont(font)
        pattern_layout.addWidget(self.pattern_text)
        
        # Add tabs
        self.tab_widget.addTab(log_tab, "Full Log")
        self.tab_widget.addTab(pattern_tab, "Pattern Matching")
        
        # Button row
        button_layout = QHBoxLayout()
        
        # Clear button
        clear_button = QPushButton("Clear")
        clear_button.setToolTip("Clear all log messages")
        clear_button.clicked.connect(self.clear_logs)
        button_layout.addWidget(clear_button)
        
        # Save button
        save_button = QPushButton("Save Log")
        save_button.setToolTip("Save the current log to a text file")
        save_button.clicked.connect(self.save_log)
        button_layout.addWidget(save_button)
        
        # Word wrap checkbox
        self.wrap_checkbox = QCheckBox("Word Wrap")
        self.wrap_checkbox.setToolTip("Toggle word wrapping in log display")
        self.wrap_checkbox.setChecked(True)
        self.wrap_checkbox.toggled.connect(self.toggle_word_wrap)
        button_layout.addWidget(self.wrap_checkbox)
        
        # Auto-scroll checkbox
        self.scroll_checkbox = QCheckBox("Auto-scroll")
        self.scroll_checkbox.setToolTip("Automatically scroll to show new log messages")
        self.scroll_checkbox.setChecked(True)
        button_layout.addWidget(self.scroll_checkbox)
        
        # Close button
        close_button = QPushButton("Close")
        close_button.setToolTip("Close the debug window")
        close_button.clicked.connect(self.accept)
        button_layout.addWidget(close_button)
        
        layout.addLayout(button_layout)
    
    def clear_logs(self):
        """Clear both text areas"""
        self.text_edit.clear()
        self.pattern_text.clear()
        
        # Process events to update UI
        from qgis.PyQt.QtCore import QCoreApplication
        QCoreApplication.processEvents()
    
    def add_log_message(self, message, level="INFO"):
        """Add a log message to the debug window"""
        # Define colors for different log levels
        colors = {
            "INFO": "black",
            "WARNING": "orange",
            "ERROR": "red",
            "PATTERN": "blue",
            "MATCH": "green",
            "NOMATCH": "darkred",
            "EXCLUDED": "purple"
        }
        
        # Get the color for this level
        color = colors.get(level, "black")
        
        # Format the message with color
        html = f"<span style='color: {color};'>{message}</span>"
        
        # Add to text edit
        self.text_edit.append(html)
        
        # Also add patterns, matches and exclusions to the pattern tab
        if level in ["PATTERN", "MATCH", "NOMATCH", "EXCLUDED"]:
            self.pattern_text.append(html)
        
        # Auto-scroll if enabled
        if self.scroll_checkbox.isChecked():
            cursor = self.text_edit.textCursor()
            cursor.movePosition(QTextCursor.End)
            self.text_edit.setTextCursor(cursor)
            
            pattern_cursor = self.pattern_text.textCursor()
            pattern_cursor.movePosition(QTextCursor.End)
            self.pattern_text.setTextCursor(pattern_cursor)
        
        # Process events to update UI
        from qgis.PyQt.QtCore import QCoreApplication
        QCoreApplication.processEvents()
    
    def toggle_word_wrap(self, enabled):
        """Toggle word wrap in the text edit"""
        if enabled:
            self.text_edit.setLineWrapMode(QTextEdit.WidgetWidth)
            self.pattern_text.setLineWrapMode(QTextEdit.WidgetWidth)
        else:
            self.text_edit.setLineWrapMode(QTextEdit.NoWrap)
            self.pattern_text.setLineWrapMode(QTextEdit.NoWrap)
    
    def save_log(self):
        """Save the debug log to a file"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Debug Log",
            os.path.expanduser("~/layer_debug_log.txt"),
            "Text Files (*.txt)"
        )
        
        if file_path:
            try:
                with open(file_path, 'w') as f:
                    # Save the selected tab content
                    if self.tab_widget.currentIndex() == 0:
                        f.write(self.text_edit.toPlainText())
                    else:
                        f.write(self.pattern_text.toPlainText())
                self.add_log_message(f"Log saved to: {file_path}", "INFO")
            except Exception as e:
                self.add_log_message(f"Error saving log: {str(e)}", "ERROR")
    
    def closeEvent(self, event):
        """Handle closing of the debug window"""
        # Disconnect from signals to avoid memory leaks
        try:
            debug_logger.log_message.disconnect(self.add_log_message)
        except:
            pass
        event.accept()

    def load_from_buffer(self):
        """Load all messages from the debug logger buffer"""
        self.clear_logs()  # Clear first
        for message, level in debug_logger.get_buffer():
            self.add_log_message(message, level)
