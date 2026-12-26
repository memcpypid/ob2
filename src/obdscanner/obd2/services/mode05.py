"""OBD-II Mode 05 — Oxygen Sensor Monitoring Test Results (legacy non-CAN)."""

from __future__ import annotations

from dataclasses import dataclass, field

from obdscanner.protocols.protocol_manager import ProtocolManager

# Common SAE J1979 Mode 05 Test IDs (TIDs)
MODE05_TEST_DESCRIPTIONS: dict[int, str] = {
    0x01: "Rich to lean sensor threshold voltage",
    0x02: "Lean to rich sensor threshold voltage",
    0x03: "Low sensor voltage for switch time calculation",
    0x04: "High sensor voltage for switch time calculation",
    0x05: "Rich to lean sensor switch time",
    0x06: "Lean to rich sensor switch time",
    0x07: "Minimum sensor voltage for test cycle",
    0x08: "Maximum sensor voltage for test cycle",
    0x09: "Time between sensor transitions",
    0x0A: "Sensor period",
}


@dataclass(frozen=True)
class O2MonitorResult:
    """Single Mode 05 oxygen sensor test result entry."""

    test_id: int
    sensor_id: int
    description: str
    value: float | None
    min_limit: float | None
    max_limit: float | None
    unit: str
    ecu_address: str
    raw_hex: str


@dataclass
class Mode05Report:
    """Mode 05 report including protocol-compatibility notes."""

    supported_on_protocol: bool
    results: list[O2MonitorResult] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _scale_mode05_value(tid: int, raw_byte: int) -> tuple[float, str]:
    if tid in (0x05, 0x06, 0x09, 0x0A):
        return raw_byte * 0.004, "s"
    return raw_byte * 0.005, "V"


class Mode05Service:
    """Read-only Mode 05 service (legacy ISO 9141-2, KWP2000, J1850 protocols)."""

    def __init__(self, protocol_manager: ProtocolManager) -> None:
        self._protocol_manager = protocol_manager

    def read_o2_monitoring(
        self,
        test_ids: tuple[int, ...] = (0x01, 0x02, 0x05, 0x06),
        sensor_id: int = 0x01,
    ) -> Mode05Report:
        """Query Mode 05 test results; transparently note CAN incompatibility."""
        proto = self._protocol_manager.active_protocol
        if proto.uses_can:
            return Mode05Report(
                supported_on_protocol=False,
                warnings=[
                    f"Mode 05 is not defined for CAN protocol '{proto.name}'. "
                    "Per SAE J1979, oxygen sensor monitoring tests on CAN vehicles "
                    "are reported via Mode 06."
                ],
            )

        results: list[O2MonitorResult] = []
        warnings: list[str] = []
        for tid in test_ids:
            cmd = f"05{tid:02X}{sensor_id:02X}"
            resp = self._protocol_manager.send_obd_request(cmd)
            if not resp.is_valid:
                continue
            for ecu, payload in sorted(resp.payload_by_ecu.items()):
                # Expected positive response: 45 <TID> <O2SID> <VAL> <MIN> <MAX>
                if len(payload) < 6 or payload[0] != 0x45:
                    warnings.append(
                        f"ECU {ecu}: Unexpected Mode 05 payload for {cmd}: "
                        f"{payload.hex(' ').upper()}"
                    )
                    continue
                val, unit = _scale_mode05_value(tid, payload[3])
                min_v, _ = _scale_mode05_value(tid, payload[4])
                max_v, _ = _scale_mode05_value(tid, payload[5])
                results.append(
                    O2MonitorResult(
                        test_id=payload[1],
                        sensor_id=payload[2],
                        description=MODE05_TEST_DESCRIPTIONS.get(
                            payload[1], f"O2 Test 0x{payload[1]:02X}"
                        ),
                        value=val,
                        min_limit=min_v,
                        max_limit=max_v,
                        unit=unit,
                        ecu_address=ecu,
                        raw_hex=payload.hex(" ").upper(),
                    )
                )

        if not results and not warnings:
            warnings.append("ECU returned no Mode 05 oxygen sensor test results.")

        return Mode05Report(supported_on_protocol=True, results=results, warnings=warnings)

