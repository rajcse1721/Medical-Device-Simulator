"""Program builder for creating a sequence of device reads and writes."""

from datetime import datetime

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QScrollArea, QSpinBox, QTextEdit, QVBoxLayout, QWidget,
)


class ProgramTab(QWidget):
    """Editable workflow used to run a planned read/write test sequence."""

    send_requested = pyqtSignal(list)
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
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self.write_btn = QPushButton("Write")
        self.read_btn = QPushButton("Read")
        for button in (self.write_btn, self.read_btn):
            button.setCheckable(True)
            button.setObjectName("operationBtn")
            button.setFixedWidth(92)
            action_row.addWidget(button)
        self.operation_group = QButtonGroup(self)
        self.operation_group.setExclusive(True)
        self.operation_group.addButton(self.write_btn)
        self.operation_group.addButton(self.read_btn)
        self.write_btn.setChecked(True)

        self.command_input = QLineEdit()
        self.command_input.setPlaceholderText("Command to write")
        action_row.addWidget(self.command_input, 1)
        self.timeout_input = QSpinBox()
        self.timeout_input.setRange(1, 3600)
        self.timeout_input.setValue(30)
        self.timeout_input.setSuffix(" sec")
        self.timeout_input.setFixedWidth(98)
        self.timeout_label = QLabel("Read timeout")
        action_row.addWidget(self.timeout_label)
        action_row.addWidget(self.timeout_input)
        self.add_btn = QPushButton("Add Write")
        self.add_btn.setFixedWidth(104)
        action_row.addWidget(self.add_btn)
        root.addLayout(action_row)

        self.write_btn.toggled.connect(self._sync_operation_controls)
        self.read_btn.toggled.connect(self._sync_operation_controls)
        self.add_btn.clicked.connect(self._add_step)

        workflow_frame = QFrame()
        workflow_frame.setObjectName("workflowFrame")
        workflow_layout = QVBoxLayout(workflow_frame)
        workflow_layout.setContentsMargins(12, 10, 12, 12)
        workflow_layout.setSpacing(8)
        workflow_header = QHBoxLayout()
        workflow_header.addWidget(QLabel("Workflow"))
        workflow_header.addStretch()
        self.clear_workflow_btn = QPushButton("Clear workflow")
        self.clear_workflow_btn.setFixedWidth(112)
        workflow_header.addWidget(self.clear_workflow_btn)
        workflow_layout.addLayout(workflow_header)

        self.steps_widget = QWidget()
        self.steps_layout = QVBoxLayout(self.steps_widget)
        self.steps_layout.setContentsMargins(0, 0, 0, 0)
        self.steps_layout.setSpacing(6)
        self.empty_label = QLabel("No steps added. Choose Read or Write, then add it to the workflow.")
        self.empty_label.setObjectName("emptyWorkflow")
        self.steps_layout.addWidget(self.empty_label)
        self.steps_layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self.steps_widget)
        workflow_layout.addWidget(scroll, 1)
        root.addWidget(workflow_frame, 1)

        log_row = QHBoxLayout()
        log_col = QVBoxLayout()
        log_col.setSpacing(4)
        log_col.addWidget(QLabel("Program log"))
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setObjectName("logBox")
        self.log_box.setFixedHeight(120)
        log_col.addWidget(self.log_box)
        log_row.addLayout(log_col, 1)
        log_actions = QVBoxLayout()
        log_actions.addStretch()
        self.download_btn = QPushButton("Download logs")
        self.download_btn.setFixedWidth(130)
        self.clear_logs_btn = QPushButton("Clear logs")
        self.clear_logs_btn.setFixedWidth(130)
        log_actions.addWidget(self.download_btn)
        log_actions.addWidget(self.clear_logs_btn)
        log_row.addLayout(log_actions)
        root.addLayout(log_row)

        footer = QHBoxLayout()
        footer.addStretch()
        self.send_btn = QPushButton("Start Workflow")
        self.send_btn.setObjectName("primaryBtn")
        self.send_btn.setFixedWidth(130)
        self.send_btn.clicked.connect(self._emit_program)
        footer.addWidget(self.send_btn)
        root.addLayout(footer)
        self.clear_workflow_btn.clicked.connect(self._clear_steps)
        self.clear_logs_btn.clicked.connect(self.clear_logs)
        self.download_btn.clicked.connect(self.download_requested)
        self._sync_operation_controls()
        self._sync_enabled_state()

    def _sync_operation_controls(self):
        is_write = self.write_btn.isChecked()
        self.command_input.setVisible(is_write)
        self.timeout_label.setVisible(not is_write)
        self.timeout_input.setVisible(not is_write)
        self.add_btn.setText("Add Write" if is_write else "Add Read")

    def _add_step(self):
        if self.write_btn.isChecked():
            command = self.command_input.text().strip()
            if not command:
                self.command_input.setFocus()
                return
            step = {"type": "write", "command": command}
            self.command_input.clear()
        else:
            step = {"type": "read", "timeout": self.timeout_input.value()}
        self._steps.append(step)
        self._render_steps()
        self._sync_enabled_state()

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
            return
        for index, step in enumerate(self._steps):
            row = QFrame()
            row.setObjectName("workflowStep")
            layout = QHBoxLayout(row)
            layout.setContentsMargins(10, 6, 8, 6)
            layout.setSpacing(8)
            number = QLabel(str(index + 1))
            number.setObjectName("stepNumber")
            number.setAlignment(Qt.AlignmentFlag.AlignCenter)
            number.setFixedWidth(22)
            layout.addWidget(number)
            if step["type"] == "write":
                kind, detail = "WRITE", step["command"]
            else:
                kind, detail = "READ", f"Wait for device data (timeout: {step['timeout']} sec)"
            tag = QLabel(kind)
            tag.setObjectName("writeTag" if step["type"] == "write" else "readTag")
            tag.setFixedWidth(48)
            layout.addWidget(tag)
            detail_label = QLabel(detail)
            detail_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(detail_label, 1)
            remove = QPushButton("Remove")
            remove.setFixedWidth(76)
            remove.setEnabled(not self._running)
            remove.clicked.connect(lambda _checked=False, i=index: self._remove_step(i))
            layout.addWidget(remove)
            self.steps_layout.insertWidget(index, row)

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
        self.log_box.append(
            f'<span style="color:#6B7280">[{ts}]</span> '
            f'<span style="color:{color}">{message}</span>'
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

    def start_read_window(self, step_number: int, timeout: int):
        self._active_read_window = {
            "step": step_number, "timeout": timeout, "payloads": [], "bytes": 0,
        }

    def capture_read_payload(self, seq: int, ctrl: str, data: str, cs: str, byte_count: int):
        if self._active_read_window is None:
            return
        self._active_read_window["payloads"].append({
            "seq": seq, "control": ctrl, "data": data, "checksum": cs, "bytes": byte_count,
        })
        self._active_read_window["bytes"] += byte_count

    def finish_read_window(self):
        if self._active_read_window is None:
            return None
        window = self._active_read_window
        self._active_read_window = None
        self._read_windows.append(window)
        return window

    def record_workflow_write(self, step_number: int, command: str):
        self._workflow_writes.append({"step": step_number, "command": command, "time": datetime.now()})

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
            "--- Workflow read results ---",
        ]
        lines += self._format_read_windows() or ["No completed READ steps."]
        lines += ["", "--- Workflow writes ---"]
        lines += self._format_workflow_writes() or ["No completed WRITE steps."]
        lines += ["", "--- All received from device (complete payloads) ---"]
        lines += self._format_payloads(self._received_payloads, "READ") or ["No data received from the device."]
        lines += ["", "--- Sent to device (complete payloads) ---"]
        lines += self._format_payloads(self._sent_payloads, "WRITE") or ["No data sent to the device."]
        lines += ["", "--- Connection and status events ---", *self._log_lines, ""]
        return "\n".join(lines)

    def _format_read_windows(self):
        lines = []
        for window in self._read_windows:
            payloads = window["payloads"]
            lines.extend([
                f"READ step {window['step']} — duration: {window['timeout']} sec",
                f"Frames received: {len(payloads)}",
                f"Bytes received: {window['bytes']}",
            ])
            if payloads:
                lines.append("Payloads:")
                for payload in payloads:
                    checksum = f" (checksum: {payload['checksum']})" if payload["checksum"] else ""
                    lines.extend([f"  [{payload['seq']}] {payload['control']}{checksum} — {payload['bytes']} bytes", payload["data"]])
            else:
                lines.append("No data received during this read window.")
            lines.append("----------------------------------------------")
        return lines

    def _format_workflow_writes(self):
        lines = []
        for item in self._workflow_writes:
            lines.extend([
                f"WRITE step {item['step']} [{item['time'].strftime('%H:%M:%S')}]",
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
                       self.add_btn, self.clear_workflow_btn, self.clear_logs_btn):
            widget.setEnabled(not running)
        self._render_steps()
        self._sync_enabled_state()

    def is_running(self) -> bool:
        return self._running

    def _sync_enabled_state(self):
        self.send_btn.setEnabled(self._connected and (self._running or bool(self._steps)))
