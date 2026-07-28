"""Raw TCP dummy device for testing DeviceConnect Simulator.

This tool deliberately does not build or validate ASTM/HL7 messages. It keeps
one TCP connection open, sends pasted text unchanged, and displays every reply
received from the simulator.
"""

import socket
import sys
import threading
from pathlib import Path

from PyQt6.QtCore import QDateTime, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QPushButton, QSpinBox, QStackedWidget, QTextEdit, QVBoxLayout, QWidget,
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


def resource_path(relative_path: str) -> str:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return str(root / relative_path)


class RawConnectionThread(QThread):
    """Keeps a raw TCP connection alive and relays all received bytes to the UI."""

    connected = pyqtSignal(str)
    received = pyqtSignal(str)
    log = pyqtSignal(str, str)
    disconnected = pyqtSignal(str)

    def __init__(self, host: str, port: int, mode: str = "client"):
        super().__init__()
        self.host = host
        self.port = port
        self.mode = mode
        self._socket = None
        self._server_socket = None
        self._running = True
        self._send_lock = threading.Lock()

    def run(self):
        reason = "Disconnected."
        try:
            if self.mode == "listener":
                self._server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self._server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                self._server_socket.bind((self.host, self.port))
                self._server_socket.listen(1)
                self.log.emit(f"Listening on {self.host}:{self.port} for the simulator...", "info")
                self._socket, address = self._server_socket.accept()
                self._server_socket.close()
                self._server_socket = None
                self.connected.emit(f"Simulator connected from {address[0]}:{address[1]}")
            else:
                self._socket = socket.create_connection((self.host, self.port), timeout=10)
                self.connected.emit(f"Connected to {self.host}:{self.port}")
            self._socket.settimeout(0.25)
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
            reason = "Disconnected." if not self._running else f"Connection error: {exc}"
            if self._running:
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
        if self._server_socket:
            try:
                self._server_socket.close()
            except OSError:
                pass
            self._server_socket = None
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
        self._send_timer = QTimer(self)
        self._send_timer.timeout.connect(self._send_continuous_data)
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
        mode_col = QVBoxLayout()
        self.mode_label = QLabel("Connection mode")
        mode_col.addWidget(self.mode_label)
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Connect to simulator", "client")
        self.mode_combo.addItem("Listen for simulator", "listener")
        self.mode_combo.currentIndexChanged.connect(self._sync_connection_mode)
        mode_col.addWidget(self.mode_combo)

        self.settings_stack = QStackedWidget()
        self.client_host_input, self.client_port_input, client_settings = self._build_endpoint_fields(
            "Simulator IP", "Simulator port", "Example: 192.168.1.100", "Example: 4000"
        )
        self.listen_host_input, self.listen_port_input, listen_settings = self._build_endpoint_fields(
            "Listen IP", "Listen port", "Example: 0.0.0.0", "Example: 4000"
        )
        self.settings_stack.addWidget(client_settings)
        self.settings_stack.addWidget(listen_settings)
        self.connect_btn = QPushButton("Connect")
        self.connect_btn.setObjectName("primaryBtn")
        self.connect_btn.setFixedWidth(110)
        self.connect_btn.clicked.connect(self._toggle_connection)
        row.addLayout(mode_col)
        row.addWidget(self.settings_stack, 1)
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
        action_row.addWidget(self.send_btn)
        action_row.addWidget(QLabel("Repeat every"))
        self.interval_input = QSpinBox()
        self.interval_input.setRange(1, 3600)
        self.interval_input.setValue(5)
        self.interval_input.setSuffix(" sec")
        self.interval_input.setEnabled(False)
        action_row.addWidget(self.interval_input)
        self.repeat_btn = QPushButton("Start Continuous Send")
        self.repeat_btn.setEnabled(False)
        self.repeat_btn.clicked.connect(self._toggle_continuous_send)
        action_row.addWidget(self.repeat_btn)
        self.clear_btn = QPushButton("Clear Received")
        self.clear_btn.clicked.connect(self.received_box_clear)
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
        self._sync_connection_mode()

    @staticmethod
    def _build_endpoint_fields(ip_label, port_label, ip_placeholder, port_placeholder):
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        ip_col = QVBoxLayout()
        ip_col.setSpacing(4)
        ip_col.addWidget(QLabel(ip_label))
        ip_input = QLineEdit()
        ip_input.setPlaceholderText(ip_placeholder)
        ip_col.addWidget(ip_input)
        port_col = QVBoxLayout()
        port_col.setSpacing(4)
        port_col.addWidget(QLabel(port_label))
        port_input = QLineEdit()
        port_input.setPlaceholderText(port_placeholder)
        port_input.setFixedWidth(120)
        port_col.addWidget(port_input)
        layout.addLayout(ip_col, 1)
        layout.addLayout(port_col)
        return ip_input, port_input, container

    def _sync_connection_mode(self):
        is_listener = self.mode_combo.currentData() == "listener"
        self.settings_stack.setCurrentIndex(1 if is_listener else 0)

    def _toggle_connection(self):
        if self._connection and self._connection.isRunning():
            self.connect_btn.setEnabled(False)
            self._connection.close()
            return
        host_input, port_input = self._active_endpoint_inputs()
        host = host_input.text().strip()
        if not host:
            self.add_log("Please enter an IP address.", "err")
            return
        try:
            port = int(port_input.text().strip())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            self.add_log("Please enter a port between 1 and 65535.", "err")
            return
        self.connect_btn.setEnabled(False)
        self._connection = RawConnectionThread(
            host, port, self.mode_combo.currentData()
        )
        self._connection.connected.connect(self._on_connected)
        self._connection.received.connect(self._show_received)
        self._connection.log.connect(self.add_log)
        self._connection.disconnected.connect(self._on_disconnected)
        self._connection.start()

    def _on_connected(self, message: str):
        self.add_log(message, "ok")
        self.client_host_input.setEnabled(False)
        self.client_port_input.setEnabled(False)
        self.listen_host_input.setEnabled(False)
        self.listen_port_input.setEnabled(False)
        self.mode_combo.setEnabled(False)
        self.send_btn.setEnabled(True)
        self.interval_input.setEnabled(True)
        self.repeat_btn.setEnabled(True)
        self.connect_btn.setText("Disconnect")
        self.connect_btn.setObjectName("dangerBtn")
        self.connect_btn.style().unpolish(self.connect_btn)
        self.connect_btn.style().polish(self.connect_btn)
        self.connect_btn.setEnabled(True)

    def _on_disconnected(self, reason: str):
        self.add_log(reason, "warn")
        self.client_host_input.setEnabled(True)
        self.client_port_input.setEnabled(True)
        self.listen_host_input.setEnabled(True)
        self.listen_port_input.setEnabled(True)
        self.mode_combo.setEnabled(True)
        self.send_btn.setEnabled(False)
        self._stop_continuous_send()
        self.interval_input.setEnabled(False)
        self.repeat_btn.setEnabled(False)
        self.connect_btn.setText("Connect")
        self.connect_btn.setObjectName("primaryBtn")
        self.connect_btn.style().unpolish(self.connect_btn)
        self.connect_btn.style().polish(self.connect_btn)
        self.connect_btn.setEnabled(True)

    def _send_raw_data(self):
        if self._connection:
            self._connection.send_raw(self.payload_box.toPlainText())

    def _toggle_continuous_send(self):
        if self._send_timer.isActive():
            self._stop_continuous_send()
            return
        self._send_raw_data()
        self._send_timer.start(self.interval_input.value() * 1000)
        self.interval_input.setEnabled(False)
        self.repeat_btn.setText("Stop Continuous Send")
        self.repeat_btn.setObjectName("dangerBtn")
        self.repeat_btn.style().unpolish(self.repeat_btn)
        self.repeat_btn.style().polish(self.repeat_btn)
        self.add_log(f"Continuous send started: every {self.interval_input.value()} second(s).", "info")

    def _send_continuous_data(self):
        if self._connection and self._connection.isRunning():
            self._send_raw_data()
        else:
            self._stop_continuous_send()

    def _stop_continuous_send(self):
        if self._send_timer.isActive():
            self._send_timer.stop()
            self.add_log("Continuous send stopped.", "info")
        self.interval_input.setEnabled(self._connection is not None and self._connection.isRunning())
        self.repeat_btn.setText("Start Continuous Send")
        self.repeat_btn.setObjectName("")
        self.repeat_btn.style().unpolish(self.repeat_btn)
        self.repeat_btn.style().polish(self.repeat_btn)

    def _active_endpoint_inputs(self):
        if self.mode_combo.currentData() == "listener":
            return self.listen_host_input, self.listen_port_input
        return self.client_host_input, self.client_port_input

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
        self._stop_continuous_send()
        if self._connection and self._connection.isRunning():
            self._connection.close()
            self._connection.wait(1000)
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    app.setApplicationName("DeviceConnect Dummy Device")
    app.setWindowIcon(QIcon(resource_path("assets/deviceconnect-icon.png")))
    window = DummyDeviceWindow()
    window.setWindowIcon(app.windowIcon())
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
