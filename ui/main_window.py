"""
Main application window - combines Config and Test sections in one screen.
"""

from datetime import datetime
from pathlib import Path
import sys

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QHBoxLayout,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ui.config_tab import ConfigTab
from ui.test_tab import TestTab
from ui.program_tab import ProgramTab
from core.tcp_client import TcpWorker, ConnectThread, ReadThread, SendSessionThread


STYLESHEET = """
QMainWindow, QWidget {
    background-color: #F4F6F8;
    color: #17212B;
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
}
QLabel {
    color: #5D6673;
    font-size: 11px;
    font-weight: 500;
}
QLabel#sectionTitle {
    color: #17212B;
    font-size: 12px;
    font-weight: bold;
}
QFrame#sectionFrame {
    background: #FFFFFF;
    border: 1px solid #D7DEE8;
    border-radius: 6px;
}
QWidget#contentPanel {
    background: #FFFFFF;
}
QLineEdit, QSpinBox, QComboBox {
    background: #FFFFFF;
    border: 1px solid #C9D2DE;
    border-radius: 4px;
    padding: 0 8px;
    color: #17212B;
    height: 32px;
    font-size: 12px;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border-color: #2563EB;
}
QSpinBox::up-button, QSpinBox::down-button {
    width: 16px;
    background: #EEF3F8;
    border: none;
}
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QComboBox QAbstractItemView {
    background: #FFFFFF;
    border: 1px solid #C9D2DE;
    color: #17212B;
    selection-background-color: #DBEAFE;
    selection-color: #17212B;
}
QPushButton {
    background: #F8FAFC;
    border: 1px solid #B7C2D0;
    border-radius: 4px;
    padding: 0 14px;
    color: #17212B;
    font-size: 12px;
    height: 32px;
}
QPushButton:hover {
    background: #EEF3F8;
}
QPushButton:pressed {
    background: #E4EAF2;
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
    border-color: #1D4ED8;
}
QPushButton#primaryBtn:disabled {
    background: #DCE4EF;
    color: #8A94A3;
    border-color: #D3DBE5;
}
QPushButton#dangerBtn {
    background: #DC2626;
    border-color: #DC2626;
    color: #FFFFFF;
    font-weight: bold;
}
QPushButton#dangerBtn:hover {
    background: #B91C1C;
}
QPushButton#viewSelector {
    background: #FFFFFF;
    border: 1px solid #B7C2D0;
    border-radius: 5px;
    font-weight: 600;
    min-width: 92px;
}
QPushButton#viewSelector:checked {
    background: #2563EB;
    border-color: #2563EB;
    color: #FFFFFF;
}
QPushButton#operationBtn:checked {
    background: #DBEAFE;
    border-color: #2563EB;
    color: #1D4ED8;
    font-weight: bold;
}
QFrame#workflowFrame {
    background: #F8FAFC;
    border: 1px solid #D7DEE8;
    border-radius: 5px;
}
QFrame#workflowStep {
    background: #FFFFFF;
    border: 1px solid #E0E6EE;
    border-radius: 4px;
}
QLabel#stepNumber { color: #FFFFFF; background: #64748B; border-radius: 11px; font-weight: bold; }
QLabel#writeTag { color: #1D4ED8; font-weight: bold; }
QLabel#readTag { color: #047857; font-weight: bold; }
QLabel#emptyWorkflow { color: #8A94A3; }
QCheckBox {
    color: #4B5563;
    font-size: 12px;
    spacing: 6px;
}
QCheckBox::indicator {
    width: 14px;
    height: 14px;
}
QFrame#statusBar {
    background: #F8FAFC;
    border: 1px solid #D7DEE8;
    border-radius: 4px;
}
QFrame#divider {
    background: #E4EAF2;
    max-height: 1px;
    border: none;
}
QTextEdit#logBox {
    background: #FFFFFF;
    border: 1px solid #CCD6E2;
    border-radius: 4px;
    color: #4B5563;
    font-family: 'Courier New', monospace;
    font-size: 11px;
    padding: 6px;
}
QTextEdit#commandBox {
    background: #FFFFFF;
    border: 1px solid #CCD6E2;
    border-radius: 4px;
    color: #17212B;
    font-family: 'Courier New', monospace;
    font-size: 11px;
    padding: 6px;
}
QTextEdit#commandBox:focus {
    border-color: #2563EB;
}
QTableWidget {
    background: #FFFFFF;
    border: 1px solid #CCD6E2;
    border-radius: 4px;
    gridline-color: #E5EAF0;
    color: #17212B;
    font-family: 'Courier New', monospace;
    font-size: 11px;
}
QHeaderView::section {
    background: #EEF3F8;
    color: #5D6673;
    border: none;
    border-bottom: 1px solid #D7DEE8;
    padding: 4px 10px;
    font-size: 10px;
    font-weight: bold;
    letter-spacing: 0;
}
QTableWidget::item {
    padding: 4px 10px;
    border-bottom: 1px solid #E5EAF0;
}
QTableWidget::item:selected {
    background: #DBEAFE;
    color: #17212B;
}
QScrollBar:vertical {
    background: #F4F6F8;
    width: 8px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #CBD5E1;
    border-radius: 4px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover {
    background: #94A3B8;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QLabel#dotDisconnected { color: #A0A8B3; font-size: 16px; }
QLabel#dotConnected    { color: #16A34A; font-size: 16px; }
QLabel#dotConnecting   { color: #D97706; font-size: 16px; }
QLabel#statusLabel     { color: #4B5563; font-size: 12px; }
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DeviceConnect Simulator")
        self.setMinimumSize(900, 760)
        self.resize(980, 820)
        self.setStyleSheet(STYLESHEET)

        self._worker = TcpWorker()
        self._conn_thread = None
        self._read_thread = None
        self._send_thread = None
        self._connected = False
        self._program_steps = []
        self._program_index = 0
        self._program_read_active = False
        self._received_frame_sizes = {}
        self._program_timer = QTimer(self)
        self._program_timer.setSingleShot(True)
        self._program_timer.timeout.connect(self._finish_program_read)

        self._build_ui()
        self._wire_signals()

    def _build_ui(self):
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.config_tab = ConfigTab()
        self.test_tab = TestTab()
        self.program_tab = ProgramTab()

        config_section = self._build_section("Config", self.config_tab)
        config_section.setMaximumHeight(190)
        work_section = self._build_work_section()

        layout.addWidget(config_section, 0)
        layout.addWidget(work_section, 1)

        self.setCentralWidget(root)

    def _build_section(self, title: str, body: QWidget):
        section = QFrame()
        section.setObjectName("sectionFrame")

        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")
        title_label.setContentsMargins(16, 10, 16, 0)
        layout.addWidget(title_label)
        layout.addWidget(body)

        return section

    def _build_work_section(self):
        section = QFrame()
        section.setObjectName("sectionFrame")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(10)

        selector = QHBoxLayout()
        selector.setSpacing(8)
        self.program_selector = QPushButton("Program")
        self.test_selector = QPushButton("Test")
        for button in (self.program_selector, self.test_selector):
            button.setObjectName("viewSelector")
            button.setCheckable(True)
            selector.addWidget(button)
        selector.addStretch()
        layout.addLayout(selector)

        self.work_stack = QStackedWidget()
        self.work_stack.addWidget(self.program_tab)
        self.work_stack.addWidget(self.test_tab)
        layout.addWidget(self.work_stack, 1)
        self.program_selector.setChecked(True)
        self.program_selector.clicked.connect(lambda: self._set_work_view(0))
        self.test_selector.clicked.connect(lambda: self._set_work_view(1))
        return section

    def _set_work_view(self, index: int):
        self.work_stack.setCurrentIndex(index)
        self.program_selector.setChecked(index == 0)
        self.test_selector.setChecked(index == 1)

    def _wire_signals(self):
        self.config_tab.conn_btn.clicked.connect(self._on_connect_toggle)

        self._worker.connected.connect(self._on_connected)
        self._worker.disconnected.connect(self._on_disconnected)
        self._worker.error.connect(self._on_error)
        self._worker.log.connect(self._on_worker_log)
        self._worker.frame_row.connect(self._on_frame_row)
        self._worker.frame_size.connect(self._on_frame_size)
        self._worker.frame_update.connect(self.test_tab.update_frame_row)

        self.test_tab.send_cmd_btn.clicked.connect(self._on_send_command)
        self.test_tab.session_btn.clicked.connect(self._on_send_session)
        self.test_tab.ack_btn.clicked.connect(self._on_send_ack)
        self.test_tab.dl_btn.clicked.connect(self._on_download_logs)
        self.test_tab.auto_ack_cb.toggled.connect(self._worker.set_auto_ack)
        self.program_tab.send_requested.connect(self._on_send_program)
        self.program_tab.stop_requested.connect(self._stop_program)
        self.program_tab.download_requested.connect(self._on_download_program_logs)

    def _on_connect_toggle(self):
        if self._connected:
            self._worker.do_disconnect()
            return

        ip = self.config_tab.get_ip()
        port = self.config_tab.get_port()
        mode = self.config_tab.get_mode()
        protocol = self.config_tab.get_protocol()
        if not ip:
            QMessageBox.warning(
                self,
                "Missing input",
                f"Please enter a {self.config_tab.get_endpoint_label().lower()}.",
            )
            return

        self.config_tab.set_connecting(ip, port, protocol)
        self._conn_thread = ConnectThread(self._worker, ip, port, mode, protocol)
        self._conn_thread.start()

    def _on_connected(self, text: str):
        self._connected = True
        self.config_tab.set_connected(text)
        self.test_tab.set_connected(True)
        self.program_tab.set_connected(True)
        self._start_read_thread()

    def _on_disconnected(self):
        self._stop_program("Workflow stopped because the connection closed.")
        self._connected = False
        self.config_tab.set_disconnected()
        self.test_tab.set_connected(False)
        self.program_tab.set_connected(False)
        self.test_tab.set_session_sending(False)

    def _on_error(self, msg: str):
        self._stop_program("Workflow stopped because of a connection error.")
        self._connected = False
        self.config_tab.set_error(msg)
        self.test_tab.set_connected(False)
        self.program_tab.set_connected(False)
        self.test_tab.set_session_sending(False)

    def _start_read_thread(self):
        if self._read_thread and self._read_thread.isRunning():
            return
        self._read_thread = ReadThread(self._worker)
        self._read_thread.start()

    def _on_send_command(self):
        self._worker.send_command(self.test_tab.get_command_text())

    def _on_send_session(self):
        if not self._connected:
            QMessageBox.warning(self, "Not connected", "Please connect before sending a session.")
            return

        mode = self.config_tab.get_mode()
        protocol = self.config_tab.get_protocol()
        if mode != "initiator" and protocol != "serial":
            QMessageBox.warning(
                self,
                "Initiator required",
                "Send Session is for Initiator (client) mode.",
            )
            return

        if self._send_thread and self._send_thread.isRunning():
            return

        self.test_tab.set_session_sending(True)
        self._send_thread = SendSessionThread(
            self._worker,
            self.test_tab.get_command_text(),
            self.test_tab.get_payload_type(),
        )
        self._send_thread.finished.connect(self._on_send_session_finished)
        self._send_thread.start()

    def _on_send_session_finished(self):
        self.test_tab.set_session_sending(False)

    def _on_send_ack(self):
        self._worker.send_ack()

    def _on_send_program(self, steps):
        if not self._connected or not steps:
            return
        self._program_steps = list(steps)
        self._program_index = 0
        self._program_read_active = False
        self.program_tab.set_running(True)
        self.program_tab.add_log(f"Workflow started: {len(steps)} step(s).", "info")
        self._run_next_program_step()

    def _run_next_program_step(self):
        if not self.program_tab.is_running():
            return
        if self._program_index >= len(self._program_steps):
            self.program_tab.add_log("Workflow completed.", "ok")
            self.program_tab.set_running(False)
            return

        step_number = self._program_index + 1
        step = self._program_steps[self._program_index]
        if step["type"] == "write":
            command = step["command"]
            self.program_tab.add_log(f"WRITE step {step_number}: sending {command}", "info")
            self.program_tab.record_workflow_write(step_number, command)
            self._worker.send_command(command)
            self._program_index += 1
            QTimer.singleShot(0, self._run_next_program_step)
            return

        timeout = step["timeout"]
        self._program_read_active = True
        self.program_tab.start_read_window(step_number, timeout)
        self.program_tab.add_log(f"READ step {step_number}: capturing device data for {timeout} sec.", "info")
        self._program_timer.start(timeout * 1000)

    def _finish_program_read(self):
        if not self.program_tab.is_running() or not self._program_read_active:
            return
        self._program_read_active = False
        result = self.program_tab.finish_read_window()
        if result:
            self.program_tab.add_log(
                f"READ step {result['step']} complete: {len(result['payloads'])} frame(s), "
                f"{result['bytes']} byte(s).",
                "ok" if result["payloads"] else "warn",
            )
        self._program_index += 1
        self._run_next_program_step()

    def _stop_program(self, message: str = "Workflow stopped."):
        if not self.program_tab.is_running():
            return
        self._program_timer.stop()
        self._program_read_active = False
        self.program_tab.finish_read_window()
        self.program_tab.set_running(False)
        self.program_tab.add_log(message, "warn")

    def _on_download_program_logs(self):
        ip = self.config_tab.get_ip()
        default_name = f"program_log_{ip.replace('.', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        path, _ = QFileDialog.getSaveFileName(
            self, "Save program log", str(self._logs_dir() / default_name), "Text files (*.txt)"
        )
        if path:
            content = self.program_tab.build_log_text(
                ip, self.config_tab.get_port(), self.config_tab.get_mode(),
                self.config_tab.get_protocol(),
            )
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            self.program_tab.add_log(f"Log saved: {path}", "ok")

    def _on_frame_size(self, seq: int, byte_count: int):
        self._received_frame_sizes[seq] = byte_count

    def _on_frame_row(self, seq, direction, ctrl, data, cs, resp, status):
        if direction == "RX":
            byte_count = self._received_frame_sizes.pop(
                seq, len(data.encode("latin-1", errors="replace"))
            )
            if self._program_read_active:
                self.program_tab.capture_read_payload(seq, ctrl, data, cs, byte_count)
            if self.work_stack.currentWidget() is self.program_tab or self.program_tab.is_running():
                self.program_tab.add_log(
                    f"Received from device: [{seq}] {ctrl} ({byte_count} byte(s)).",
                    "info",
                )
        if self.work_stack.currentWidget() is self.program_tab:
            self.program_tab.add_frame_row(seq, direction, ctrl, data, cs, resp, status)
        else:
            self.test_tab.add_frame_row(seq, direction, ctrl, data, cs, resp, status)

    def _on_worker_log(self, message: str, level: str = ""):
        if self.work_stack.currentWidget() is self.program_tab:
            self.program_tab.add_log(message, level)
        else:
            self.test_tab.add_log(message, level)

    def _on_download_logs(self):
        ip = self.config_tab.get_ip()
        port = self.config_tab.get_port()
        mode = self.config_tab.get_mode()
        protocol = self.config_tab.get_protocol()
        payload_type = self.test_tab.get_payload_type()

        default_name = f"astm_log_{ip.replace('.','_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        path, _ = QFileDialog.getSaveFileName(
            self, "Save session log", str(self._logs_dir() / default_name), "Text files (*.txt)"
        )
        if path:
            content = self.test_tab.build_log_text(ip, port, mode, protocol, payload_type)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            self.test_tab.add_log(f"Log saved: {path}", "ok")

    @staticmethod
    def _logs_dir() -> Path:
        """Return a writable logs folder beside the EXE or source application."""
        base_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
        log_dir = base_dir / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        return log_dir
