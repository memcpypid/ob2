"""Background QObject worker running all ELM327 serial I/O on a dedicated QThread."""

from __future__ import annotations

import time

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from obdscanner.adapter.adapter_detector import AdapterDetector
from obdscanner.adapter.base import ConnectionState, RawExchange
from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.adapter.serial_transport import SerialTransport
from obdscanner.config import Elm327Settings, SerialSettings
from obdscanner.core.session_manager import SessionManager
from obdscanner.database.repositories import DiagnosticHistoryRepository, DTCRepository
from obdscanner.obd2.dtc_manager import DTCRecord
from obdscanner.obd2.pid_manager import PIDManager
from obdscanner.obd2.readiness import ReadinessService
from obdscanner.obd2.services.mode0a import Mode0AService
from obdscanner.obd2.services.mode01 import Mode01Service
from obdscanner.obd2.services.mode02 import Mode02Service
from obdscanner.obd2.services.mode03 import Mode03Service
from obdscanner.obd2.services.mode04 import Mode04Service
from obdscanner.obd2.services.mode05 import Mode05Service
from obdscanner.obd2.services.mode06 import Mode06Service
from obdscanner.obd2.services.mode07 import Mode07Service
from obdscanner.obd2.services.mode09 import Mode09Service
from obdscanner.protocols.base import ECUConnectionState
from obdscanner.protocols.ecu_targeting import (
    STANDARD_ECU_TARGETS,
    ECUTarget,
    apply_ecu_target,
    build_custom_ecu_target,
)
from obdscanner.protocols.module_scanner import ModuleScanner
from obdscanner.protocols.protocol_manager import ProtocolManager
from obdscanner.protocols.uds import UDSClient
from obdscanner.services.autoscan_service import AutoscanService
from obdscanner.services.live_data_service import AdaptivePollScheduler
from obdscanner.services.system_test_service import SystemTestService
from obdscanner.utils.exceptions import OBDScannerError, SerialDisconnectedError
from obdscanner.utils.logger import get_logger

logger = get_logger("gui.worker")


class AdapterWorker(QObject):
    """Owns ELM327Client operations so the GUI thread never blocks on serial I/O."""

    state_changed = Signal(object, str)  # ConnectionState, detail message
    ecu_state_changed = Signal(object, str)  # ECUConnectionState, detail message
    ecu_scan_completed = Signal(object, object)  # ProtocolDiscoveryResult, SupportedPIDsResult|None
    live_reading_received = Signal(object)  # DecodedPIDValue
    live_polling_state_changed = Signal(bool, bool)  # polling, paused
    dtcs_read_completed = Signal(list)  # list[DTCRecord]
    dtc_warnings_updated = Signal(list)  # list[str]
    clear_dtcs_completed = Signal(bool, str)
    freeze_frame_completed = Signal(object)  # FreezeFrameSnapshot
    readiness_completed = Signal(list)  # list[ReadinessReport]
    vehicle_info_completed = Signal(object)  # VehicleInfoReport
    mode06_completed = Signal(object)  # Mode06Report
    mode05_completed = Signal(object)  # Mode05Report
    ecu_target_applied = Signal(object, list)  # ECUTarget, warnings
    battery_test_completed = Signal(object)  # BatteryTestReport
    powertrain_check_completed = Signal(object)  # PowertrainCheckReport
    module_scan_completed = Signal(object)  # ModuleScanReport
    autoscan_completed = Signal(object)  # FullAutoscanResult
    uds_dtcs_completed = Signal(object)  # UDSDTCReport
    uds_did_completed = Signal(object)  # UDSDIDResult
    adapter_info_updated = Signal(object)  # AdapterInfo | None
    exchange_recorded = Signal(object)  # RawExchange
    command_completed = Signal(object)  # RawExchange
    detection_progress = Signal(str)
    detection_completed = Signal(list)  # list[DetectionResult]
    busy_changed = Signal(bool, str)
    error_occurred = Signal(str)

    def __init__(
        self,
        session: SessionManager,
        dtc_repo: DTCRepository | None = None,
        history_repo: DiagnosticHistoryRepository | None = None,
    ) -> None:
        super().__init__()
        self._session = session
        self._dtc_repo = dtc_repo
        self._history_repo = history_repo
        self._session_id: int | None = None
        self._client: ELM327Client | None = None
        self._protocol_manager: ProtocolManager | None = None
        self._active_target: ECUTarget = STANDARD_ECU_TARGETS[0]
        self._poll_timer = QTimer(self)
        self._poll_timer.setSingleShot(True)
        self._poll_timer.timeout.connect(self._poll_next_pid)
        self._scheduler: AdaptivePollScheduler | None = None
        self._pid_manager: PIDManager | None = None
        self._polling = False
        self._paused = False

    @Slot(str, int, object, object)
    def connect_and_initialize(
        self,
        port: str,
        baudrate: int,
        serial_settings: SerialSettings,
        elm_settings: Elm327Settings,
    ) -> None:
        """Open serial port, run ELM327 initialization, and emit AdapterInfo."""
        self.busy_changed.emit(True, f"Connecting to {port} at {baudrate} baud...")
        self._close_existing()

        self._session.set_state(ConnectionState.CONNECTING)
        self.state_changed.emit(ConnectionState.CONNECTING, f"Opening {port} @ {baudrate}...")

        try:
            transport = SerialTransport(
                port=port,
                baudrate=baudrate,
                read_timeout=serial_settings.read_timeout,
                write_timeout=serial_settings.write_timeout,
                post_open_delay=elm_settings.post_open_delay,
            )
            client = ELM327Client(
                transport=transport,
                default_timeout=serial_settings.read_timeout,
                reset_timeout=serial_settings.reset_timeout,
                on_exchange=self._handle_exchange,
            )
            client.connect(
                reconnect_attempts=serial_settings.reconnect_attempts,
                reconnect_delay=serial_settings.reconnect_delay,
            )
            self._client = client
            self._session.set_client(client)

            self._session.set_state(ConnectionState.INITIALIZING)
            self.state_changed.emit(
                ConnectionState.INITIALIZING, f"Initializing ELM327 on {port}..."
            )
            self.busy_changed.emit(True, "Running ELM327 initialization sequence...")

            info = client.initialize(elm_settings)
            self._session.set_adapter_info(info)
            if self._history_repo is not None:
                self._session_id = self._history_repo.create_session(
                    protocol_name=info.protocol.name if info.protocol else "",
                    protocol_code=info.protocol.code if info.protocol else "",
                    notes=f"{info.firmware_version} on {port} @ {baudrate}",
                )
            self._session.set_state(ConnectionState.CONNECTED)
            self.adapter_info_updated.emit(info)
            self.state_changed.emit(
                ConnectionState.CONNECTED,
                f"Connected: {info.firmware_version} ({port} @ {baudrate})",
            )
        except OBDScannerError as exc:
            logger.error("Connection/init failed: %s", exc)
            self._close_existing()
            self._session.set_state(ConnectionState.ERROR, str(exc))
            self.state_changed.emit(ConnectionState.ERROR, str(exc))
            self.error_occurred.emit(str(exc))
        except Exception as exc:
            logger.exception("Unexpected error during connection/init")
            self._close_existing()
            msg = f"Unexpected error: {exc}"
            self._session.set_state(ConnectionState.ERROR, msg)
            self.state_changed.emit(ConnectionState.ERROR, msg)
            self.error_occurred.emit(msg)
        finally:
            self.busy_changed.emit(False, "")

    @Slot(object)
    def reinitialize(self, elm_settings: Elm327Settings) -> None:
        """Re-run ELM327 initialization sequence on the active connection."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Adapter is not connected.")
            return

        self.busy_changed.emit(True, "Re-initializing ELM327 adapter...")
        self._session.set_state(ConnectionState.INITIALIZING)
        self.state_changed.emit(ConnectionState.INITIALIZING, "Re-initializing adapter...")
        try:
            info = self._client.initialize(elm_settings)
            self._session.set_adapter_info(info)
            self._session.set_state(ConnectionState.CONNECTED)
            self.adapter_info_updated.emit(info)
            self.state_changed.emit(
                ConnectionState.CONNECTED,
                f"Connected: {info.firmware_version}",
            )
        except OBDScannerError as exc:
            self._session.set_state(ConnectionState.ERROR, str(exc))
            self.state_changed.emit(ConnectionState.ERROR, str(exc))
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot()
    def disconnect_adapter(self) -> None:
        """Close the active adapter connection."""
        self.stop_live_polling()
        self.busy_changed.emit(True, "Disconnecting...")
        try:
            self._close_existing()
            self._session.set_adapter_info(None)
            self._session.set_state(ConnectionState.DISCONNECTED)
            self.adapter_info_updated.emit(None)
            self.state_changed.emit(ConnectionState.DISCONNECTED, "Disconnected")
        finally:
            self._session.set_adapter_info(None)
            self.ecu_state_changed.emit(ECUConnectionState.UNKNOWN, "ECU: Unknown")
            self.busy_changed.emit(False, "")

    @Slot(str)
    def scan_ecu_and_pids(self, preferred_protocol_code: str = "0") -> None:
        """Discover active OBD-II protocol via 0100 probe and list supported Mode 01 PIDs."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot scan ECU: adapter is not connected.")
            return

        self.busy_changed.emit(True, "Probing ECU with Mode 01 PID 0x00...")
        self.ecu_state_changed.emit(ECUConnectionState.PROBING, "ECU: Probing...")
        try:
            proto_mgr = ProtocolManager(self._client)
            self._protocol_manager = proto_mgr
            discovery = proto_mgr.discover_protocol(preferred_code=preferred_protocol_code)
            pids_result = None
            if discovery.verified_by_ecu:
                self.busy_changed.emit(True, "Discovering supported Mode 01 PID ranges...")
                mode01 = Mode01Service(proto_mgr)
                pids_result = mode01.discover_supported_pids()
            self.ecu_state_changed.emit(
                discovery.ecu_state,
                f"ECU: {discovery.ecu_state.value.replace('_', ' ').title()}",
            )
            self.ecu_scan_completed.emit(discovery, pids_result)
        except SerialDisconnectedError as exc:
            self._close_existing()
            self._session.set_adapter_info(None)
            self._session.set_state(ConnectionState.ERROR, str(exc))
            self.adapter_info_updated.emit(None)
            self.state_changed.emit(ConnectionState.ERROR, str(exc))
            self.ecu_state_changed.emit(ECUConnectionState.ERROR, "ECU: Disconnected")
            self.error_occurred.emit(str(exc))
        except OBDScannerError as exc:
            self.ecu_state_changed.emit(ECUConnectionState.ERROR, "ECU: Error")
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot(list, int)
    def start_live_polling(self, pids: list[int], target_cycle_ms: int = 600) -> None:
        """Start non-blocking single-shot timer polling across selected Mode 01 PIDs."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot start live data: adapter is not connected.")
            return
        if not pids:
            self.error_occurred.emit("Select at least one PID before starting live data.")
            return

        if self._protocol_manager is None:
            self._protocol_manager = ProtocolManager(self._client)
        self._pid_manager = PIDManager(self._protocol_manager)
        self._scheduler = AdaptivePollScheduler(pids=pids, target_cycle_ms=target_cycle_ms)
        self._polling = True
        self._paused = False
        self.live_polling_state_changed.emit(True, False)
        self._poll_timer.start(10)

    @Slot(bool)
    def set_live_polling_paused(self, paused: bool) -> None:
        """Pause or resume live data polling."""
        if not self._polling:
            return
        self._paused = paused
        self.live_polling_state_changed.emit(True, paused)
        if paused:
            self._poll_timer.stop()
        else:
            self._poll_timer.start(10)

    @Slot()
    def stop_live_polling(self) -> None:
        """Stop live data polling timer cleanly."""
        self._poll_timer.stop()
        was_polling = self._polling
        self._polling = False
        self._paused = False
        if was_polling:
            self.live_polling_state_changed.emit(False, False)

    @Slot()
    def _poll_next_pid(self) -> None:
        if not self._polling or self._paused:
            return
        if (
            self._client is None
            or not self._client.is_connected
            or self._scheduler is None
            or self._pid_manager is None
        ):
            self.stop_live_polling()
            return

        pid = self._scheduler.next_pid()
        if pid is None:
            self.stop_live_polling()
            return

        start = time.monotonic()
        elapsed_ms = 0.0
        try:
            readings = self._pid_manager.read_pid(pid, timeout=2.0)
            elapsed_ms = (time.monotonic() - start) * 1000.0
            any_ok = any(not r.is_error for r in readings)
            self._scheduler.record_outcome(pid, success=any_ok, elapsed_ms=elapsed_ms)
            for reading in readings:
                self.live_reading_received.emit(reading)
        except SerialDisconnectedError as exc:
            self.stop_live_polling()
            self._close_existing()
            self._session.set_adapter_info(None)
            self._session.set_state(ConnectionState.ERROR, str(exc))
            self.adapter_info_updated.emit(None)
            self.state_changed.emit(ConnectionState.ERROR, str(exc))
            self.ecu_state_changed.emit(ECUConnectionState.ERROR, "ECU: Disconnected")
            self.error_occurred.emit(str(exc))
            return
        except OBDScannerError as exc:
            elapsed_ms = (time.monotonic() - start) * 1000.0
            self._scheduler.record_outcome(pid, success=False, elapsed_ms=elapsed_ms)
            logger.debug("Live PID 0x%02X read error: %s", pid, exc)

        if self._polling and not self._paused:
            delay_ms = self._scheduler.next_delay_ms(elapsed_ms)
            self._poll_timer.start(delay_ms)

    @Slot()
    def read_all_dtcs(self) -> None:
        """Read Modes 03, 07, and 0A DTCs using local licensed DB lookup if available."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot read DTCs: adapter is not connected.")
            return
        self.stop_live_polling()
        self.busy_changed.emit(True, "Reading Stored, Pending, and Permanent DTCs...")
        try:
            proto_mgr = self._protocol_manager or ProtocolManager(self._client)
            self._protocol_manager = proto_mgr
            lookup = self._dtc_repo.lookup if self._dtc_repo is not None else None
            records: list[DTCRecord] = []
            warnings: list[str] = []
            records.extend(Mode03Service(proto_mgr, lookup=lookup).read_stored_dtcs())
            records.extend(Mode07Service(proto_mgr, lookup=lookup).read_pending_dtcs())
            perm_recs, perm_warnings = Mode0AService(
                proto_mgr, lookup=lookup
            ).read_permanent_dtcs_with_warnings()
            records.extend(perm_recs)
            warnings.extend(perm_warnings)
            if self._history_repo is not None and records:
                self._history_repo.save_dtcs(records, session_id=self._session_id)
            self.dtc_warnings_updated.emit(warnings)
            self.dtcs_read_completed.emit(records)
        except OBDScannerError as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot(bool)
    def clear_dtcs(self, user_confirmed: bool) -> None:
        """Execute Mode 04 only when explicit user confirmation is True."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot clear DTCs: adapter is not connected.")
            return
        self.stop_live_polling()
        self.busy_changed.emit(True, "Clearing DTCs (Mode 04)...")
        try:
            proto_mgr = self._protocol_manager or ProtocolManager(self._client)
            self._protocol_manager = proto_mgr
            ok, message = Mode04Service(proto_mgr).clear_dtcs(user_confirmed=user_confirmed)
            self.clear_dtcs_completed.emit(ok, message)
        except OBDScannerError as exc:
            self.clear_dtcs_completed.emit(False, str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot()
    def read_freeze_frame(self) -> None:
        """Read Mode 02 Freeze Frame 0 snapshot."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot read freeze frame: adapter is not connected.")
            return
        self.stop_live_polling()
        self.busy_changed.emit(True, "Reading Freeze Frame (Mode 02)...")
        try:
            proto_mgr = self._protocol_manager or ProtocolManager(self._client)
            self._protocol_manager = proto_mgr
            snapshot = Mode02Service(proto_mgr).read_freeze_frame()
            if self._history_repo is not None and snapshot.has_data:
                self._history_repo.save_freeze_frame(snapshot, session_id=self._session_id)
            self.freeze_frame_completed.emit(snapshot)
        except OBDScannerError as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot()
    def read_readiness(self) -> None:
        """Read Mode 01 PIDs 0x01 and 0x41 readiness monitors."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot read readiness: adapter is not connected.")
            return
        self.stop_live_polling()
        self.busy_changed.emit(True, "Reading Readiness Monitors (0101 / 0141)...")
        try:
            proto_mgr = self._protocol_manager or ProtocolManager(self._client)
            self._protocol_manager = proto_mgr
            reports = ReadinessService(proto_mgr).read_readiness()
            self.readiness_completed.emit(reports)
        except OBDScannerError as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot()
    def read_vehicle_info(self) -> None:
        """Read Mode 09 vehicle information (VIN, CalID, CVN, ECU Name)."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot read vehicle info: adapter is not connected.")
            return
        self.stop_live_polling()
        self.busy_changed.emit(True, "Reading Vehicle Information (Mode 09)...")
        try:
            proto_mgr = self._protocol_manager or ProtocolManager(self._client)
            self._protocol_manager = proto_mgr
            report = Mode09Service(proto_mgr).read_vehicle_info()
            self.vehicle_info_completed.emit(report)
        except OBDScannerError as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot()
    def read_mode06(self) -> None:
        """Read Mode 06 On-board Monitoring Test Results."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot read Mode 06: adapter is not connected.")
            return
        self.stop_live_polling()
        self.busy_changed.emit(True, "Reading On-board Monitoring Tests (Mode 06)...")
        try:
            proto_mgr = self._protocol_manager or ProtocolManager(self._client)
            self._protocol_manager = proto_mgr
            report = Mode06Service(proto_mgr).read_monitoring_tests()
            self.mode06_completed.emit(report)
        except OBDScannerError as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot()
    def read_mode05(self) -> None:
        """Read Mode 05 Oxygen Sensor Monitoring (legacy non-CAN protocols)."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot read Mode 05: adapter is not connected.")
            return
        self.stop_live_polling()
        self.busy_changed.emit(True, "Reading O2 Sensor Monitoring (Mode 05)...")
        try:
            proto_mgr = self._protocol_manager or ProtocolManager(self._client)
            self._protocol_manager = proto_mgr
            report = Mode05Service(proto_mgr).read_o2_monitoring()
            self.mode05_completed.emit(report)
        except OBDScannerError as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot(object)
    def set_ecu_target(self, target: ECUTarget) -> None:
        """Apply ATSH/ATCRA CAN target addressing for subsequent OBD-II requests."""
        self._active_target = target
        if self._client is None or not self._client.is_connected:
            self.ecu_target_applied.emit(target, [])
            return
        self.stop_live_polling()
        try:
            _ok, warnings = apply_ecu_target(self._client, target)
            self.ecu_target_applied.emit(target, warnings)
        except OBDScannerError as exc:
            self.ecu_target_applied.emit(target, [str(exc)])

    @Slot()
    def run_battery_test(self) -> None:
        """Run safe ATRV + Mode 01 0x42 battery & charging health check."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot run battery test: adapter is not connected.")
            return
        self.stop_live_polling()
        self.busy_changed.emit(True, "Running battery & charging voltage test...")
        try:
            proto_mgr = self._protocol_manager or ProtocolManager(self._client)
            self._protocol_manager = proto_mgr
            report = SystemTestService(self._client, proto_mgr).run_battery_charging_test()
            self.battery_test_completed.emit(report)
        except OBDScannerError as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot()
    def run_powertrain_check(self) -> None:
        """Run safe read-only fuel trim & sensor plausibility health check."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot run health check: adapter is not connected.")
            return
        self.stop_live_polling()
        self.busy_changed.emit(True, "Running fuel trim & sensor plausibility checks...")
        try:
            proto_mgr = self._protocol_manager or ProtocolManager(self._client)
            self._protocol_manager = proto_mgr
            report = SystemTestService(self._client, proto_mgr).run_powertrain_health_check()
            self.powertrain_check_completed.emit(report)
        except OBDScannerError as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot(str, str, bool)
    def scan_modules(self, custom_tx: str, custom_rx: str, use_uds: bool) -> None:
        """Scan standard OBD-II CAN addresses (7E0–7E7) plus optional custom ID."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot scan modules: adapter is not connected.")
            return
        self.stop_live_polling()
        self.busy_changed.emit(True, "Scanning CAN ECU addresses (7E0–7E7)...")
        try:
            extras: list[tuple[str, str, str]] = []
            if custom_tx.strip():
                target = build_custom_ecu_target(custom_tx, custom_rx)
                extras.append((target.tx_header, target.rx_header, target.label))
            report = ModuleScanner(self._client).scan_standard_obd2_modules(
                extra_targets=extras or None,
                use_uds_tester_present=use_uds,
            )
            # Re-apply user's selected ECU target after scan finishes
            if not self._active_target.is_broadcast:
                apply_ecu_target(self._client, self._active_target)
            self.module_scan_completed.emit(report)
        except OBDScannerError as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot()
    def run_full_autoscan(self) -> None:
        """Execute One-Click Full Autoscan across all read-only OBD-II services."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot run Full Autoscan: adapter is not connected.")
            return
        self.stop_live_polling()
        self.busy_changed.emit(True, "Starting Full Autoscan...")
        try:
            lookup = self._dtc_repo.lookup if self._dtc_repo is not None else None
            svc = AutoscanService(self._client, lookup=lookup)
            result = svc.run_full_scan(
                preferred_protocol="0",
                progress=lambda msg: self.busy_changed.emit(True, msg),
            )
            if self._history_repo is not None and result.dtcs:
                self._history_repo.save_dtcs(result.dtcs, session_id=self._session_id)
            if self._history_repo is not None and result.freeze_frame and result.freeze_frame.has_data:
                self._history_repo.save_freeze_frame(
                    result.freeze_frame, session_id=self._session_id
                )
            self.autoscan_completed.emit(result)
        except OBDScannerError as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot(object, int)
    def read_uds_dtcs(self, target: ECUTarget, status_mask: int) -> None:
        """Run read-only UDS 19 02 ReadDTCInformation on the chosen CAN module."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot read UDS DTCs: adapter is not connected.")
            return
        self.stop_live_polling()
        self.busy_changed.emit(True, f"Reading UDS 19 02 DTCs from {target.label}...")
        try:
            lookup = self._dtc_repo.lookup if self._dtc_repo is not None else None
            report = UDSClient(self._client).read_dtcs_by_status_mask(
                target=target,
                status_mask=status_mask,
                lookup=lookup,
                restore_broadcast=True,
            )
            if not self._active_target.is_broadcast:
                apply_ecu_target(self._client, self._active_target)
            self.uds_dtcs_completed.emit(report)
        except OBDScannerError as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot(object, str)
    def read_uds_did(self, target: ECUTarget, did_hex: str) -> None:
        """Run read-only UDS 22 <DID> ReadDataByIdentifier on the chosen CAN module."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot read UDS DID: adapter is not connected.")
            return
        self.stop_live_polling()
        self.busy_changed.emit(True, f"Reading UDS DID 0x{did_hex} from {target.label}...")
        try:
            res = UDSClient(self._client).read_did(
                target=target,
                did_hex=did_hex,
                restore_broadcast=True,
            )
            if not self._active_target.is_broadcast:
                apply_ecu_target(self._client, self._active_target)
            self.uds_did_completed.emit(res)
        except OBDScannerError as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot(str, float)
    def send_at_command(self, command: str, timeout: float = 0.0) -> None:
        """Send a single AT command through the active ELM327Client."""
        if self._client is None or not self._client.is_connected:
            self.error_occurred.emit("Cannot send command: adapter is not connected.")
            return

        self.busy_changed.emit(True, f"Sending {command}...")
        try:
            ex = self._client.send_command(command, timeout=timeout if timeout > 0 else None)
            self.command_completed.emit(ex)
        except SerialDisconnectedError as exc:
            self._close_existing()
            self._session.set_adapter_info(None)
            self._session.set_state(ConnectionState.ERROR, str(exc))
            self.adapter_info_updated.emit(None)
            self.state_changed.emit(ConnectionState.ERROR, str(exc))
            self.error_occurred.emit(str(exc))
        except OBDScannerError as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.busy_changed.emit(False, "")

    @Slot(list)
    def detect_adapters(self, baudrates: list[int]) -> None:
        """Probe available serial ports across baudrates to find ELM327 adapters."""
        if self._client is not None and self._client.is_connected:
            self.error_occurred.emit(
                "Disconnect from the active adapter before running auto-detection."
            )
            return

        self.busy_changed.emit(True, "Scanning serial ports for ELM327 adapters...")
        try:
            detector = AdapterDetector(probe_timeout=1.2)
            results = detector.detect(
                baudrates=baudrates,
                only_likely_ports=True,
                stop_on_first=False,
                progress_callback=self.detection_progress.emit,
            )
            self.detection_completed.emit(results)
        except Exception as exc:
            self.error_occurred.emit(f"Auto-detection failed: {exc}")
            self.detection_completed.emit([])
        finally:
            self.busy_changed.emit(False, "")

    def _handle_exchange(self, exchange: RawExchange) -> None:
        self._session.record_exchange(exchange)
        self.exchange_recorded.emit(exchange)

    def _close_existing(self) -> None:
        self.stop_live_polling()
        self._protocol_manager = None
        self._session_id = None
        if self._client is not None:
            try:
                self._client.disconnect()
            except Exception as exc:
                logger.warning("Error closing existing client: %s", exc)
            self._client = None
        self._session.set_client(None)

