"""OBD-II Mode 07 — Read Pending Diagnostic Trouble Codes."""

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


class Mode07Service:
    """Read-only service for Mode 07 pending DTCs (response SID 0x47)."""

    def __init__(
        self,
        protocol_manager: ProtocolManager,
        lookup: DTCLookup | None = None,
    ) -> None:
        self._protocol_manager = protocol_manager
        self._lookup = lookup

    def read_pending_dtcs(self) -> list[DTCRecord]:
        response = self._protocol_manager.send_obd_request("07")
        if not response.is_valid:
            return []
        records: list[DTCRecord] = []
        for ecu, payload in sorted(response.payload_by_ecu.items()):
            for code in parse_dtc_payload(payload, expected_response_mode=0x47):
                defn = self._lookup(code) if self._lookup is not None else None
                records.append(build_dtc_record(code, DTCStatusType.PENDING, ecu, defn))
        return records

