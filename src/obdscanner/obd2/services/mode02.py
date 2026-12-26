"""OBD-II Mode 02 — Freeze Frame Data service."""

from __future__ import annotations

from obdscanner.obd2.dtc_manager import decode_dtc_pair
from obdscanner.obd2.freeze_frame import FreezeFrameSnapshot
from obdscanner.obd2.pid_decoder import decode_mode01_pid
from obdscanner.protocols.protocol_manager import ProtocolManager

DEFAULT_FREEZE_FRAME_PIDS: tuple[int, ...] = (
    0x04,
    0x05,
    0x06,
    0x07,
    0x0B,
    0x0C,
    0x0D,
    0x0E,
    0x0F,
    0x10,
    0x11,
    0x42,
)


def extract_mode02_payload(payload: bytes, expected_pid: int, frame_num: int = 0) -> bytes | None:
    """Extract data bytes after ``42 <pid> <frame_num>``."""
    if len(payload) < 3:
        return None
    if payload[0] != 0x42 or payload[1] != expected_pid or payload[2] != frame_num:
        return None
    return payload[3:]


class Mode02Service:
    """Read-only service for Mode 02 Freeze Frame diagnostics."""

    def __init__(self, protocol_manager: ProtocolManager) -> None:
        self._protocol_manager = protocol_manager

    def read_freeze_frame(
        self,
        frame_number: int = 0,
        pids: tuple[int, ...] = DEFAULT_FREEZE_FRAME_PIDS,
    ) -> FreezeFrameSnapshot:
        """Read triggering DTC (PID 0x02) and decode available freeze frame PIDs."""
        snapshot = FreezeFrameSnapshot(frame_number=frame_number)

        # 1. Read DTC that caused freeze frame storage (02 02 <frame>)
        dtc_resp = self._protocol_manager.send_obd_request(f"0202{frame_number:02X}")
        if dtc_resp.is_valid:
            for ecu, payload in sorted(dtc_resp.payload_by_ecu.items()):
                data = extract_mode02_payload(payload, expected_pid=0x02, frame_num=frame_number)
                if data is None or len(data) < 2:
                    continue
                code = decode_dtc_pair(data[0], data[1])
                if code is not None:
                    snapshot.trigger_dtc = code
                    snapshot.trigger_ecu = ecu
                    break
        else:
            snapshot.warnings.append(
                f"Freeze frame DTC (0202{frame_number:02X}) unavailable: {dtc_resp.status.value}."
            )
            return snapshot

        if not snapshot.trigger_dtc:
            snapshot.warnings.append("No active freeze frame DTC stored (0000).")
            return snapshot

        # 2. Read and decode each freeze frame PID using SAE J1979 formulas
        for pid in pids:
            resp = self._protocol_manager.send_obd_request(f"02{pid:02X}{frame_number:02X}")
            if not resp.is_valid:
                continue
            for ecu, payload in sorted(resp.payload_by_ecu.items()):
                data = extract_mode02_payload(payload, expected_pid=pid, frame_num=frame_number)
                if data is None:
                    continue
                decoded = decode_mode01_pid(pid, data, ecu_address=ecu)
                if not decoded.is_error:
                    snapshot.values.append(decoded)

        return snapshot

