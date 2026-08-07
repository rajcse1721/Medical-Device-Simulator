"""Program builder for creating a sequence of device reads and writes."""

from datetime import datetime
from html import escape

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QScrollArea, QSpinBox, QTextEdit, QVBoxLayout, QWidget,
)


class ProgramTab(QWidget):
    """Editable workflow used to run a planned read/write test sequence."""

    send_requested = pyqtSignal(list)
    direct_requested = pyqtSignal(dict)
    stop_requested = pyqtSignal()
    download_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("contentPanel")
        self._connected = False
        self._steps = []
        self._log_lines = []
        self._received_payloads = []
        self._sent_payloads = []
        self._read_windows = []
        self._workflow_writes = []
        self._active_read_window = None
        self._running = False
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(14)

        action_row = QHBoxLayout()
        action_row.setSpacing(14)
        self.write_btn = QPushButton("Write")
        self.read_btn = QPushButton("Read")
        for button in (self.write_btn, self.read_btn):
            button.setCheckable(True)
            button.setObjectName("operationBtn")
            button.setFixedWidth(120)
            action_row.addWidget(button)
        self.operation_group = QButtonGroup(self)
        self.operation_group.setExclusive(True)
        self.operation_group.addButton(self.write_btn)
        self.operation_group.addButton(self.read_btn)
        self.write_btn.setChecked(True)

        self.command_input = QLineEdit()
        self.command_input.setPlaceholderText(r"Command to write, e.g. *2A\04\r")
        action_row.addWidget(self.command_input, 1)
        self.timeout_input = QSpinBox()
        self.timeout_input.setRange(1, 3600)
        self.timeout_input.setValue(1)
        self.timeout_input.setSuffix(" sec")
        self.timeout_input.setFixedWidth(120)
        self.timeout_label = QLabel("Read timeout")
        action_row.addWidget(self.timeout_label)
        action_row.addWidget(self.timeout_input)
        self.start_btn = QPushButton("Start")
        self.start_btn.setObjectName("primaryBtn")
        self.start_btn.setFixedWidth(124)
        action_row.addWidget(self.start_btn)
        self.add_btn = QPushButton("Add Write")
        self.add_btn.setFixedWidth(136)
        action_row.addWidget(self.add_btn)
        root.addLayout(action_row)

        self.write_btn.toggled.connect(self._sync_operation_controls)
        self.read_btn.toggled.connect(self._sync_operation_controls)
        self.start_btn.clicked.connect(self._run_current_operation)
        self.add_btn.clicked.connect(self._add_step)

        self.workflow_frame = QFrame()
        self.workflow_frame.setObjectName("workflowFrame")
        workflow_layout = QVBoxLayout(self.workflow_frame)
        workflow_layout.setContentsMargins(16, 14, 16, 16)
        workflow_layout.setSpacing(12)
        workflow_header = QHBoxLayout()
        workflow_header.addWidget(QLabel("Workflow"))
        workflow_header.addStretch()
        self.send_btn = QPushButton("Start Workflow")
        self.send_btn.setObjectName("primaryBtn")
        self.send_btn.setFixedWidth(164)
        self.send_btn.clicked.connect(self._emit_program)
        workflow_header.addWidget(self.send_btn)
        self.clear_workflow_btn = QPushButton("Clear workflow")
        self.clear_workflow_btn.setFixedWidth(146)
        workflow_header.addWidget(self.clear_workflow_btn)
        workflow_layout.addLayout(workflow_header)

        self.steps_widget = QWidget()
        self.steps_layout = QVBoxLayout(self.steps_widget)
        self.steps_layout.setContentsMargins(0, 0, 0, 0)
        self.steps_layout.setSpacing(12)
        self.empty_label = QLabel("No steps added. Choose Read or Write, then add it to the workflow.")
        self.empty_label.setObjectName("emptyWorkflow")
        self.steps_layout.addWidget(self.empty_label)
        self.steps_layout.addStretch()
        self.steps_scroll = QScrollArea()
        self.steps_scroll.setWidgetResizable(True)
        self.steps_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.steps_scroll.setWidget(self.steps_widget)
        workflow_layout.addWidget(self.steps_scroll)
        root.addWidget(self.workflow_frame)

        log_frame = QFrame()
        log_frame.setObjectName("programLogFrame")
        log_layout = QVBoxLayout(log_frame)
        log_layout.setContentsMargins(16, 14, 16, 16)
        log_layout.setSpacing(12)
        log_header = QHBoxLayout()
        log_header.addWidget(QLabel("Program log"))
        log_header.addStretch()
        self.download_btn = QPushButton("Download logs")
        self.download_btn.setFixedWidth(140)
        self.clear_logs_btn = QPushButton("Clear logs")
        self.clear_logs_btn.setFixedWidth(140)
        log_header.addWidget(self.download_btn)
        log_header.addWidget(self.clear_logs_btn)
        log_layout.addLayout(log_header)
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setObjectName("logBox")
        self.log_box.setMinimumHeight(200)
        log_layout.addWidget(self.log_box, 1)
        root.addWidget(log_frame, 1)
        self.clear_workflow_btn.clicked.connect(self._clear_steps)
        self.clear_logs_btn.clicked.connect(self.clear_logs)
        self.download_btn.clicked.connect(self.download_requested)
        self._sync_operation_controls()
        self._sync_enabled_state()
        self._update_workflow_height()

    def _sync_operation_controls(self):
        is_write = self.write_btn.isChecked()
        self.command_input.setVisible(is_write)
        self.timeout_label.setVisible(not is_write)
        self.timeout_input.setVisible(not is_write)
        self.start_btn.setText("Send" if is_write else "Start Read")
        self.add_btn.setText("Add Write" if is_write else "Add Read")

    def _add_step(self):
        step = self._current_step()
        if step is None:
            return
        if step["type"] == "write":
            self.command_input.clear()
        self._steps.append(step)
        self._render_steps()
        self._sync_enabled_state()

    def _run_current_operation(self):
        step = self._current_step()
        if step is not None:
            self.direct_requested.emit(step)

    def _current_step(self):
        if self.write_btn.isChecked():
            command = self.command_input.text()
            if not command.strip():
                self.command_input.setFocus()
                return None
            return {"type": "write", "command": command}
        return {"type": "read", "timeout": self.timeout_input.value()}

    def _render_steps(self):
        while self.steps_layout.count() > 1:
            item = self.steps_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not self._steps:
            self.empty_label = QLabel(
                "No steps added. Choose Read or Write, then add it to the workflow."
            )
            self.empty_label.setObjectName("emptyWorkflow")
            self.steps_layout.insertWidget(0, self.empty_label)
            self._update_workflow_height()
            return
        for index, step in enumerate(self._steps):
            row = QFrame()
            row.setObjectName("workflowStep")
            layout = QHBoxLayout(row)
            layout.setContentsMargins(16, 12, 14, 12)
            layout.setSpacing(14)
            number = QLabel(str(index + 1))
            number.setObjectName("stepNumber")
            number.setAlignment(Qt.AlignmentFlag.AlignCenter)
            number.setFixedWidth(30)
            layout.addWidget(number)
            if step["type"] == "write":
                kind, detail = "WRITE", step["command"]
            else:
                kind, detail = "READ", f"Wait for device data (timeout: {step['timeout']} sec)"
            tag = QLabel(kind)
            tag.setObjectName("writeTag" if step["type"] == "write" else "readTag")
            tag.setFixedWidth(68)
            layout.addWidget(tag)
            detail_label = QLabel(detail)
            detail_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(detail_label, 1)
            remove = QPushButton("Remove")
            remove.setFixedWidth(100)
            remove.setEnabled(not self._running)
            remove.clicked.connect(lambda _checked=False, i=index: self._remove_step(i))
            layout.addWidget(remove)
            self.steps_layout.insertWidget(index, row)
        self._update_workflow_height()

    def _update_workflow_height(self):
        """Keep an empty workflow compact; show a scroll bar for longer workflows."""
        row_height = 72
        content_height = 72 if not self._steps else min(440, len(self._steps) * row_height + 12)
        self.steps_scroll.setFixedHeight(content_height)
        # Header, spacing, and frame margins together require about 84 pixels.
        self.workflow_frame.setFixedHeight(content_height + 84)

    def _remove_step(self, index):
        self._steps.pop(index)
        self._render_steps()
        self._sync_enabled_state()

    def _clear_steps(self):
        self._steps.clear()
        self._render_steps()
        self._sync_enabled_state()

    def _emit_program(self):
        if self._running:
            self.stop_requested.emit()
            return
        self.send_requested.emit(list(self._steps))

    def add_log(self, message: str, level: str = "", include_in_export: bool = True):
        ts = datetime.now().strftime("%H:%M:%S")
        colors = {"ok": "#15803D", "err": "#B91C1C", "info": "#1D4ED8", "warn": "#B45309"}
        color = colors.get(level, "#4B5563")
        display_message = escape(message).replace("\n", "<br>")
        self.log_box.append(
            f'<span style="color:#6B7280">[{ts}]</span> '
            f'<span style="color:{color}">{display_message}</span>'
        )
        self.log_box.verticalScrollBar().setValue(self.log_box.verticalScrollBar().maximum())
        if include_in_export:
            self._log_lines.append(f"[{ts}] {message}")

    def add_frame_row(self, seq: int, direction: str, ctrl: str,
                      data: str, cs: str, response: str, status: str):
        """Record the full device payload, without the Test view's visual shortening."""
        payload = {"seq": seq, "control": ctrl, "data": data, "checksum": cs}
        (self._received_payloads if direction == "RX" else self._sent_payloads).append(payload)
        checksum = f" CS:{cs}" if cs else ""
        self.add_log(f"[{seq}] {direction} {ctrl}{checksum}  {data}", status, include_in_export=False)

    def start_read_window(self, step_number: int, timeout: int, run_label: str = "Workflow"):
        self._active_read_window = {
            "step": step_number, "timeout": timeout, "run_label": run_label,
            "payloads": [], "bytes": 0, "started_at": datetime.now(),
            "completed": False,
        }

    def capture_read_payload(self, seq: int, ctrl: str, data: str, cs: str, byte_count: int):
        if self._active_read_window is None:
            return
        self._active_read_window["payloads"].append({
            "seq": seq, "control": ctrl, "data": data, "checksum": cs, "bytes": byte_count,
        })
        self._active_read_window["bytes"] += byte_count

    def complete_active_read_window(self):
        if self._active_read_window is not None:
            self._active_read_window["completed"] = True

    def finish_read_window(self):
        if self._active_read_window is None:
            return None
        window = self._active_read_window
        self._active_read_window = None
        window["ended_at"] = datetime.now()
        window["elapsed"] = max(
            0, round((window["ended_at"] - window["started_at"]).total_seconds(), 1)
        )
        self._read_windows.append(window)
        return window

    def record_workflow_write(self, step_number: int, command: str, run_label: str = "Workflow"):
        self._workflow_writes.append({
            "step": step_number, "command": command, "run_label": run_label, "time": datetime.now(),
        })

    def clear_logs(self):
        self.log_box.clear()
        self._log_lines.clear()
        self._received_payloads.clear()
        self._sent_payloads.clear()
        self._read_windows.clear()
        self._workflow_writes.clear()
        self._active_read_window = None

    def build_log_text(self, ip: str, port: int, mode: str, protocol: str) -> str:
        lines = [
            "==============================================",
            "  DeviceConnect Simulator — Program Log",
            "==============================================",
            f"  Protocol : {protocol.upper()}",
            f"  Device   : {ip}",
            f"  Port     : {port}",
            f"  Mode     : {mode}",
            f"  Date     : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "==============================================",
            "",
            "--- READ results ---",
        ]
        lines += self._format_read_windows() or ["No completed READ actions."]
        lines += ["", "--- All data received from device (complete payloads) ---"]
        lines += self._format_payloads(self._received_payloads, "RECEIVED") or ["No data received from the device."]
        lines += ["", "--- Sent to device (complete payloads) ---"]
        lines += self._format_payloads(self._sent_payloads, "WRITE") or ["No data sent to the device."]
        lines += ["", "--- Connection and status events ---", *self._log_lines, ""]
        return "\n".join(lines)

    def _format_read_windows(self):
        lines = []
        for window in self._read_windows:
            payloads = window["payloads"]
            heading = (
                f"READ step {window['step']}" if window.get("run_label", "Workflow") == "Workflow"
                else "READ"
            )
            if not window.get("completed", True):
                heading = (
                    f"{heading} (stopped after {window.get('elapsed', 0)} sec; "
                    f"selected time: {window['timeout']} sec)"
                )
            lines.extend([
                f"{heading} — duration: {window['timeout']} sec",
            ])
            if not payloads:
                lines.append("No device data received during this READ.")
            else:
                lines.extend([
                    f"Device data received: {window['bytes']} byte(s)",
                    "Captured data:",
                ])
                for payload in payloads:
                    lines.append(payload["data"])
            lines.append("----------------------------------------------")
        return lines

    def _format_workflow_writes(self):
        lines = []
        for item in self._workflow_writes:
            heading = (
                f"WRITE step {item['step']}" if item.get("run_label", "Workflow") == "Workflow"
                else "WRITE"
            )
            lines.extend([
                f"{heading} [{item['time'].strftime('%H:%M:%S')}]",
                item["command"],
                "----------------------------------------------",
            ])
        return lines

    @staticmethod
    def _format_payloads(payloads, action: str = ""):
        lines = []
        for payload in payloads:
            checksum = f" (checksum: {payload['checksum']})" if payload["checksum"] else ""
            lines.extend([
                f"[{payload['seq']}] {action}{checksum}",
                payload["data"],
                "----------------------------------------------",
            ])
        return lines

    def set_connected(self, connected: bool):
        self._connected = connected
        self._sync_enabled_state()

    def set_running(self, running: bool):
        self._running = running
        self.send_btn.setText("Stop Workflow" if running else "Start Workflow")
        self.send_btn.setObjectName("dangerBtn" if running else "primaryBtn")
        self.send_btn.style().unpolish(self.send_btn)
        self.send_btn.style().polish(self.send_btn)
        for widget in (self.write_btn, self.read_btn, self.command_input, self.timeout_input,
                       self.start_btn, self.add_btn, self.clear_workflow_btn, self.clear_logs_btn):
            widget.setEnabled(not running)
        self._render_steps()
        self._sync_enabled_state()

    def is_running(self) -> bool:
        return self._running

    def _sync_enabled_state(self):
        self.send_btn.setEnabled(self._connected and (self._running or bool(self._steps)))
        self.start_btn.setEnabled(self._connected and not self._running)
