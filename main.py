"""BEM-OSM Patcher - Main entry point."""

import sys
from PySide6.QtWidgets import QApplication
from src.ui.main_window import MainWindow


def main():
    """Main entry point for the application."""
    app = QApplication(sys.argv)

    # Set application metadata
    app.setApplicationName("BEM-OSM Patcher")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("BEM")

    # Create and show main window
    window = MainWindow()
    window.show()

    # Run application
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
