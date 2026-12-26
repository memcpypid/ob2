"""Background QObject worker running all ELM327 serial I/O on a dedicated QThread."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal, Slot

from obdscanner.adapter.adapter_detector import AdapterDetector
from obdscanner.adapter.base import ConnectionState, RawExchange
from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.adapter.serial_transport import SerialTransport
from obdscanner.config import Elm327Settings, SerialSettings
from obdscanner.core.session_manager import SessionManager
from obdscanner.obd2.services.mode01 import Mode01Service
from obdscanner.protocols.base import ECUConnectionState
from obdscanner.protocols.protocol_manager import ProtocolManager
from obdscanner.utils.exceptions import OBDScannerError, SerialDisconnectedError
from obdscanner.utils.logger import get_logger

logger = get_logger("gui.worker")


class AdapterWorker(QObject):
    """Owns ELM327Client operations so the GUI thread never blocks on serial I/O."""

    state_changed = Signal(object, str)  # ConnectionState, detail message
    ecu_state_changed = Signal(object, str)  # ECUConnectionState, detail message
    ecu_scan_completed = Signal(object, object)  # ProtocolDiscoveryResult, SupportedPIDsResult|None
    adapter_info_updated = Signal(object)  # AdapterInfo | None
    exchange_recorded = Signal(object)  # RawExchange
    command_completed = Signal(object)  # RawExchange
    detection_progress = Signal(str)
    detection_completed = Signal(list)  # list[DetectionResult]
    busy_changed = Signal(bool, str)
    error_occurred = Signal(str)

    def __init__(self, session: SessionManager) -> None:
        super().__init__()
        self._session = session
        self._client: ELM327Client | None = None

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
        if self._client is not None:
            try:
                self._client.disconnect()
            except Exception as exc:
                logger.warning("Error closing existing client: %s", exc)
            self._client = None
        self._session.set_client(None)

