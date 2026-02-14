import sys
from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow
from infra.logger import setup_logger

def main():
    setup_logger()
    app = QApplication(sys.argv)
    app.setApplicationName("Smart Course Organizer")
    app.setOrganizationName("ShamsArab")
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
