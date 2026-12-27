"""Dashboard page summarizing Phase 1 adapter status and quick actions."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from obdscanner.adapter.base import AdapterInfo, ConnectionState, VoltageStatus
from obdscanner.gui.widgets.status_widgets import InfoCard, PageHeader


class DashboardPage(QWidget):
    """Overview of adapter health, voltage classification, protocol, and roadmap."""

    navigate_requested = Signal(str)
    autoscan_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        header = PageHeader(
            "Dashboard",
            "Universal OBD2 Scanner — ELM327 Diagnostics (Read-Only Default)",
        )
        root.addWidget(header)

        # KPI cards row
        cards_grid = QGridLayout()
        cards_grid.setSpacing(12)
        self.card_connection = InfoCard("Adapter State", "Disconnected", "No active serial link")
        self.card_firmware = InfoCard("Firmware ID", "—", "Run initialization via ATI")
        self.card_protocol = InfoCard("Protocol (ATDP)", "—", "ATDPN: —")
        self.card_voltage = InfoCard("Voltage (ATRV)", "—", "Not measured yet")

        cards_grid.addWidget(self.card_connection, 0, 0)
        cards_grid.addWidget(self.card_firmware, 0, 1)
        cards_grid.addWidget(self.card_protocol, 0, 2)
        cards_grid.addWidget(self.card_voltage, 0, 3)
        root.addLayout(cards_grid)

        # Warning banner (shown when 0.0V or clone/init warnings exist)
        self.warning_banner = QLabel("")
        self.warning_banner.setObjectName("WarningBanner")
        self.warning_banner.setWordWrap(True)
        self.warning_banner.setVisible(False)
        root.addWidget(self.warning_banner)

        # Quick actions
        actions_group = QGroupBox("Quick Actions")
        actions_layout = QHBoxLayout(actions_group)
        btn_connect = QPushButton("Connect Adapter")
        btn_connect.setObjectName("PrimaryButton")
        btn_connect.clicked.connect(lambda: self.navigate_requested.emit("connection"))

        self.btn_autoscan = QPushButton("Full Autoscan")
        self.btn_autoscan.setObjectName("PrimaryButton")
        self.btn_autoscan.setEnabled(False)
        self.btn_autoscan.setToolTip(
            "One-click read-only sweep: Battery, 0100, Mode 09 VIN, Readiness, DTCs, Freeze Frame."
        )
        self.btn_autoscan.clicked.connect(self.autoscan_requested.emit)

        btn_scan = QPushButton("ECU Scan")
        btn_scan.clicked.connect(lambda: self.navigate_requested.emit("ecu_scan"))

        btn_live = QPushButton("Live Data")
        btn_live.clicked.connect(lambda: self.navigate_requested.emit("live_data"))

        btn_dtc = QPushButton("Trouble Codes")
        btn_dtc.clicked.connect(lambda: self.navigate_requested.emit("dtc"))

        btn_terminal = QPushButton("Open AT Terminal")
        btn_terminal.clicked.connect(lambda: self.navigate_requested.emit("terminal"))

        btn_logs = QPushButton("View Comm Logs")
        btn_logs.clicked.connect(lambda: self.navigate_requested.emit("logs"))

        btn_settings = QPushButton("Settings")
        btn_settings.clicked.connect(lambda: self.navigate_requested.emit("settings"))

        actions_layout.addWidget(btn_connect)
        actions_layout.addWidget(self.btn_autoscan)
        actions_layout.addWidget(btn_scan)
        actions_layout.addWidget(btn_live)
        actions_layout.addWidget(btn_dtc)
        actions_layout.addWidget(btn_terminal)
        actions_layout.addWidget(btn_logs)
        actions_layout.addWidget(btn_settings)
        actions_layout.addStretch(1)
        root.addWidget(actions_group)

        # Development phase transparency card
        roadmap_group = QGroupBox("Implementation Status")
        roadmap_layout = QVBoxLayout(roadmap_group)
        roadmap_label = QLabel(
            "<b>Phase 1 — ELM327 Communication Foundation (Implemented):</b> Serial enumeration, "
            "auto-detection, configurable initialization (ATZ/ATE0/ATL0/ATS0/ATH/ATAT/ATDP/ATRV), "
            "capability probing, raw TX/RX logging, and AT Command Terminal.<br><br>"
            "<b>Phase 2 — OBD-II Protocol Engine (Implemented):</b> Protocol selection & ECU "
            "validation (0100 probe), CAN 11/29-bit & ISO-TP multi-frame reassembly, ISO 9141-2, "
            "ISO 14230 KWP2000, J1850 PWM/VPW parsers, NRC 7F decoding, and Mode 01 supported PID "
            "discovery.<br><br>"
            "<b>Phase 3 — Live Data Engine (Implemented):</b> SAE J1979 PID decoder, "
            "adaptive non-blocking polling scheduler, radial gauges, PyQtGraph line charts, "
            "min/max/current table, pause/resume, and CSV export.<br><br>"
            "<b>Phase 4 — DTC Diagnostics &amp; Readiness (Implemented):</b> "
            "Modes 02 (Freeze Frame), 03 (Stored DTC), 07 (Pending DTC), "
            "0A (Permanent DTC), Readiness Monitors (0101/0141), "
            "confirmed-only Mode 04 Clear DTC, and SQLite database with migrations &amp; honest "
            "'Unknown DTC' fallback.<br><br>"
            "<b>Phase 5 — Advanced Diagnostics (Implemented):</b> Modes 05 (O2 legacy), "
            "06 (On-board Monitoring Tests), 09 (VIN with ISO 3779 check, CalID, CVN, ECU Name), "
            "and documented safety guard disabling Mode 08.<br><br>"
            "<b>Phase 6 — Manufacturer Extensions (Framework Ready):</b> Opt-in read-only "
            "plugin interface &amp; registry under <code>manufacturers/</code> (starts empty; "
            "no unverified OEM claims).<br><br>"
            "<b>Phase 7 — History, Reports &amp; Packaging (Implemented):</b> SQLite Diagnostic "
            "History viewer, JSON/Markdown/HTML diagnostic reports, and PyInstaller spec.<br><br>"
            "<i>Note: Vehicle compatibility depends on protocol, ECU, model year, ELM327 hardware, "
            "and firmware version. ECU flashing, coding, actuation, and automatic DTC clearing are "
            "intentionally excluded for safety.</i>"
        )
        roadmap_label.setWordWrap(True)
        roadmap_layout.addWidget(roadmap_label)
        root.addWidget(roadmap_group)

        root.addStretch(1)

    def update_state(self, state: ConnectionState, detail: str = "") -> None:
        self.card_connection.set_content(state.value.replace("_", " ").title(), detail)
        if hasattr(self, "btn_autoscan"):
            self.btn_autoscan.setEnabled(state == ConnectionState.CONNECTED)
        if state == ConnectionState.DISCONNECTED:
            self.card_firmware.set_content("—", "Not connected")
            self.card_protocol.set_content("—", "ATDPN: —")
            self.card_voltage.set_content("—", "Not measured")
            self.warning_banner.setVisible(False)

    def update_adapter_info(self, info: AdapterInfo | None) -> None:
        if info is None:
            self.update_state(ConnectionState.DISCONNECTED, "No active serial link")
            return

        clone_note = "Clone/non-genuine indicator" if info.is_likely_clone else "Standard ID"
        if info.device_description:
            clone_note = f"{info.device_description} • {clone_note}"
        self.card_firmware.set_content(info.firmware_version, clone_note)

        if info.protocol is not None:
            auto_txt = "Auto" if info.protocol.is_auto else "Fixed"
            self.card_protocol.set_content(
                info.protocol.name,
                f"ATDPN: {info.protocol.raw_dpn or info.protocol.code} ({auto_txt})",
            )
        else:
            self.card_protocol.set_content("Unknown", "ATDP not queried")

        if info.voltage is not None:
            v_text = (
                f"{info.voltage.volts:.1f} V"
                if info.voltage.volts is not None
                else (info.voltage.raw_text or "—")
            )
            status_label = info.voltage.status.value.replace("_", " ").title()
            if info.voltage.status == VoltageStatus.NEEDS_VERIFICATION:
                status_label = "⚠ Verification Required"
            self.card_voltage.set_content(v_text, status_label)
        else:
            self.card_voltage.set_content("—", "ATRV not queried")

        if info.warnings:
            self.warning_banner.setText("Warnings:\n• " + "\n• ".join(info.warnings))
            self.warning_banner.setVisible(True)
        else:
            self.warning_banner.setVisible(False)

