"""
ASTM E1394 protocol core — control bytes, frame building, checksum.
"""

ENQ = b'\x05'
ACK = b'\x06'
NAK = b'\x15'
STX = b'\x02'
ETX = b'\x03'
EOT = b'\x04'
CR  = b'\x0D'
LF  = b'\x0A'


def checksum(data: str) -> str:
    """ASTM checksum: sum of ASCII values mod 256, returned as 2-char hex."""
    total = sum(ord(c) for c in data) & 0xFF
    return format(total, '02X')


def frame_checksum(record: str) -> str:
    """Checksum for an ASTM frame: record text plus CR and ETX."""
    return checksum(record + CR.decode("latin-1") + ETX.decode("latin-1"))


def build_frame(record: str) -> bytes:
    """
    Wrap a record string in STX ... ETX + checksum + CR + LF.
    ASTM checksums include the record text, CR, and ETX.
    """
    cs = frame_checksum(record)
    frame = STX + record.encode('latin-1', errors='replace') + CR + ETX + cs.encode('ascii') + CR + LF
    return frame


def build_session(h, p, o, r) -> list:
    """
    Build the full ASTM session as a list of step dicts.
    Each step has: label, type (ctrl/frame/wait), bytes_to_send, display_data, cs
    """
    H = f"1H|^&|||{h['sender']}|||||||{h['proc_id']}|{h['version']}|{h['datetime']}"
    P = f"2P|1|{p['patient_id']}|||{p['last_name']}^{p['first_name']}|||{p['dob']}"
    O = f"3O|1|{o['sample_id']}||^^^{o['test_name']}|{o['report_type']}||||{o['priority']}||||||"
    R = f"4R|1|^^^{r['test_id']}|{r['value']}||||N|{r['status']}||||{r['result_datetime']}||"
    L = "5L|1"

    steps = [
        {"label": "ENQ",  "type": "ctrl",  "send": ENQ,          "data": "<ENQ>",  "cs": ""},
        {"label": "ACK",  "type": "wait",  "send": None,         "data": "<ACK>",  "cs": ""},
        {"label": "H",    "type": "frame", "send": build_frame(H),"data": H,        "cs": frame_checksum(H)},
        {"label": "ACK",  "type": "wait",  "send": None,         "data": "<ACK>",  "cs": ""},
        {"label": "P",    "type": "frame", "send": build_frame(P),"data": P,        "cs": frame_checksum(P)},
        {"label": "ACK",  "type": "wait",  "send": None,         "data": "<ACK>",  "cs": ""},
        {"label": "O",    "type": "frame", "send": build_frame(O),"data": O,        "cs": frame_checksum(O)},
        {"label": "ACK",  "type": "wait",  "send": None,         "data": "<ACK>",  "cs": ""},
        {"label": "R",    "type": "frame", "send": build_frame(R),"data": R,        "cs": frame_checksum(R)},
        {"label": "ACK",  "type": "wait",  "send": None,         "data": "<ACK>",  "cs": ""},
        {"label": "L",    "type": "frame", "send": build_frame(L),"data": L,        "cs": frame_checksum(L)},
        {"label": "ACK",  "type": "wait",  "send": None,         "data": "<ACK>",  "cs": ""},
        {"label": "EOT",  "type": "ctrl",  "send": EOT,          "data": "<EOT>",  "cs": ""},
    ]
    return steps
