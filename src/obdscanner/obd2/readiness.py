"""OBD-II Readiness Monitor decoding (Mode 01 PIDs 0x01 and 0x41)."""

from __future__ import annotations

from dataclasses import dataclass, field

from obdscanner.obd2.services.mode01 import extract_mode01_pid_payload
from obdscanner.protocols.protocol_manager import ProtocolManager

_CONTINUOUS_MONITORS: tuple[tuple[str, int], ...] = (
    ("Misfire", 0),
    ("Fuel System", 1),
    ("Components", 2),
)

_SPARK_MONITORS: tuple[tuple[str, int], ...] = (
    ("Catalyst", 0),
    ("Heated Catalyst", 1),
    ("Evaporative System", 2),
    ("Secondary Air System", 3),
    ("A/C Refrigerant", 4),
    ("Oxygen Sensor", 5),
    ("Oxygen Sensor Heater", 6),
    ("EGR / VVT System", 7),
)

_COMPRESSION_MONITORS: tuple[tuple[str, int], ...] = (
    ("NMHC Catalyst", 0),
    ("NOx / SCR Monitor", 1),
    ("Boost Pressure", 3),
    ("Exhaust Gas Sensor", 5),
    ("PM Filter Monitoring", 6),
    ("EGR / VVT System", 7),
)


@dataclass(frozen=True)
class MonitorItem:
    """Single OBD-II readiness monitor status."""

    name: str
    cycle: str  # "Since DTCs Cleared" or "This Drive Cycle"
    supported: bool
    complete: bool

    @property
    def status_label(self) -> str:
        if not self.supported:
            return "Not Applicable"
        return "Complete" if self.complete else "Incomplete"


@dataclass
class ReadinessReport:
    """Decoded Mode 01 PID 0x01 (and optional 0x41) readiness status."""

    ecu_address: str
    mil_on: bool
    dtc_count: int
    ignition_type: str  # "Spark" or "Compression"
    monitors: list[MonitorItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def decode_readiness_bytes(
    data_bytes: bytes,
    cycle_label: str = "Since DTCs Cleared",
    ecu_address: str = "ECU",
) -> ReadinessReport | None:
    """Decode the 4 status bytes (A, B, C, D) from Mode 01 PID 0x01 or 0x41."""
    if len(data_bytes) < 4:
        return None
    byte_a, byte_b, byte_c, byte_d = data_bytes[0], data_bytes[1], data_bytes[2], data_bytes[3]

    mil_on = bool(byte_a & 0x80)
    dtc_count = byte_a & 0x7F
    is_compression = bool(byte_b & 0x08)
    ignition_type = "Compression" if is_compression else "Spark"

    monitors: list[MonitorItem] = []
    # Continuous monitors: Byte B low nibble = supported, high nibble (bits 4..6) = incomplete
    for name, bit in _CONTINUOUS_MONITORS:
        supported = bool(byte_b & (1 << bit))
        incomplete = bool(byte_b & (1 << (bit + 4)))
        monitors.append(
            MonitorItem(
                name=name,
                cycle=cycle_label,
                supported=supported,
                complete=supported and not incomplete,
            )
        )

    # Non-continuous monitors: Byte C = supported, Byte D = incomplete
    table = _COMPRESSION_MONITORS if is_compression else _SPARK_MONITORS
    for name, bit in table:
        supported = bool(byte_c & (1 << bit))
        incomplete = bool(byte_d & (1 << bit))
        monitors.append(
            MonitorItem(
                name=name,
                cycle=cycle_label,
                supported=supported,
                complete=supported and not incomplete,
            )
        )

    return ReadinessReport(
        ecu_address=ecu_address,
        mil_on=mil_on,
        dtc_count=dtc_count,
        ignition_type=ignition_type,
        monitors=monitors,
    )


class ReadinessService:
    """Reads and decodes Mode 01 PID 0x01 and 0x41 readiness monitors."""

    def __init__(self, protocol_manager: ProtocolManager) -> None:
        self._protocol_manager = protocol_manager

    def read_readiness(self) -> list[ReadinessReport]:
        """Query PID 0x01 (and 0x41 if available) and return per-ECU reports."""
        reports: list[ReadinessReport] = []

        resp_01 = self._protocol_manager.send_obd_request("0101")
        if resp_01.is_valid:
            for ecu, payload in sorted(resp_01.payload_by_ecu.items()):
                data = extract_mode01_pid_payload(payload, expected_pid=0x01)
                if data is None:
                    continue
                rep = decode_readiness_bytes(data, "Since DTCs Cleared", ecu_address=ecu)
                if rep is not None:
                    reports.append(rep)

        resp_41 = self._protocol_manager.send_obd_request("0141")
        if resp_41.is_valid:
            for ecu, payload in sorted(resp_41.payload_by_ecu.items()):
                data = extract_mode01_pid_payload(payload, expected_pid=0x41)
                if data is None:
                    continue
                rep41 = decode_readiness_bytes(data, "This Drive Cycle", ecu_address=ecu)
                if rep41 is None:
                    continue
                matching = next((r for r in reports if r.ecu_address == ecu), None)
                if matching is not None:
                    matching.monitors.extend(rep41.monitors)
                else:
                    reports.append(rep41)

        return reports

