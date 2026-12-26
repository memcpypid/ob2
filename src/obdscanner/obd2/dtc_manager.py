"""SAE J2012 / ISO 15031-6 DTC decoding, classification, and local lookup models."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

_PREFIX_MAP: tuple[str, str, str, str] = ("P", "C", "B", "U")


class DTCStatusType(str, Enum):
    """OBD-II DTC storage status corresponding to diagnostic Modes 03, 07, and 0A."""

    STORED = "stored"
    PENDING = "pending"
    PERMANENT = "permanent"


@dataclass(frozen=True)
class DTCDefinition:
    """Licensed local database entry describing a diagnostic trouble code."""

    code: str
    category: str
    description: str
    possible_meaning: str = ""
    diagnostic_notes: str = ""
    source: str = ""


@dataclass(frozen=True)
class DTCRecord:
    """Decoded trouble code returned by an ECU with honest lookup metadata."""

    code: str
    status_type: DTCStatusType
    category: str
    description: str
    ecu_address: str
    possible_meaning: str = ""
    diagnostic_notes: str = ""
    source: str = ""
    is_known: bool = False


def classify_dtc_category(code: str) -> str:
    """Return the standard SAE J2012 prefix category without inventing descriptions."""
    cleaned = code.strip().upper()
    if len(cleaned) < 2:
        return "Unknown"
    system_map = {
        "P": "Powertrain",
        "C": "Chassis",
        "B": "Body",
        "U": "Network",
    }
    system = system_map.get(cleaned[0], "Unknown")
    digit = cleaned[1]
    if digit == "0":
        return f"SAE Generic {system}"
    if digit == "1":
        return f"Manufacturer-Specific {system}"
    if digit == "2":
        return f"SAE Generic / Extended {system}"
    if digit == "3":
        return f"Reserved / Extended {system}"
    return system


def decode_dtc_pair(byte_high: int, byte_low: int) -> str | None:
    """Decode two raw OBD-II DTC bytes into a 5-character code (e.g. ``P0301``).

    Returns ``None`` for ``0x00, 0x00`` padding entries.
    """
    if byte_high == 0x00 and byte_low == 0x00:
        return None
    prefix = _PREFIX_MAP[(byte_high >> 6) & 0x03]
    digit1 = (byte_high >> 4) & 0x03
    digit2 = byte_high & 0x0F
    digit3 = (byte_low >> 4) & 0x0F
    digit4 = byte_low & 0x0F
    return f"{prefix}{digit1}{digit2:X}{digit3:X}{digit4:X}"


def parse_dtc_payload(
    payload: bytes,
    expected_response_mode: int,
) -> list[str]:
    """Extract decoded DTC codes from a Mode 03/07/0A positive response payload.

    Handles both ISO 15765-4 CAN format (``<mode> <count> <b1> <b2> ...``) and
    legacy K-line/J1850 format (``<mode> <b1> <b2> ...`` without count byte).
    """
    if not payload or payload[0] != expected_response_mode:
        return []

    body = payload[1:]
    if not body:
        return []

    # CAN responses include an explicit DTC count byte when len(body) is odd
    # (1 count byte + 2*N DTC bytes). Legacy K-line responses contain 2*N bytes.
    dtc_bytes = body[1:] if len(body) % 2 == 1 else body

    codes: list[str] = []
    for idx in range(0, len(dtc_bytes) - 1, 2):
        code = decode_dtc_pair(dtc_bytes[idx], dtc_bytes[idx + 1])
        if code is not None and code not in codes:
            codes.append(code)
    return codes


def build_dtc_record(
    code: str,
    status_type: DTCStatusType,
    ecu_address: str,
    definition: DTCDefinition | None = None,
) -> DTCRecord:
    """Create a DTCRecord, defaulting to 'Unknown DTC' if absent from local DB."""
    if definition is not None:
        return DTCRecord(
            code=code,
            status_type=status_type,
            category=definition.category or classify_dtc_category(code),
            description=definition.description,
            ecu_address=ecu_address,
            possible_meaning=definition.possible_meaning,
            diagnostic_notes=definition.diagnostic_notes,
            source=definition.source,
            is_known=True,
        )
    return DTCRecord(
        code=code,
        status_type=status_type,
        category=classify_dtc_category(code),
        description="Unknown DTC",
        ecu_address=ecu_address,
        source="Not present in local DTC database",
        is_known=False,
    )
