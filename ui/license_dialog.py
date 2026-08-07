"""First-launch dialog for offline DeviceConnect license activation."""

from PyQt6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPushButton, QVBoxLayout,
)

from core.licensing import activate_license, device_id


class LicenseDialog(QDialog):
    def __init__(self, reason: str = "License activation is required.", parent=None):
        super().__init__(parent)
        self.setWindowTitle("DeviceConnect Simulator — License activation")
        self.setModal(True)
        self.setFixedWidth(540)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)
        layout.addWidget(QLabel("License activation"))
        self.status = QLabel(reason)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addWidget(QLabel("This PC ID (send this to your license administrator for a PC-bound license)"))
        self.device_id_input = QLineEdit(device_id())
        self.device_id_input.setReadOnly(True)
        layout.addWidget(self.device_id_input)
        layout.addWidget(QLabel("Signed license file"))
        row = QHBoxLayout()
        self.path_input = QLineEdit()
        self.path_input.setReadOnly(True)
        browse = QPushButton("Browse")
        browse.clicked.connect(self._browse)
        row.addWidget(self.path_input, 1)
        row.addWidget(browse)
        layout.addLayout(row)
        actions = QHBoxLayout()
        actions.addStretch()
        activate = QPushButton("Activate")
        activate.setDefault(True)
        activate.clicked.connect(self._activate)
        actions.addWidget(activate)
        layout.addLayout(actions)

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select license file", "", "DeviceConnect license (*.dcl);;All files (*.*)")
        if path:
            self.path_input.setText(path)

    def _activate(self):
        path = self.path_input.text().strip()
        if not path:
            self.status.setText("Select the signed license file first.")
            return
        valid, message, _license_data = activate_license(path)
        if valid:
            QMessageBox.information(self, "License activated", message)
            self.accept()
        else:
            self.status.setText(message)
