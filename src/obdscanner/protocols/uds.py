"""Read-only ISO 14229 (UDS) client for enhanced module diagnostics (ABS, BCM, EPS, SRS, IC)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.obd2.dtc_manager import DTCDefinition, classify_dtc_category, decode_dtc_pair
from obdscanner.protocols.ecu_targeting import ECUTarget, apply_ecu_target, reset_ecu_target
from obdscanner.protocols.protocol_manager import ProtocolManager
from obdscanner.utils.exceptions import ValidationError

# Strictly blocked mutating/programming UDS service IDs
_BLOCKED_UDS_SIDS: frozenset[int] = frozenset(
    {
        0x11,  # ECUReset
        0x14,  # ClearDiagnosticInformation (use gated OBD-II Mode 04 instead)
        0x27,  # SecurityAccess
        0x28,  # CommunicationControl
        0x2E,  # WriteDataByIdentifier
        0x2F,  # InputOutputControlByIdentifier (actuation)
        0x31,  # RoutineControl
        0x34,  # RequestDownload
        0x35,  # RequestUpload
        0x36,  # TransferData
        0x37,  # RequestTransferExit
        0x3D,  # WriteMemoryByAddress
    }
)

_UDS_STATUS_BITS: tuple[tuple[int, str], ...] = (
    (0x01, "TestFailed"),
    (0x02, "FailedThisCycle"),
    (0x04, "Pending"),
    (0x08, "Confirmed"),
    (0x10, "NotCompleteSinceClear"),
    (0x20, "FailedSinceClear"),
    (0x40, "NotCompleteThisCycle"),
    (0x80, "MIL/Warning"),
)

DTCLookupFn = Callable[[str], DTCDefinition | None]


@dataclass(frozen=True)
class UDSDTCRecord:
    """Decoded ISO 14229 3-byte DTC + Failure Type Byte (FTB) + status flags."""

    code: str
    ftb: int
    status_byte: int
    status_flags: tuple[str, ...]
    category: str
    description: str
    source: str
    ecu_address: str
    raw_hex: str

    @property
    def status_summary(self) -> str:
        return ", ".join(self.status_flags) if self.status_flags else f"0x{self.status_byte:02X}"

    @property
    def full_code(self) -> str:
        return f"{self.code}-{self.ftb:02X}"


@dataclass
class UDSDTCReport:
    """Result of UDS 0x19 0x02 ReadDTCInformation against a target module."""

    target: ECUTarget
    availability_mask: int | None = None
    records: list[UDSDTCRecord] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    error_message: str = ""


@dataclass(frozen=True)
class UDSDIDResult:
    """Result of safe read-only UDS 0x22 ReadDataByIdentifier."""

    target: ECUTarget
    did_hex: str
    success: bool
    raw_bytes: bytes = b""
    ascii_preview: str = ""
    error_message: str = ""


def decode_uds_status_byte(status_byte: int) -> tuple[str, ...]:
    """Decode ISO 14229-1 DTC status byte into human-readable flags."""
    return tuple(name for mask, name in _UDS_STATUS_BITS if status_byte & mask)


def parse_uds_1902_payload(
    payload: bytes,
    ecu_address: str,
    lookup: DTCLookupFn | None = None,
) -> tuple[int | None, list[UDSDTCRecord]]:
    """Parse UDS positive reply ``59 02 <availMask> [<b0> <b1> <b2> <status>]*``."""
    if len(payload) < 3 or payload[0] != 0x59 or payload[1] != 0x02:
        return None, []

    avail_mask = payload[2]
    body = payload[3:]
    records: list[UDSDTCRecord] = []
    for idx in range(0, len(body) - 3, 4):
        b0, b1, b2, status = body[idx], body[idx + 1], body[idx + 2], body[idx + 3]
        if b0 == 0 and b1 == 0 and b2 == 0:
            continue
        code = decode_dtc_pair(b0, b1) or f"0x{b0:02X}{b1:02X}"
        defn = lookup(code) if lookup is not None else None
        records.append(
            UDSDTCRecord(
                code=code,
                ftb=b2,
                status_byte=status,
                status_flags=decode_uds_status_byte(status),
                category=defn.category if defn else classify_dtc_category(code),
                description=defn.description if defn else "Unknown DTC",
                source=defn.source if defn else "Not present in local DTC database",
                ecu_address=ecu_address,
                raw_hex=bytes([b0, b1, b2, status]).hex(" ").upper(),
            )
        )
    return avail_mask, records


class UDSClient:
    """Strictly read-only UDS client (permits 0x3E, 0x19 02, and 0x22 only)."""

    def __init__(self, client: ELM327Client) -> None:
        self._client = client

    @staticmethod
    def _ensure_read_only_sid(service_id: int) -> None:
        if service_id in _BLOCKED_UDS_SIDS:
            raise ValidationError(
                f"UDS service 0x{service_id:02X} is blocked under read-only safety policy."
            )

    def read_dtcs_by_status_mask(
        self,
        target: ECUTarget,
        status_mask: int = 0xFF,
        lookup: DTCLookupFn | None = None,
        restore_broadcast: bool = True,
    ) -> UDSDTCReport:
        """Read DTCs from a specific CAN module using UDS ``19 02 <mask>``."""
        self._ensure_read_only_sid(0x19)
        mask = status_mask & 0xFF
        report = UDSDTCReport(target=target)
        proto_mgr = ProtocolManager(self._client)

        try:
            ok, warns = apply_ecu_target(self._client, target)
            report.warnings.extend(warns)
            if not ok:
                report.error_message = "; ".join(warns) or f"Failed to target {target.label}"
                return report

            resp = proto_mgr.send_obd_request(f"1902{mask:02X}", timeout=4.0)
            report.warnings.extend(resp.warnings)
            if not resp.is_valid:
                report.error_message = (
                    resp.error_message
                    or f"Module {target.label} did not return UDS 0x59 0x02 ({resp.status.value})."
                )
                return report

            for ecu, payload in sorted(resp.payload_by_ecu.items()):
                avail, recs = parse_uds_1902_payload(payload, ecu_address=ecu, lookup=lookup)
                if avail is not None:
                    report.availability_mask = avail
                report.records.extend(recs)
        finally:
            if restore_broadcast:
                reset_ecu_target(self._client)

        return report

    def read_did(
        self,
        target: ECUTarget,
        did_hex: str,
        restore_broadcast: bool = True,
    ) -> UDSDIDResult:
        """Read a single 2-byte UDS Data Identifier via ``22 <DID_H> <DID_L>``."""
        self._ensure_read_only_sid(0x22)
        cleaned = did_hex.strip().upper().replace("0X", "").replace(" ", "")
        if len(cleaned) != 4:
            raise ValidationError(
                f"Invalid UDS DID '{did_hex}'. Expected 4 hex characters (e.g. F190 for VIN)."
            )
        try:
            did_int = int(cleaned, 16)
        except ValueError as exc:
            raise ValidationError(f"Invalid hex UDS DID '{did_hex}'.") from exc

        proto_mgr = ProtocolManager(self._client)
        try:
            ok, warns = apply_ecu_target(self._client, target)
            if not ok:
                return UDSDIDResult(
                    target=target,
                    did_hex=cleaned,
                    success=False,
                    error_message="; ".join(warns) or f"Failed to target {target.label}",
                )

            resp = proto_mgr.send_obd_request(f"22{cleaned}", timeout=3.5)
            if not resp.is_valid:
                return UDSDIDResult(
                    target=target,
                    did_hex=cleaned,
                    success=False,
                    error_message=resp.error_message or f"{resp.status.value.upper()}",
                )

            first_ecu = next(iter(sorted(resp.payload_by_ecu.keys())))
            payload = resp.payload_by_ecu[first_ecu]
            expected_hi, expected_lo = (did_int >> 8) & 0xFF, did_int & 0xFF
            if (
                len(payload) < 3
                or payload[0] != 0x62
                or payload[1] != expected_hi
                or payload[2] != expected_lo
            ):
                return UDSDIDResult(
                    target=target,
                    did_hex=cleaned,
                    success=False,
                    raw_bytes=payload,
                    error_message=f"Unexpected UDS 0x22 reply: {payload.hex(' ').upper()}",
                )

            data = payload[3:]
            ascii_txt = "".join(chr(b) if 0x20 <= b <= 0x7E else "." for b in data)
            return UDSDIDResult(
                target=target,
                did_hex=cleaned,
                success=True,
                raw_bytes=data,
                ascii_preview=ascii_txt,
            )
        finally:
            if restore_broadcast:
                reset_ecu_target(self._client)

