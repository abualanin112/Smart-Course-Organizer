from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, 
    QPushButton, QComboBox, QTextEdit, QDialogButtonBox,
    QWidget, QMessageBox
)
from PySide6.QtCore import Qt
from infra.config import ConfigManager

class AddLessonDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Lesson Placeholder")
        
        layout = QVBoxLayout(self)
        
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Lesson Title")
        layout.addWidget(QLabel("Title:"))
        layout.addWidget(self.name_edit)
        
        self.ext_combo = QComboBox()
        self.ext_combo.addItems([".mp4", ".mkv", ".avi", ".mov"])
        layout.addWidget(QLabel("Extension:"))
        layout.addWidget(self.ext_combo)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_data(self):
        return self.name_edit.text(), self.ext_combo.currentText()

class RulesDialog(QDialog):
    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Cleaning Rules")
        self.config = config
        
        layout = QVBoxLayout(self)
        
        # Junk Patterns
        layout.addWidget(QLabel("Junk Patterns (Regex, one per line):"))
        self.junk_edit = QTextEdit()
        patterns = self.config.get("cleaning.junk_patterns", [])
        self.junk_edit.setPlainText("\n".join(patterns))
        layout.addWidget(self.junk_edit)
        
        # Templates
        layout.addWidget(QLabel("Naming Template:"))
        self.template_edit = QLineEdit()
        self.template_edit.setText(self.config.get("naming.default_template", ""))
        layout.addWidget(self.template_edit)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def save(self):
        patterns = [line for line in self.junk_edit.toPlainText().split('\n') if line.strip()]
        self.config.set("cleaning.junk_patterns", patterns)
        self.config.set("naming.default_template", self.template_edit.text())
        self.accept()
