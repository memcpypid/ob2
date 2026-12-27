"""One-Click Full Autoscan orchestrating standard OBD-II modes & battery check safely."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.obd2.dtc_manager import DTCDefinition, DTCRecord
from obdscanner.obd2.freeze_frame import FreezeFrameSnapshot
from obdscanner.obd2.readiness import ReadinessReport, ReadinessService
from obdscanner.obd2.services.mode01 import Mode01Service, SupportedPIDsResult
from obdscanner.obd2.services.mode02 import Mode02Service
from obdscanner.obd2.services.mode03 import Mode03Service
from obdscanner.obd2.services.mode07 import Mode07Service
from obdscanner.obd2.services.mode09 import Mode09Service, VehicleInfoReport
from obdscanner.obd2.services.mode0a import Mode0AService
from obdscanner.protocols.protocol_manager import ProtocolDiscoveryResult, ProtocolManager
from obdscanner.services.system_test_service import BatteryTestReport, SystemTestService

ProgressFn = Callable[[str], None]
DTCLookupFn = Callable[[str], DTCDefinition | None]


@dataclass
class FullAutoscanResult:
    """Complete read-only diagnostic snapshot collected by One-Click Full Autoscan."""

    discovery: ProtocolDiscoveryResult | None = None
    supported_pids: SupportedPIDsResult | None = None
    vehicle_info: VehicleInfoReport | None = None
    readiness_reports: list[ReadinessReport] = field(default_factory=list)
    dtcs: list[DTCRecord] = field(default_factory=list)
    freeze_frame: FreezeFrameSnapshot | None = None
    battery_report: BatteryTestReport | None = None
    warnings: list[str] = field(default_factory=list)


class AutoscanService:
    """Runs a full, safe, read-only diagnostic sweep across standard OBD-II modes."""

    def __init__(
        self,
        client: ELM327Client,
        lookup: DTCLookupFn | None = None,
    ) -> None:
        self._client = client
        self._lookup = lookup

    def run_full_scan(
        self,
        preferred_protocol: str = "0",
        progress: ProgressFn | None = None,
    ) -> FullAutoscanResult:
        res = FullAutoscanResult()
        proto_mgr = ProtocolManager(self._client)

        def _notify(msg: str) -> None:
            if progress is not None:
                progress(msg)

        _notify("Autoscan 1/6: Checking battery & charging voltage...")
        res.battery_report = SystemTestService(self._client, proto_mgr).run_battery_charging_test(
            sample_count=3
        )

        _notify("Autoscan 2/6: Verifying OBD-II protocol & ECU response (0100)...")
        res.discovery = proto_mgr.discover_protocol(preferred_code=preferred_protocol)
        res.warnings.extend(res.discovery.warnings)
        if not res.discovery.verified_by_ecu:
            return res

        _notify("Autoscan 3/6: Discovering supported Mode 01 PIDs...")
        res.supported_pids = Mode01Service(proto_mgr).discover_supported_pids()
        res.warnings.extend(res.supported_pids.warnings)

        _notify("Autoscan 4/6: Reading Vehicle Information (Mode 09)...")
        res.vehicle_info = Mode09Service(proto_mgr).read_vehicle_info()
        res.warnings.extend(res.vehicle_info.warnings)

        _notify("Autoscan 5/6: Reading Readiness Monitors (0101 / 0141)...")
        res.readiness_reports = ReadinessService(proto_mgr).read_readiness()

        _notify("Autoscan 6/6: Reading DTCs (03 / 07 / 0A) & Freeze Frame (02)...")
        res.dtcs.extend(Mode03Service(proto_mgr, lookup=self._lookup).read_stored_dtcs())
        res.dtcs.extend(Mode07Service(proto_mgr, lookup=self._lookup).read_pending_dtcs())
        perm, perm_warn = Mode0AService(
            proto_mgr, lookup=self._lookup
        ).read_permanent_dtcs_with_warnings()
        res.dtcs.extend(perm)
        res.warnings.extend(perm_warn)

        if res.dtcs:
            res.freeze_frame = Mode02Service(proto_mgr).read_freeze_frame()

        return res

