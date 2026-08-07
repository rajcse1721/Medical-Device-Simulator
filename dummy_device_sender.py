"""
DeviceConnect Dummy Device.

Small TCP sender used to test DeviceConnect Simulator in Acceptor mode.
"""

import re
import socket
import sys
import time

from PyQt6.QtCore import QDateTime, QThread, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.astm import ACK, ENQ, EOT, NAK, build_frame, frame_checksum


SAMPLE_RECORDS = [
    r"1H|\^&|||07046002^Luminex^3.1|||||||P|LIS2-A2|20190627194930",
    "2P|1|practicePatient12345|laboratoryPatient12345",
    "3O|1|spec123|1020041972|^^^RSP_IVD ^^|||||||||||||||||||||F",
    "4R|1|^^^RSP_IVD^Adenovirus^result|Detected|||||F||user9|||Bay:4",
    "5R|2|^^^RSP_IVD^Adenovirus^score|0.0|||||F||user9|||Bay:4",
    "6R|3|^^^RSP_IVD^Adenovirus^significance|exceptional|||||F||user9|||Bay:4",
    "7P|2|practicePatient123456|laboratoryPatient12345",
    "0O|1|spec123|1020041973|^^^RSP_IVD ^^|||||||||||||||||||||F",
    "1R|1|^^^RSP_IVD ^Bordetella holmesii^result|Not Detected|||||F||user8|||Bay:1",
    "2R|2|^^^RSP_IVD ^Bordetella holmesii^score|0.0|||||F||user8|||Bay:1",
    "3R|3|^^^RSP_IVD ^Bordetella  holmesii^significance|nominal|||||F||user8|||Bay:1",
    "4L|1|N",
]

SCRIPT_FRAME_RE = re.compile(
    r"\.Transmit\s+STX\s*&\s*\"(?P<record>.*?)\"\s*&\s*CR\s*&\s*ETX\s*&\s*\"(?P<checksum>[0-9A-Fa-f]{2})\"",
    re.IGNORECASE,
)


STYLESHEET = """
QMainWindow, QWidget {
    background-color: #F4F6F8;
    color: #17212B;
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
}
QFrame#panel {
    background: #FFFFFF;
    border: 1px solid #D7DEE8;
    border-radius: 6px;
}
QLabel {
    color: #5D6673;
    font-size: 11px;
    font-weight: 500;
}
QLineEdit, QSpinBox {
    background: #FFFFFF;
    border: 1px solid #C9D2DE;
    border-radius: 4px;
    color: #17212B;
    height: 32px;
    padding: 0 8px;
}
QLineEdit:focus, QSpinBox:focus, QTextEdit:focus {
    border-color: #2563EB;
}
QPushButton {
    background: #F8FAFC;
    border: 1px solid #B7C2D0;
    border-radius: 4px;
    color: #17212B;
    height: 32px;
    padding: 0 14px;
}
QPushButton:hover {
    background: #EEF3F8;
}
QPushButton:disabled {
    background: #EEF1F5;
    color: #8A94A3;
    border-color: #D3DBE5;
}
QPushButton#primaryBtn {
    background: #2563EB;
    border-color: #2563EB;
    color: #FFFFFF;
    font-weight: bold;
}
QPushButton#primaryBtn:hover {
    background: #1D4ED8;
}
QTextEdit {
    background: #FFFFFF;
    border: 1px solid #CCD6E2;
    border-radius: 4px;
    color: #17212B;
    font-family: 'Courier New', monospace;
    font-size: 11px;
    padding: 6px;
}
"""


def parse_records(text: str):
    content = (text or "").strip()
    if not content:
        return SAMPLE_RECORDS.copy()

    script_matches = list(SCRIPT_FRAME_RE.finditer(content))
    if script_matches:
        return [match.group("record") for match in script_matches]

    records = []
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        lower_line = line.lower()
        upper_line = line.upper()
        if lower_line.startswith(".waitforstring"):
            continue
        if upper_line in ("ENQ", "ACK", "NAK", "EOT", "<ENQ>", "<ACK>", "<NAK>", "<EOT>"):
            continue
        if lower_line.startswith(".transmit"):
            continue

        records.append(line)

    return records


def send_session(host: str, port: int, records, log, timeout: float = 120.0):
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(0.25)
        log(f"Connected to {host}:{port}", "ok")

        _send_and_wait(sock, ENQ, "ENQ", log, timeout)

        for record in records:
            checksum = frame_checksum(record)
            frame = build_frame(record)
            _send_and_wait(sock, frame, f"STX... CS:{checksum}", log, timeout)

        sock.sendall(EOT)
        log("Write: EOT", "ok")
        log("Payload sent successfully.", "ok")


def _send_and_wait(sock, payload: bytes, label: str, log, timeout: float):
    sock.sendall(payload)
    log(f"Write: {label}", "info")
    response = _wait_for_response(sock, timeout)
    if response == ACK:
        log("Read: ACK", "ok")
        return
    if response == NAK:
        log(f"Read: NAK after {label}", "err")
        raise RuntimeError(f"Received NAK after {label}")
    raise TimeoutError(f"ACK timeout after {label}")


def _wait_for_response(sock, timeout: float):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            data = sock.recv(1)
        except socket.timeout:
            continue

        if not data:
            raise ConnectionError("Connection closed while waiting for ACK")
        if data in (ACK, NAK):
            return data

    return None


class SenderThread(QThread):
    log = pyqtSignal(str, str)

    def __init__(self, host: str, port: int, payload_text: str):
        super().__init__()
        self.host = host
        self.port = port
        self.payload_text = payload_text

    def run(self):
        try:
            records = parse_records(self.payload_text)
            if not records:
                self.log.emit("No records found to send.", "warn")
                return
            self.log.emit(f"Prepared {len(records)} records.", "info")
            send_session(self.host, self.port, records, self.log.emit)
        except Exception as exc:
            self.log.emit(f"Error: {exc}", "err")


class DummyDeviceWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DeviceConnect Dummy Device")
        self.setMinimumSize(820, 620)
        self.resize(980, 720)
        self.setStyleSheet(STYLESHEET)
        self._thread = None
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
        row.setSpacing(10)

        host_col = QVBoxLayout()
        host_col.setSpacing(4)
        host_col.addWidget(QLabel("Simulator IP"))
        self.host_input = QLineEdit("127.0.0.1")
        host_col.addWidget(self.host_input)

        port_col = QVBoxLayout()
        port_col.setSpacing(4)
        port_col.addWidget(QLabel("Port"))
        self.port_input = QSpinBox()
        self.port_input.setRange(1, 65535)
        self.port_input.setValue(9021)
        self.port_input.setFixedWidth(110)
        port_col.addWidget(self.port_input)

        self.send_btn = QPushButton("Send Payload")
        self.send_btn.setObjectName("primaryBtn")
        self.send_btn.setFixedWidth(130)
        self.send_btn.clicked.connect(self._on_send_payload)

        self.clear_btn = QPushButton("Clear Log")
        self.clear_btn.setFixedWidth(100)
        self.clear_btn.clicked.connect(self.log_box_clear)

        row.addLayout(host_col, 1)
        row.addLayout(port_col)
        row.addWidget(self.send_btn, 0)
        row.addWidget(self.clear_btn, 0)

        panel_layout.addLayout(row)

        panel_layout.addWidget(QLabel("ASTM records"))
        self.payload_box = QTextEdit()
        self.payload_box.setMinimumHeight(260)
        self.payload_box.setPlainText("\n".join(SAMPLE_RECORDS))
        self.payload_box.setFont(QFont("Courier New", 10))
        panel_layout.addWidget(self.payload_box)

<<<<<<< Updated upstream
        panel_layout.addWidget(QLabel("Log"))
=======
        action_row = QHBoxLayout()
        self.send_btn = QPushButton("Send Raw Data")
        self.send_btn.setObjectName("primaryBtn")
        self.send_btn.setEnabled(False)
        self.send_btn.clicked.connect(self._send_raw_data)
        action_row.addWidget(self.send_btn)
        action_row.addWidget(QLabel("Repeat every"))
        self.interval_input = QSpinBox()
        self.interval_input.setRange(1, 3600)
        self.interval_input.setValue(1)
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
>>>>>>> Stashed changes
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMinimumHeight(180)
        self.log_box.setFont(QFont("Courier New", 10))
        panel_layout.addWidget(self.log_box)

        layout.addWidget(panel)
        self.setCentralWidget(root)

    def _on_send_payload(self):
        if self._thread and self._thread.isRunning():
            return

        host = self.host_input.text().strip()
        if not host:
            self.add_log("Simulator IP is required.", "err")
            return

        self.send_btn.setEnabled(False)
        self._thread = SenderThread(host, self.port_input.value(), self.payload_box.toPlainText())
        self._thread.log.connect(self.add_log)
        self._thread.finished.connect(self._on_send_finished)
        self._thread.start()

    def _on_send_finished(self):
        self.send_btn.setEnabled(True)

    def add_log(self, message: str, level: str = ""):
        ts = QDateTime.currentDateTime().toString("hh:mm:ss")
        colors = {"ok": "#15803D", "err": "#B91C1C", "info": "#1D4ED8", "warn": "#B45309"}
        color = colors.get(level, "#4B5563")
        self.log_box.append(
            f'<span style="color:#6B7280">[{ts}]</span> '
            f'<span style="color:{color}">{message}</span>'
        )
        self.log_box.verticalScrollBar().setValue(self.log_box.verticalScrollBar().maximum())

    def log_box_clear(self):
        self.log_box.clear()


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    app.setApplicationName("DeviceConnect Dummy Device")

    window = DummyDeviceWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
