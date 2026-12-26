"""OBD-II Mode 01 (Current Powertrain Data) supported PID discovery (Phase 2)."""

from __future__ import annotations

from dataclasses import dataclass, field

from obdscanner.protocols.base import OBDResponse
from obdscanner.protocols.protocol_manager import ProtocolManager

PID_SUPPORT_RANGES: tuple[int, ...] = (0x00, 0x20, 0x40, 0x60, 0x80, 0xA0, 0xC0)


@dataclass
class SupportedPIDsResult:
    """Discovered Mode 01 supported PIDs grouped by ECU and merged across ECUs."""

    pids_by_ecu: dict[str, set[int]] = field(default_factory=dict)
    all_pids: list[int] = field(default_factory=list)
    queried_ranges: list[int] = field(default_factory=list)
    raw_responses: list[OBDResponse] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def extract_mode01_pid_payload(payload: bytes, expected_pid: int) -> bytes | None:
    """Extract data bytes following ``41 <expected_pid>`` from a Mode 01 response."""
    if len(payload) < 2:
        return None
    if payload[0] != 0x41 or payload[1] != expected_pid:
        return None
    return payload[2:]


def decode_supported_pid_bitmap(base_pid: int, bitmap_bytes: bytes) -> set[int]:
    """Decode a 4-byte SAE J1979 MSB-first supported-PID bitmap.

    For ``base_pid=0x00``, bit 31 (MSB of byte 0) represents PID ``0x01``, and
    bit 0 (LSB of byte 3) represents PID ``0x20`` (the continuation indicator).
    """
    if len(bitmap_bytes) < 4:
        return set()
    value = int.from_bytes(bitmap_bytes[:4], byteorder="big")
    supported: set[int] = set()
    for offset in range(1, 33):
        if value & (1 << (32 - offset)):
            supported.add(base_pid + offset)
    return supported


class Mode01Service:
    """Read-only Mode 01 service focused on supported PID discovery (Phase 2)."""

    def __init__(self, protocol_manager: ProtocolManager) -> None:
        self._protocol_manager = protocol_manager

    def discover_supported_pids(self) -> SupportedPIDsResult:
        """Query ``0100`` and follow continuation bitmaps (``0120``..``01C0``)."""
        result = SupportedPIDsResult()
        merged: set[int] = set()

        for base_pid in PID_SUPPORT_RANGES:
            cmd = f"01{base_pid:02X}"
            response = self._protocol_manager.send_obd_request(cmd)
            result.queried_ranges.append(base_pid)
            result.raw_responses.append(response)

            if not response.is_valid:
                if base_pid == 0x00:
                    result.warnings.append(
                        f"Mode 01 PID 0x00 query failed ({response.status.value})."
                    )
                break

            next_range_supported = False
            for ecu, payload in response.payload_by_ecu.items():
                bitmap = extract_mode01_pid_payload(payload, expected_pid=base_pid)
                if bitmap is None or len(bitmap) < 4:
                    result.warnings.append(
                        f"ECU {ecu}: Unexpected payload for {cmd}: {payload.hex(' ').upper()}"
                    )
                    continue
                ecu_pids = decode_supported_pid_bitmap(base_pid, bitmap)
                result.pids_by_ecu.setdefault(ecu, set()).update(ecu_pids)
                merged.update(ecu_pids)
                if (base_pid + 0x20) in ecu_pids:
                    next_range_supported = True

            if not next_range_supported:
                break

        result.all_pids = sorted(merged)
        return result

