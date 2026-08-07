"""
Test tab — device read flow, optional manual ACK/command, test log, download logs.
"""

from datetime import datetime

from PyQt6.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QTextEdit, QAbstractItemView, QCheckBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QBrush


STATUS_COLORS = {
    "ok":   ("#EAF3DE", "#27500A"),
    "nak":  ("#FCEBEB", "#791F1F"),
    "err":  ("#FCEBEB", "#A32D2D"),
    "warn": ("#FAEEDA", "#633806"),
    "run":  ("#DBEAFE", "#1D4ED8"),
}

DIR_COLORS = {
    "TX": ("#DBEAFE", "#1D4ED8"),
    "RX": ("#E1F5EE", "#085041"),
}


class TestTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("contentPanel")
        self._log_lines = []
        self._connected = False
        self._sending_session = False
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(14)

        # ── Controls row ────────────────────────────────────────────────────
        command_frame = QFrame()
        command_frame.setObjectName("commandFrame")
        ctrl_col = QVBoxLayout(command_frame)
        ctrl_col.setContentsMargins(0, 0, 0, 0)
        ctrl_col.setSpacing(12)

        header_row = QHBoxLayout()
<<<<<<< Updated upstream
        header_row.setSpacing(8)
        header_row.addWidget(QLabel("Command / ASTM records"))
=======
        header_row.setSpacing(14)
        self.payload_label = QLabel("Command / payload (auto-detected)")
        self.payload_label.setObjectName("panelTitle")
        header_row.addWidget(self.payload_label)
>>>>>>> Stashed changes
        header_row.addStretch()

        self.auto_ack_cb = QCheckBox("Auto ACK")
        self.auto_ack_cb.setChecked(False)

        self.session_btn = QPushButton("Send Session")
        self.session_btn.setFixedHeight(40)
        self.session_btn.setFixedWidth(160)
        self.session_btn.setObjectName("primaryBtn")
        self.session_btn.setEnabled(False)

        self.send_cmd_btn = QPushButton("Send")
        self.send_cmd_btn.setFixedHeight(40)
        self.send_cmd_btn.setFixedWidth(116)
        self.send_cmd_btn.setObjectName("primaryBtn")
        self.send_cmd_btn.setEnabled(False)

        self.ack_btn = QPushButton("Send ACK")
        self.ack_btn.setFixedHeight(40)
        self.ack_btn.setFixedWidth(136)
        self.ack_btn.setEnabled(False)

        header_row.addWidget(self.auto_ack_cb)
        header_row.addWidget(self.session_btn)
        header_row.addWidget(self.send_cmd_btn)
        header_row.addWidget(self.ack_btn)
        ctrl_col.addLayout(header_row)

        self.cmd_input = QTextEdit()
<<<<<<< Updated upstream
        self.cmd_input.setPlaceholderText("Manual command, or one ASTM record per line for Send Session")
=======
        self.cmd_input.setPlaceholderText(
            r"Enter ASTM, HL7, or raw command bytes. Raw commands support <CR>/<LF>, \04, \00, \7f."
        )
>>>>>>> Stashed changes
        self.cmd_input.setObjectName("commandBox")
        self.cmd_input.setMinimumHeight(180)
        self.cmd_input.setMaximumHeight(230)
        self.cmd_input.setFont(QFont("Courier New", 11))
        ctrl_col.addWidget(self.cmd_input)

        root.addWidget(command_frame)

        # ── Frame table label ────────────────────────────────────────────────
<<<<<<< Updated upstream
        root.addWidget(QLabel("ASTM frame-by-frame flow"))
=======
        flow_frame = QFrame()
        flow_frame.setObjectName("flowFrame")
        flow_layout = QVBoxLayout(flow_frame)
        flow_layout.setContentsMargins(0, 0, 0, 0)
        flow_layout.setSpacing(12)
        flow_title = QLabel("Communication flow")
        flow_title.setObjectName("panelTitle")
        flow_layout.addWidget(flow_title)
>>>>>>> Stashed changes

        # ── Frame table ──────────────────────────────────────────────────────
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["#", "Dir", "Control", "Frame data", "CS", "Response"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(False)
        self.table.setFont(QFont("Courier New", 11))
        self.table.setMinimumHeight(280)

        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(0, 40)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(1, 60)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(2, 104)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(4, 64)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(5, 108)

        flow_layout.addWidget(self.table, 1)
        root.addWidget(flow_frame, 2)

        # ── Bottom row: log + download ────────────────────────────────────────
        log_frame = QFrame()
        log_frame.setObjectName("testLogFrame")
        log_layout = QVBoxLayout(log_frame)
        log_layout.setContentsMargins(0, 0, 0, 0)
        log_layout.setSpacing(12)
        log_header = QHBoxLayout()
        log_title = QLabel("Test log")
        log_title.setObjectName("panelTitle")
        log_header.addWidget(log_title)
        log_header.addStretch()
        self.dl_btn = QPushButton("Download logs")
        self.dl_btn.setFixedHeight(40)
        self.dl_btn.setFixedWidth(152)
        self.clear_logs_btn = QPushButton("Clear logs")
        self.clear_logs_btn.setFixedHeight(40)
        self.clear_logs_btn.setFixedWidth(152)
        self.clear_logs_btn.clicked.connect(self.reset)
        log_header.addWidget(self.dl_btn)
        log_header.addWidget(self.clear_logs_btn)
        log_layout.addLayout(log_header)
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setObjectName("logBox")
        self.log_box.setMinimumHeight(180)
        self.log_box.setFont(QFont("Courier New", 11))
        log_layout.addWidget(self.log_box, 1)
        root.addWidget(log_frame, 1)

    # ── Frame table helpers ──────────────────────────────────────────────────

    def add_frame_row(self, seq: int, direction: str, ctrl: str,
                      data: str, cs: str, resp: str, status: str):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setRowHeight(row, 38)

        display_data = data if len(data) <= 50 else data[:50] + "…"

        dir_bg, dir_fg = DIR_COLORS.get(direction, ("#F1EFE8", "#444441"))
        row_bg, row_fg = STATUS_COLORS.get(status, ("#FFFFFF", "#2C2C2A"))

        cells = [
            (str(seq),       Qt.AlignmentFlag.AlignCenter),
            (direction,      Qt.AlignmentFlag.AlignCenter),
            (ctrl,           Qt.AlignmentFlag.AlignLeft),
            (display_data,   Qt.AlignmentFlag.AlignLeft),
            (cs or "—",      Qt.AlignmentFlag.AlignCenter),
            (resp,           Qt.AlignmentFlag.AlignCenter),
        ]

        for col, (text, align) in enumerate(cells):
            item = QTableWidgetItem(text)
            item.setTextAlignment(align | Qt.AlignmentFlag.AlignVCenter)
            if col == 1:
                item.setForeground(QBrush(QColor(dir_fg)))
                item.setBackground(QBrush(QColor(dir_bg)))
            else:
                item.setForeground(QBrush(QColor(row_fg)))
                item.setBackground(QBrush(QColor(row_bg)))
            self.table.setItem(row, col, item)

        self.table.scrollToBottom()

    def update_frame_row(self, seq: int, resp: str, status: str):
        """Find row by seq number (col 0) and update resp + colors."""
        row_bg, row_fg = STATUS_COLORS.get(status, ("#FFFFFF", "#2C2C2A"))
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item and item.text() == str(seq):
                # Update response cell
                resp_item = self.table.item(row, 5)
                if resp_item:
                    resp_item.setText(resp)
                # Recolor all cells in row
                for col in range(self.table.columnCount()):
                    cell = self.table.item(row, col)
                    if cell:
                        if col == 1:
                            dir_bg, dir_fg = DIR_COLORS.get(cell.text(), ("#F1EFE8", "#444441"))
                            cell.setForeground(QBrush(QColor(dir_fg)))
                            cell.setBackground(QBrush(QColor(dir_bg)))
                        else:
                            cell.setForeground(QBrush(QColor(row_fg)))
                            cell.setBackground(QBrush(QColor(row_bg)))
                break

    # ── Log helper ───────────────────────────────────────────────────────────

    def add_log(self, msg: str, level: str = ""):
        ts = datetime.now().strftime("%H:%M:%S")
        colors = {"ok": "#15803D", "err": "#B91C1C", "info": "#1D4ED8", "warn": "#B45309"}
        color = colors.get(level, "#4B5563")
        line = f'<span style="color:#6B7280">[{ts}]</span> <span style="color:{color}">{msg}</span>'
        self.log_box.append(line)
        self.log_box.verticalScrollBar().setValue(self.log_box.verticalScrollBar().maximum())
        self._log_lines.append(f"[{ts}] {msg}")

    def set_connected(self, connected: bool):
        self._connected = connected
        if not connected:
            self._sending_session = False
        self._sync_action_buttons()

    def set_session_sending(self, sending: bool):
        self._sending_session = sending
        self._sync_action_buttons()

    def _sync_action_buttons(self):
        enabled = self._connected and not self._sending_session
        self.session_btn.setEnabled(enabled)
        self.send_cmd_btn.setEnabled(enabled)
        self.ack_btn.setEnabled(enabled)

    def get_command_text(self) -> str:
        return self.cmd_input.toPlainText()

<<<<<<< Updated upstream
=======
    def get_payload_type(self) -> str:
        """Identify known structured payloads; everything else is raw data."""
        text = self.get_command_text().lstrip()
        normalized = text.replace("\r\n", "\n")
        lines = [line.strip() for line in normalized.split("\n") if line.strip()]
        first_line = lines[0] if lines else ""
        if text.startswith("\x0b") or "<VT>" in text.upper() or first_line.startswith("MSH|"):
            return "hl7"
        if self._looks_like_astm_input(lines):
            return "astm"
        if self._looks_like_hex(text):
            return "hex"
        return "ascii"

    def should_send_as_session(self) -> bool:
        """Allow Send to run structured HL7/ASTM blocks without requiring a second button."""
        payload_type = self.get_payload_type()
        if payload_type == "hl7":
            return True
        if payload_type != "astm":
            return False

        normalized = self.get_command_text().lstrip().replace("\r\n", "\n")
        lines = [line.strip() for line in normalized.split("\n") if line.strip()]
        if any(line.lower().startswith(".transmit") for line in lines):
            return True

        astm_records = [line for line in lines if self._looks_like_astm_record(line)]
        if len(astm_records) > 1:
            return True

        return any(("ETX" in line.upper() or "& CR" in line.upper() or "<ETX>" in line.upper()) for line in lines)

    @staticmethod
    def _looks_like_astm_input(lines: list[str]) -> bool:
        if not lines:
            return False

        first_line = lines[0]
        if TestTab._looks_like_astm_record(first_line):
            return True

        for line in lines:
            upper_line = line.upper()
            lower_line = line.lower()
            if lower_line.startswith(".transmit") and "STX" in upper_line and "ETX" in upper_line:
                return True
        return False

    @staticmethod
    def _looks_like_astm_record(line: str) -> bool:
        value = line.lstrip('"')
        return bool(
            value
            and (
                (len(value) > 2 and value[0].isdigit() and value[1] in "HPOLRC" and value[2] == "|")
                or (len(value) > 1 and value[0] in "HPOLRC" and value[1] == "|")
            )
        )

    @staticmethod
    def _looks_like_hex(text: str) -> bool:
        value = text.strip()
        explicit = value.upper().startswith("HEX:")
        if explicit:
            value = value[4:].strip()
        normalized = re.sub(r"\b0x", "", value, flags=re.IGNORECASE)
        tokens = [token for token in re.split(r"[\s,:;\-]+", normalized) if token]
        if len(tokens) >= 2 and all(re.fullmatch(r"[0-9A-Fa-f]{1,2}", token) for token in tokens):
            return True
        compact = re.sub(r"[\s,:;\-]", "", normalized)
        if not compact or len(compact) % 2 or not re.fullmatch(r"[0-9A-Fa-f]+", compact):
            return False
        return explicit

>>>>>>> Stashed changes
    def clear_command_text(self):
        self.cmd_input.clear()

    # ── Reset ────────────────────────────────────────────────────────────────

    def reset(self):
        self.table.setRowCount(0)
        self.log_box.clear()
        self._log_lines.clear()

    # ── Download ─────────────────────────────────────────────────────────────

    def build_log_text(self, ip: str, port: int, mode: str, protocol: str = "tcp") -> str:
        endpoint_label = "Serial" if protocol == "serial" else "Device"
        port_label = "Baud" if protocol == "serial" else "Port"
        lines = [
            "==============================================",
            "  DeviceConnect Simulator — Session Log",
            "==============================================",
            f"  Protocol : {protocol.upper()}",
            f"  {endpoint_label:<8} : {ip}",
            f"  {port_label:<8} : {port}",
            f"  Mode     : {mode}",
            f"  Date     : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "==============================================",
            "",
            "--- Frame map ---",
        ]
        for row in range(self.table.rowCount()):
            cells = [self.table.item(row, c).text() if self.table.item(row, c) else "" for c in range(6)]
            lines.append(f"[{cells[0]:>2}] {cells[1]} {cells[2]:<10} CS:{cells[4]}  {cells[3]}")
        lines += ["", "--- Session events ---"] + self._log_lines + [""]
        return "\n".join(lines)
