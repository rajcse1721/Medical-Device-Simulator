"""
Test tab — device read flow, optional manual ACK/command, test log, download logs.
"""

from datetime import datetime
import re

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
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
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # ── Controls row ────────────────────────────────────────────────────
        ctrl_col = QVBoxLayout()
        ctrl_col.setSpacing(6)

        header_row = QHBoxLayout()
        header_row.setSpacing(8)
        self.payload_label = QLabel("Command / payload (auto-detected)")
        header_row.addWidget(self.payload_label)
        header_row.addStretch()

        self.auto_ack_cb = QCheckBox("Auto ACK")
        self.auto_ack_cb.setChecked(False)

        self.session_btn = QPushButton("Send Session")
        self.session_btn.setFixedHeight(32)
        self.session_btn.setFixedWidth(128)
        self.session_btn.setObjectName("primaryBtn")
        self.session_btn.setEnabled(False)

        self.send_cmd_btn = QPushButton("Send")
        self.send_cmd_btn.setFixedHeight(32)
        self.send_cmd_btn.setFixedWidth(88)
        self.send_cmd_btn.setObjectName("primaryBtn")
        self.send_cmd_btn.setEnabled(False)

        self.ack_btn = QPushButton("Send ACK")
        self.ack_btn.setFixedHeight(32)
        self.ack_btn.setFixedWidth(104)
        self.ack_btn.setEnabled(False)

        header_row.addWidget(self.auto_ack_cb)
        header_row.addWidget(self.session_btn)
        header_row.addWidget(self.send_cmd_btn)
        header_row.addWidget(self.ack_btn)
        ctrl_col.addLayout(header_row)

        self.cmd_input = QTextEdit()
        self.cmd_input.setPlaceholderText(
            "Enter any command or payload. ASTM and HL7 are detected automatically."
        )
        self.cmd_input.setObjectName("commandBox")
        self.cmd_input.setMinimumHeight(118)
        self.cmd_input.setMaximumHeight(150)
        self.cmd_input.setFont(QFont("Courier New", 10))
        ctrl_col.addWidget(self.cmd_input)

        root.addLayout(ctrl_col)

        # ── Frame table label ────────────────────────────────────────────────
        root.addWidget(QLabel("Communication flow"))

        # ── Frame table ──────────────────────────────────────────────────────
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["#", "Dir", "Control", "Frame data", "CS", "Response"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(False)
        self.table.setFont(QFont("Courier New", 10))
        self.table.setMinimumHeight(220)

        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(0, 32)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(1, 52)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(2, 88)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(4, 56)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(5, 90)

        root.addWidget(self.table)

        # ── Bottom row: log + download ────────────────────────────────────────
        bot_row = QHBoxLayout()
        bot_row.setSpacing(10)

        log_col = QVBoxLayout()
        log_col.setSpacing(4)
        log_col.addWidget(QLabel("Test log"))
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setObjectName("logBox")
        self.log_box.setFixedHeight(100)
        self.log_box.setFont(QFont("Courier New", 10))
        log_col.addWidget(self.log_box)

        self.dl_btn = QPushButton("Download logs")
        self.dl_btn.setFixedHeight(32)
        self.dl_btn.setFixedWidth(130)

        self.clear_logs_btn = QPushButton("Clear logs")
        self.clear_logs_btn.setFixedHeight(32)
        self.clear_logs_btn.setFixedWidth(130)
        self.clear_logs_btn.clicked.connect(self.reset)

        action_col = QVBoxLayout()
        action_col.setSpacing(8)
        action_col.addStretch()
        action_col.addWidget(self.dl_btn)
        action_col.addWidget(self.clear_logs_btn)

        bot_row.addLayout(log_col, 1)
        bot_row.addLayout(action_col)

        root.addLayout(bot_row)

    # ── Frame table helpers ──────────────────────────────────────────────────

    def add_frame_row(self, seq: int, direction: str, ctrl: str,
                      data: str, cs: str, resp: str, status: str):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setRowHeight(row, 26)

        display_data = data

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
            # Keep the complete payload for exports even when the grid uses a
            # shortened preview to remain readable.
            if col == 3:
                item.setData(Qt.ItemDataRole.UserRole, data)
                item.setToolTip(data)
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

    def get_payload_type(self) -> str:
        """Identify known structured payloads; everything else is raw data."""
        text = self.get_command_text().lstrip()
        normalized = text.replace("\r\n", "\n")
        first_line = next((line.strip() for line in normalized.split("\n") if line.strip()), "")
        if text.startswith("\x0b") or "<VT>" in text.upper() or first_line.startswith("MSH|"):
            return "hl7"
        if first_line and (
            (len(first_line) > 1 and first_line[0].isdigit() and first_line[1:2] in "HPOLRC" and first_line[2:3] == "|")
            or (first_line[:1] in "HPOLRC" and first_line[1:2] == "|")
        ):
            return "astm"
        if self._looks_like_hex(text):
            return "hex"
        return "ascii"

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

    def clear_command_text(self):
        self.cmd_input.clear()

    # ── Reset ────────────────────────────────────────────────────────────────

    def reset(self):
        self.table.setRowCount(0)
        self.log_box.clear()
        self._log_lines.clear()

    # ── Download ─────────────────────────────────────────────────────────────

    def build_log_text(self, ip: str, port: int, mode: str, protocol: str = "tcp", payload_type: str = "astm") -> str:
        endpoint_label = "Serial" if protocol == "serial" else "Device"
        port_label = "Baud" if protocol == "serial" else "Port"
        lines = [
            "==============================================",
            "  DeviceConnect Simulator — Session Log",
            "==============================================",
            f"  Protocol : {protocol.upper()}",
            f"  Payload  : {payload_type.upper()}",
            f"  {endpoint_label:<8} : {ip}",
            f"  {port_label:<8} : {port}",
            f"  Mode     : {mode}",
            f"  Date     : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "==============================================",
            "",
            "--- Received from device (complete payloads) ---",
        ]
        received = []
        sent = []
        for row in range(self.table.rowCount()):
            cells = [self.table.item(row, c).text() if self.table.item(row, c) else "" for c in range(6)]
            data_item = self.table.item(row, 3)
            full_data = data_item.data(Qt.ItemDataRole.UserRole) if data_item else ""
            cells[3] = full_data if full_data is not None else cells[3]
            entry = [
                f"[{cells[0]}] {'READ' if cells[1] == 'RX' else 'WRITE'}",
                cells[3],
                "----------------------------------------------",
            ]
            (received if cells[1] == "RX" else sent).extend(entry)

        lines += received or ["No data received from the device."]
        lines += ["", "--- Sent to device (complete payloads) ---"]
        lines += sent or ["No data sent to the device."]
        lines += ["", "--- Connection and status events ---"] + self._log_lines + [""]
        return "\n".join(lines)
