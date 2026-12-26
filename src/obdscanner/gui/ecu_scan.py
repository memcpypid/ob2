"""ECU Scan page (Phase 2): protocol discovery, ECU validation, and Mode 01 PID list."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from obdscanner.gui.widgets.status_widgets import InfoCard, PageHeader
from obdscanner.obd2.pid_catalog import get_pid_metadata
from obdscanner.obd2.services.mode01 import SupportedPIDsResult
from obdscanner.protocols.base import ECUConnectionState
from obdscanner.protocols.protocol_manager import ProtocolDiscoveryResult

_PROTOCOL_CHOICES: tuple[tuple[str, str], ...] = (
    ("0", "0 — Automatic (ATSP0, recommended)"),
    ("6", "6 — ISO 15765-4 CAN (11-bit, 500 kbaud)"),
    ("7", "7 — ISO 15765-4 CAN (29-bit, 500 kbaud)"),
    ("8", "8 — ISO 15765-4 CAN (11-bit, 250 kbaud)"),
    ("9", "9 — ISO 15765-4 CAN (29-bit, 250 kbaud)"),
    ("5", "5 — ISO 14230-4 KWP (fast init, 10.4 kbaud)"),
    ("4", "4 — ISO 14230-4 KWP (5 baud init, 10.4 kbaud)"),
    ("3", "3 — ISO 9141-2 (5 baud init, 10.4 kbaud)"),
    ("2", "2 — SAE J1850 VPW (10.4 kbaud)"),
    ("1", "1 — SAE J1850 PWM (41.6 kbaud)"),
)


class EcuScanPage(QWidget):
    """Discover OBD-II protocol, validate ECU link, and enumerate supported Mode 01 PIDs."""

    scan_requested = Signal(str)  # preferred protocol code ('0'..'9')

    def __init__(self, theme: str = "dark", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._adapter_connected = False
        self._last_discovery: ProtocolDiscoveryResult | None = None
        self._last_pids: SupportedPIDsResult | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            PageHeader(
                "ECU Scan",
                "Phase 2 — Validate OBD-II protocol against a live ECU and discover "
                "supported Mode 01 PIDs (read-only).",
            )
        )

        controls = QGroupBox("Protocol Discovery & ECU Probe")
        ctrl_layout = QHBoxLayout(controls)
        ctrl_layout.addWidget(QLabel("Protocol:"))

        self.protocol_combo = QComboBox()
        self.protocol_combo.setMinimumWidth(310)
        for code, label in _PROTOCOL_CHOICES:
            self.protocol_combo.addItem(label, code)
        ctrl_layout.addWidget(self.protocol_combo)

        self.btn_scan = QPushButton("Scan ECU & Discover PIDs")
        self.btn_scan.setObjectName("PrimaryButton")
        self.btn_scan.setEnabled(False)
        self.btn_scan.clicked.connect(
            lambda: self.scan_requested.emit(str(self.protocol_combo.currentData()))
        )
        ctrl_layout.addWidget(self.btn_scan)
        ctrl_layout.addStretch(1)
        root.addWidget(controls)

        self.banner = QLabel("")
        self.banner.setObjectName("WarningBanner")
        self.banner.setWordWrap(True)
        self.banner.setVisible(False)
        root.addWidget(self.banner)

        # Summary KPI cards
        cards = QGridLayout()
        cards.setSpacing(10)
        self.card_ecu_state = InfoCard("ECU State", "Unknown", "Run scan to probe 0100")
        self.card_protocol = InfoCard("Validated Protocol", "—", "ATDPN: —")
        self.card_ecu_count = InfoCard("Responding ECUs", "0", "—")
        self.card_pid_count = InfoCard("Supported PIDs", "0", "Mode 01 discovery")
        cards.addWidget(self.card_ecu_state, 0, 0)
        cards.addWidget(self.card_protocol, 0, 1)
        cards.addWidget(self.card_ecu_count, 0, 2)
        cards.addWidget(self.card_pid_count, 0, 3)
        root.addLayout(cards)

        # Split tables: ECUs + Supported Mode 01 PIDs
        tables_row = QHBoxLayout()
        tables_row.setSpacing(12)

        ecu_group = QGroupBox("Detected ECUs")
        ecu_layout = QVBoxLayout(ecu_group)
        self.ecu_table = QTableWidget(0, 3)
        self.ecu_table.setHorizontalHeaderLabels(["ECU Address", "PIDs", "Status"])
        self.ecu_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.ecu_table.setAlternatingRowColors(True)
        self.ecu_table.verticalHeader().setVisible(False)
        ecu_hdr = self.ecu_table.horizontalHeader()
        ecu_hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        ecu_hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        ecu_hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        ecu_layout.addWidget(self.ecu_table)
        tables_row.addWidget(ecu_group, 2)

        pid_group = QGroupBox("Supported Mode 01 PIDs")
        pid_layout = QVBoxLayout(pid_group)
        self.pid_table = QTableWidget(0, 4)
        self.pid_table.setHorizontalHeaderLabels(["PID", "Name (SAE J1979)", "Unit", "ECUs"])
        self.pid_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.pid_table.setAlternatingRowColors(True)
        self.pid_table.verticalHeader().setVisible(False)
        pid_hdr = self.pid_table.horizontalHeader()
        pid_hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        pid_hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        pid_hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        pid_hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        pid_layout.addWidget(self.pid_table)
        tables_row.addWidget(pid_group, 5)

        root.addLayout(tables_row, 1)

    def set_theme(self, theme: str) -> None:
        self._theme = "light" if theme == "light" else "dark"
        if self._last_discovery is not None:
            self.update_scan_result(self._last_discovery, self._last_pids)

    def _status_color(self, ok: bool) -> QColor:
        if self._theme == "light":
            return QColor("#1a7f37") if ok else QColor("#9a6700")
        return QColor("#56d364") if ok else QColor("#e3b341")

    def set_adapter_connected(self, connected: bool, busy: bool = False) -> None:
        self._adapter_connected = connected
        self.btn_scan.setEnabled(connected and not busy)
        self.protocol_combo.setEnabled(connected and not busy)
        if not connected:
            self.clear_results()

    def clear_results(self) -> None:
        self._last_discovery = None
        self._last_pids = None
        self.card_ecu_state.set_content("Unknown", "Connect adapter and run scan")
        self.card_protocol.set_content("—", "ATDPN: —")
        self.card_ecu_count.set_content("0", "—")
        self.card_pid_count.set_content("0", "Mode 01 discovery")
        self.ecu_table.setRowCount(0)
        self.pid_table.setRowCount(0)
        self.banner.setVisible(False)

    def update_scan_result(
        self,
        discovery: ProtocolDiscoveryResult,
        pids: SupportedPIDsResult | None,
    ) -> None:
        self._last_discovery = discovery
        self._last_pids = pids

        state_label = discovery.ecu_state.value.replace("_", " ").title()
        verified_note = "Verified via 0100" if discovery.verified_by_ecu else "Not verified by ECU"
        self.card_ecu_state.set_content(state_label, verified_note)
        self.card_protocol.set_content(
            discovery.protocol.name,
            f"ATDPN: {discovery.raw_dpn or discovery.protocol.code}",
        )

        warnings = list(discovery.warnings)
        if pids is not None:
            warnings.extend(pids.warnings)
        if warnings:
            self.banner.setText("• " + "\n• ".join(warnings))
            self.banner.setVisible(True)
        else:
            self.banner.setVisible(False)

        if not discovery.verified_by_ecu or pids is None:
            self.card_ecu_count.set_content("0", "No positive 41 00 reply")
            self.card_pid_count.set_content("0", "Mode 01 discovery")
            self.ecu_table.setRowCount(0)
            self.pid_table.setRowCount(0)
            return

        ecus = sorted(pids.pids_by_ecu.keys())
        self.card_ecu_count.set_content(str(len(ecus)), ", ".join(ecus) or "—")
        self.card_pid_count.set_content(
            str(len(pids.all_pids)),
            f"Queried ranges: {', '.join(f'{r:02X}' for r in pids.queried_ranges)}",
        )

        self.ecu_table.setRowCount(len(ecus))
        for row, ecu in enumerate(ecus):
            self.ecu_table.setItem(row, 0, QTableWidgetItem(ecu))
            self.ecu_table.setItem(row, 1, QTableWidgetItem(str(len(pids.pids_by_ecu[ecu]))))
            status_item = QTableWidgetItem(
                "Connected" if discovery.ecu_state == ECUConnectionState.CONNECTED else state_label
            )
            status_item.setForeground(self._status_color(True))
            self.ecu_table.setItem(row, 2, status_item)

        self.pid_table.setRowCount(len(pids.all_pids))
        for row, pid in enumerate(pids.all_pids):
            meta = get_pid_metadata(pid)
            owners = [ecu for ecu in ecus if pid in pids.pids_by_ecu[ecu]]
            self.pid_table.setItem(row, 0, QTableWidgetItem(f"0x{pid:02X}"))
            self.pid_table.setItem(row, 1, QTableWidgetItem(meta.name))
            self.pid_table.setItem(row, 2, QTableWidgetItem(meta.unit or "—"))
            self.pid_table.setItem(row, 3, QTableWidgetItem(", ".join(owners)))

