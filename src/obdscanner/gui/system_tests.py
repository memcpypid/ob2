"""System Tests page: Battery/Charging, Fuel Trim & Sensor Checks, ECU Module Scan & Safety."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from obdscanner.gui.widgets.status_widgets import InfoCard, PageHeader
from obdscanner.manufacturers.uds_profiles import get_profile_modules
from obdscanner.protocols.ecu_targeting import (
    NON_EMISSIONS_ECU_NOTICE,
    ECUTarget,
    build_custom_ecu_target,
)
from obdscanner.protocols.module_scanner import ModuleScanReport
from obdscanner.protocols.uds import UDSDIDResult, UDSDTCReport
from obdscanner.services.system_test_service import (
    BatteryTestReport,
    PowertrainCheckReport,
    TestResultStatus,
)
from obdscanner.utils.exceptions import ValidationError


class SystemTestsPage(QWidget):
    """Safe, read-only diagnostic health tests & CAN module topology scanner."""

    battery_test_requested = Signal()
    powertrain_check_requested = Signal()
    module_scan_requested = Signal(str, str, bool)  # custom_tx, custom_rx, use_uds_3e00
    uds_dtcs_requested = Signal(object, int)  # ECUTarget, status_mask
    uds_did_requested = Signal(object, str)  # ECUTarget, did_hex

    def __init__(self, theme: str = "dark", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = "light" if theme == "light" else "dark"
        self._last_pt_report: PowertrainCheckReport | None = None
        self._last_mod_report: ModuleScanReport | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            PageHeader(
                "System Tests & Module Scan",
                "Read-only health tests (Battery/Charging, Fuel Trim & Sensors) and "
                "CAN ECU module topology probing.",
            )
        )

        self.tabs = QTabWidget()

        # --- Tab 1: Battery & Charging Test ---
        batt_tab = QWidget()
        bl = QVBoxLayout(batt_tab)
        bl.setSpacing(12)
        b_bar = QHBoxLayout()
        self.btn_batt_test = QPushButton("Run Battery & Charging Test (ATRV + 0142)")
        self.btn_batt_test.setObjectName("PrimaryButton")
        self.btn_batt_test.setEnabled(False)
        self.btn_batt_test.clicked.connect(self.battery_test_requested.emit)
        b_bar.addWidget(self.btn_batt_test)
        b_bar.addStretch(1)
        bl.addLayout(b_bar)

        b_cards = QGridLayout()
        b_cards.setSpacing(10)
        self.card_batt_status = InfoCard("Test Status", "—", "Run test to measure")
        self.card_batt_avg = InfoCard("Adapter Avg (ATRV)", "—", "5-sample average")
        self.card_batt_range = InfoCard("Min / Max (ATRV)", "—", "Stability window")
        self.card_batt_ecu = InfoCard("ECU Supply (0142)", "—", "Reported by ECM")
        b_cards.addWidget(self.card_batt_status, 0, 0)
        b_cards.addWidget(self.card_batt_avg, 0, 1)
        b_cards.addWidget(self.card_batt_range, 0, 2)
        b_cards.addWidget(self.card_batt_ecu, 0, 3)
        bl.addLayout(b_cards)

        self.batt_summary = QLabel(
            "Reference ranges:\n"
            "• Resting / Key-ON Engine-OFF: 12.2 – 12.9 V\n"
            "• Engine Running (Alternator Charging): 13.5 – 14.8 V\n"
            "• Below 11.5 V: Weak / discharged battery — charge before diagnostics\n"
            "• Above 15.0 V: Possible voltage regulator overcharge\n"
            "• 0.0 V: Verification required (unplugged or unsupported ATRV hardware)"
        )
        self.batt_summary.setObjectName("Card")
        self.batt_summary.setStyleSheet("padding: 12px;")
        self.batt_summary.setWordWrap(True)
        bl.addWidget(self.batt_summary)
        bl.addStretch(1)
        self.tabs.addTab(batt_tab, "Battery & Charging")

        # --- Tab 2: Fuel Trim & Sensor Plausibility ---
        pt_tab = QWidget()
        pl = QVBoxLayout(pt_tab)
        p_bar = QHBoxLayout()
        self.btn_pt_test = QPushButton("Run Fuel Trim & Sensor Health Check")
        self.btn_pt_test.setObjectName("PrimaryButton")
        self.btn_pt_test.setEnabled(False)
        self.btn_pt_test.clicked.connect(self.powertrain_check_requested.emit)
        p_bar.addWidget(self.btn_pt_test)
        p_bar.addStretch(1)
        pl.addLayout(p_bar)

        self.pt_banner = QLabel("")
        self.pt_banner.setObjectName("WarningBanner")
        self.pt_banner.setWordWrap(True)
        self.pt_banner.setVisible(False)
        pl.addWidget(self.pt_banner)

        self.pt_table = QTableWidget(0, 5)
        self.pt_table.setHorizontalHeaderLabels(
            ["Check", "Measured", "Reference", "Status", "Diagnostic Guidance"]
        )
        self.pt_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.pt_table.setAlternatingRowColors(True)
        self.pt_table.verticalHeader().setVisible(False)
        ph = self.pt_table.horizontalHeader()
        ph.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        ph.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        ph.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        ph.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        ph.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        pl.addWidget(self.pt_table, 1)
        self.tabs.addTab(pt_tab, "Fuel Trim & Sensors")

        # --- Tab 3: ECU Module Topology Scan ---
        mod_tab = QWidget()
        ml = QVBoxLayout(mod_tab)
        m_notice = QLabel(NON_EMISSIONS_ECU_NOTICE)
        m_notice.setObjectName("WarningBanner")
        m_notice.setWordWrap(True)
        ml.addWidget(m_notice)

        m_bar = QHBoxLayout()
        m_bar.addWidget(QLabel("Optional Custom TX ID:"))
        self.custom_tx_input = QLineEdit()
        self.custom_tx_input.setPlaceholderText("e.g. 760")
        self.custom_tx_input.setMaximumWidth(100)
        m_bar.addWidget(self.custom_tx_input)

        m_bar.addWidget(QLabel("RX ID:"))
        self.custom_rx_input = QLineEdit()
        self.custom_rx_input.setPlaceholderText("e.g. 768")
        self.custom_rx_input.setMaximumWidth(100)
        m_bar.addWidget(self.custom_rx_input)

        self.chk_uds = QCheckBox("Use UDS TesterPresent (3E00)")
        m_bar.addWidget(self.chk_uds)

        self.btn_mod_scan = QPushButton("Scan CAN Modules (7E0–7E7)")
        self.btn_mod_scan.setObjectName("PrimaryButton")
        self.btn_mod_scan.setEnabled(False)
        self.btn_mod_scan.clicked.connect(
            lambda: self.module_scan_requested.emit(
                self.custom_tx_input.text().strip(),
                self.custom_rx_input.text().strip(),
                self.chk_uds.isChecked(),
            )
        )
        m_bar.addWidget(self.btn_mod_scan)
        m_bar.addStretch(1)
        ml.addLayout(m_bar)

        self.mod_banner = QLabel("")
        self.mod_banner.setObjectName("WarningBanner")
        self.mod_banner.setWordWrap(True)
        self.mod_banner.setVisible(False)
        ml.addWidget(self.mod_banner)

        self.mod_table = QTableWidget(0, 6)
        self.mod_table.setHorizontalHeaderLabels(
            ["TX → RX", "Module", "Probe", "Result", "Raw Payload", "Time"]
        )
        self.mod_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.mod_table.setAlternatingRowColors(True)
        self.mod_table.verticalHeader().setVisible(False)
        mh = self.mod_table.horizontalHeader()
        mh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        mh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        mh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        mh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        mh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        mh.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        ml.addWidget(self.mod_table, 1)
        self.tabs.addTab(mod_tab, "ECU Module Scan")

        # --- Tab 4: UDS Enhanced Read-Only (ABS / BCM / EPS / SRS / IC) ---
        uds_tab = QWidget()
        ul = QVBoxLayout(uds_tab)

        u_note = QLabel(
            "Community-documented UDS (ISO 14229) read-only diagnostics (19 02 ReadDTCInformation "
            "& 22 ReadDataByIdentifier). Profiles are marked unverified until tested on your car. "
            "Some Ford/Mazda body modules sit on MS-CAN (125 kbaud) requiring a dual-CAN adapter."
        )
        u_note.setObjectName("WarningBanner")
        u_note.setWordWrap(True)
        ul.addWidget(u_note)

        u_row1 = QHBoxLayout()
        u_row1.addWidget(QLabel("Brand Profile:"))
        self.uds_profile_combo = QComboBox()
        self.uds_profile_combo.addItem("Mazda / Ford (HS-CAN)", "mazda")
        self.uds_profile_combo.addItem("Toyota / Lexus", "toyota")
        self.uds_profile_combo.currentIndexChanged.connect(self._populate_uds_modules)
        u_row1.addWidget(self.uds_profile_combo)

        u_row1.addWidget(QLabel("Module:"))
        self.uds_module_combo = QComboBox()
        self.uds_module_combo.setMinimumWidth(260)
        u_row1.addWidget(self.uds_module_combo)

        u_row1.addWidget(QLabel("Custom TX/RX:"))
        self.uds_custom_tx = QLineEdit()
        self.uds_custom_tx.setPlaceholderText("TX e.g. 760")
        self.uds_custom_tx.setMaximumWidth(90)
        self.uds_custom_rx = QLineEdit()
        self.uds_custom_rx.setPlaceholderText("RX e.g. 768")
        self.uds_custom_rx.setMaximumWidth(90)
        u_row1.addWidget(self.uds_custom_tx)
        u_row1.addWidget(self.uds_custom_rx)
        u_row1.addStretch(1)
        ul.addLayout(u_row1)

        u_row2 = QHBoxLayout()
        u_row2.addWidget(QLabel("DTC Mask:"))
        self.uds_mask_combo = QComboBox()
        self.uds_mask_combo.addItem("0xFF — All DTCs", 0xFF)
        self.uds_mask_combo.addItem("0x08 — Confirmed", 0x08)
        self.uds_mask_combo.addItem("0x04 — Pending", 0x04)
        self.uds_mask_combo.addItem("0x01 — Active (TestFailed)", 0x01)
        u_row2.addWidget(self.uds_mask_combo)

        self.btn_uds_dtcs = QPushButton("Read UDS DTCs (19 02)")
        self.btn_uds_dtcs.setObjectName("PrimaryButton")
        self.btn_uds_dtcs.setEnabled(False)
        self.btn_uds_dtcs.clicked.connect(self._on_uds_dtcs_clicked)
        u_row2.addWidget(self.btn_uds_dtcs)

        u_row2.addSpacing(14)
        u_row2.addWidget(QLabel("DID:"))
        self.uds_did_input = QLineEdit("F190")
        self.uds_did_input.setPlaceholderText("e.g. F190")
        self.uds_did_input.setMaximumWidth(80)
        u_row2.addWidget(self.uds_did_input)

        self.btn_uds_did = QPushButton("Read DID (22)")
        self.btn_uds_did.setEnabled(False)
        self.btn_uds_did.clicked.connect(self._on_uds_did_clicked)
        u_row2.addWidget(self.btn_uds_did)
        u_row2.addStretch(1)
        ul.addLayout(u_row2)

        self.uds_banner = QLabel("")
        self.uds_banner.setObjectName("WarningBanner")
        self.uds_banner.setWordWrap(True)
        self.uds_banner.setVisible(False)
        ul.addWidget(self.uds_banner)

        self.uds_table = QTableWidget(0, 6)
        self.uds_table.setHorizontalHeaderLabels(
            ["Code-FTB", "Status Flags", "Description", "ECU", "Raw", "Source"]
        )
        self.uds_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.uds_table.setAlternatingRowColors(True)
        self.uds_table.verticalHeader().setVisible(False)
        uh = self.uds_table.horizontalHeader()
        uh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        uh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        uh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        uh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        uh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        uh.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        ul.addWidget(self.uds_table, 1)

        self.uds_did_result = QLabel("DID result: —")
        self.uds_did_result.setObjectName("CardDetail")
        self.uds_did_result.setWordWrap(True)
        ul.addWidget(self.uds_did_result)

        self._populate_uds_modules()
        self.tabs.addTab(uds_tab, "UDS (ABS/BCM/EPS)")

        # --- Tab 5: Active Actuation Policy (Transparent Safety Lock) ---
        safe_tab = QWidget()
        sl = QVBoxLayout(safe_tab)
        box = QGroupBox("Why Bidirectional Actuation (Mode 08 / UDS 0x2F) Is Locked")
        bl_safe = QVBoxLayout(box)
        safe_lbl = QLabel(
            "Commercial scanners (e.g., Ancel, Thinkdiag, Launch, Autel) implement bidirectional "
            "component tests (cooling fan override, injector cut-off, EVAP purge test, ABS bleed, "
            "steering angle reset) using licensed, OEM-specific UDS/KWP service databases and "
            "safety interlocks.\n\n"
            "For safety and accuracy, this application enforces read-only operations by default:\n"
            "• OBD-II Mode 08 (Control of On-board System) is disabled.\n"
            "• UDS 0x2F (IOControl) / 0x31 (RoutineControl) / ECU Coding & Flashing are excluded.\n"
            "• Mode 04 (Clear DTC) requires explicit user confirmation.\n"
            "• BCM, ABS, EPS, SRS, and IPC modules cannot be assumed reachable via generic OBD-II."
        )
        safe_lbl.setWordWrap(True)
        bl_safe.addWidget(safe_lbl)
        sl.addWidget(box)
        sl.addStretch(1)
        self.tabs.addTab(safe_tab, "Actuation Safety Policy")

        root.addWidget(self.tabs, 1)

    def set_theme(self, theme: str) -> None:
        self._theme = "light" if theme == "light" else "dark"
        if self._last_pt_report is not None:
            self.set_powertrain_report(self._last_pt_report)
        if self._last_mod_report is not None:
            self.set_module_scan_report(self._last_mod_report)

    def set_adapter_connected(self, connected: bool, busy: bool = False) -> None:
        self.btn_batt_test.setEnabled(connected and not busy)
        self.btn_pt_test.setEnabled(connected and not busy)
        self.btn_mod_scan.setEnabled(connected and not busy)
        self.btn_uds_dtcs.setEnabled(connected and not busy)
        self.btn_uds_did.setEnabled(connected and not busy)

    def _populate_uds_modules(self) -> None:
        key = str(self.uds_profile_combo.currentData())
        self.uds_module_combo.clear()
        for target in get_profile_modules(key):
            self.uds_module_combo.addItem(target.label, target)

    def _selected_uds_target(self) -> ECUTarget | None:
        custom_tx = self.uds_custom_tx.text().strip()
        if custom_tx:
            try:
                return build_custom_ecu_target(custom_tx, self.uds_custom_rx.text().strip())
            except ValidationError as exc:
                QMessageBox.warning(self, "Invalid CAN Header", str(exc))
                return None
        data = self.uds_module_combo.currentData()
        return data if isinstance(data, ECUTarget) else None

    def _on_uds_dtcs_clicked(self) -> None:
        target = self._selected_uds_target()
        if target is not None:
            mask = int(self.uds_mask_combo.currentData())
            self.uds_dtcs_requested.emit(target, mask)

    def _on_uds_did_clicked(self) -> None:
        target = self._selected_uds_target()
        if target is not None:
            did = self.uds_did_input.text().strip()
            self.uds_did_requested.emit(target, did)

    def set_uds_dtc_report(self, report: UDSDTCReport) -> None:
        notes: list[str] = list(report.warnings)
        if report.error_message:
            notes.append(report.error_message)
        if not report.records and not report.error_message:
            notes.append(f"Module {report.target.label} returned 0 UDS DTCs.")
        if notes:
            self.uds_banner.setText("• " + "\n• ".join(notes))
            self.uds_banner.setVisible(True)
        else:
            self.uds_banner.setVisible(False)

        self.uds_table.setRowCount(len(report.records))
        for row, rec in enumerate(report.records):
            self.uds_table.setItem(row, 0, QTableWidgetItem(rec.full_code))
            self.uds_table.setItem(row, 1, QTableWidgetItem(rec.status_summary))
            self.uds_table.setItem(row, 2, QTableWidgetItem(rec.description))
            self.uds_table.setItem(row, 3, QTableWidgetItem(rec.ecu_address))
            self.uds_table.setItem(row, 4, QTableWidgetItem(rec.raw_hex))
            self.uds_table.setItem(row, 5, QTableWidgetItem(rec.source))

    def set_uds_did_result(self, result: UDSDIDResult) -> None:
        if result.success:
            self.uds_did_result.setText(
                f"DID 0x{result.did_hex} ({result.target.label}): "
                f"HEX={result.raw_bytes.hex(' ').upper()} | ASCII='{result.ascii_preview}'"
            )
        else:
            self.uds_did_result.setText(
                f"DID 0x{result.did_hex} failed: {result.error_message}"
            )

    def _status_color(self, status: TestResultStatus) -> QColor:
        if self._theme == "light":
            return {
                TestResultStatus.PASS: QColor("#1a7f37"),
                TestResultStatus.WARNING: QColor("#9a6700"),
                TestResultStatus.FAIL: QColor("#cf222e"),
                TestResultStatus.UNAVAILABLE: QColor("#656d76"),
            }[status]
        return {
            TestResultStatus.PASS: QColor("#56d364"),
            TestResultStatus.WARNING: QColor("#e3b341"),
            TestResultStatus.FAIL: QColor("#ff7b72"),
            TestResultStatus.UNAVAILABLE: QColor("#8b949e"),
        }[status]

    def set_battery_report(self, report: BatteryTestReport) -> None:
        self.card_batt_status.set_content(report.status.value.upper(), report.classification.value)
        self.card_batt_avg.set_content(
            f"{report.avg_volts:.2f} V" if report.avg_volts is not None else "—",
            f"{len(report.samples_volts)} sample(s)",
        )
        if report.min_volts is not None and report.max_volts is not None:
            self.card_batt_range.set_content(
                f"{report.min_volts:.2f} / {report.max_volts:.2f} V",
                f"Spread: {report.max_volts - report.min_volts:.2f} V",
            )
        else:
            self.card_batt_range.set_content("—", "")
        self.card_batt_ecu.set_content(
            f"{report.ecu_voltage:.2f} V" if report.ecu_voltage is not None else "N/A",
            "Mode 01 PID 0x42",
        )
        self.batt_summary.setText(report.summary)

    def set_powertrain_report(self, report: PowertrainCheckReport) -> None:
        self._last_pt_report = report
        if report.warnings:
            self.pt_banner.setText("• " + "\n• ".join(report.warnings))
            self.pt_banner.setVisible(True)
        else:
            self.pt_banner.setVisible(False)

        self.pt_table.setRowCount(len(report.items))
        for row, item in enumerate(report.items):
            self.pt_table.setItem(row, 0, QTableWidgetItem(item.check_name))
            self.pt_table.setItem(row, 1, QTableWidgetItem(item.measured))
            self.pt_table.setItem(row, 2, QTableWidgetItem(item.reference_range))
            st_item = QTableWidgetItem(item.status.value.upper())
            st_item.setForeground(self._status_color(item.status))
            self.pt_table.setItem(row, 3, st_item)
            self.pt_table.setItem(row, 4, QTableWidgetItem(item.explanation))

    def set_module_scan_report(self, report: ModuleScanReport) -> None:
        self._last_mod_report = report
        if report.warnings:
            self.mod_banner.setText("• " + "\n• ".join(report.warnings))
            self.mod_banner.setVisible(True)
        else:
            self.mod_banner.setVisible(False)

        self.mod_table.setRowCount(len(report.results))
        for row, r in enumerate(report.results):
            pair = f"{r.tx_header} → {r.rx_header}" if r.rx_header else r.tx_header
            self.mod_table.setItem(row, 0, QTableWidgetItem(pair))
            self.mod_table.setItem(row, 1, QTableWidgetItem(r.label))
            self.mod_table.setItem(row, 2, QTableWidgetItem(r.probe_method))
            res_item = QTableWidgetItem(r.response_summary)
            res_item.setForeground(
                self._status_color(
                    TestResultStatus.PASS if r.responded else TestResultStatus.UNAVAILABLE
                )
            )
            self.mod_table.setItem(row, 3, res_item)
            self.mod_table.setItem(row, 4, QTableWidgetItem(r.raw_hex or "—"))
            self.mod_table.setItem(row, 5, QTableWidgetItem(f"{r.elapsed_ms:.0f} ms"))

