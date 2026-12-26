"""CAN frame header parsing helpers for ISO 15765-4 (11-bit and 29-bit)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from obdscanner.protocols.base import parse_hex_bytes

# Standard OBD-II physical response arbitration ID ranges
CAN_11BIT_RESP_MIN = 0x7E8
CAN_11BIT_RESP_MAX = 0x7EF
CAN_11BIT_FUNC_REQ = 0x7DF

CAN_29BIT_RESP_PREFIX = 0x18DAF100
CAN_29BIT_RESP_MASK = 0xFFFFFF00

_SPACED_LINE_RE = re.compile(r"^[0-9A-F\s]+$", re.IGNORECASE)


@dataclass(frozen=True)
class CANFrame:
    """Parsed CAN frame extracted from an ELM327 line with ATH1 enabled."""

    arbitration_id: int
    is_extended: bool
    data: bytes
    raw_line: str

    @property
    def ecu_address(self) -> str:
        """Formatted uppercase hex ECU arbitration ID."""
        if self.is_extended:
            return f"{self.arbitration_id:08X}"
        return f"{self.arbitration_id:03X}"


def is_obd_response_id(arbitration_id: int, is_extended: bool) -> bool:
    """Return True if arbitration ID falls in standard OBD-II ECU response range."""
    if is_extended:
        return (arbitration_id & CAN_29BIT_RESP_MASK) == CAN_29BIT_RESP_PREFIX
    return CAN_11BIT_RESP_MIN <= arbitration_id <= CAN_11BIT_RESP_MAX


def parse_can_line(line: str, is_29bit: bool | None = None) -> CANFrame | None:
    """Parse a single ELM327 CAN line (supports spaced ``ATS1`` and compact ``ATS0``).

    Returns ``None`` if the line does not look like a CAN frame with header
    (for example, when ``ATH0`` is active or the line is an ELM status token).
    """
    cleaned = line.strip().upper()
    if not cleaned or not _SPACED_LINE_RE.match(cleaned):
        return None

    parts = cleaned.split()
    # Case 1: Spaced tokens — first token is arbitration ID (3 hex = 11-bit, 8 hex = 29-bit)
    if len(parts) >= 2:
        header = parts[0]
        if len(header) == 3 and is_29bit is not True:
            data = parse_hex_bytes(" ".join(parts[1:]))
            if data is not None and 1 <= len(data) <= 8:
                return CANFrame(
                    arbitration_id=int(header, 16),
                    is_extended=False,
                    data=data,
                    raw_line=cleaned,
                )
        if len(header) == 8 and is_29bit is not False:
            data = parse_hex_bytes(" ".join(parts[1:]))
            if data is not None and 1 <= len(data) <= 8:
                return CANFrame(
                    arbitration_id=int(header, 16),
                    is_extended=True,
                    data=data,
                    raw_line=cleaned,
                )
        return None

    # Case 2: Compact (ATS0) line — length = 3 + 2*N (odd) for 11-bit, or 8 + 2*N (even) for 29-bit
    compact = parts[0]
    if is_29bit is True or (is_29bit is None and len(compact) >= 10 and len(compact) % 2 == 0):
        header_hex = compact[:8]
        data_hex = compact[8:]
        if len(data_hex) % 2 == 0 and 2 <= len(data_hex) <= 16:
            arb_id = int(header_hex, 16)
            if is_29bit is True or is_obd_response_id(arb_id, True):
                return CANFrame(
                    arbitration_id=arb_id,
                    is_extended=True,
                    data=bytes.fromhex(data_hex),
                    raw_line=cleaned,
                )

    if is_29bit is False or (is_29bit is None and len(compact) >= 5 and len(compact) % 2 == 1):
        header_hex = compact[:3]
        data_hex = compact[3:]
        if len(data_hex) % 2 == 0 and 2 <= len(data_hex) <= 16:
            arb_id = int(header_hex, 16)
            if is_29bit is False or is_obd_response_id(arb_id, False):
                return CANFrame(
                    arbitration_id=arb_id,
                    is_extended=False,
                    data=bytes.fromhex(data_hex),
                    raw_line=cleaned,
                )

    return None

