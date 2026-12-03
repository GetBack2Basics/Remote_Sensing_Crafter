# -*- coding: utf-8 -*-
"""
README.md editor for the ProjectCraft plugin
"""

import os
from qgis.PyQt.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
                                QTextEdit, QFileDialog, QMessageBox, QSplitter,
                                QLabel, QScrollArea, QWidget)
from qgis.PyQt.QtGui import QIcon, QFont, QTextCursor
from qgis.PyQt.QtCore import Qt, QUrl
from qgis.PyQt.QtWebKitWidgets import QWebView  # For markdown preview
from qgis.utils import iface

class ReadmeEditor(QDialog):
    """Dialog for viewing and editing the README.md file"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.readme_path = os.path.join(os.path.dirname(__file__), "README.md")
        self.setup_ui()
        self.load_readme()
    
    def setup_ui(self):
        """Setup the dialog UI"""
        self.setWindowTitle("ProjectCraft Documentation")
        self.setWindowIcon(QIcon(os.path.join(os.path.dirname(__file__), 'icon.png')))
        self.resize(900, 700)
        
        layout = QVBoxLayout()
        self.setLayout(layout)
        
        # Create splitter for editor and preview
        self.splitter = QSplitter(Qt.Horizontal)
        
        # Text editor
        self.text_edit = QTextEdit()
        self.text_edit.setAcceptRichText(False)  # Plain text to preserve markdown
        self.text_edit.textChanged.connect(self.update_preview)
        font = QFont("Courier New", 10)
        self.text_edit.setFont(font)
        self.splitter.addWidget(self.text_edit)
        
        try:
            # Preview panel - try to use QWebView if available
            self.preview = QWebView()
            self.preview.setMinimumWidth(400)
            self.splitter.addWidget(self.preview)
        except Exception:
            # Fallback to simple label if QWebView is not available
            self.preview = QLabel("Markdown preview not available")
            self.preview.setAlignment(Qt.AlignTop)
            self.preview.setWordWrap(True)
            
            # Wrap in scroll area
            scroll = QScrollArea()
            scroll.setWidget(self.preview)
            scroll.setWidgetResizable(True)
            self.splitter.addWidget(scroll)
        
        # Add splitter to layout
        layout.addWidget(self.splitter)
        
        # Button row
        button_layout = QHBoxLayout()
        
        # Save button
        self.save_button = QPushButton("Save")
        self.save_button.clicked.connect(self.save_readme)
        button_layout.addWidget(self.save_button)
        
        # File location
        self.file_label = QLabel(self.readme_path)
        self.file_label.setStyleSheet("color: gray; font-style: italic;")
        button_layout.addWidget(self.file_label)
        
        # Space between buttons
        button_layout.addStretch()
        
        # Close button
        self.close_button = QPushButton("Close")
        self.close_button.clicked.connect(self.accept)
        button_layout.addWidget(self.close_button)
        
        layout.addLayout(button_layout)
    
    def load_readme(self):
        """Load the README.md file into the text editor"""
        try:
            if os.path.exists(self.readme_path):
                with open(self.readme_path, 'r', encoding='utf-8') as f:
                    self.text_edit.setPlainText(f.read())
                self.text_edit.setDocumentTitle(self.readme_path)
                self.update_preview()
            else:
                self.text_edit.setPlainText("# ProjectCraft Documentation\n\nREADME.md file not found.")
                QMessageBox.warning(self, "Warning", f"README.md file not found at:\n{self.readme_path}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error loading README.md:\n{str(e)}")
            self.text_edit.setPlainText(f"# Error\n\nFailed to load README.md: {str(e)}")
    
    def update_preview(self):
        """Update the preview panel with rendered markdown"""
        try:
            # Get markdown content
            markdown_text = self.text_edit.toPlainText()
            
            if hasattr(self.preview, 'setHtml'):
                # Use QWebView for HTML rendering
                # Basic CSS for markdown styling
                css = """
                <style>
                body { font-family: Arial, sans-serif; line-height: 1.6; padding: 20px; }
                h1 { color: #2c3e50; border-bottom: 1px solid #eee; }
                h2 { color: #2980b9; margin-top: 24px; }
                h3 { color: #3498db; }
                code { background-color: #f8f8f8; padding: 2px 4px; border-radius: 3px; }
                pre { background-color: #f8f8f8; padding: 10px; border-radius: 4px; overflow-x: auto; }
                table { border-collapse: collapse; width: 100%; }
                th, td { border: 1px solid #ddd; padding: 8px; }
                th { background-color: #f2f2f2; }
                </style>
                """
                
                # Convert markdown to HTML (very simple implementation)
                html = css + "<body>"
                for line in markdown_text.split("\n"):
                    if line.startswith("# "):
                        html += f"<h1>{line[2:]}</h1>"
                    elif line.startswith("## "):
                        html += f"<h2>{line[3:]}</h2>"
                    elif line.startswith("### "):
                        html += f"<h3>{line[4:]}</h3>"
                    elif line.startswith("```"):
                        html += "<pre><code>"
                        html += line[3:] + "\n"
                    elif line.startswith("- "):
                        html += f"<ul><li>{line[2:]}</li></ul>"
                    else:
                        html += f"<p>{line}</p>"
                html += "</body>"
                
                self.preview.setHtml(html)
            else:
                # Fallback for simple label
                self.preview.setText("Preview not available")
        except Exception as e:
            if hasattr(self.preview, 'setHtml'):
                self.preview.setHtml(f"<h1>Error Rendering Preview</h1><p>{str(e)}</p>")
    
    def save_readme(self):
        """Save changes to the README.md file"""
        try:
            # Confirm overwrite if file exists
            if os.path.exists(self.readme_path):
                reply = QMessageBox.question(self, "Confirm Save", 
                    "Are you sure you want to save changes to README.md?",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                
                if reply == QMessageBox.No:
                    return
            
            # Save file
            with open(self.readme_path, 'w', encoding='utf-8') as f:
                f.write(self.text_edit.toPlainText())
            
            QMessageBox.information(self, "Success", "README.md saved successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error saving README.md:\n{str(e)}")


def open_readme_editor(iface):
    """Open the README editor dialog"""
    dialog = ReadmeEditor(iface.mainWindow())
    dialog.exec_()
