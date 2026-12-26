"""OBD-II Mode 06 — On-board Monitoring Test Results (CAN & legacy)."""

from __future__ import annotations

from dataclasses import dataclass, field

from obdscanner.protocols.protocol_manager import ProtocolManager

# Common SAE J1979 Mode 06 On-Board Diagnostic Monitor IDs (OBDMIDs) for CAN
CAN_OBDMID_NAMES: dict[int, str] = {
    0x01: "Exhaust Gas Sensor Monitor — B1S1",
    0x02: "Exhaust Gas Sensor Monitor — B1S2",
    0x05: "Exhaust Gas Sensor Monitor — B2S1",
    0x06: "Exhaust Gas Sensor Monitor — B2S2",
    0x21: "Catalyst Monitor Bank 1",
    0x22: "Catalyst Monitor Bank 2",
    0x31: "EGR Monitor Bank 1",
    0x32: "EGR Monitor Bank 2",
    0x3B: "EVAP Monitor (0.090 in.)",
    0x3C: "EVAP Monitor (0.040 in.)",
    0x3D: "EVAP Monitor (0.020 in.)",
    0x41: "O2 Sensor Heater Monitor — B1S1",
    0x42: "O2 Sensor Heater Monitor — B1S2",
    0xA1: "Misfire Monitor General Data",
    0xA2: "Misfire Cylinder 1 Data",
    0xA3: "Misfire Cylinder 2 Data",
    0xA4: "Misfire Cylinder 3 Data",
    0xA5: "Misfire Cylinder 4 Data",
    0xA6: "Misfire Cylinder 5 Data",
    0xA7: "Misfire Cylinder 6 Data",
    0xA8: "Misfire Cylinder 7 Data",
    0xA9: "Misfire Cylinder 8 Data",
}

# Subset of SAE J1979 Unit and Scaling ID (UASID) table: (scale, offset, unit, signed)
_UAS_TABLE: dict[int, tuple[float, float, str, bool]] = {
    0x01: (1.0, 0.0, "count", False),
    0x02: (0.1, 0.0, "count", False),
    0x03: (0.01, 0.0, "count", False),
    0x04: (0.001, 0.0, "count", False),
    0x07: (0.25, 0.0, "rpm", False),
    0x08: (0.01, 0.0, "km/h", False),
    0x09: (1.0, 0.0, "km/h", False),
    0x0A: (0.122, 0.0, "mV", False),
    0x0B: (0.001, 0.0, "V", False),
    0x0C: (0.01, 0.0, "V", False),
    0x10: (1.0, 0.0, "ms", False),
    0x11: (100.0, 0.0, "ms", False),
    0x12: (1.0, 0.0, "s", False),
    0x16: (0.1, 0.0, "°C", False),
    0x18: (0.01, 0.0, "kPa", False),
    0x19: (0.079, 0.0, "kPa", False),
    0x24: (1.0, 0.0, "count", False),
    0x2F: (0.01, 0.0, "%", False),
    0x30: (0.001526, 0.0, "%", False),
    0x81: (1.0, 0.0, "count", True),
    0x8A: (0.122, 0.0, "mV", True),
    0x8B: (0.001, 0.0, "V", True),
    0x90: (1.0, 0.0, "ms", True),
    0x96: (0.1, 0.0, "°C", True),
    0xB0: (0.003052, 0.0, "%", True),
}

_MODE06_SUPPORT_RANGES: tuple[int, ...] = (0x00, 0x20, 0x40, 0x60, 0x80, 0xA0)


@dataclass(frozen=True)
class Mode06TestResult:
    """Single Mode 06 test measurement with optional min/max limits and pass status."""

    obdmid: int
    test_id: int
    name: str
    value: float
    min_limit: float
    max_limit: float
    unit: str
    uasid: int
    ecu_address: str
    raw_hex: str

    @property
    def passed(self) -> bool:
        """Return True if value lies inclusively within [min_limit, max_limit]."""
        return self.min_limit <= self.value <= self.max_limit

    @property
    def status_label(self) -> str:
        return "Pass" if self.passed else "Out of Range"


@dataclass
class Mode06Report:
    """Aggregated Mode 06 scan report."""

    supported_mids: list[int] = field(default_factory=list)
    results: list[Mode06TestResult] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _decode_u16(hi: int, lo: int, signed: bool) -> int:
    raw = (hi << 8) | lo
    if signed and raw >= 0x8000:
        return raw - 0x10000
    return raw


def _decode_scaled(hi: int, lo: int, uasid: int) -> tuple[float, str]:
    spec = _UAS_TABLE.get(uasid)
    if spec is None:
        return float(_decode_u16(hi, lo, signed=False)), f"raw(0x{uasid:02X})"
    scale, offset, unit, signed = spec
    return _decode_u16(hi, lo, signed=signed) * scale + offset, unit


def parse_mode06_can_payload(payload: bytes, ecu_address: str = "ECU") -> list[Mode06TestResult]:
    """Parse CAN Mode 06 positive response: ``46`` followed by 9-byte records.

    Each 9-byte record is:
    ``<OBDMID> <TID> <UASID> <VAL_H> <VAL_L> <MIN_H> <MIN_L> <MAX_H> <MAX_L>``
    """
    if not payload or payload[0] != 0x46:
        return []
    body = payload[1:]
    results: list[Mode06TestResult] = []
    for idx in range(0, len(body) - 8, 9):
        rec = body[idx : idx + 9]
        obdmid, tid, uasid = rec[0], rec[1], rec[2]
        val, unit = _decode_scaled(rec[3], rec[4], uasid)
        min_v, _ = _decode_scaled(rec[5], rec[6], uasid)
        max_v, _ = _decode_scaled(rec[7], rec[8], uasid)
        base_name = CAN_OBDMID_NAMES.get(obdmid, f"Monitor 0x{obdmid:02X}")
        results.append(
            Mode06TestResult(
                obdmid=obdmid,
                test_id=tid,
                name=f"{base_name} (TID 0x{tid:02X})",
                value=val,
                min_limit=min_v,
                max_limit=max_v,
                unit=unit,
                uasid=uasid,
                ecu_address=ecu_address,
                raw_hex=rec.hex(" ").upper(),
            )
        )
    return results


class Mode06Service:
    """Read-only Mode 06 On-Board Monitoring test reader."""

    def __init__(self, protocol_manager: ProtocolManager) -> None:
        self._protocol_manager = protocol_manager

    def discover_supported_mids(self) -> list[int]:
        """Discover supported Mode 06 OBDMIDs using bitmap requests (0600, 0620, ...)."""
        from obdscanner.obd2.services.mode01 import decode_supported_pid_bitmap

        supported: set[int] = set()
        for base in _MODE06_SUPPORT_RANGES:
            resp = self._protocol_manager.send_obd_request(f"06{base:02X}")
            if not resp.is_valid:
                break
            next_supported = False
            for payload in resp.payload_by_ecu.values():
                if len(payload) < 6 or payload[0] != 0x46 or payload[1] != base:
                    continue
                mids = decode_supported_pid_bitmap(base, payload[2:6])
                supported.update(mids)
                if (base + 0x20) in mids:
                    next_supported = True
            if not next_supported:
                break
        return sorted(m for m in supported if m not in _MODE06_SUPPORT_RANGES)

    def read_monitoring_tests(self, mids: list[int] | None = None) -> Mode06Report:
        """Query supported (or specified) Mode 06 OBDMIDs and parse results."""
        if not self._protocol_manager.active_protocol.uses_can:
            return Mode06Report(
                warnings=[
                    "Mode 06 structured 9-byte parsing currently targets CAN (ISO 15765-4). "
                    "Legacy non-CAN Mode 06 test IDs vary by manufacturer and are not yet parsed."
                ]
            )

        target_mids = mids if mids is not None else self.discover_supported_mids()
        if not target_mids:
            return Mode06Report(warnings=["No supported Mode 06 monitor IDs returned by ECU."])

        results: list[Mode06TestResult] = []
        for mid in target_mids:
            resp = self._protocol_manager.send_obd_request(f"06{mid:02X}")
            if not resp.is_valid:
                continue
            for ecu, payload in sorted(resp.payload_by_ecu.items()):
                results.extend(parse_mode06_can_payload(payload, ecu_address=ecu))

        return Mode06Report(supported_mids=list(target_mids), results=results)

