"""Main desktop window coordinating navigation, worker QThread, and themes."""

from __future__ import annotations

from PySide6.QtCore import QMetaObject, Qt, QThread, Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from obdscanner import __app_name__, __version__
from obdscanner.adapter.base import AdapterInfo, ConnectionState, RawExchange, VoltageStatus
from obdscanner.config import AppConfig, save_config
from obdscanner.core.session_manager import SessionManager
from obdscanner.database.connection import DatabaseManager
from obdscanner.database.repositories import DiagnosticHistoryRepository, DTCRepository
from obdscanner.gui.about import AboutPage
from obdscanner.gui.connection import ConnectionPage
from obdscanner.gui.dashboard import DashboardPage
from obdscanner.gui.dtc_viewer import TroubleCodesPage
from obdscanner.gui.ecu_scan import EcuScanPage
from obdscanner.gui.freeze_frame import FreezeFramePage
from obdscanner.gui.history import DiagnosticHistoryPage
from obdscanner.gui.live_data import LiveDataPage
from obdscanner.gui.log_viewer import LogViewerPage
from obdscanner.gui.onboard_monitoring import OnboardMonitoringPage
from obdscanner.gui.readiness import ReadinessPage
from obdscanner.gui.reports import ReportsPage
from obdscanner.gui.settings import SettingsPage
from obdscanner.gui.system_tests import SystemTestsPage
from obdscanner.gui.terminal import TerminalPage
from obdscanner.gui.themes.theme_manager import get_stylesheet
from obdscanner.gui.vehicle_info import VehicleInfoPage
from obdscanner.gui.widgets.status_widgets import StatusBadge
from obdscanner.gui.workers.adapter_worker import AdapterWorker
from obdscanner.obd2.dtc_manager import DTCRecord
from obdscanner.obd2.freeze_frame import FreezeFrameSnapshot
from obdscanner.obd2.readiness import ReadinessReport
from obdscanner.obd2.services.mode09 import VehicleInfoReport
from obdscanner.protocols.base import ECUConnectionState
from obdscanner.protocols.ecu_targeting import STANDARD_ECU_TARGETS, ECUTarget
from obdscanner.services.autoscan_service import FullAutoscanResult
from obdscanner.services.live_data_service import LiveDataService
from obdscanner.services.report_service import DiagnosticReportData
from obdscanner.utils.exceptions import ConfigurationError


class MainWindow(QMainWindow):
    """Primary responsive desktop shell for Universal OBD2 Scanner."""

    _sig_connect = Signal(str, int, object, object)
    _sig_reinit = Signal(object)
    _sig_disconnect = Signal()
    _sig_detect = Signal(list)
    _sig_send_cmd = Signal(str, float)
    _sig_scan_ecu = Signal(str)
    _sig_start_live = Signal(list, int)
    _sig_pause_live = Signal(bool)
    _sig_stop_live = Signal()
    _sig_read_dtcs = Signal()
    _sig_clear_dtcs = Signal(bool)
    _sig_read_ff = Signal()
    _sig_read_readiness = Signal()
    _sig_read_vehicle_info = Signal()
    _sig_read_mode06 = Signal()
    _sig_read_mode05 = Signal()
    _sig_set_ecu_target = Signal(object)
    _sig_battery_test = Signal()
    _sig_powertrain_check = Signal()
    _sig_module_scan = Signal(str, str, bool)
    _sig_autoscan = Signal()
    _sig_uds_dtcs = Signal(object, int)
    _sig_uds_did = Signal(object, str)

    def __init__(
        self,
        config: AppConfig | None = None,
        db_manager: DatabaseManager | None = None,
    ) -> None:
        super().__init__()
        self._config = config or AppConfig()
        self._session = SessionManager()
        self._db = db_manager or DatabaseManager()
        self._dtc_repo = DTCRepository(self._db, auto_seed=True)
        self._history_repo = DiagnosticHistoryRepository(self._db)
        self._live_service = LiveDataService()
        self._last_vehicle_info: VehicleInfoReport | None = None
        self._last_dtcs: list[DTCRecord] = []
        self._last_freeze_frame: FreezeFrameSnapshot | None = None
        self._last_readiness: list[ReadinessReport] = []
        self._session.comm_log.set_max_entries(self._config.ui.max_log_entries)
        self._current_state = ConnectionState.DISCONNECTED
        self._busy = False

        self.setWindowTitle(f"{__app_name__} v{__version__}")
        self.resize(1180, 740)
        self.setMinimumSize(900, 600)

        self._setup_ui()
        self._setup_worker()
        self.apply_theme(self._config.ui.theme)

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Left sidebar navigation
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(215)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(12, 16, 12, 14)
        side_layout.setSpacing(4)

        lbl_title = QLabel("Universal OBD2")
        lbl_title.setObjectName("AppTitle")
        lbl_sub = QLabel(f"ELM327 Scanner • v{__version__}")
        lbl_sub.setObjectName("AppSubtitle")
        side_layout.addWidget(lbl_title)
        side_layout.addWidget(lbl_sub)
        side_layout.addSpacing(14)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: dict[str, QPushButton] = {}
        self._page_indices: dict[str, int] = {}

        nav_items = [
            ("dashboard", "Dashboard"),
            ("connection", "Connect Adapter"),
            ("vehicle_info", "Vehicle Info"),
            ("ecu_scan", "ECU Scan"),
            ("live_data", "Live Data"),
            ("dtc", "Trouble Codes"),
            ("freeze_frame", "Freeze Frame"),
            ("readiness", "Readiness Monitor"),
            ("monitoring", "On-board Monitoring"),
            ("system_tests", "System Tests"),
            ("terminal", "AT Terminal"),
            ("history", "Diagnostic History"),
            ("reports", "Reports"),
            ("logs", "Comm Logs"),
            ("settings", "Settings"),
            ("about", "About"),
        ]
        for key, label in nav_items:
            btn = QPushButton(label)
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _checked=False, k=key: self.navigate_to(k))
            self._nav_group.addButton(btn)
            self._nav_buttons[key] = btn
            side_layout.addWidget(btn)

        side_layout.addStretch(1)
        self.btn_theme_toggle = QPushButton("Switch Theme")
        self.btn_theme_toggle.clicked.connect(self._toggle_theme)
        side_layout.addWidget(self.btn_theme_toggle)

        root.addWidget(sidebar)

        # Right column: top bar + stacked pages
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        topbar = QFrame()
        topbar.setObjectName("TopBar")
        topbar.setFixedHeight(48)
        top_layout = QHBoxLayout(topbar)
        top_layout.setContentsMargins(18, 0, 18, 0)
        top_layout.setSpacing(10)

        self.badge_adapter = StatusBadge("Adapter: Disconnected", "neutral")
        self.badge_ecu = StatusBadge("ECU: Unknown", "neutral")
        self.badge_protocol = StatusBadge("Protocol: —", "neutral")
        self.badge_voltage = StatusBadge("Voltage: —", "neutral")
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setFixedWidth(130)
        self.progress.setVisible(False)

        top_layout.addWidget(self.badge_adapter)
        top_layout.addWidget(self.badge_ecu)
        top_layout.addWidget(self.badge_protocol)
        top_layout.addWidget(self.badge_voltage)
        top_layout.addStretch(1)

        ecu_lbl = QLabel("Target ECU:")
        ecu_lbl.setObjectName("CardDetail")
        self.ecu_target_combo = QComboBox()
        self.ecu_target_combo.setMinimumWidth(240)
        for target in STANDARD_ECU_TARGETS:
            self.ecu_target_combo.addItem(target.label, target)
        self.ecu_target_combo.setToolTip(
            "Select target CAN ECU via ATSH/ATCRA (Broadcast 7DF, ECM 7E0→7E8, TCM 7E1→7E9, etc.). "
            "Note: BCM/ABS/EPS/SRS use OEM-specific UDS CAN IDs."
        )
        self.ecu_target_combo.currentIndexChanged.connect(self._on_ecu_target_changed)
        top_layout.addWidget(ecu_lbl)
        top_layout.addWidget(self.ecu_target_combo)
        top_layout.addWidget(self.progress)
        right.addWidget(topbar)

        # Pages stack
        self.stack = QStackedWidget()
        self.dashboard_page = DashboardPage()
        self.connection_page = ConnectionPage(self._config)
        self.vehicle_info_page = VehicleInfoPage()
        self.ecu_scan_page = EcuScanPage(theme=self._config.ui.theme)
        self.live_data_page = LiveDataPage(self._live_service, theme=self._config.ui.theme)
        self.dtc_page = TroubleCodesPage(theme=self._config.ui.theme, dtc_repo=self._dtc_repo)
        self.freeze_frame_page = FreezeFramePage()
        self.readiness_page = ReadinessPage(theme=self._config.ui.theme)
        self.monitoring_page = OnboardMonitoringPage(theme=self._config.ui.theme)
        self.system_tests_page = SystemTestsPage(theme=self._config.ui.theme)
        self.terminal_page = TerminalPage(self._session.comm_log)
        self.history_page = DiagnosticHistoryPage(self._history_repo)
        self.reports_page = ReportsPage(self._build_report_data)
        self.logs_page = LogViewerPage(self._session.comm_log)
        self.settings_page = SettingsPage(self._config)
        self.about_page = AboutPage()

        pages = [
            ("dashboard", self.dashboard_page),
            ("connection", self.connection_page),
            ("vehicle_info", self.vehicle_info_page),
            ("ecu_scan", self.ecu_scan_page),
            ("live_data", self.live_data_page),
            ("dtc", self.dtc_page),
            ("freeze_frame", self.freeze_frame_page),
            ("readiness", self.readiness_page),
            ("monitoring", self.monitoring_page),
            ("system_tests", self.system_tests_page),
            ("terminal", self.terminal_page),
            ("history", self.history_page),
            ("reports", self.reports_page),
            ("logs", self.logs_page),
            ("settings", self.settings_page),
            ("about", self.about_page),
        ]
        for key, widget in pages:
            idx = self.stack.addWidget(widget)
            self._page_indices[key] = idx

        right.addWidget(self.stack, 1)
        root.addLayout(right, 1)

        # Wire page signals
        self.dashboard_page.navigate_requested.connect(self.navigate_to)
        self.dashboard_page.autoscan_requested.connect(self._sig_autoscan.emit)
        self.connection_page.connect_clicked.connect(self._request_connect)
        self.connection_page.disconnect_clicked.connect(self._sig_disconnect.emit)
        self.connection_page.reinit_clicked.connect(
            lambda: self._sig_reinit.emit(self._config.elm327)
        )
        self.connection_page.detect_clicked.connect(
            lambda: self._sig_detect.emit(list(self._config.serial.auto_detect_baudrates))
        )
        self.terminal_page.send_command_requested.connect(
            lambda cmd: self._sig_send_cmd.emit(cmd, 0.0)
        )
        self.ecu_scan_page.scan_requested.connect(self._sig_scan_ecu.emit)
        self.live_data_page.start_polling_requested.connect(self._sig_start_live.emit)
        self.live_data_page.pause_polling_requested.connect(self._sig_pause_live.emit)
        self.live_data_page.stop_polling_requested.connect(self._sig_stop_live.emit)
        self.dtc_page.read_dtcs_requested.connect(self._sig_read_dtcs.emit)
        self.dtc_page.clear_dtcs_requested.connect(self._sig_clear_dtcs.emit)
        self.dtc_page.import_dtc_csv_requested.connect(self._on_import_dtc_csv)
        self.freeze_frame_page.read_freeze_frame_requested.connect(self._sig_read_ff.emit)
        self.readiness_page.read_readiness_requested.connect(self._sig_read_readiness.emit)
        self.vehicle_info_page.read_vehicle_info_requested.connect(
            self._sig_read_vehicle_info.emit
        )
        self.monitoring_page.read_mode06_requested.connect(self._sig_read_mode06.emit)
        self.monitoring_page.read_mode05_requested.connect(self._sig_read_mode05.emit)
        self.system_tests_page.battery_test_requested.connect(self._sig_battery_test.emit)
        self.system_tests_page.powertrain_check_requested.connect(self._sig_powertrain_check.emit)
        self.system_tests_page.module_scan_requested.connect(self._sig_module_scan.emit)
        self.system_tests_page.uds_dtcs_requested.connect(self._sig_uds_dtcs.emit)
        self.system_tests_page.uds_did_requested.connect(self._sig_uds_did.emit)
        self.settings_page.settings_saved.connect(self._on_settings_saved)
        self.settings_page.theme_changed.connect(self.apply_theme)

        self.statusBar().showMessage(f"Ready — {__app_name__} v{__version__}")
        self.navigate_to("dashboard")

    def _setup_worker(self) -> None:
        self._worker_thread = QThread(self)
        self._worker = AdapterWorker(
            self._session,
            dtc_repo=self._dtc_repo,
            history_repo=self._history_repo,
        )
        self._worker.moveToThread(self._worker_thread)

        # Outgoing commands (queued across threads)
        self._sig_connect.connect(self._worker.connect_and_initialize)
        self._sig_reinit.connect(self._worker.reinitialize)
        self._sig_disconnect.connect(self._worker.disconnect_adapter)
        self._sig_detect.connect(self._worker.detect_adapters)
        self._sig_send_cmd.connect(self._worker.send_at_command)
        self._sig_scan_ecu.connect(self._worker.scan_ecu_and_pids)
        self._sig_start_live.connect(self._worker.start_live_polling)
        self._sig_pause_live.connect(self._worker.set_live_polling_paused)
        self._sig_stop_live.connect(self._worker.stop_live_polling)
        self._sig_read_dtcs.connect(self._worker.read_all_dtcs)
        self._sig_clear_dtcs.connect(self._worker.clear_dtcs)
        self._sig_read_ff.connect(self._worker.read_freeze_frame)
        self._sig_read_readiness.connect(self._worker.read_readiness)
        self._sig_read_vehicle_info.connect(self._worker.read_vehicle_info)
        self._sig_read_mode06.connect(self._worker.read_mode06)
        self._sig_read_mode05.connect(self._worker.read_mode05)
        self._sig_set_ecu_target.connect(self._worker.set_ecu_target)
        self._sig_battery_test.connect(self._worker.run_battery_test)
        self._sig_powertrain_check.connect(self._worker.run_powertrain_check)
        self._sig_module_scan.connect(self._worker.scan_modules)
        self._sig_autoscan.connect(self._worker.run_full_autoscan)
        self._sig_uds_dtcs.connect(self._worker.read_uds_dtcs)
        self._sig_uds_did.connect(self._worker.read_uds_did)

        # Incoming updates
        self._worker.state_changed.connect(self._on_state_changed)
        self._worker.ecu_state_changed.connect(self._on_ecu_state_changed)
        self._worker.ecu_scan_completed.connect(self._on_ecu_scan_completed)
        self._worker.live_reading_received.connect(self.live_data_page.handle_reading)
        self._worker.live_polling_state_changed.connect(self.live_data_page.set_polling_state)
        self._worker.dtcs_read_completed.connect(self._on_dtcs_read)
        self._worker.dtc_warnings_updated.connect(self.dtc_page.set_warnings)
        self._worker.clear_dtcs_completed.connect(self.dtc_page.show_clear_result)
        self._worker.freeze_frame_completed.connect(self._on_freeze_frame_read)
        self._worker.readiness_completed.connect(self._on_readiness_read)
        self._worker.vehicle_info_completed.connect(self._on_vehicle_info_read)
        self._worker.mode06_completed.connect(self.monitoring_page.set_mode06_report)
        self._worker.mode05_completed.connect(self.monitoring_page.set_mode05_report)
        self._worker.ecu_target_applied.connect(self._on_ecu_target_applied)
        self._worker.battery_test_completed.connect(self.system_tests_page.set_battery_report)
        self._worker.powertrain_check_completed.connect(self.system_tests_page.set_powertrain_report)
        self._worker.module_scan_completed.connect(self.system_tests_page.set_module_scan_report)
        self._worker.autoscan_completed.connect(self._on_autoscan_completed)
        self._worker.uds_dtcs_completed.connect(self.system_tests_page.set_uds_dtc_report)
        self._worker.uds_did_completed.connect(self.system_tests_page.set_uds_did_result)
        self._worker.adapter_info_updated.connect(self._on_adapter_info_updated)
        self._worker.exchange_recorded.connect(self._on_exchange_recorded)
        self._worker.detection_progress.connect(self.connection_page.show_detection_progress)
        self._worker.detection_completed.connect(self.connection_page.show_detection_results)
        self._worker.busy_changed.connect(self._on_busy_changed)
        self._worker.error_occurred.connect(self._on_error)

        self._worker_thread.start()

    def navigate_to(self, key: str) -> None:
        if key not in self._page_indices:
            return
        self.stack.setCurrentIndex(self._page_indices[key])
        self._nav_buttons[key].setChecked(True)
        if key == "logs":
            self.logs_page.refresh()
        elif key == "history":
            self.history_page.refresh()
        elif key == "reports":
            self.reports_page.refresh_preview()

    def apply_theme(self, theme: str) -> None:
        self._config.ui.theme = "light" if theme == "light" else "dark"
        self.setStyleSheet(get_stylesheet(self._config.ui.theme))
        self.connection_page.set_theme(self._config.ui.theme)
        self.ecu_scan_page.set_theme(self._config.ui.theme)
        self.live_data_page.set_theme(self._config.ui.theme)
        self.dtc_page.set_theme(self._config.ui.theme)
        self.readiness_page.set_theme(self._config.ui.theme)
        self.monitoring_page.set_theme(self._config.ui.theme)
        self.system_tests_page.set_theme(self._config.ui.theme)
        next_label = "Light Theme" if self._config.ui.theme == "dark" else "Dark Theme"
        self.btn_theme_toggle.setText(f"Switch to {next_label}")

    def _toggle_theme(self) -> None:
        new_theme = "light" if self._config.ui.theme == "dark" else "dark"
        self.apply_theme(new_theme)
        self.settings_page.theme_combo.blockSignals(True)
        self.settings_page.theme_combo.setCurrentIndex(0 if new_theme == "dark" else 1)
        self.settings_page.theme_combo.blockSignals(False)

    def _request_connect(self, port: str, baudrate: int) -> None:
        self._config.serial.last_port = port
        self._config.serial.baudrate = baudrate
        self._try_save_config()
        self._sig_connect.emit(port, baudrate, self._config.serial, self._config.elm327)

    def _on_state_changed(self, state: ConnectionState, detail: str) -> None:
        self._current_state = state
        variant_map = {
            ConnectionState.DISCONNECTED: "neutral",
            ConnectionState.CONNECTING: "info",
            ConnectionState.INITIALIZING: "info",
            ConnectionState.CONNECTED: "ok",
            ConnectionState.ERROR: "error",
        }
        self.badge_adapter.set_status(
            f"Adapter: {state.value.replace('_', ' ').title()}",
            variant_map.get(state, "neutral"),
        )
        self.dashboard_page.update_state(state, detail)
        self.connection_page.set_connection_state(state, self._busy)
        self.ecu_scan_page.set_adapter_connected(state == ConnectionState.CONNECTED, self._busy)
        self.live_data_page.set_adapter_connected(state == ConnectionState.CONNECTED)
        self.dtc_page.set_adapter_connected(state == ConnectionState.CONNECTED, self._busy)
        self.freeze_frame_page.set_adapter_connected(state == ConnectionState.CONNECTED, self._busy)
        self.readiness_page.set_adapter_connected(state == ConnectionState.CONNECTED, self._busy)
        self.vehicle_info_page.set_adapter_connected(state == ConnectionState.CONNECTED, self._busy)
        self.monitoring_page.set_adapter_connected(state == ConnectionState.CONNECTED, self._busy)
        self.system_tests_page.set_adapter_connected(state == ConnectionState.CONNECTED, self._busy)
        self.terminal_page.set_connected(state == ConnectionState.CONNECTED, self._busy)
        if state != ConnectionState.CONNECTED:
            self.badge_ecu.set_status("ECU: Unknown", "neutral")
            self.badge_protocol.set_status("Protocol: —", "neutral")
            self.badge_voltage.set_status("Voltage: —", "neutral")
        self.statusBar().showMessage(detail)

    def _on_ecu_state_changed(self, ecu_state: ECUConnectionState, label: str) -> None:
        variant_map = {
            ECUConnectionState.UNKNOWN: "neutral",
            ECUConnectionState.PROBING: "info",
            ECUConnectionState.CONNECTED: "ok",
            ECUConnectionState.NOT_RESPONDING: "warning",
            ECUConnectionState.ERROR: "error",
        }
        self.badge_ecu.set_status(label, variant_map.get(ecu_state, "neutral"))

    def _on_ecu_scan_completed(self, discovery: object, pids: object) -> None:
        from obdscanner.obd2.services.mode01 import SupportedPIDsResult
        from obdscanner.protocols.protocol_manager import ProtocolDiscoveryResult

        assert isinstance(discovery, ProtocolDiscoveryResult)
        assert pids is None or isinstance(pids, SupportedPIDsResult)
        self.ecu_scan_page.update_scan_result(discovery, pids)
        if pids is not None and pids.all_pids:
            self.live_data_page.set_supported_pids(set(pids.all_pids))
        self.badge_protocol.set_status(f"Protocol: {discovery.protocol.name}", "info")
        if discovery.verified_by_ecu:
            self.statusBar().showMessage(
                f"ECU verified on {discovery.protocol.name} "
                f"({len(discovery.ecu_addresses)} ECU(s))."
            )
        else:
            self.statusBar().showMessage(
                f"ECU did not respond ({discovery.ecu_state.value})."
            )

    def _on_adapter_info_updated(self, info: AdapterInfo | None) -> None:
        self.dashboard_page.update_adapter_info(info)
        self.connection_page.update_adapter_info(info)
        if info is None:
            return
        if info.protocol is not None:
            self.badge_protocol.set_status(f"Protocol: {info.protocol.name}", "info")
        if info.voltage is not None:
            v_str = (
                f"{info.voltage.volts:.1f}V"
                if info.voltage.volts is not None
                else (info.voltage.raw_text or "—")
            )
            if info.voltage.status == VoltageStatus.NEEDS_VERIFICATION:
                self.badge_voltage.set_status(f"Voltage: {v_str} (Verify)", "warning")
            elif info.voltage.status in (VoltageStatus.LOW, VoltageStatus.HIGH):
                self.badge_voltage.set_status(f"Voltage: {v_str}", "warning")
            elif info.voltage.status in (
                VoltageStatus.NORMAL_ENGINE_OFF,
                VoltageStatus.NORMAL_CHARGING,
            ):
                self.badge_voltage.set_status(f"Voltage: {v_str}", "ok")
            else:
                self.badge_voltage.set_status(f"Voltage: {v_str}", "neutral")

    def _on_exchange_recorded(self, exchange: RawExchange) -> None:
        self.terminal_page.append_exchange(exchange)
        self.logs_page.append_exchange(exchange)

    def _on_busy_changed(self, busy: bool, message: str) -> None:
        self._busy = busy
        self.progress.setVisible(busy)
        self.connection_page.set_connection_state(self._current_state, busy)
        self.ecu_scan_page.set_adapter_connected(
            self._current_state == ConnectionState.CONNECTED, busy
        )
        self.dtc_page.set_adapter_connected(
            self._current_state == ConnectionState.CONNECTED, busy
        )
        self.freeze_frame_page.set_adapter_connected(
            self._current_state == ConnectionState.CONNECTED, busy
        )
        self.readiness_page.set_adapter_connected(
            self._current_state == ConnectionState.CONNECTED, busy
        )
        self.vehicle_info_page.set_adapter_connected(
            self._current_state == ConnectionState.CONNECTED, busy
        )
        self.monitoring_page.set_adapter_connected(
            self._current_state == ConnectionState.CONNECTED, busy
        )
        self.system_tests_page.set_adapter_connected(
            self._current_state == ConnectionState.CONNECTED, busy
        )
        self.terminal_page.set_connected(self._current_state == ConnectionState.CONNECTED, busy)
        if message:
            self.statusBar().showMessage(message)

    def _on_error(self, message: str) -> None:
        self.connection_page.show_banner(message, error=True)
        self.statusBar().showMessage(f"Error: {message}")
        QMessageBox.warning(self, "Adapter Communication Error", message)

    def _on_settings_saved(self, config: AppConfig) -> None:
        self._config = config
        self._session.comm_log.set_max_entries(config.ui.max_log_entries)
        self.apply_theme(config.ui.theme)
        self._try_save_config()

    def _try_save_config(self) -> None:
        try:
            save_config(self._config)
        except ConfigurationError as exc:
            self.statusBar().showMessage(f"Warning: could not persist settings: {exc}")

    def _on_ecu_target_changed(self) -> None:
        target = self.ecu_target_combo.currentData()
        if isinstance(target, ECUTarget):
            self._sig_set_ecu_target.emit(target)

    def _on_ecu_target_applied(self, target: object, warnings: list[str]) -> None:
        if isinstance(target, ECUTarget):
            if warnings:
                self.statusBar().showMessage(
                    f"Target ECU {target.label} warning: {'; '.join(warnings)}"
                )
            else:
                self.statusBar().showMessage(f"Target ECU set to: {target.label}")

    def _on_autoscan_completed(self, result: object) -> None:
        if not isinstance(result, FullAutoscanResult):
            return
        if result.battery_report is not None:
            self.system_tests_page.set_battery_report(result.battery_report)
        if result.discovery is not None:
            self._on_ecu_scan_completed(result.discovery, result.supported_pids)
        if result.vehicle_info is not None:
            self._on_vehicle_info_read(result.vehicle_info)
        if result.readiness_reports:
            self._on_readiness_read(result.readiness_reports)
        self._on_dtcs_read(result.dtcs)
        if result.freeze_frame is not None:
            self._on_freeze_frame_read(result.freeze_frame)
        if result.warnings:
            self.dtc_page.set_warnings(result.warnings)
        self.reports_page.refresh_preview()
        self.navigate_to("reports")
        self.statusBar().showMessage(
            f"Full Autoscan complete — {len(result.dtcs)} DTC(s) found. Report ready."
        )

    def _on_dtcs_read(self, records: list[DTCRecord]) -> None:
        self._last_dtcs = list(records)
        self.dtc_page.set_dtcs(records)

    def _on_freeze_frame_read(self, snapshot: FreezeFrameSnapshot) -> None:
        self._last_freeze_frame = snapshot
        self.freeze_frame_page.set_snapshot(snapshot)

    def _on_readiness_read(self, reports: list[ReadinessReport]) -> None:
        self._last_readiness = list(reports)
        self.readiness_page.set_reports(reports)

    def _on_vehicle_info_read(self, report: VehicleInfoReport) -> None:
        self._last_vehicle_info = report
        self.vehicle_info_page.set_report(report)

    def _build_report_data(self) -> DiagnosticReportData:
        return DiagnosticReportData(
            adapter_info=self._session.adapter_info,
            vehicle_info=self._last_vehicle_info,
            dtcs=list(self._last_dtcs),
            freeze_frame=self._last_freeze_frame,
            readiness_reports=list(self._last_readiness),
            live_stats=self._live_service.stats_snapshot(),
        )

    def _on_import_dtc_csv(self, filename: str) -> None:
        from pathlib import Path

        path = Path(filename)
        try:
            count = self._dtc_repo.import_csv(
                path,
                source=path.name,
                license_name="User-supplied",
            )
            self.dtc_page.refresh_dictionary()
            QMessageBox.information(
                self,
                "DTC Database Updated",
                f"Imported {count} DTC definition(s) from {path.name}.",
            )
        except OSError as exc:
            QMessageBox.critical(self, "Import Failed", f"Could not import CSV:\n{exc}")

    def closeEvent(self, event: QCloseEvent) -> None:
        self._try_save_config()
        if self._worker_thread.isRunning():
            # Route disconnect onto the worker thread so close is thread-safe
            # even if the user closes the window during connect/init/scan.
            QMetaObject.invokeMethod(
                self._worker,
                "disconnect_adapter",
                Qt.ConnectionType.BlockingQueuedConnection,
            )
            self._worker_thread.quit()
            self._worker_thread.wait(3000)
        self._db.close()
        super().closeEvent(event)

