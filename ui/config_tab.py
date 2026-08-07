"""
Config tab — IP address, port, mode selection, connect/disconnect, session log.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QSpinBox, QComboBox, QPushButton, QTextEdit, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, QDateTime
from PyQt6.QtGui import QColor, QTextCharFormat, QTextCursor, QFont


class ConfigTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("contentPanel")
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(14)

        # ── Connection row ──────────────────────────────────────────────────
        conn_row = QHBoxLayout()
        conn_row.setSpacing(18)

        ip_col = QVBoxLayout()
        ip_col.setSpacing(6)
        self.endpoint_label = QLabel("IP address")
        ip_col.addWidget(self.endpoint_label)
        self.ip_input = QLineEdit("192.168.1.100")
        self.ip_input.setPlaceholderText("192.168.1.100")
        self.ip_input.setFixedHeight(36)
        ip_col.addWidget(self.ip_input)

        port_col = QVBoxLayout()
        port_col.setSpacing(6)
        self.port_label = QLabel("Port")
        port_col.addWidget(self.port_label)
        self.port_input = QSpinBox()
        self.port_input.setRange(1, 65535)
        self.port_input.setValue(4000)
        self.port_input.setFixedHeight(36)
        self.port_input.setFixedWidth(112)
        port_col.addWidget(self.port_input)

        mode_col = QVBoxLayout()
        mode_col.setSpacing(6)
        mode_col.addWidget(QLabel("Mode"))
        self.mode_combo = QComboBox()
<<<<<<< Updated upstream
        self.mode_combo.addItems(["Initiator (client)", "Acceptor (server)"])
        self.mode_combo.setFixedHeight(32)
=======
        self.mode_combo.addItems(["Acceptor (server)", "Initiator (client)"])
        self.mode_combo.currentTextChanged.connect(self._sync_mode_endpoint)
        self.mode_combo.setFixedHeight(36)
>>>>>>> Stashed changes
        mode_col.addWidget(self.mode_combo)

        protocol_col = QVBoxLayout()
        protocol_col.setSpacing(6)
        protocol_col.addWidget(QLabel("Protocol mode"))
        self.protocol_combo = QComboBox()
        self.protocol_combo.addItems(["TCP", "UDP", "Serial", "REST"])
        self.protocol_combo.setFixedHeight(36)
        self.protocol_combo.currentTextChanged.connect(self._sync_protocol_fields)
        protocol_col.addWidget(self.protocol_combo)

        self.conn_btn = QPushButton("Connect")
        self.conn_btn.setFixedHeight(36)
        self.conn_btn.setFixedWidth(124)
        self.conn_btn.setObjectName("primaryBtn")

        conn_row.addLayout(ip_col, 3)
        conn_row.addLayout(port_col, 1)
        conn_row.addLayout(mode_col, 2)
        conn_row.addLayout(protocol_col, 1)
        conn_row.addWidget(self.conn_btn, 0, Qt.AlignmentFlag.AlignBottom)

        root.addLayout(conn_row)
        self._sync_protocol_fields(self.protocol_combo.currentText())

        # ── Status bar ──────────────────────────────────────────────────────
        self.status_bar = QFrame()
        self.status_bar.setObjectName("statusBar")
        self.status_bar.setFixedHeight(44)
        sb_layout = QHBoxLayout(self.status_bar)
        sb_layout.setContentsMargins(14, 0, 14, 0)

        self.status_dot = QLabel("●")
        self.status_dot.setObjectName("dotDisconnected")
        self.status_dot.setFixedWidth(16)

        self.status_label = QLabel("Not connected")
        self.status_label.setObjectName("statusLabel")

        sb_layout.addWidget(self.status_dot)
        sb_layout.addWidget(self.status_label)
        sb_layout.addStretch()

        root.addWidget(self.status_bar)

        # ── Divider ─────────────────────────────────────────────────────────
        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setObjectName("divider")
        root.addWidget(div)

        # ── Session log ─────────────────────────────────────────────────────
        root.addWidget(QLabel("Session log"))
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setObjectName("logBox")
        self.log_box.setMinimumHeight(120)
        self.log_box.setFont(QFont("Courier New", 10))
        root.addWidget(self.log_box)

    # ── Public helpers ───────────────────────────────────────────────────────

    def get_ip(self) -> str:
        return self.ip_input.text().strip()

    def get_port(self) -> int:
        return self.port_input.value()

    def get_mode(self) -> str:
        return "acceptor" if "Acceptor" in self.mode_combo.currentText() else "initiator"

    def get_protocol(self) -> str:
        return self.protocol_combo.currentText().lower()

    def get_endpoint_label(self) -> str:
        return self.endpoint_label.text()

    def set_connecting(self, endpoint, port, protocol="tcp"):
        target = f"{endpoint} @ {port} baud" if protocol == "serial" else f"{endpoint}:{port}"
        self.status_dot.setObjectName("dotConnecting")
        self.status_dot.style().unpolish(self.status_dot)
        self.status_dot.style().polish(self.status_dot)
        self.status_label.setText(f"Connecting to {target}...")
        self.conn_btn.setEnabled(False)
        self.add_log(f"{protocol.upper()} connect -> {target} [{self.get_mode().upper()}]", "info")

    def set_connected(self, text: str):
        self.status_dot.setObjectName("dotConnected")
        self.status_dot.style().unpolish(self.status_dot)
        self.status_dot.style().polish(self.status_dot)
        self.status_label.setText(text)
        self.conn_btn.setText("Disconnect")
        self.conn_btn.setObjectName("dangerBtn")
        self.conn_btn.style().unpolish(self.conn_btn)
        self.conn_btn.style().polish(self.conn_btn)
        self.conn_btn.setEnabled(True)

    def set_disconnected(self):
        self.status_dot.setObjectName("dotDisconnected")
        self.status_dot.style().unpolish(self.status_dot)
        self.status_dot.style().polish(self.status_dot)
        self.status_label.setText("Not connected")
        self.conn_btn.setText("Connect")
        self.conn_btn.setObjectName("primaryBtn")
        self.conn_btn.style().unpolish(self.conn_btn)
        self.conn_btn.style().polish(self.conn_btn)
        self.conn_btn.setEnabled(True)

    def set_error(self, msg: str):
        self.set_disconnected()
        self.add_log(f"Error: {msg}", "err")

    def add_log(self, msg: str, level: str = ""):
        ts = QDateTime.currentDateTime().toString("hh:mm:ss")
        colors = {"ok": "#15803D", "err": "#B91C1C", "info": "#1D4ED8", "warn": "#B45309"}
        color = colors.get(level, "#4B5563")
        self.log_box.append(
            f'<span style="color:#6B7280">[{ts}]</span> '
            f'<span style="color:{color}">{msg}</span>'
        )
        self.log_box.verticalScrollBar().setValue(
            self.log_box.verticalScrollBar().maximum()
        )

    def _sync_protocol_fields(self, protocol_text: str):
        protocol = protocol_text.lower()
        current_endpoint = self.ip_input.text().strip()

        if protocol == "serial":
            self.endpoint_label.setText("Serial port")
            self.ip_input.setPlaceholderText("COM3")
            if not current_endpoint or current_endpoint == "192.168.1.100":
                self.ip_input.setText("COM3")

            self.port_label.setText("Baud")
            self.port_input.setRange(1200, 921600)
            self.port_input.setSingleStep(1200)
            if self.port_input.value() == 4000:
                self.port_input.setValue(9600)
            return

        self.endpoint_label.setText("IP address")
        self.ip_input.setPlaceholderText("192.168.1.100")
        if current_endpoint.upper().startswith("COM"):
            self.ip_input.setText("192.168.1.100")

        self.port_label.setText("Port")
        self.port_input.setRange(1, 65535)
        self.port_input.setSingleStep(1)
        if self.port_input.value() > 65535:
            self.port_input.setValue(4000)
