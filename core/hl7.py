"""
HL7 v2 MLLP helpers.
"""

import re

MLLP_START = b"\x0b"
MLLP_END = b"\x1c"
CR = b"\x0d"

MLLP_START_CHAR = "\x0b"
MLLP_END_CHAR = "\x1c"
CR_CHAR = "\r"
LF_CHAR = "\n"

CONTROL_TOKENS = {
    "VT": MLLP_START_CHAR,
    "SB": MLLP_START_CHAR,
    "MLLP_START": MLLP_START_CHAR,
    "FS": MLLP_END_CHAR,
    "EB": MLLP_END_CHAR,
    "MLLP_END": MLLP_END_CHAR,
    "CR": CR_CHAR,
    "LF": LF_CHAR,
}

CONTROL_TOKEN_RE = re.compile(
    r"<\s*(VT|SB|MLLP_START|FS|EB|MLLP_END|CR|LF)\s*>",
    re.IGNORECASE,
)


DEFAULT_HL7_MESSAGE = """MSH|^~\\&|GE.CARESCAPE|MMS|||20260619103100||ORU^R01|20260619103100-459|P|2.3||||||UNICODE UTF-8
PID|||999999999^^^A^MR||U
PV1||E|STA_ENDOR12
OBR|1||||||20260619103100
OBX|1|ST|HR||54|/min|||||R
OBX|2|ST|CO2-EX||0|mm(hg)|||||R
OBX|3|ST|CO2-IN||0|mm(hg)|||||R
OBX|4|ST|CO2-RR||0|breaths/min|||||R
OBX|5|ST|O2-EX||20.8|%|||||R
OBX|6|ST|O2-IN||20.8|%|||||R
OBX|7|ST|SPO2-R||54|/min|||||R
OBX|8|ST|SPO2-%||100|%|||||R"""


def expand_hl7_control_tokens(message_text: str) -> str:
    """Accept readable HL7 control tokens such as <VT>, <CR>, and <FS>."""

    def replace_token(match: re.Match) -> str:
        return CONTROL_TOKENS[match.group(1).upper()]

    return CONTROL_TOKEN_RE.sub(replace_token, message_text or "")


def normalize_hl7_message(message_text: str) -> str:
    text = (message_text or "").strip()
    if not text:
        text = DEFAULT_HL7_MESSAGE

    text = expand_hl7_control_tokens(text).strip()
    while text.startswith(MLLP_START_CHAR):
        text = text[1:].lstrip()

    end_idx = text.find(MLLP_END_CHAR)
    if end_idx != -1:
        text = text[:end_idx]

    text = text.strip("\r\n")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    segments = [line.strip() for line in text.split("\n") if line.strip()]
    return "\r".join(segments)


def build_mllp_message(message_text: str) -> bytes:
    message = normalize_hl7_message(message_text)
    return MLLP_START + (message + "\r").encode("utf-8") + MLLP_END + CR


def decode_mllp_message(frame: bytes) -> str:
    payload = frame
    if payload.startswith(MLLP_START):
        payload = payload[1:]
    end_idx = payload.find(MLLP_END)
    if end_idx != -1:
        payload = payload[:end_idx]
    return payload.decode("utf-8", errors="replace")


def hl7_ack_code(message: str) -> str:
    for segment in message.replace("\r\n", "\r").replace("\n", "\r").split("\r"):
        if segment.startswith("MSA|"):
            fields = segment.split("|")
            return fields[1].strip().upper() if len(fields) > 1 else ""
    return ""


def is_positive_ack(code: str) -> bool:
    return code.upper() in ("AA", "CA")


def is_negative_ack(code: str) -> bool:
    return code.upper() in ("AE", "AR", "CE", "CR")
