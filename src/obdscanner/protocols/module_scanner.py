"""Read-only CAN ECU module topology scanner (standard 7E0–7E7 + optional custom IDs)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from obdscanner.adapter.base import ResponseStatus
from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.protocols.ecu_targeting import (
    STANDARD_ECU_TARGETS,
    ECUTarget,
    apply_ecu_target,
    build_custom_ecu_target,
    reset_ecu_target,
)
from obdscanner.protocols.protocol_manager import ProtocolManager


@dataclass(frozen=True)
class ModuleProbeResult:
    """Result of probing a single physical CAN ECU address (read-only)."""

    target_id: str
    label: str
    tx_header: str
    rx_header: str
    responded: bool
    probe_method: str
    response_summary: str
    elapsed_ms: float
    raw_hex: str = ""
    notes: str = ""


@dataclass
class ModuleScanReport:
    """Aggregated topology scan result across probed CAN addresses."""

    results: list[ModuleProbeResult] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def responding_count(self) -> int:
        return sum(1 for r in self.results if r.responded)


class ModuleScanner:
    """Safe, read-only scanner that checks which physical CAN ECUs respond."""

    def __init__(self, client: ELM327Client) -> None:
        self._client = client

    def scan_standard_obd2_modules(
        self,
        extra_targets: list[tuple[str, str, str]] | None = None,
        use_uds_tester_present: bool = False,
    ) -> ModuleScanReport:
        """Probe standard OBD-II slots (7E0–7E7) plus optional custom ``(tx, rx, label)`` pairs.

        Always uses read-only probes (``0100`` or UDS ``3E 00`` TesterPresent) and
        restores broadcast addressing (``7DF``) inside a ``finally`` block.
        """
        report = ModuleScanReport()
        proto_mgr = ProtocolManager(self._client)
        proto, _, _ = proto_mgr.query_adapter_protocol()
        if not proto.uses_can:
            report.warnings.append(
                f"Active protocol '{proto.name}' is not CAN (ISO 15765-4). "
                "Physical ATSH/ATCRA CAN module scanning is intended for CAN vehicles."
            )

        targets: list[ECUTarget] = [t for t in STANDARD_ECU_TARGETS if not t.is_broadcast]
        if extra_targets:
            for tx, rx, label in extra_targets:
                targets.append(build_custom_ecu_target(tx, rx, label))

        probe_cmd = "3E00" if use_uds_tester_present else "0100"
        method_label = "UDS TesterPresent (3E00)" if use_uds_tester_present else "OBD-II 0100"

        try:
            for target in targets:
                ok, warn_list = apply_ecu_target(self._client, target)
                report.warnings.extend(warn_list)
                if not ok:
                    report.results.append(
                        ModuleProbeResult(
                            target_id=target.target_id,
                            label=target.label,
                            tx_header=target.tx_header,
                            rx_header=target.rx_header,
                            responded=False,
                            probe_method=method_label,
                            response_summary="ATSH failed",
                            elapsed_ms=0.0,
                            notes="; ".join(warn_list),
                        )
                    )
                    continue

                start = time.monotonic()
                resp = proto_mgr.send_obd_request(probe_cmd, timeout=1.2)
                elapsed_ms = (time.monotonic() - start) * 1000.0

                responded = False
                summary = resp.status.value.upper()
                raw_hex = ""
                if resp.is_valid:
                    responded = True
                    first_ecu = next(iter(sorted(resp.payload_by_ecu.keys())))
                    payload = resp.payload_by_ecu[first_ecu]
                    raw_hex = payload.hex(" ").upper()
                    if probe_cmd == "0100" and payload.startswith(b"\x41\x00"):
                        summary = f"OBD-II Active ({first_ecu})"
                    elif probe_cmd == "3E00" and payload.startswith(b"\x7E"):
                        summary = f"UDS Active ({first_ecu})"
                    else:
                        summary = f"Positive Reply ({first_ecu})"
                elif resp.negative_responses:
                    responded = True
                    nrc = resp.negative_responses[0]
                    summary = f"NRC 0x{nrc.nrc:02X} ({nrc.description})"
                elif resp.status == ResponseStatus.NO_DATA:
                    summary = "No Response"

                report.results.append(
                    ModuleProbeResult(
                        target_id=target.target_id,
                        label=target.label,
                        tx_header=target.tx_header,
                        rx_header=target.rx_header,
                        responded=responded,
                        probe_method=method_label,
                        response_summary=summary,
                        elapsed_ms=elapsed_ms,
                        raw_hex=raw_hex,
                        notes=target.notes,
                    )
                )
        finally:
            reset_ecu_target(self._client)

        return report

