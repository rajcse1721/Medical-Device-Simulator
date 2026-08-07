"""
Main application window - combines Config and Test sections in one screen.
"""

from datetime import datetime

from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QLabel,
    QMainWindow,
    QMessageBox,
<<<<<<< Updated upstream
=======
    QPushButton,
    QHBoxLayout,
    QStackedWidget,
    QStyle,
>>>>>>> Stashed changes
    QVBoxLayout,
    QWidget,
)

from ui.config_tab import ConfigTab
from ui.test_tab import TestTab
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
    font-size: 12px;
    font-weight: 500;
}
QLabel#sectionTitle {
    color: #17212B;
    font-size: 13px;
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
    padding: 0 10px;
    color: #17212B;
    height: 36px;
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
    padding: 0 16px;
    color: #17212B;
    font-size: 12px;
    height: 36px;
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
<<<<<<< Updated upstream
=======
QPushButton#viewSelector {
    background: #FFFFFF;
    border: 1px solid #B7C2D0;
    border-radius: 5px;
    font-weight: 600;
    min-width: 104px;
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
QFrame#workflowFrame, QFrame#programLogFrame {
    background: #F8FAFC;
    border: 1px solid #D7DEE8;
    border-radius: 5px;
}
QFrame#commandFrame, QFrame#flowFrame, QFrame#testLogFrame {
    background: transparent;
    border: none;
    border-radius: 0;
}
QFrame#workflowStep {
    background: #FFFFFF;
    border: 1px solid #E0E6EE;
    border-radius: 4px;
}
QLabel#stepNumber { color: #FFFFFF; background: #64748B; border-radius: 13px; font-weight: bold; }
QLabel#writeTag { color: #1D4ED8; font-weight: bold; }
QLabel#readTag { color: #047857; font-weight: bold; }
QLabel#emptyWorkflow { color: #8A94A3; }
QLabel#panelTitle {
    color: #243040;
    font-size: 12px;
    font-weight: 600;
    background: transparent;
}
>>>>>>> Stashed changes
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
    font-size: 12px;
    padding: 8px;
}
QTextEdit#commandBox {
    background: #FFFFFF;
    border: 1px solid #CCD6E2;
    border-radius: 4px;
    color: #17212B;
    font-family: 'Courier New', monospace;
    font-size: 12px;
    padding: 8px;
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
    font-size: 12px;
}
QHeaderView::section {
    background: #EEF3F8;
    color: #5D6673;
    border: none;
    border-bottom: 1px solid #D7DEE8;
    padding: 6px 10px;
    font-size: 11px;
    font-weight: bold;
    letter-spacing: 0;
}
QTableWidget::item {
    padding: 6px 10px;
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
    APP_VERSION = "1.0.0"

    def __init__(self):
        super().__init__()
        self.setWindowTitle("DeviceConnect Simulator")
        self.setMinimumSize(1160, 880)
        self.resize(1360, 960)
        self.setStyleSheet(STYLESHEET)

        self._worker = TcpWorker()
        self._conn_thread = None
        self._read_thread = None
        self._send_thread = None
        self._connected = False
<<<<<<< Updated upstream
=======
        self._program_steps = []
        self._program_index = 0
        self._program_run_label = "Workflow"
        self._program_read_active = False
        self._program_read_finish_queued = False
        self._received_frame_sizes = {}
        self._program_timer = QTimer(self)
        self._program_timer.setSingleShot(True)
        self._program_timer.timeout.connect(self._finish_program_read)
>>>>>>> Stashed changes

        self._build_ui()
        self._wire_signals()
        self.menuBar().hide()

    def _show_about(self):
        QMessageBox.about(
            self,
            "About",
            "<b>DeviceConnect Simulator</b><br><br>"
            f"Version {self.APP_VERSION}<br>"
            "Developed by Rajesh.<br>"
            "Medical device communication testing tool.",
        )

    def _build_ui(self):
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        self.config_tab = ConfigTab()
        self.test_tab = TestTab()

<<<<<<< Updated upstream
        config_section = self._build_section("Config", self.config_tab)
        config_section.setMaximumHeight(300)
        test_section = self._build_section("Test", self.test_tab)
=======
        config_section = self._build_section("Config", self.config_tab, include_help=True)
        config_section.setMaximumHeight(220)
        work_section = self._build_work_section()
>>>>>>> Stashed changes

        layout.addWidget(config_section, 0)
        layout.addWidget(test_section, 1)

        self.setCentralWidget(root)

    def _build_section(self, title: str, body: QWidget, include_help: bool = False):
        section = QFrame()
        section.setObjectName("sectionFrame")

        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(16, 8, 8, 0)

        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")
        title_row.addWidget(title_label)
        title_row.addStretch()
        if include_help:
            help_button = QPushButton()
            help_button.setToolTip("About DeviceConnect Simulator")
            help_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MessageBoxQuestion))
            help_button.setFixedSize(24, 24)
            help_button.clicked.connect(self._show_about)
            title_row.addWidget(help_button)
        layout.addLayout(title_row)
        layout.addWidget(body)

        return section

<<<<<<< Updated upstream
=======
    def _build_work_section(self):
        section = QFrame()
        section.setObjectName("sectionFrame")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(10)

        selector = QHBoxLayout()
        selector.setSpacing(10)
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

>>>>>>> Stashed changes
    def _wire_signals(self):
        self.config_tab.conn_btn.clicked.connect(self._on_connect_toggle)

        self._worker.connected.connect(self._on_connected)
        self._worker.disconnected.connect(self._on_disconnected)
        self._worker.error.connect(self._on_error)
        self._worker.log.connect(self.config_tab.add_log)
        self._worker.log.connect(self.test_tab.add_log)
        self._worker.frame_row.connect(self._on_frame_row)
        self._worker.frame_update.connect(self.test_tab.update_frame_row)

        self.test_tab.send_cmd_btn.clicked.connect(self._on_send_command)
        self.test_tab.session_btn.clicked.connect(self._on_send_session)
        self.test_tab.ack_btn.clicked.connect(self._on_send_ack)
        self.test_tab.dl_btn.clicked.connect(self._on_download_logs)
        self.test_tab.auto_ack_cb.toggled.connect(self._worker.set_auto_ack)
<<<<<<< Updated upstream
=======
        self.program_tab.send_requested.connect(self._on_send_program)
        self.program_tab.direct_requested.connect(self._on_run_direct_operation)
        self.program_tab.stop_requested.connect(self._stop_program)
        self.program_tab.download_requested.connect(self._on_download_program_logs)
>>>>>>> Stashed changes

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
        self._start_read_thread()
        self.config_tab.add_log("Ready to read medical device data.", "ok")

    def _on_disconnected(self):
        self._connected = False
        self.config_tab.set_disconnected()
        self.test_tab.set_connected(False)
        self.test_tab.set_session_sending(False)

    def _on_error(self, msg: str):
        self._connected = False
        self.config_tab.set_error(msg)
        self.test_tab.set_connected(False)
        self.test_tab.set_session_sending(False)

    def _start_read_thread(self):
        if self._read_thread and self._read_thread.isRunning():
            return
        self._read_thread = ReadThread(self._worker)
        self._read_thread.start()

    def _on_send_command(self):
        if self.test_tab.should_send_as_session():
            self._start_test_send_session(self.test_tab.get_payload_type(), "Please connect before sending this payload.")
            return

        self._worker.send_command(self.test_tab.get_command_text())

    def _on_send_session(self):
        self._start_test_send_session(self.test_tab.get_payload_type(), "Please connect before sending a session.")

    def _start_test_send_session(self, payload_type: str, disconnected_message: str):
        if not self._connected:
            QMessageBox.warning(self, "Not connected", disconnected_message)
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
<<<<<<< Updated upstream
        self._send_thread = SendSessionThread(self._worker, self.test_tab.get_command_text())
=======
        self._send_thread = SendSessionThread(
            self._worker,
            self.test_tab.get_command_text(),
            payload_type,
        )
>>>>>>> Stashed changes
        self._send_thread.finished.connect(self._on_send_session_finished)
        self._send_thread.start()

    def _on_send_session_finished(self):
        self.test_tab.set_session_sending(False)

    def _on_send_ack(self):
        self._worker.send_ack()

<<<<<<< Updated upstream
    def _on_frame_row(self, seq, direction, ctrl, data, cs, resp, status):
        self.test_tab.add_frame_row(seq, direction, ctrl, data, cs, resp, status)
=======
    def _on_send_program(self, steps):
        self._start_program_run(steps, "Workflow")

    def _on_run_direct_operation(self, step):
        self._start_program_run([step], "Single")

    def _start_program_run(self, steps, label: str):
        if not self._connected or not steps:
            return
        self._program_steps = list(steps)
        self._program_index = 0
        self._program_run_label = label
        self._program_read_active = False
        self._program_read_finish_queued = False
        self.program_tab.set_running(True)
        if label == "Workflow":
            self.program_tab.add_log(f"Workflow started: {len(steps)} step(s).", "info")
        self._run_next_program_step()

    def _run_next_program_step(self):
        if not self.program_tab.is_running():
            return
        if self._program_index >= len(self._program_steps):
            if self._program_run_label == "Workflow":
                self.program_tab.add_log("Workflow finished.", "ok")
            self.program_tab.set_running(False)
            return

        step_number = self._program_index + 1
        step = self._program_steps[self._program_index]
        action_label = (
            f"{step['type'].upper()} step {step_number}"
            if self._program_run_label == "Workflow"
            else step["type"].upper()
        )
        if step["type"] == "write":
            command = step["command"]
            self.program_tab.add_log(f"{action_label}: {command}", "info")
            self.program_tab.record_workflow_write(step_number, command, self._program_run_label)
            self._worker.send_command(command)
            self._program_index += 1
            QTimer.singleShot(0, self._run_next_program_step)
            return

        timeout = step["timeout"]
        self._program_read_active = True
        self._program_read_finish_queued = False
        self.program_tab.start_read_window(step_number, timeout, self._program_run_label)
        self.program_tab.add_log(
            f"{action_label} started: collecting device data for {timeout} sec.",
            "info",
        )
        self._program_timer.start(timeout * 1000)

    def _finish_program_read(self):
        if not self.program_tab.is_running() or not self._program_read_active:
            return
        self._program_timer.stop()
        self._program_read_active = False
        self._program_read_finish_queued = False
        self.program_tab.complete_active_read_window()
        result = self.program_tab.finish_read_window()
        if result:
            action_label = (
                f"READ step {result['step']}"
                if result.get("run_label", "Workflow") == "Workflow"
                else "READ"
            )
            if result["payloads"]:
                received_data = "\n".join(payload["data"] for payload in result["payloads"])
                elapsed = result.get("elapsed", result["timeout"])
                self.program_tab.add_log(
                    f"{action_label} finished after {elapsed} sec.",
                    "ok",
                )
                self.program_tab.add_log(
                    f"Data received during this READ:\n{received_data}",
                    "ok",
                )
            else:
                self.program_tab.add_log(
                    f"{action_label} finished: {result['timeout']} sec completed. "
                    "No device data received.",
                    "warn",
                )
        self._program_index += 1
        self._run_next_program_step()

    def _stop_program(self, message: str = "Workflow stopped."):
        if not self.program_tab.is_running():
            return
        self._program_timer.stop()
        result = self.program_tab.finish_read_window() if self._program_read_active else None
        self._program_read_active = False
        self._program_read_finish_queued = False
        if result:
            action_label = (
                f"READ step {result['step']}"
                if result.get("run_label", "Workflow") == "Workflow"
                else "READ"
            )
            self.program_tab.add_log(
                f"{action_label} stopped after {result['elapsed']} sec "
                f"(selected time: {result['timeout']} sec).",
                "warn",
            )
            if result["payloads"]:
                received_data = "\n".join(payload["data"] for payload in result["payloads"])
                self.program_tab.add_log(
                    f"Data received before READ stopped:\n{received_data}",
                    "warn",
                )
            else:
                self.program_tab.add_log("No device data received before READ stopped.", "warn")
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
            captured_by_read = self._program_read_active
            if captured_by_read:
                self.program_tab.capture_read_payload(seq, ctrl, data, cs, byte_count)
            if (self.work_stack.currentWidget() is self.program_tab or self.program_tab.is_running()) and not captured_by_read:
                self.program_tab.add_log(
                    f"Device data received outside READ: {byte_count} byte(s) ({ctrl}).",
                    "info",
                )
        if self.work_stack.currentWidget() is self.program_tab:
            self.program_tab.add_frame_row(seq, direction, ctrl, data, cs, resp, status)
        else:
            self.test_tab.add_frame_row(seq, direction, ctrl, data, cs, resp, status)
        if direction == "RX" and captured_by_read and ctrl == "EOT" and not self._program_read_finish_queued:
            self._program_read_finish_queued = True
            QTimer.singleShot(0, self._finish_program_read)

    def _on_worker_log(self, message: str, level: str = ""):
        if self.work_stack.currentWidget() is self.program_tab:
            self.program_tab.add_log(message, level)
        else:
            self.test_tab.add_log(message, level)
>>>>>>> Stashed changes

    def _on_download_logs(self):
        ip = self.config_tab.get_ip()
        port = self.config_tab.get_port()
        mode = self.config_tab.get_mode()
        protocol = self.config_tab.get_protocol()

        default_name = f"astm_log_{ip.replace('.','_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        path, _ = QFileDialog.getSaveFileName(
            self, "Save session log", default_name, "Text files (*.txt)"
        )
        if path:
            content = self.test_tab.build_log_text(ip, port, mode, protocol)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            self.test_tab.add_log(f"Log saved: {path}", "ok")
