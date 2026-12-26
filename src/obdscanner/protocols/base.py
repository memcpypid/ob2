"""Base models, helpers, and abstract interface for OBD-II protocols."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum

from obdscanner.adapter.base import RawExchange, ResponseStatus
from obdscanner.obd2.nrc import describe_nrc

_HEX_CLEAN_RE = re.compile(r"^[0-9A-F\s]+$", re.IGNORECASE)


class ProtocolFamily(str, Enum):
    """High-level OBD-II physical/link protocol family."""

    AUTO = "auto"
    J1850_PWM = "j1850_pwm"
    J1850_VPW = "j1850_vpw"
    ISO_9141_2 = "iso_9141_2"
    ISO_14230_KWP = "iso_14230_kwp"
    ISO_15765_CAN = "iso_15765_can"
    UNKNOWN = "unknown"


class ECUConnectionState(str, Enum):
    """State of communication with a vehicle ECU (distinct from adapter link)."""

    UNKNOWN = "unknown"
    PROBING = "probing"
    CONNECTED = "connected"
    NOT_RESPONDING = "not_responding"
    ERROR = "error"


@dataclass(frozen=True)
class OBDFrame:
    """Single decoded OBD-II frame from an ECU response."""

    ecu_address: str
    payload: bytes
    header_raw: str = ""
    raw_line: str = ""
    is_extended_id: bool = False


@dataclass(frozen=True)
class NegativeResponse:
    """Decoded ISO 14229 / SAE J1979 negative response (0x7F)."""

    service_id: int
    nrc: int
    description: str
    ecu_address: str


@dataclass
class ParsedProtocolPayload:
    """Output of protocol-specific line parsing."""

    frames: list[OBDFrame] = field(default_factory=list)
    payload_by_ecu: dict[str, bytes] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


@dataclass
class OBDResponse:
    """Structured OBD-II response covering single-ECU and multi-ECU replies."""

    request_hex: str
    status: ResponseStatus
    protocol_code: str
    frames: list[OBDFrame] = field(default_factory=list)
    payload_by_ecu: dict[str, bytes] = field(default_factory=dict)
    negative_responses: list[NegativeResponse] = field(default_factory=list)
    raw_exchange: RawExchange | None = None
    searching_seen: bool = False
    warnings: list[str] = field(default_factory=list)
    error_message: str = ""

    @property
    def ecu_addresses(self) -> list[str]:
        """Return ordered list of responding ECU identifiers."""
        return sorted(self.payload_by_ecu.keys())

    @property
    def is_valid(self) -> bool:
        """Return True if at least one ECU returned a positive payload."""
        return (
            self.status == ResponseStatus.DATA
            and len(self.payload_by_ecu) > 0
            and not self.error_message
        )


def strip_searching_lines(lines: tuple[str, ...] | list[str]) -> list[str]:
    """Filter out ELM327 'SEARCHING...' status lines and blank lines."""
    result: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.upper().startswith("SEARCHING"):
            remainder = re.sub(r"^SEARCHING\.{0,3}\s*", "", stripped, flags=re.IGNORECASE).strip()
            if remainder:
                result.append(remainder)
            continue
        result.append(stripped)
    return result


def parse_hex_bytes(text: str) -> bytes | None:
    """Parse a spaced or compact hexadecimal line into bytes.

    Returns ``None`` if the line contains non-hex characters or odd length.
    """
    cleaned = text.strip()
    if not cleaned or not _HEX_CLEAN_RE.match(cleaned):
        return None
    compact = cleaned.replace(" ", "")
    if len(compact) % 2 != 0:
        return None
    return bytes.fromhex(compact)


def detect_negative_response(
    payload: bytes,
    request_mode: int,
    ecu_address: str,
) -> NegativeResponse | None:
    """Detect and decode a ``7F <service> <nrc>`` negative response payload."""
    if len(payload) >= 3 and payload[0] == 0x7F and payload[1] == request_mode:
        nrc = payload[2]
        return NegativeResponse(
            service_id=payload[1],
            nrc=nrc,
            description=describe_nrc(nrc),
            ecu_address=ecu_address,
        )
    return None


class OBDProtocol(ABC):
    """Abstract base class for OBD-II link-layer protocol parsers."""

    def __init__(self, code: str, name: str, family: ProtocolFamily) -> None:
        self._code = code.upper()
        self._name = name
        self._family = family

    @property
    def code(self) -> str:
        return self._code

    @property
    def name(self) -> str:
        return self._name

    @property
    def family(self) -> ProtocolFamily:
        return self._family

    @property
    def uses_can(self) -> bool:
        return self._family == ProtocolFamily.ISO_15765_CAN

    @property
    def is_29bit(self) -> bool:
        return False

    @abstractmethod
    def parse_lines(self, lines: tuple[str, ...] | list[str]) -> ParsedProtocolPayload:
        """Parse cleaned ELM327 response lines into ECU-keyed payload bytes."""

