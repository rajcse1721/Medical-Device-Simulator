"""Raw TCP dummy device for testing DeviceConnect Simulator.

This tool deliberately does not build or validate ASTM/HL7 messages. It keeps
one TCP connection open, sends pasted text unchanged, and displays every reply
received from the simulator.
"""

import socket
import sys
import threading

from PyQt6.QtCore import QDateTime, QThread, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QPushButton, QSpinBox, QTextEdit, QVBoxLayout, QWidget,
)


STYLESHEET = """
QMainWindow, QWidget { background-color: #F4F6F8; color: #17212B; font-family: 'Segoe UI', Arial, sans-serif; font-size: 13px; }
QFrame#panel { background: #FFFFFF; border: 1px solid #D7DEE8; border-radius: 6px; }
QLabel { color: #5D6673; font-size: 11px; font-weight: 500; }
QLineEdit, QSpinBox { background: #FFFFFF; border: 1px solid #C9D2DE; border-radius: 4px; color: #17212B; height: 32px; padding: 0 8px; }
QLineEdit:focus, QSpinBox:focus, QTextEdit:focus { border-color: #2563EB; }
QPushButton { background: #F8FAFC; border: 1px solid #B7C2D0; border-radius: 4px; color: #17212B; height: 32px; padding: 0 14px; }
QPushButton:hover { background: #EEF3F8; }
QPushButton:disabled { background: #EEF1F5; color: #8A94A3; border-color: #D3DBE5; }
QPushButton#primaryBtn { background: #2563EB; border-color: #2563EB; color: #FFFFFF; font-weight: bold; }
QPushButton#primaryBtn:hover { background: #1D4ED8; }
QPushButton#dangerBtn { background: #DC2626; border-color: #DC2626; color: #FFFFFF; font-weight: bold; }
QTextEdit { background: #FFFFFF; border: 1px solid #CCD6E2; border-radius: 4px; color: #17212B; font-family: 'Courier New', monospace; font-size: 11px; padding: 6px; }
"""


class RawConnectionThread(QThread):
    """Keeps a raw TCP connection alive and relays all received bytes to the UI."""

    connected = pyqtSignal(str)
    received = pyqtSignal(str)
    log = pyqtSignal(str, str)
    disconnected = pyqtSignal(str)

    def __init__(self, host: str, port: int):
        super().__init__()
        self.host = host
        self.port = port
        self._socket = None
        self._running = True
        self._send_lock = threading.Lock()

    def run(self):
        reason = "Disconnected."
        try:
            self._socket = socket.create_connection((self.host, self.port), timeout=10)
            self._socket.settimeout(0.25)
            self.connected.emit(f"Connected to {self.host}:{self.port}")
            self.log.emit("Raw connection ready. ACKs and message validation are disabled.", "ok")

            while self._running:
                try:
                    data = self._socket.recv(4096)
                except socket.timeout:
                    continue
                if not data:
                    reason = "Simulator closed the connection."
                    break
                text = data.decode("utf-8", errors="replace")
                self.received.emit(text)
                self.log.emit(f"Received {len(data)} byte(s).", "ok")
        except Exception as exc:
            reason = f"Connection error: {exc}"
            self.log.emit(reason, "err")
        finally:
            self._running = False
            self._close_socket()
            self.disconnected.emit(reason)

    def send_raw(self, text: str) -> bool:
        if not text:
            self.log.emit("Nothing to send.", "warn")
            return False
        try:
            with self._send_lock:
                if not self._socket:
                    raise ConnectionError("Not connected")
                payload = text.encode("utf-8")
                self._socket.sendall(payload)
            self.log.emit(f"Sent {len(payload)} byte(s).", "info")
            return True
        except Exception as exc:
            self.log.emit(f"Send error: {exc}", "err")
            return False

    def close(self):
        self._running = False
        self._close_socket()

    def _close_socket(self):
        if self._socket:
            try:
                self._socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self._socket.close()
            except OSError:
                pass
            self._socket = None


class DummyDeviceWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DeviceConnect Dummy Device - Raw TCP Tester")
        self.setMinimumSize(820, 670)
        self.resize(980, 760)
        self.setStyleSheet(STYLESHEET)
        self._connection = None
        self._build_ui()

    def _build_ui(self):
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        panel = QFrame()
        panel.setObjectName("panel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(16, 16, 16, 16)
        panel_layout.setSpacing(12)

        row = QHBoxLayout()
        host_col = QVBoxLayout()
        host_col.addWidget(QLabel("Simulator IP"))
        self.host_input = QLineEdit("127.0.0.1")
        host_col.addWidget(self.host_input)
        port_col = QVBoxLayout()
        port_col.addWidget(QLabel("Port"))
        self.port_input = QSpinBox()
        self.port_input.setRange(1, 65535)
        self.port_input.setValue(9021)
        self.port_input.setFixedWidth(110)
        port_col.addWidget(self.port_input)
        self.connect_btn = QPushButton("Connect")
        self.connect_btn.setObjectName("primaryBtn")
        self.connect_btn.setFixedWidth(110)
        self.connect_btn.clicked.connect(self._toggle_connection)
        row.addLayout(host_col, 1)
        row.addLayout(port_col)
        row.addWidget(self.connect_btn)
        panel_layout.addLayout(row)

        panel_layout.addWidget(QLabel("Raw data to send (any text; no ASTM/HL7 validation)"))
        self.payload_box = QTextEdit()
        self.payload_box.setPlaceholderText("Paste or type any dummy data here...")
        self.payload_box.setPlainText("Dummy data from DeviceConnect Dummy Device")
        self.payload_box.setMinimumHeight(180)
        self.payload_box.setFont(QFont("Courier New", 10))
        panel_layout.addWidget(self.payload_box)

        action_row = QHBoxLayout()
        self.send_btn = QPushButton("Send Raw Data")
        self.send_btn.setObjectName("primaryBtn")
        self.send_btn.setEnabled(False)
        self.send_btn.clicked.connect(self._send_raw_data)
        self.clear_btn = QPushButton("Clear Received")
        self.clear_btn.clicked.connect(self.received_box_clear)
        action_row.addWidget(self.send_btn)
        action_row.addWidget(self.clear_btn)
        action_row.addStretch()
        panel_layout.addLayout(action_row)

        panel_layout.addWidget(QLabel("Data received from simulator"))
        self.received_box = QTextEdit()
        self.received_box.setReadOnly(True)
        self.received_box.setMinimumHeight(150)
        self.received_box.setFont(QFont("Courier New", 10))
        panel_layout.addWidget(self.received_box)

        panel_layout.addWidget(QLabel("Connection log"))
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMinimumHeight(110)
        self.log_box.setFont(QFont("Courier New", 10))
        panel_layout.addWidget(self.log_box)
        layout.addWidget(panel)
        self.setCentralWidget(root)

    def _toggle_connection(self):
        if self._connection and self._connection.isRunning():
            self.connect_btn.setEnabled(False)
            self._connection.close()
            return
        host = self.host_input.text().strip()
        if not host:
            self.add_log("Simulator IP is required.", "err")
            return
        self.connect_btn.setEnabled(False)
        self._connection = RawConnectionThread(host, self.port_input.value())
        self._connection.connected.connect(self._on_connected)
        self._connection.received.connect(self._show_received)
        self._connection.log.connect(self.add_log)
        self._connection.disconnected.connect(self._on_disconnected)
        self._connection.start()

    def _on_connected(self, message: str):
        self.add_log(message, "ok")
        self.host_input.setEnabled(False)
        self.port_input.setEnabled(False)
        self.send_btn.setEnabled(True)
        self.connect_btn.setText("Disconnect")
        self.connect_btn.setObjectName("dangerBtn")
        self.connect_btn.style().unpolish(self.connect_btn)
        self.connect_btn.style().polish(self.connect_btn)
        self.connect_btn.setEnabled(True)

    def _on_disconnected(self, reason: str):
        self.add_log(reason, "warn")
        self.host_input.setEnabled(True)
        self.port_input.setEnabled(True)
        self.send_btn.setEnabled(False)
        self.connect_btn.setText("Connect")
        self.connect_btn.setObjectName("primaryBtn")
        self.connect_btn.style().unpolish(self.connect_btn)
        self.connect_btn.style().polish(self.connect_btn)
        self.connect_btn.setEnabled(True)

    def _send_raw_data(self):
        if self._connection:
            self._connection.send_raw(self.payload_box.toPlainText())

    def _show_received(self, text: str):
        self.received_box.append(text)
        self.received_box.verticalScrollBar().setValue(self.received_box.verticalScrollBar().maximum())

    def add_log(self, message: str, level: str = ""):
        ts = QDateTime.currentDateTime().toString("hh:mm:ss")
        colors = {"ok": "#15803D", "err": "#B91C1C", "info": "#1D4ED8", "warn": "#B45309"}
        color = colors.get(level, "#4B5563")
        self.log_box.append(f'<span style="color:#6B7280">[{ts}]</span> <span style="color:{color}">{message}</span>')
        self.log_box.verticalScrollBar().setValue(self.log_box.verticalScrollBar().maximum())

    def received_box_clear(self):
        self.received_box.clear()

    def closeEvent(self, event):
        if self._connection and self._connection.isRunning():
            self._connection.close()
            self._connection.wait(1000)
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    app.setApplicationName("DeviceConnect Dummy Device")
    window = DummyDeviceWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
