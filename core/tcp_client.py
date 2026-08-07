"""
Transport worker for the ASTM LIS simulator.

The simulator primarily listens to a connected medical device:
Read ENQ -> Write ACK
Read STX... frame -> Write ACK
Read EOT -> stop acknowledging
"""

import ctypes
import json
import socket
import sys
import threading
import time
from ctypes import wintypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib import request

from PyQt6.QtCore import QObject, QThread, pyqtSignal

from core.astm import ACK, CR, ENQ, EOT, ETX, LF, NAK, STX, build_frame, frame_checksum


CTRL_NAMES = {
    ENQ: "ENQ",
    ACK: "ACK",
    NAK: "NAK",
    EOT: "EOT",
}

COMMAND_BYTES = {
    "ENQ": ENQ,
    "<ENQ>": ENQ,
    "ACK": ACK,
    "<ACK>": ACK,
    "NAK": NAK,
    "<NAK>": NAK,
    "EOT": EOT,
    "<EOT>": EOT,
}

DEFAULT_SESSION_RECORDS = [
    "1H|^&|||Laura XL|||||||P|E 1394-97|20150106142536",
    "2P|1|00010032|||CLAUDE^DOMINIQUE|||",
    "3O|1|00010032||^^^CHEMESTRY|R||||Regular Primary||||||",
    "4R|1|^^^SG|1.020||||N|F||||20150106112502||",
    "5R|2|^^^LEU|Neg.|Leu/uL||07^05|N|F||||20150106112933||",
    "6L|1",
]


class TcpWorker(QObject):
    """Handles transport operations in background threads."""

    log = pyqtSignal(str, str)             # message, level (info/ok/warn/err)
    frame_row = pyqtSignal(int, str, str, str, str, str, str)
                                           # seq, dir, ctrl, data, cs, resp, status
    frame_update = pyqtSignal(int, str, str)
    connected = pyqtSignal(str)
    disconnected = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._sock = None
        self._serial = None
        self._rest_server = None
        self._rest_thread = None
        self._running = False
        self._seq = 0
        self._sock_lock = threading.Lock()
        self._ack_condition = threading.Condition()
        self._pending_response = None
        self._rx_frame = bytearray()
        self._protocol = "tcp"
        self._mode = "initiator"
        self._endpoint = ""
        self._port = 0
        self._udp_peer = None
        self._rest_url = None
        self._rest_response = threading.local()
        self._auto_ack = False

    def set_auto_ack(self, enabled: bool):
        self._auto_ack = enabled
        state = "enabled" if enabled else "disabled"
        self.log.emit(f"Auto ACK {state}.", "info")

    # ------------------------------------------------------------------ connect
    def do_connect(self, endpoint: str, port: int, mode: str, protocol: str = "tcp"):
        self._protocol = (protocol or "tcp").lower()
        self._mode = mode
        self._endpoint = endpoint.strip()
        self._port = port
        self._udp_peer = None
        self._rest_url = None
        self._rx_frame = bytearray()

        try:
            if self._protocol == "tcp":
                self._connect_tcp(self._endpoint, port, mode)
            elif self._protocol == "udp":
                self._connect_udp(self._endpoint, port, mode)
            elif self._protocol == "serial":
                self._connect_serial(self._endpoint, port)
            elif self._protocol == "rest":
                self._connect_rest(self._endpoint, port, mode)
            else:
                raise ValueError(f"Unsupported protocol mode: {protocol}")
        except Exception as e:
            self.error.emit(str(e))
            self._close_transport()

    def _connect_tcp(self, ip: str, port: int, mode: str):
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.settimeout(10)

        if mode == "acceptor":
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind((ip, port))
            srv.listen(1)
            self.log.emit(f"Listening on {ip}:{port} (TCP acceptor)...", "info")
            self._sock, addr = srv.accept()
            srv.close()
            self.log.emit(f"Incoming TCP connection from {addr[0]}:{addr[1]}", "ok")
        else:
            self._sock.connect((ip, port))
            self.log.emit(f"TCP socket connected to {ip}:{port}", "ok")

        self._sock.settimeout(0.25)
        self.connected.emit(f"Connected - {ip}:{port} - {mode} - TCP")

    def _connect_udp(self, ip: str, port: int, mode: str):
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.settimeout(0.25)

        if mode == "acceptor":
            self._sock.bind((ip, port))
            self.log.emit(f"Listening on {ip}:{port} (UDP acceptor)...", "info")
            self.connected.emit(f"Connected - {ip}:{port} - {mode} - UDP")
        else:
            self._sock.connect((ip, port))
            self._udp_peer = (ip, port)
            self.log.emit(f"UDP endpoint ready for {ip}:{port}", "ok")
            self.connected.emit(f"Connected - {ip}:{port} - {mode} - UDP")

    def _connect_serial(self, port_name: str, baud_rate: int):
        self._serial = WindowsSerialPort(port_name, baud_rate)
        self.log.emit(f"Serial port opened: {port_name} @ {baud_rate}", "ok")
        self.connected.emit(f"Connected - {port_name} - {baud_rate} baud - SERIAL")

    def _connect_rest(self, ip: str, port: int, mode: str):
        if mode == "acceptor":
            self._rest_server = AstmRestServer((ip, port), RestRequestHandler, self)
            self._rest_thread = threading.Thread(
                target=self._rest_server.serve_forever,
                name="astm-rest-server",
                daemon=True,
            )
            self._rest_thread.start()
            self.log.emit(f"REST server listening on http://{ip}:{port}/", "ok")
            self.connected.emit(f"Connected - {ip}:{port} - {mode} - REST")
        else:
            self._rest_url = f"http://{ip}:{port}/"
            self.log.emit(f"REST client ready for {self._rest_url}", "ok")
            self.connected.emit(f"Connected - {ip}:{port} - {mode} - REST")

    # --------------------------------------------------------------- disconnect
    def do_disconnect(self):
        self._running = False
        with self._ack_condition:
            self._ack_condition.notify_all()
        self._close_transport()

        self.disconnected.emit()
        self.log.emit(f"{self._protocol.upper()} connection closed.", "err")

    def _close_transport(self):
        if self._rest_server:
            try:
                self._rest_server.shutdown()
            except Exception:
                pass
            try:
                self._rest_server.server_close()
            except Exception:
                pass
            self._rest_server = None

        if self._serial:
            try:
                self._serial.close()
            except Exception:
                pass
            self._serial = None

        if self._sock:
            try:
                if self._protocol == "tcp":
                    self._sock.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None

        self._udp_peer = None
        self._rest_url = None

    # --------------------------------------------------------------- read loop
    def read_loop(self):
        self._running = True
        self.log.emit(f"{self._protocol.upper()} read loop started.", "info")

        if self._protocol == "rest":
            self._read_loop_rest()
            return

        while self._running:
            try:
                data = self._read_transport()

                if not data:
                    if self._protocol in ("udp", "serial"):
                        continue
                    self.log.emit("Remote connection closed.", "warn")
                    self.do_disconnect()
                    return

                self._handle_incoming(data)
            except socket.timeout:
                continue
            except OSError:
                if self._running:
                    self.log.emit("Socket read stopped.", "warn")
                    self.do_disconnect()
                    return
                break
            except Exception as e:
                self.log.emit(f"Read error: {e}", "err")
                self.do_disconnect()
                return

        self._running = False

    def _read_loop_rest(self):
        while self._running:
            time.sleep(0.25)
        self._running = False

    def _read_transport(self) -> bytes:
        if self._protocol == "serial":
            if not self._serial:
                return b""
            return self._serial.read(4096)

        with self._sock_lock:
            if not self._sock:
                return b""
            self._sock.settimeout(0.25)

            if self._protocol == "udp" and self._mode == "acceptor":
                data, addr = self._sock.recvfrom(4096)
                if addr != self._udp_peer:
                    self._udp_peer = addr
                    self.log.emit(f"UDP peer set to {addr[0]}:{addr[1]}", "ok")
                return data

            return self._sock.recv(4096)

    def _handle_incoming(self, data: bytes):
        for byte in data:
            value = bytes([byte])

            if self._rx_frame:
                self._rx_frame.append(byte)
                self._try_complete_frame()
                continue

            if value == STX:
<<<<<<< Updated upstream
=======
                self._flush_raw_data()
>>>>>>> Stashed changes
                self._rx_frame = bytearray(value)
                continue

            if value in CTRL_NAMES:
                label = CTRL_NAMES[value]
                self._record_read(label, f"<{label}>")
                if value in (ACK, NAK):
                    self._notify_response(label)

                if value == ENQ:
                    if self._auto_ack:
                        self.send_ack(auto=True)
                    else:
                        self.log.emit("ACK pending for ENQ. Click Send ACK to respond.", "warn")
                elif value == EOT:
                    self.log.emit("ASTM session ended at EOT.", "ok")
                continue

            if value in (CR, LF):
                continue

<<<<<<< Updated upstream
            self._record_read("DATA", value.hex(" ").upper(), status="warn")

    def _try_complete_frame(self):
        etx_idx = self._rx_frame.find(ETX)
        if etx_idx == -1 or len(self._rx_frame) < etx_idx + 5:
=======
    def _flush_raw_data(self):
        if not self._raw_rx_buffer:
            return
        raw_payload = bytes(self._raw_rx_buffer)
        self._raw_rx_buffer.clear()
        ctrl, text = self._classify_raw_payload(raw_payload)
        if ctrl == "HL7" and self._handle_hl7_ack_text(text, byte_count=len(raw_payload)):
            return
        self._record_read(ctrl, text, status="ok", byte_count=len(raw_payload))

    def _try_complete_frame(self):
        etx_idx = self._rx_frame.find(ETX)
        has_valid_astm_ending = (
            etx_idx != -1
            and len(self._rx_frame) >= etx_idx + 5
            and self._rx_frame[etx_idx + 3:etx_idx + 5] == CR + LF
        )
        if not has_valid_astm_ending:
>>>>>>> Stashed changes
            return

        frame = bytes(self._rx_frame[:etx_idx + 5])
        self._rx_frame = bytearray()

        record_bytes = frame[1:etx_idx]
        if record_bytes.endswith(CR):
            record_bytes = record_bytes[:-1]

        record = record_bytes.decode("latin-1", errors="replace")
        checksum = frame[etx_idx + 1:etx_idx + 3].decode("latin-1", errors="replace")

        self._record_read("STX...", record, checksum)
        if self._auto_ack:
            self.send_ack(auto=True)
        else:
            self.log.emit("ACK pending for received frame. Click Send ACK to respond.", "warn")

<<<<<<< Updated upstream
=======
    def _try_complete_hl7_message(self):
        end_idx = self._hl7_rx_frame.find(MLLP_END)
        if end_idx == -1 or len(self._hl7_rx_frame) < end_idx + 2:
            return

        frame = bytes(self._hl7_rx_frame[:end_idx + 2])
        remaining = bytes(self._hl7_rx_frame[end_idx + 2:])
        self._hl7_rx_frame = bytearray()

        message = decode_mllp_message(frame)
        if self._handle_hl7_ack_text(message, byte_count=len(frame)):
            if remaining:
                self._handle_incoming(remaining)
            return

        self._record_read("HL7", message, status="ok", byte_count=len(frame))
        if remaining:
            self._handle_incoming(remaining)

    def _handle_hl7_ack_text(self, message: str, byte_count: int | None = None) -> bool:
        ack_code = hl7_ack_code(message)
        if not ack_code:
            return False

        status = "ok" if is_positive_ack(ack_code) else "err"
        self._record_read("HL7 ACK", message, status=status, byte_count=byte_count)
        self.log.emit(f"HL7 ACK code: {ack_code}", status)
        if is_positive_ack(ack_code):
            self._notify_response("HL7-ACK")
        elif is_negative_ack(ack_code):
            self._notify_response("HL7-NAK")
        return True

>>>>>>> Stashed changes
    def _next_seq(self):
        self._seq += 1
        return self._seq

    def _record_read(self, ctrl: str, data: str, cs: str = "", status: str = "ok"):
        self.frame_row.emit(self._next_seq(), "RX", ctrl, data, cs, "received", status)
        self.log.emit(f"Read: {ctrl}", status)

    def _clear_pending_response(self):
        with self._ack_condition:
            self._pending_response = None

    def _notify_response(self, label: str):
        with self._ack_condition:
            self._pending_response = label
            self._ack_condition.notify_all()

    def _wait_for_ack(self, timeout: float = 10.0):
        deadline = time.monotonic() + timeout
        with self._ack_condition:
            while self._running:
                if self._pending_response in ("ACK", "NAK"):
                    response = self._pending_response
                    self._pending_response = None
                    return response

                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None
                self._ack_condition.wait(remaining)

            return None

    def handle_rest_request(self, raw_body: bytes) -> bytes:
        payload = self._decode_rest_body(raw_body)
        if not payload:
            self.log.emit("REST request received with empty body.", "warn")
            return b"EMPTY"

        self._begin_rest_response()
        self._handle_incoming(payload)
        response = self._end_rest_response()
        return response or b"OK"

    def _decode_rest_body(self, raw_body: bytes) -> bytes:
        body = raw_body.strip()
        if not body:
            return b""

        if body.startswith(b"{") or body.startswith(b"["):
            try:
                parsed = json.loads(body.decode("utf-8"))
                if isinstance(parsed, dict):
                    if "hex" in parsed:
                        return bytes.fromhex(str(parsed["hex"]))
                    if "command" in parsed:
                        return self._encode_command(str(parsed["command"]))[1]
                    if "data" in parsed:
                        return self._encode_rest_value(parsed["data"])
                    if "payload" in parsed:
                        return self._encode_rest_value(parsed["payload"])
                return json.dumps(parsed).encode("utf-8")
            except Exception:
                return raw_body

        return raw_body

    def _encode_rest_value(self, value) -> bytes:
        if isinstance(value, list):
            return bytes(int(item) & 0xFF for item in value)
        return str(value).encode("latin-1", errors="replace")

    def _begin_rest_response(self):
        self._rest_response.payloads = []

    def _end_rest_response(self) -> bytes:
        payloads = getattr(self._rest_response, "payloads", [])
        self._rest_response.payloads = []
        return b"".join(payloads)

    # --------------------------------------------------------------- manual TX
    def send_astm_session(self, records_text: str, timeout: float = 10.0):
        if not self._can_send_payload():
            self.log.emit(f"Cannot send session: {self._protocol.upper()} is not connected.", "err")
            return

        if self._mode != "initiator" and self._protocol != "serial":
            self.log.emit("Send Session is for Initiator mode. Switch Mode to Initiator (client).", "warn")
            return

        records = self._parse_session_records(records_text)
        if not records:
            self.log.emit("No ASTM records found for session transmit.", "warn")
            return

        self.log.emit(f"Starting ASTM transmit session with {len(records)} records.", "info")
        if not self._send_and_wait_ack(ENQ, "ENQ", "<ENQ>", timeout=timeout):
            return

        for record in records:
            checksum = frame_checksum(record)
            frame = build_frame(record)
            if not self._send_and_wait_ack(frame, "STX...", record, cs=checksum, timeout=timeout):
                return

        self._send_payload(EOT, "EOT", "<EOT>")
        self.log.emit("ASTM transmit session completed.", "ok")

    def _send_and_wait_ack(self, payload: bytes, ctrl: str, data: str, cs: str = "", timeout: float = 10.0):
        self._clear_pending_response()
        if not self._send_payload(payload, ctrl, data, cs=cs):
            return False

        self.log.emit("Waiting for ACK...", "info")
        response = self._wait_for_ack(timeout)
        if response == "ACK":
            return True
        if response == "NAK":
            self.log.emit(f"Session stopped: received NAK after {ctrl}.", "err")
            return False

        self.log.emit(f"Session stopped: ACK timeout after {ctrl}.", "err")
        return False

    def _parse_session_records(self, records_text: str):
        text = (records_text or "").strip()
        if not text:
            return DEFAULT_SESSION_RECORDS.copy()

        records = []
        for raw_line in text.splitlines():
            record = self._clean_record_line(raw_line)
            if record:
                records.append(record)
        return records

    def _clean_record_line(self, raw_line: str) -> str:
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            return ""

        lower_line = line.lower()
        if lower_line.startswith(".waitforstring"):
            return ""
        if lower_line.startswith(".transmit"):
            line = line[len(".transmit"):].strip()
            lower_line = line.lower()

        if line.upper() in ("ENQ", "<ENQ>", "ACK", "<ACK>", "NAK", "<NAK>", "EOT", "<EOT>"):
            return ""

        legacy_record = self._extract_legacy_astm_record(line)
        if legacy_record:
            return legacy_record

        for prefix in ("<STX>", "STX"):
            if line.upper().startswith(prefix):
                line = line[len(prefix):].strip()
                break

        upper_line = line.upper()
        etx_pos = upper_line.find("<ETX>")
        if etx_pos != -1:
            line = line[:etx_pos].strip()

        return line.rstrip("\r\n")

    @staticmethod
    def _extract_legacy_astm_record(line: str) -> str:
        upper_line = line.upper()
        marker = upper_line.find("ETX")
        if marker == -1:
            return ""

        record_part = line[:marker]
        cr_marker = record_part.upper().rfind("& CR")
        if cr_marker != -1:
            record_part = record_part[:cr_marker]

        record_part = re.sub(
            r"^\s*(?:<STX>|STX)\s*(?:&\s*)?",
            "",
            record_part,
            flags=re.IGNORECASE,
        ).strip()

        if len(record_part) >= 2 and record_part[0] == '"' and record_part[-1] == '"':
            record_part = record_part[1:-1]
        elif record_part.startswith('"'):
            record_part = record_part[1:]
        elif record_part.endswith('"'):
            record_part = record_part[:-1]

        return record_part.strip()

    def send_command(self, text: str):
        command = text.strip()
        if not command:
            self.log.emit("Command is empty.", "warn")
            return

        if self._looks_like_removed_script(command):
            self.log.emit("Script commands are not supported. Connect and read device data directly.", "warn")
            return

        try:
            ctrl, payload = self._encode_command(command)
        except ValueError as error:
            self.log.emit(str(error), "err")
            return
        data = command
        lower_command = command.strip().lower()
        if lower_command.startswith(".transmit"):
            ctrl, data = self._classify_raw_payload(payload)
        self._send_payload(payload, ctrl, data)

    def send_ack(self, auto: bool = False):
        self._send_payload(ACK, "ACK", "<ACK>", auto=auto)

    def send_nak(self):
        self._send_payload(NAK, "NAK", "<NAK>")

    def _looks_like_removed_script(self, command: str) -> bool:
        for raw_line in command.splitlines():
            line = raw_line.strip()
            lower_line = line.lower()
            if lower_line.startswith(".waitforstring"):
                return True
            if lower_line.startswith(".transmit") and self._decode_transmit_input(line) is None:
                return True
        return False

    def _encode_command(self, command: str):
        normalized = command.strip().upper()
        if normalized in COMMAND_BYTES:
            return normalized.strip("<>"), COMMAND_BYTES[normalized]
<<<<<<< Updated upstream
        return "DATA", command.encode("latin-1", errors="replace")
=======
        hex_payload = self._decode_hex_input(command)
        if hex_payload is not None:
            return "HEX", hex_payload
        transmit_payload = self._decode_transmit_input(command)
        if transmit_payload is not None:
            return "ASCII", transmit_payload
        payload_text = self._decode_raw_command(command)
        return "ASCII", payload_text.encode("latin-1", errors="replace")

    @staticmethod
    def _decode_transmit_input(command: str):
        lines = [line.strip() for line in (command or "").splitlines() if line.strip()]
        if len(lines) != 1 or not lines[0].lower().startswith(".transmit"):
            return None

        expression = lines[0][len(".transmit"):].strip()
        if not expression:
            return b""

        terms = TcpWorker._split_transmit_expression(expression)
        if terms is None:
            return None

        values = []
        for term in terms:
            value = TcpWorker._decode_transmit_term(term)
            if value is None:
                return None
            values.append(value)
        return "".join(values).encode("latin-1", errors="replace")

    @staticmethod
    def _split_transmit_expression(expression: str):
        terms = []
        current = []
        in_quote = False
        i = 0
        while i < len(expression):
            char = expression[i]
            if char == '"':
                current.append(char)
                if in_quote and i + 1 < len(expression) and expression[i + 1] == '"':
                    current.append(expression[i + 1])
                    i += 2
                    continue
                in_quote = not in_quote
                i += 1
                continue
            if char == "&" and not in_quote:
                terms.append("".join(current).strip())
                current = []
                i += 1
                continue
            current.append(char)
            i += 1

        if in_quote:
            return None
        terms.append("".join(current).strip())
        return [term for term in terms if term]

    @staticmethod
    def _decode_transmit_term(term: str):
        if len(term) >= 2 and term[0] == '"' and term[-1] == '"':
            return term[1:-1].replace('""', '"')

        control_tokens = {
            "STX": "\x02",
            "ETX": "\x03",
            "EOT": "\x04",
            "ENQ": "\x05",
            "ACK": "\x06",
            "NAK": "\x15",
            "VT": "\x0b",
            "FS": "\x1c",
            "CR": "\r",
            "LF": "\n",
            "CRLF": "\r\n",
        }
        upper_term = term.strip().upper()
        if upper_term in control_tokens:
            return control_tokens[upper_term]

        if upper_term.startswith("<") and upper_term.endswith(">"):
            decoded = TcpWorker._decode_raw_command(upper_term)
            return decoded if decoded != upper_term else None

        return None

    def _decode_request_count_binary_input(self, command: str):
        text = command.strip()
        match = re.match(r"^BIN16\s*:\s*@(.+)$", text, flags=re.IGNORECASE)
        if match:
            body = "@" + match.group(1).strip()
        else:
            match = re.match(
                r"^(?:BIN16COUNT|COUNTBIN16|COUNT16|REQ16|REQBIN16|REQUEST16)\s*:\s*(.+)$",
                text,
                flags=re.IGNORECASE,
            )
            if not match:
                return None
            body = match.group(1).strip()

        source, dynamic_options, binary_options = self._parse_request_count_command(body)
        binary_config = self._parse_binary_options(binary_options)
        if binary_config is None:
            raise ValueError("Invalid request-aware binary options.")

        count = dynamic_options["count"]
        if count is None:
            if not source:
                raise ValueError(
                    "Request-aware binary command needs a source prefix, "
                    "for example BIN16: @SDADS START=1."
                )
            count = self._request_item_count(
                source,
                dynamic_options["width"],
                dynamic_options["request_checksum_chars"],
            )

        if count <= 0:
            raise ValueError("Request-aware binary command resolved to zero values.")

        fill_value = dynamic_options["fill"]
        if fill_value is None:
            start = dynamic_options["start"]
            step = dynamic_options["step"]
            values = [start + (index * step) for index in range(count)]
        else:
            values = [fill_value] * count

        payload = bytearray()
        for value in values:
            value &= 0xFFFF
            if binary_config["order"] == "LE":
                payload.extend((value & 0xFF, (value >> 8) & 0xFF))
            else:
                payload.extend(((value >> 8) & 0xFF, value & 0xFF))

        frame = bytearray(payload)
        delimiter = binary_config["end"]
        if delimiter:
            frame.extend(delimiter)

        checksum_type = binary_config["checksum"]
        if checksum_type != "NONE":
            checksum_source = bytes(frame) if binary_config["checksum_over"] == "FRAME" else bytes(payload)
            frame.append(self._binary_checksum(checksum_source, checksum_type))

        source_text = f" from {source.upper()}" if source else ""
        self.log.emit(f"Built {count} request-aware 16-bit value(s){source_text}.", "info")
        return bytes(frame)

    def _parse_request_count_command(self, body: str):
        body_part, option_parts = self._split_binary_body_options(body)
        inline_parts = [part for part in re.split(r"\s+", body_part.strip()) if part]
        source = None
        option_tokens = []

        for part in inline_parts:
            if "=" in part:
                option_tokens.append(part)
                continue
            if source is None:
                source = part[1:] if part.startswith("@") else part
                continue
            raise ValueError(f"Unexpected request-aware binary token: {part}")

        option_tokens.extend(option_parts)
        dynamic_options = {
            "count": None,
            "width": 3,
            "request_checksum_chars": 2,
            "start": 0,
            "step": 1,
            "fill": None,
        }
        binary_options = []

        for option in option_tokens:
            tokens = (
                [part for part in re.split(r"\s+", option.strip()) if part]
                if option.count("=") > 1 else [option.strip()]
            )
            for token in tokens:
                if not token:
                    continue
                if "=" not in token:
                    raise ValueError(f"Invalid request-aware binary option: {token}")
                key, value = [part.strip() for part in token.split("=", 1)]
                key = key.upper()

                if key in ("SOURCE", "PREFIX", "REQUEST", "REQ"):
                    source = value[1:] if value.startswith("@") else value
                elif key == "COUNT":
                    parsed = self._parse_integer(value)
                    if parsed is None or parsed < 0:
                        raise ValueError("COUNT must be a non-negative integer.")
                    dynamic_options["count"] = parsed
                elif key in ("WIDTH", "ITEM_WIDTH", "TOKEN_WIDTH"):
                    parsed = self._parse_integer(value)
                    if parsed is None or parsed <= 0:
                        raise ValueError("WIDTH must be a positive integer.")
                    dynamic_options["width"] = parsed
                elif key in ("REQUEST_CS", "REQ_CS", "REQUEST_CHECKSUM", "STRIP"):
                    parsed = self._parse_integer(value)
                    if parsed is None or parsed < 0:
                        raise ValueError("REQUEST_CS must be a non-negative integer.")
                    dynamic_options["request_checksum_chars"] = parsed
                elif key == "START":
                    parsed = self._parse_integer(value)
                    if parsed is None:
                        raise ValueError("START must be an integer.")
                    dynamic_options["start"] = parsed
                elif key == "STEP":
                    parsed = self._parse_integer(value)
                    if parsed is None:
                        raise ValueError("STEP must be an integer.")
                    dynamic_options["step"] = parsed
                elif key in ("FILL", "VALUE"):
                    parsed = self._parse_integer(value)
                    if parsed is None:
                        raise ValueError("FILL must be an integer.")
                    dynamic_options["fill"] = parsed
                else:
                    binary_options.append(token)

        if source:
            source = source.strip().upper()
        return source, dynamic_options, binary_options

    def _remember_request_payload(self, payload: bytes):
        text = payload.decode("latin-1", errors="ignore").strip("\r\n")
        text = text.rstrip("\x04").strip("\r\n")
        if not text:
            return

        match = re.match(r"^([A-Za-z_]+)(.+)$", text)
        if not match:
            return

        prefix = match.group(1).upper()
        tail = match.group(2).strip()
        if not tail:
            return

        with self._request_lock:
            self._request_memory[prefix] = {
                "tail": tail,
                "text": text,
                "captured_at": time.monotonic(),
            }

    def _request_item_count(self, source: str, width: int, checksum_chars: int) -> int:
        source_key = source.strip().upper()
        with self._request_lock:
            remembered = self._request_memory.get(source_key)

        if not remembered:
            raise ValueError(
                f"No request captured for {source_key}. Read the device request before sending this response."
            )

        tail = remembered["tail"]
        if checksum_chars:
            if len(tail) <= checksum_chars:
                raise ValueError(
                    f"Captured request {source_key} is too short to strip {checksum_chars} checksum chars."
                )
            body = tail[:-checksum_chars]
        else:
            body = tail

        body = body.strip()
        if not body:
            raise ValueError(f"Captured request {source_key} has no countable body.")

        separator_tokens = [token for token in re.split(r"[\s,;]+", body) if token]
        if len(separator_tokens) > 1:
            return len(separator_tokens)

        compact = re.sub(r"\s+", "", body)
        if len(compact) % width != 0:
            raise ValueError(
                f"Captured request {source_key} body length {len(compact)} is not divisible by WIDTH={width}."
            )
        return len(compact) // width

    @staticmethod
    def _decode_framed_binary_input(command: str):
        text = command.strip()
        match = re.match(
            r"^(?:BIN|BINARY|FRAME|FRAMED)(16|HEX)\s*:\s*(.+)$",
            text,
            flags=re.IGNORECASE,
        )
        if not match:
            return None

        mode = match.group(1).upper()
        body, options = TcpWorker._split_binary_body_options(match.group(2).strip())
        config = TcpWorker._parse_binary_options(options)
        if config is None:
            return None

        if mode == "HEX":
            payload = TcpWorker._decode_hex_bytes(body)
        else:
            payload = TcpWorker._pack_binary_16bit_values(body, config["order"])
        if payload is None:
            return None

        frame = bytearray(payload)
        delimiter = config["end"]
        if delimiter:
            frame.extend(delimiter)

        checksum_type = config["checksum"]
        if checksum_type != "NONE":
            checksum_source = bytes(frame) if config["checksum_over"] == "FRAME" else payload
            frame.append(TcpWorker._binary_checksum(checksum_source, checksum_type))

        return bytes(frame)

    @staticmethod
    def _split_binary_body_options(text: str):
        parts = [part.strip() for part in text.split("|")]
        return parts[0], parts[1:]

    @staticmethod
    def _parse_binary_options(options: list[str]):
        config = {
            "end": bytes((0x7F,)),
            "checksum": "XOR",
            "checksum_over": "FRAME",
            "order": "BE",
        }

        for option in options:
            if not option:
                continue
            if "=" not in option:
                return None
            key, value = [part.strip() for part in option.split("=", 1)]
            key = key.upper()
            value_upper = value.upper()

            if key in ("END", "DELIM", "DELIMITER"):
                if value_upper in ("NONE", "NO", "OFF"):
                    config["end"] = b""
                    continue
                end_bytes = TcpWorker._decode_hex_bytes(value)
                if end_bytes is None:
                    return None
                config["end"] = end_bytes
            elif key in ("CHECKSUM", "CS"):
                if value_upper not in ("XOR", "SUM8", "NONE"):
                    return None
                config["checksum"] = value_upper
            elif key in ("CHECKSUM_OVER", "CS_OVER"):
                if value_upper not in ("FRAME", "PAYLOAD"):
                    return None
                config["checksum_over"] = value_upper
            elif key in ("ORDER", "ENDIAN", "BYTE_ORDER"):
                if value_upper not in ("BE", "LE"):
                    return None
                config["order"] = value_upper
            else:
                return None

        return config

    @staticmethod
    def _binary_checksum(payload: bytes, checksum_type: str) -> int:
        if checksum_type == "SUM8":
            return sum(payload) & 0xFF

        checksum = 0
        for byte in payload:
            checksum ^= byte
        return checksum & 0xFF

    @staticmethod
    def _decode_hex_bytes(text: str):
        normalized = re.sub(r"\b0x", "", text.strip(), flags=re.IGNORECASE)
        tokens = [token for token in re.split(r"[\s,:;\-]+", normalized) if token]
        if not tokens or not all(re.fullmatch(r"[0-9A-Fa-f]{1,2}", token) for token in tokens):
            compact = re.sub(r"[\s,:;\-]", "", normalized)
            if not compact or len(compact) % 2 or not re.fullmatch(r"[0-9A-Fa-f]+", compact):
                return None
            try:
                return bytes.fromhex(compact)
            except ValueError:
                return None
        return bytes(int(token, 16) for token in tokens)

    @staticmethod
    def _pack_binary_16bit_values(text: str, byte_order: str = "BE"):
        values = []
        for token in re.split(r"[\s,;]+", text.strip()):
            if not token:
                continue
            expanded = TcpWorker._expand_binary_16bit_token(token)
            if expanded is None:
                return None
            values.extend(expanded)
        if not values:
            return None

        payload = bytearray()
        for value in values:
            value &= 0xFFFF
            if byte_order == "LE":
                payload.extend((value & 0xFF, (value >> 8) & 0xFF))
            else:
                payload.extend(((value >> 8) & 0xFF, value & 0xFF))
        return bytes(payload)

    @staticmethod
    def _expand_binary_16bit_token(token: str):
        if ".." in token:
            start_text, end_text = token.split("..", 1)
            start = TcpWorker._parse_integer(start_text)
            end = TcpWorker._parse_integer(end_text)
            if start is None or end is None:
                return None
            step = 1 if end >= start else -1
            return list(range(start, end + step, step))

        value = TcpWorker._parse_integer(token)
        return [value] if value is not None else None

    @staticmethod
    def _parse_integer(token: str):
        try:
            value = token.strip()
            if value.lower().startswith("0x"):
                return int(value, 16)
            return int(value, 10)
        except ValueError:
            return None

    @staticmethod
    def _decode_hex_input(command: str):
        """Return bytes for an explicit or space-separated hexadecimal payload."""
        text = command.strip()
        explicit = text.upper().startswith("HEX:")
        if explicit:
            text = text[4:].strip()
        normalized = re.sub(r"\b0x", "", text, flags=re.IGNORECASE)
        tokens = [token for token in re.split(r"[\s,:;\-]+", normalized) if token]
        if len(tokens) >= 2 and all(re.fullmatch(r"[0-9A-Fa-f]{1,2}", token) for token in tokens):
            return bytes(int(token, 16) for token in tokens)
        compact = re.sub(r"[\s,:;\-]", "", normalized)
        if not explicit or not compact or len(compact) % 2 or not re.fullmatch(r"[0-9A-Fa-f]+", compact):
            return None
        try:
            return bytes.fromhex(compact)
        except ValueError:
            return None

    @staticmethod
    def _classify_raw_payload(payload: bytes):
        """Give raw traffic a useful log type without changing its bytes."""
        text = payload.decode("latin-1", errors="replace")
        first_line = next((line.strip() for line in text.replace("\r", "\n").split("\n") if line.strip()), "")
        if first_line.startswith("MSH|"):
            return "HL7", text
        if first_line and (
            (len(first_line) > 2 and first_line[0].isdigit() and first_line[1] in "HPOLRC" and first_line[2] == "|")
            or (len(first_line) > 1 and first_line[0] in "HPOLRC" and first_line[1] == "|")
        ):
            return "ASTM", text
        printable_count = sum(byte in (9, 10, 13) or 32 <= byte <= 126 for byte in payload)
        if payload and printable_count / len(payload) >= 0.75:
            return "ASCII", TcpWorker._escape_control_bytes(payload)
        return "HEX", payload.hex(" ").upper()

    @staticmethod
    def _escape_control_bytes(payload: bytes) -> str:
        """Keep custom ASCII packets readable while making control bytes visible."""
        visible = []
        common_octal = {
            1: "\\01", 2: "\\02", 3: "\\03", 4: "\\04", 5: "\\05",
            6: "\\06", 7: "\\07",
        }
        for byte in payload:
            if byte == 13:
                visible.append("\\r")
            elif byte == 10:
                visible.append("\\n")
            elif byte == 9:
                visible.append("\\t")
            elif 32 <= byte <= 126:
                visible.append(chr(byte))
            elif byte in common_octal:
                visible.append(common_octal[byte])
            else:
                visible.append(f"\\{byte:03o}")
        return "".join(visible)

    @staticmethod
    def _decode_raw_command(command: str) -> str:
        """Translate common device-control notation into the actual bytes."""
        payload = command
        replacements = {
            "<STX>": "\x02", "<ETX>": "\x03", "<ENQ>": "\x05",
            "<EOT>": "\x04", "<ACK>": "\x06", "<NAK>": "\x15",
            "<CR>": "\r", "<LF>": "\n",
            "Enums.STX_STRING": "\x02", "Enums.ETX_STRING": "\x03",
            "Enums.CR_STRING": "\r", "Enums.LF_STRING": "\n",
        }
        for token, value in replacements.items():
            payload = payload.replace(token, value)
        payload = payload.replace("\\r", "\r").replace("\\n", "\n").replace("\\t", "\t")
        # Device traces concatenate two-digit control markers directly with
        # numeric text (for example ``\0200`` means STX + ``00`` and
        # ``\037c3a`` means ETX + ``7c3a``).
        for escaped, value in (
            ("\\01", "\x01"), ("\\02", "\x02"), ("\\03", "\x03"),
            ("\\04", "\x04"), ("\\05", "\x05"), ("\\06", "\x06"),
            ("\\07", "\x07"),
        ):
            payload = payload.replace(escaped, value)
        payload = re.sub(
            r"\\x([0-9A-Fa-f]{2})",
            lambda match: chr(int(match.group(1), 16)),
            payload,
        )
        # Mixed ASCII notation can use \XX for a hexadecimal byte, such as
        # \e1. Two-digit control markers above have already been expanded.
        payload = re.sub(
            r"\\([0-9A-Fa-f]{2})",
            lambda match: chr(int(match.group(1), 16)),
            payload,
        )
        return re.sub(
            r"\\([0-7]{1,3})",
            lambda match: chr(int(match.group(1), 8)),
            payload,
        )
>>>>>>> Stashed changes

    def _send_payload(self, payload: bytes, ctrl: str, data: str, auto: bool = False, cs: str = ""):
        if not self._can_send_payload():
            self.log.emit(f"Cannot send: {self._protocol.upper()} is not connected.", "err")
            return False

        seq = self._next_seq()
        try:
            self._write_transport(payload)
            self.frame_row.emit(seq, "TX", ctrl, data, cs, "sent", "ok")
            self.log.emit(f"Write: {ctrl}", "ok" if auto else "info")
            return True
        except Exception as e:
            self.frame_row.emit(seq, "TX", ctrl, data, cs, "ERR", "err")
            self.log.emit(f"Send error: {e}", "err")
            return False

    def _can_send_payload(self) -> bool:
        if self._protocol in ("tcp", "udp"):
            return self._sock is not None
        if self._protocol == "serial":
            return self._serial is not None
        if self._protocol == "rest":
            return self._rest_url is not None or hasattr(self._rest_response, "payloads")
        return False

    def _write_transport(self, payload: bytes):
        if self._protocol == "tcp":
            with self._sock_lock:
                self._sock.sendall(payload)
            return

        if self._protocol == "udp":
            with self._sock_lock:
                if self._mode == "acceptor":
                    if not self._udp_peer:
                        raise RuntimeError("UDP peer is unknown. Wait for the device to send first.")
                    self._sock.sendto(payload, self._udp_peer)
                else:
                    self._sock.send(payload)
            return

        if self._protocol == "serial":
            self._serial.write(payload)
            return

        if self._protocol == "rest":
            if hasattr(self._rest_response, "payloads"):
                self._rest_response.payloads.append(payload)
                return
            if not self._rest_url:
                raise RuntimeError("REST server replies only inside an HTTP request.")
            self._post_rest_payload(payload)
            return

        raise RuntimeError(f"Unsupported protocol mode: {self._protocol}")

    def _post_rest_payload(self, payload: bytes):
        http_request = request.Request(
            self._rest_url,
            data=payload,
            method="POST",
            headers={"Content-Type": "application/octet-stream"},
        )
        with request.urlopen(http_request, timeout=10) as response:
            response_body = response.read()
            if response_body:
                self.log.emit(f"REST response {response.status} received.", "info")
                self._handle_incoming(response_body)
            else:
                self.log.emit(f"REST response {response.status} received with empty body.", "info")


class AstmRestServer(ThreadingHTTPServer):
    def __init__(self, server_address, handler_class, worker):
        super().__init__(server_address, handler_class)
        self.worker = worker


class RestRequestHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw_body = self.rfile.read(length)
        response = self.server.worker.handle_rest_request(raw_body)

        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        if response:
            self.wfile.write(response)

    def do_GET(self):
        body = b"DeviceConnect Simulator REST endpoint"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


class WindowsSerialPort:
    GENERIC_READ = 0x80000000
    GENERIC_WRITE = 0x40000000
    OPEN_EXISTING = 3
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    def __init__(self, port_name: str, baud_rate: int):
        if sys.platform != "win32":
            raise RuntimeError("Serial protocol mode is supported on Windows only in this build.")
        if not port_name:
            raise ValueError("Serial port is required, for example COM3.")

        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._configure_api()
        self._handle = None
        self._open(port_name, baud_rate)

    def _configure_api(self):
        self._kernel32.CreateFileW.argtypes = [
            ctypes.c_wchar_p,
            ctypes.wintypes.DWORD,
            ctypes.wintypes.DWORD,
            ctypes.c_void_p,
            ctypes.wintypes.DWORD,
            ctypes.wintypes.DWORD,
            ctypes.c_void_p,
        ]
        self._kernel32.CreateFileW.restype = ctypes.wintypes.HANDLE
        self._kernel32.GetCommState.argtypes = [ctypes.wintypes.HANDLE, ctypes.POINTER(DCB)]
        self._kernel32.SetCommState.argtypes = [ctypes.wintypes.HANDLE, ctypes.POINTER(DCB)]
        self._kernel32.SetCommTimeouts.argtypes = [ctypes.wintypes.HANDLE, ctypes.POINTER(COMMTIMEOUTS)]
        self._kernel32.ReadFile.argtypes = [
            ctypes.wintypes.HANDLE,
            ctypes.c_void_p,
            ctypes.wintypes.DWORD,
            ctypes.POINTER(ctypes.wintypes.DWORD),
            ctypes.c_void_p,
        ]
        self._kernel32.WriteFile.argtypes = [
            ctypes.wintypes.HANDLE,
            ctypes.c_void_p,
            ctypes.wintypes.DWORD,
            ctypes.POINTER(ctypes.wintypes.DWORD),
            ctypes.c_void_p,
        ]
        self._kernel32.CloseHandle.argtypes = [ctypes.wintypes.HANDLE]

    def _open(self, port_name: str, baud_rate: int):
        path = self._format_port_name(port_name)
        handle = self._kernel32.CreateFileW(
            path,
            self.GENERIC_READ | self.GENERIC_WRITE,
            0,
            None,
            self.OPEN_EXISTING,
            0,
            None,
        )
        if handle == self.INVALID_HANDLE_VALUE:
            self._raise_last_error(f"Could not open serial port {port_name}")

        self._handle = handle
        self._configure_port(baud_rate)

    def _format_port_name(self, port_name: str) -> str:
        clean_name = port_name.strip()
        if clean_name.startswith("\\\\.\\"):
            return clean_name
        return f"\\\\.\\{clean_name}"

    def _configure_port(self, baud_rate: int):
        dcb = DCB()
        dcb.DCBlength = ctypes.sizeof(DCB)
        if not self._kernel32.GetCommState(self._handle, ctypes.byref(dcb)):
            self._raise_last_error("Could not read serial port settings")

        dcb.BaudRate = baud_rate
        dcb.flags = 1
        dcb.ByteSize = 8
        dcb.Parity = 0
        dcb.StopBits = 0

        if not self._kernel32.SetCommState(self._handle, ctypes.byref(dcb)):
            self._raise_last_error("Could not apply serial port settings")

        timeouts = COMMTIMEOUTS()
        timeouts.ReadIntervalTimeout = 0xFFFFFFFF
        timeouts.ReadTotalTimeoutMultiplier = 0
        timeouts.ReadTotalTimeoutConstant = 250
        timeouts.WriteTotalTimeoutMultiplier = 0
        timeouts.WriteTotalTimeoutConstant = 1000
        if not self._kernel32.SetCommTimeouts(self._handle, ctypes.byref(timeouts)):
            self._raise_last_error("Could not apply serial port timeouts")

    def read(self, size: int) -> bytes:
        buffer = ctypes.create_string_buffer(size)
        bytes_read = ctypes.wintypes.DWORD()
        ok = self._kernel32.ReadFile(
            self._handle,
            buffer,
            size,
            ctypes.byref(bytes_read),
            None,
        )
        if not ok:
            self._raise_last_error("Serial read failed")
        return buffer.raw[: bytes_read.value]

    def write(self, payload: bytes):
        bytes_written = ctypes.wintypes.DWORD()
        ok = self._kernel32.WriteFile(
            self._handle,
            payload,
            len(payload),
            ctypes.byref(bytes_written),
            None,
        )
        if not ok:
            self._raise_last_error("Serial write failed")
        if bytes_written.value != len(payload):
            raise OSError("Serial write incomplete")

    def close(self):
        if self._handle:
            self._kernel32.CloseHandle(self._handle)
            self._handle = None

    def _raise_last_error(self, prefix: str):
        err = ctypes.get_last_error()
        raise OSError(err, f"{prefix}: {ctypes.FormatError(err)}")


class DCB(ctypes.Structure):
    _fields_ = [
        ("DCBlength", ctypes.wintypes.DWORD),
        ("BaudRate", ctypes.wintypes.DWORD),
        ("flags", ctypes.wintypes.DWORD),
        ("wReserved", ctypes.wintypes.WORD),
        ("XonLim", ctypes.wintypes.WORD),
        ("XoffLim", ctypes.wintypes.WORD),
        ("ByteSize", ctypes.wintypes.BYTE),
        ("Parity", ctypes.wintypes.BYTE),
        ("StopBits", ctypes.wintypes.BYTE),
        ("XonChar", ctypes.c_char),
        ("XoffChar", ctypes.c_char),
        ("ErrorChar", ctypes.c_char),
        ("EofChar", ctypes.c_char),
        ("EvtChar", ctypes.c_char),
        ("wReserved1", ctypes.wintypes.WORD),
    ]


class COMMTIMEOUTS(ctypes.Structure):
    _fields_ = [
        ("ReadIntervalTimeout", ctypes.wintypes.DWORD),
        ("ReadTotalTimeoutMultiplier", ctypes.wintypes.DWORD),
        ("ReadTotalTimeoutConstant", ctypes.wintypes.DWORD),
        ("WriteTotalTimeoutMultiplier", ctypes.wintypes.DWORD),
        ("WriteTotalTimeoutConstant", ctypes.wintypes.DWORD),
    ]


class ConnectThread(QThread):
    def __init__(self, worker, endpoint, port, mode, protocol="tcp"):
        super().__init__()
        self.worker = worker
        self.endpoint = endpoint
        self.port = port
        self.mode = mode
        self.protocol = protocol

    def run(self):
        self.worker.do_connect(self.endpoint, self.port, self.mode, self.protocol)


class ReadThread(QThread):
    def __init__(self, worker):
        super().__init__()
        self.worker = worker

    def run(self):
        self.worker.read_loop()


class SendSessionThread(QThread):
    def __init__(self, worker, records_text):
        super().__init__()
        self.worker = worker
        self.records_text = records_text

    def run(self):
        self.worker.send_astm_session(self.records_text)
