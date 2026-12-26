"""OBD-II Mode 0A — Read Permanent Diagnostic Trouble Codes."""

from __future__ import annotations

from collections.abc import Callable

from obdscanner.obd2.dtc_manager import (
    DTCDefinition,
    DTCRecord,
    DTCStatusType,
    build_dtc_record,
    parse_dtc_payload,
)
from obdscanner.protocols.protocol_manager import ProtocolManager

DTCLookup = Callable[[str], DTCDefinition | None]


class Mode0AService:
    """Read-only service for Mode 0A permanent DTCs (response SID 0x4A)."""

    def __init__(
        self,
        protocol_manager: ProtocolManager,
        lookup: DTCLookup | None = None,
    ) -> None:
        self._protocol_manager = protocol_manager
        self._lookup = lookup

    def read_permanent_dtcs(self) -> list[DTCRecord]:
        records, _warnings = self.read_permanent_dtcs_with_warnings()
        return records

    def read_permanent_dtcs_with_warnings(self) -> tuple[list[DTCRecord], list[str]]:
        """Read Mode 0A permanent DTCs and report clone/mismatch warnings."""
        response = self._protocol_manager.send_obd_request("0A")
        warnings: list[str] = list(response.warnings)
        if not response.is_valid:
            return [], warnings
        records: list[DTCRecord] = []
        for ecu, payload in sorted(response.payload_by_ecu.items()):
            if payload and payload[0] != 0x4A:
                warnings.append(
                    f"Mode 0A (Permanent DTCs) received unexpected service ID "
                    f"0x{payload[0]:02X} from {ecu} (expected 0x4A). "
                    "Some ELM327 v1.5 clones do not support Mode 0A and echo the previous reply."
                )
                continue
            for code in parse_dtc_payload(payload, expected_response_mode=0x4A):
                defn = self._lookup(code) if self._lookup is not None else None
                records.append(build_dtc_record(code, DTCStatusType.PERMANENT, ecu, defn))
        return records, warnings

