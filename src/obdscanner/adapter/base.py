"""Base interfaces and data models for ELM327 transport and adapter layers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class ConnectionState(str, Enum):
    """High-level adapter connection lifecycle states."""

    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    INITIALIZING = "initializing"
    CONNECTED = "connected"
    ERROR = "error"


class ResponseStatus(str, Enum):
    """Classification of an ELM327 command response."""

    OK = "ok"
    DATA = "data"
    EMPTY = "empty"
    TIMEOUT = "timeout"
    UNKNOWN_COMMAND = "unknown_command"
    NO_DATA = "no_data"
    UNABLE_TO_CONNECT = "unable_to_connect"
    BUS_INIT_ERROR = "bus_init_error"
    BUS_ERROR = "bus_error"
    CAN_ERROR = "can_error"
    STOPPED = "stopped"
    SEARCHING = "searching"
    BUFFER_FULL = "buffer_full"
    ERROR = "error"


class VoltageStatus(str, Enum):
    """Diagnostic classification of the voltage reported by ATRV."""

    UNKNOWN = "unknown"
    NEEDS_VERIFICATION = "needs_verification"
    LOW = "low"
    NORMAL_ENGINE_OFF = "normal_engine_off"
    NORMAL_CHARGING = "normal_charging"
    HIGH = "high"


@dataclass(frozen=True)
class SerialPortInfo:
    """Metadata describing an enumerated serial port."""

    device: str
    description: str = "n/a"
    hwid: str = "n/a"
    vid: int | None = None
    pid: int | None = None
    manufacturer: str | None = None
    product: str | None = None
    is_likely_elm327: bool = False
    match_reason: str = ""

    @property
    def display_label(self) -> str:
        """Human-readable label suitable for dropdown lists."""
        desc = self.description if self.description and self.description != "n/a" else ""
        tag = " [USB Serial]" if self.is_likely_elm327 else ""
        if desc:
            return f"{self.device} — {desc}{tag}"
        return f"{self.device}{tag}"


@dataclass(frozen=True)
class RawExchange:
    """Single TX/RX exchange with the ELM327 adapter."""

    timestamp: datetime
    command: str
    raw_tx: bytes
    raw_rx: bytes
    cleaned_text: str
    cleaned_lines: tuple[str, ...]
    elapsed_ms: float
    status: ResponseStatus
    prompt_received: bool
    searching_seen: bool = False
    error_message: str = ""

    @property
    def timestamp_iso(self) -> str:
        """ISO-8601 UTC timestamp string with millisecond precision."""
        return self.timestamp.astimezone(timezone.utc).isoformat(timespec="milliseconds")

    @property
    def is_error(self) -> bool:
        """Return True if the response status indicates an error or timeout."""
        return self.status not in (ResponseStatus.OK, ResponseStatus.DATA, ResponseStatus.SEARCHING)


@dataclass(frozen=True)
class VoltageReading:
    """Parsed ATRV voltage reading with verification classification."""

    volts: float | None
    raw_text: str
    status: VoltageStatus
    message: str


@dataclass(frozen=True)
class ProtocolInfo:
    """Parsed protocol identification from ATDP and ATDPN."""

    code: str
    name: str
    is_auto: bool
    raw_dp: str
    raw_dpn: str


@dataclass
class AdapterCapabilities:
    """Detected runtime capabilities of the connected ELM327 adapter."""

    firmware_identified: bool = False
    echo_control: bool | None = None
    linefeed_control: bool | None = None
    space_control: bool | None = None
    header_control: bool | None = None
    adaptive_timing: bool | None = None
    protocol_selection: bool | None = None
    can_configuration: bool | None = None
    device_description_at1: bool | None = None
    voltage_sensing: bool | None = None
    command_support: dict[str, bool] = field(default_factory=dict)


@dataclass(frozen=True)
class InitStepResult:
    """Result of executing a single step in the ELM327 initialization sequence."""

    command: str
    label: str
    success: bool
    optional: bool
    status: ResponseStatus
    raw_response: str
    cleaned_response: str
    elapsed_ms: float
    note: str = ""


@dataclass
class AdapterInfo:
    """Structured identification and capability summary for an ELM327 adapter."""

    port: str
    baudrate: int
    firmware_version: str = "Unknown"
    raw_ati: str = ""
    device_description: str = ""
    is_likely_clone: bool = False
    clone_indicators: list[str] = field(default_factory=list)
    protocol: ProtocolInfo | None = None
    voltage: VoltageReading | None = None
    capabilities: AdapterCapabilities = field(default_factory=AdapterCapabilities)
    init_steps: list[InitStepResult] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    initialized_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class SerialTransportProtocol(ABC):
    """Abstract transport interface separating serial I/O from ELM327 logic."""

    @property
    @abstractmethod
    def port(self) -> str:
        """Configured serial port path or identifier."""

    @property
    @abstractmethod
    def baudrate(self) -> int:
        """Configured serial baudrate."""

    @property
    @abstractmethod
    def is_open(self) -> bool:
        """Return True if the underlying connection is currently open."""

    @abstractmethod
    def open(self) -> None:
        """Open the transport connection."""

    @abstractmethod
    def close(self) -> None:
        """Close the transport connection safely."""

    @abstractmethod
    def reset_buffers(self) -> None:
        """Flush/discard pending input and output buffers."""

    @abstractmethod
    def write_bytes(self, data: bytes) -> None:
        """Write raw bytes to the transport."""

    @abstractmethod
    def read_until_prompt(
        self,
        prompt: bytes = b">",
        timeout: float = 2.0,
    ) -> tuple[bytes, bool]:
        """Read bytes until prompt or timeout.

        Returns ``(raw_bytes, prompt_received)``.
        """

