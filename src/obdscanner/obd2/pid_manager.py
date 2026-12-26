"""Mode 01 PID manager combining ECU capability tracking with SAE J1979 decoding."""

from __future__ import annotations

from datetime import datetime, timezone

from obdscanner.obd2.pid_decoder import (
    DecodedPIDValue,
    PIDDefinition,
    decode_mode01_pid,
    get_pid_definition,
    list_decodable_pids,
)
from obdscanner.obd2.services.mode01 import extract_mode01_pid_payload
from obdscanner.protocols.protocol_manager import ProtocolManager


class PIDManager:
    """Reads and decodes supported Mode 01 PIDs through ProtocolManager."""

    def __init__(
        self,
        protocol_manager: ProtocolManager,
        supported_pids: set[int] | None = None,
    ) -> None:
        self._protocol_manager = protocol_manager
        self._supported_pids: set[int] = (
            set(supported_pids) if supported_pids is not None else set()
        )

    @property
    def supported_pids(self) -> set[int]:
        return set(self._supported_pids)

    def set_supported_pids(self, pids: set[int] | list[int]) -> None:
        """Update discovered ECU-supported PID set."""
        self._supported_pids = set(pids)

    def available_definitions(self, only_supported: bool = False) -> list[PIDDefinition]:
        """Return decodable PID definitions, optionally filtered by ECU support."""
        defs = list_decodable_pids()
        if only_supported and self._supported_pids:
            return [d for d in defs if d.pid in self._supported_pids]
        return defs

    def read_pid(self, pid: int, timeout: float = 2.5) -> list[DecodedPIDValue]:
        """Query a single Mode 01 PID and decode all responding ECUs."""
        now = datetime.now(timezone.utc)
        defn = get_pid_definition(pid)
        cmd = f"01{pid:02X}"

        if defn is None:
            return [
                DecodedPIDValue(
                    pid=pid,
                    name=f"PID 0x{pid:02X}",
                    value=None,
                    unit="",
                    raw_bytes=b"",
                    ecu_address="—",
                    timestamp=now,
                    is_error=True,
                    error_message=f"Unsupported decoder for PID 0x{pid:02X}.",
                )
            ]

        response = self._protocol_manager.send_obd_request(cmd, timeout=timeout)
        if not response.is_valid:
            msg = response.error_message or f"{response.status.value.upper()}"
            return [
                DecodedPIDValue(
                    pid=pid,
                    name=defn.name,
                    value=None,
                    unit=defn.unit,
                    raw_bytes=b"",
                    ecu_address="—",
                    timestamp=now,
                    precision=defn.precision,
                    is_error=True,
                    error_message=msg,
                )
            ]

        decoded: list[DecodedPIDValue] = []
        for ecu, payload in sorted(response.payload_by_ecu.items()):
            data_bytes = extract_mode01_pid_payload(payload, expected_pid=pid)
            if data_bytes is None:
                decoded.append(
                    DecodedPIDValue(
                        pid=pid,
                        name=defn.name,
                        value=None,
                        unit=defn.unit,
                        raw_bytes=payload,
                        ecu_address=ecu,
                        timestamp=now,
                        precision=defn.precision,
                        is_error=True,
                        error_message=f"Unexpected Mode 01 header: {payload.hex(' ').upper()}",
                    )
                )
                continue
            decoded.append(
                decode_mode01_pid(
                    pid=pid,
                    data_bytes=data_bytes,
                    ecu_address=ecu,
                    timestamp=now,
                )
            )
        return decoded
