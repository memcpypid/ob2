"""OBD-II Mode 09 — Vehicle Information (VIN, Calibration ID, CVN, ECU Name)."""

from __future__ import annotations

from dataclasses import dataclass, field

from obdscanner.obd2.vin_decoder import VINInfo, validate_vin
from obdscanner.protocols.protocol_manager import ProtocolManager


@dataclass
class VehicleInfoReport:
    """Aggregated Mode 09 vehicle identification data (no speculative decoding)."""

    supported_pids: list[int] = field(default_factory=list)
    vin: VINInfo | None = None
    vin_ecu: str = ""
    calibration_ids: dict[str, list[str]] = field(default_factory=dict)
    cvns: dict[str, list[str]] = field(default_factory=dict)
    ecu_names: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def _clean_ascii(raw: bytes) -> str:
    return "".join(chr(b) for b in raw if 0x20 <= b <= 0x7E).strip()


def parse_mode09_vin(payload: bytes) -> str | None:
    """Parse Mode 09 PID 02 VIN response (``49 02 <count> <17 ASCII bytes>``)."""
    if len(payload) < 20 or payload[0] != 0x49 or payload[1] != 0x02:
        return None
    # Byte 2 is message count (usually 0x01 on CAN)
    vin_bytes = payload[3:20]
    return _clean_ascii(vin_bytes)


def parse_mode09_calibration_ids(payload: bytes) -> list[str]:
    """Parse Mode 09 PID 04 Calibration IDs (16-byte padded ASCII strings)."""
    if len(payload) < 3 or payload[0] != 0x49 or payload[1] != 0x04:
        return []
    body = payload[3:]
    ids: list[str] = []
    for idx in range(0, len(body), 16):
        chunk = _clean_ascii(body[idx : idx + 16])
        if chunk:
            ids.append(chunk)
    return ids


def parse_mode09_cvns(payload: bytes) -> list[str]:
    """Parse Mode 09 PID 06 Calibration Verification Numbers (4-byte hex each)."""
    if len(payload) < 7 or payload[0] != 0x49 or payload[1] != 0x06:
        return []
    body = payload[3:]
    cvns: list[str] = []
    for idx in range(0, len(body) - 3, 4):
        cvns.append(body[idx : idx + 4].hex().upper())
    return cvns


def parse_mode09_ecu_name(payload: bytes) -> str | None:
    """Parse Mode 09 PID 0A ECU Name (20-byte ASCII string)."""
    if len(payload) < 4 or payload[0] != 0x49 or payload[1] != 0x0A:
        return None
    name = _clean_ascii(payload[3:23])
    return name or None


class Mode09Service:
    """Read-only Mode 09 Vehicle Information service using ISO-TP reassembly."""

    def __init__(self, protocol_manager: ProtocolManager) -> None:
        self._protocol_manager = protocol_manager

    def read_vehicle_info(self) -> VehicleInfoReport:
        """Query supported Mode 09 PIDs and decode VIN, CalID, CVN, and ECU Name."""
        from obdscanner.obd2.services.mode01 import decode_supported_pid_bitmap

        report = VehicleInfoReport()

        # Query supported Mode 09 PIDs (0900)
        sup_resp = self._protocol_manager.send_obd_request("0900")
        supported: set[int] = set()
        if sup_resp.is_valid:
            for payload in sup_resp.payload_by_ecu.values():
                if len(payload) >= 6 and payload[0] == 0x49 and payload[1] == 0x00:
                    supported.update(decode_supported_pid_bitmap(0x00, payload[2:6]))
        report.supported_pids = sorted(supported)

        def _should_query(pid: int) -> bool:
            # If 0900 returned no bitmap, still attempt safe read-only queries
            return (not supported) or (pid in supported)

        # VIN (0902)
        if _should_query(0x02):
            vin_resp = self._protocol_manager.send_obd_request("0902", timeout=6.0)
            if vin_resp.is_valid:
                for ecu, payload in sorted(vin_resp.payload_by_ecu.items()):
                    raw_vin = parse_mode09_vin(payload)
                    if raw_vin:
                        report.vin = validate_vin(raw_vin)
                        report.vin_ecu = ecu
                        if not report.vin.is_valid_format or report.vin.check_digit_valid is False:
                            report.warnings.append(report.vin.validation_note)
                        break
            else:
                report.warnings.append(f"VIN (0902) unavailable: {vin_resp.status.value}.")

        # Calibration ID (0904)
        if _should_query(0x04):
            cal_resp = self._protocol_manager.send_obd_request("0904", timeout=6.0)
            if cal_resp.is_valid:
                for ecu, payload in sorted(cal_resp.payload_by_ecu.items()):
                    cals = parse_mode09_calibration_ids(payload)
                    if cals:
                        report.calibration_ids[ecu] = cals

        # Calibration Verification Number (0906)
        if _should_query(0x06):
            cvn_resp = self._protocol_manager.send_obd_request("0906", timeout=6.0)
            if cvn_resp.is_valid:
                for ecu, payload in sorted(cvn_resp.payload_by_ecu.items()):
                    cvns = parse_mode09_cvns(payload)
                    if cvns:
                        report.cvns[ecu] = cvns

        # ECU Name (090A)
        if _should_query(0x0A):
            name_resp = self._protocol_manager.send_obd_request("090A", timeout=6.0)
            if name_resp.is_valid:
                for ecu, payload in sorted(name_resp.payload_by_ecu.items()):
                    name = parse_mode09_ecu_name(payload)
                    if name:
                        report.ecu_names[ecu] = name

        return report

