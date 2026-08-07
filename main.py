"""
DeviceConnect Simulator entry point.
Run: python main.py
"""

import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont
from ui.main_window import MainWindow
from ui.license_dialog import LicenseDialog
from core.licensing import current_license


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    app.setApplicationName("DeviceConnect Simulator")

    valid, message, _license_data = current_license()
    if not valid:
        dialog = LicenseDialog(message)
        if not dialog.exec():
            return
        valid, _message, _license_data = current_license()
        if not valid:
            return

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
