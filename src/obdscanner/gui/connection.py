"""Connect Adapter page: serial port detection, connection, init results, capabilities."""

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

from obdscanner.adapter.adapter_detector import DetectionResult
from obdscanner.adapter.base import AdapterInfo, ConnectionState, VoltageStatus
from obdscanner.adapter.serial_transport import list_serial_ports
from obdscanner.config import AppConfig
from obdscanner.gui.widgets.status_widgets import InfoCard, PageHeader
from obdscanner.utils.validators import COMMON_BAUDRATES


class ConnectionPage(QWidget):
    """Manage ELM327 serial port selection, auto-detection, and initialization details."""

    connect_clicked = Signal(str, int)
    disconnect_clicked = Signal()
    reinit_clicked = Signal()
    detect_clicked = Signal()

    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._theme = config.ui.theme
        self._last_info: AdapterInfo | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            PageHeader(
                "Connect Adapter",
                "Enumerate serial ports, auto-detect ELM327 adapters, "
                "and inspect initialization results.",
            )
        )

        # Controls group
        controls = QGroupBox("Serial Connection")
        grid = QGridLayout(controls)
        grid.setSpacing(10)

        grid.addWidget(QLabel("Serial Port:"), 0, 0)
        self.port_combo = QComboBox()
        self.port_combo.setEditable(True)
        self.port_combo.setMinimumWidth(280)
        grid.addWidget(self.port_combo, 0, 1)

        self.btn_refresh = QPushButton("Refresh Ports")
        self.btn_refresh.clicked.connect(self.refresh_ports)
        grid.addWidget(self.btn_refresh, 0, 2)

        self.btn_detect = QPushButton("Auto-Detect")
        self.btn_detect.clicked.connect(self.detect_clicked.emit)
        grid.addWidget(self.btn_detect, 0, 3)

        grid.addWidget(QLabel("Baudrate:"), 1, 0)
        self.baud_combo = QComboBox()
        self.baud_combo.setEditable(True)
        for baud in COMMON_BAUDRATES:
            self.baud_combo.addItem(str(baud), baud)
        self.baud_combo.setCurrentText(str(config.serial.baudrate))
        grid.addWidget(self.baud_combo, 1, 1)

        btn_row = QHBoxLayout()
        self.btn_connect = QPushButton("Connect & Initialize")
        self.btn_connect.setObjectName("PrimaryButton")
        self.btn_connect.clicked.connect(self._on_connect_clicked)

        self.btn_reinit = QPushButton("Re-Initialize")
        self.btn_reinit.setEnabled(False)
        self.btn_reinit.clicked.connect(self.reinit_clicked.emit)

        self.btn_disconnect = QPushButton("Disconnect")
        self.btn_disconnect.setObjectName("DangerButton")
        self.btn_disconnect.setEnabled(False)
        self.btn_disconnect.clicked.connect(self.disconnect_clicked.emit)

        btn_row.addWidget(self.btn_connect)
        btn_row.addWidget(self.btn_reinit)
        btn_row.addWidget(self.btn_disconnect)
        btn_row.addStretch(1)
        grid.addLayout(btn_row, 1, 2, 1, 2)

        self.detect_status_label = QLabel("")
        self.detect_status_label.setObjectName("CardDetail")
        grid.addWidget(self.detect_status_label, 2, 0, 1, 4)

        root.addWidget(controls)

        # Warnings / Error banner
        self.banner = QLabel("")
        self.banner.setWordWrap(True)
        self.banner.setVisible(False)
        root.addWidget(self.banner)

        # Summary cards
        summary_grid = QGridLayout()
        summary_grid.setSpacing(10)
        self.card_fw = InfoCard("Firmware (ATI)", "—", "")
        self.card_desc = InfoCard("Device (AT@1)", "—", "")
        self.card_proto = InfoCard("Protocol (ATDP/ATDPN)", "—", "")
        self.card_volt = InfoCard("Voltage (ATRV)", "—", "")
        summary_grid.addWidget(self.card_fw, 0, 0)
        summary_grid.addWidget(self.card_desc, 0, 1)
        summary_grid.addWidget(self.card_proto, 0, 2)
        summary_grid.addWidget(self.card_volt, 0, 3)
        root.addLayout(summary_grid)

        # Split tables: Init sequence steps & Capability matrix
        tables_row = QHBoxLayout()
        tables_row.setSpacing(12)

        init_group = QGroupBox("Initialization Sequence Results")
        init_layout = QVBoxLayout(init_group)
        self.init_table = QTableWidget(0, 5)
        self.init_table.setHorizontalHeaderLabels(["Command", "Step", "Status", "Response", "Time"])
        self.init_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.init_table.setAlternatingRowColors(True)
        self.init_table.verticalHeader().setVisible(False)
        init_hdr = self.init_table.horizontalHeader()
        init_hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        init_hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        init_hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        init_hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        init_hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        init_layout.addWidget(self.init_table)
        tables_row.addWidget(init_group, 3)

        cap_group = QGroupBox("Detected Capabilities")
        cap_layout = QVBoxLayout(cap_group)
        self.cap_table = QTableWidget(0, 2)
        self.cap_table.setHorizontalHeaderLabels(["Capability", "Status"])
        self.cap_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.cap_table.setAlternatingRowColors(True)
        self.cap_table.verticalHeader().setVisible(False)
        cap_hdr = self.cap_table.horizontalHeader()
        cap_hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        cap_hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        cap_layout.addWidget(self.cap_table)
        tables_row.addWidget(cap_group, 2)

        root.addLayout(tables_row, 1)

        self.refresh_ports()

    def refresh_ports(self) -> None:
        """Reload available serial ports, ranking likely ELM327 USB adapters first."""
        current_text = self.selected_port()
        self.port_combo.clear()
        ports = list_serial_ports()
        for info in ports:
            self.port_combo.addItem(info.display_label, info.device)

        preferred = current_text or self._config.serial.last_port
        if preferred:
            for idx in range(self.port_combo.count()):
                if self.port_combo.itemData(idx) == preferred:
                    self.port_combo.setCurrentIndex(idx)
                    break
        elif self.port_combo.count() > 0:
            self.port_combo.setCurrentIndex(0)

        likely_count = sum(1 for p in ports if p.is_likely_elm327)
        self.detect_status_label.setText(
            f"Found {len(ports)} serial port(s) ({likely_count} likely USB/Bluetooth adapter)."
        )

    def selected_port(self) -> str:
        idx = self.port_combo.currentIndex()
        data = self.port_combo.itemData(idx) if idx >= 0 else None
        text = self.port_combo.currentText().strip()
        if data and text == self.port_combo.itemText(idx):
            return str(data)
        return text.split("—", 1)[0].strip()

    def selected_baudrate(self) -> int:
        raw = self.baud_combo.currentText().strip()
        return int(raw)

    def _on_connect_clicked(self) -> None:
        port = self.selected_port()
        if not port:
            self.show_banner("Please select or enter a serial port.", error=True)
            return
        try:
            baud = self.selected_baudrate()
        except ValueError:
            self.show_banner(
                f"Invalid baudrate '{self.baud_combo.currentText()}'. Enter an integer.",
                error=True,
            )
            return
        self.hide_banner()
        self.connect_clicked.emit(port, baud)

    def set_connection_state(self, state: ConnectionState, busy: bool = False) -> None:
        connected = state == ConnectionState.CONNECTED
        self.btn_connect.setEnabled(not connected and not busy)
        self.btn_detect.setEnabled(not connected and not busy)
        self.btn_refresh.setEnabled(not busy)
        self.port_combo.setEnabled(not connected and not busy)
        self.baud_combo.setEnabled(not connected and not busy)
        self.btn_reinit.setEnabled(connected and not busy)
        self.btn_disconnect.setEnabled(connected and not busy)

    def show_detection_progress(self, message: str) -> None:
        self.detect_status_label.setText(message)

    def show_detection_results(self, results: list[DetectionResult]) -> None:
        if not results:
            self.detect_status_label.setText("No ELM327 adapter detected.")
            self.show_banner(
                "Auto-detection did not find a responding ELM327 adapter. "
                "Check USB connection, driver, port permissions, or try a custom baudrate.",
                error=False,
            )
            return

        first = results[0]
        self.hide_banner()
        self.detect_status_label.setText(
            f"Detected {len(results)} adapter(s): {first.firmware_version} "
            f"on {first.port} @ {first.baudrate} baud."
        )
        matched = False
        for idx in range(self.port_combo.count()):
            if self.port_combo.itemData(idx) == first.port:
                self.port_combo.setCurrentIndex(idx)
                matched = True
                break
        if not matched:
            self.port_combo.setCurrentText(first.port)
        self.baud_combo.setCurrentText(str(first.baudrate))

    def show_banner(self, message: str, error: bool = False) -> None:
        self.banner.setObjectName("ErrorBanner" if error else "WarningBanner")
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)
        self.banner.setText(message)
        self.banner.setVisible(True)

    def hide_banner(self) -> None:
        self.banner.setVisible(False)

    def set_theme(self, theme: str) -> None:
        """Update table status colors to maintain contrast across Light and Dark themes."""
        self._theme = "light" if theme == "light" else "dark"
        if self._last_info is not None:
            self.update_adapter_info(self._last_info)

    def _status_color(self, ok: bool) -> QColor:
        if self._theme == "light":
            return QColor("#1a7f37") if ok else QColor("#9a6700")
        return QColor("#56d364") if ok else QColor("#e3b341")

    def update_adapter_info(self, info: AdapterInfo | None) -> None:
        self._last_info = info
        if info is None:
            self.card_fw.set_content("—", "")
            self.card_desc.set_content("—", "")
            self.card_proto.set_content("—", "")
            self.card_volt.set_content("—", "")
            self.init_table.setRowCount(0)
            self.cap_table.setRowCount(0)
            return

        clone_txt = "Clone indicator detected" if info.is_likely_clone else "No clone indicator"
        self.card_fw.set_content(info.firmware_version, clone_txt)
        self.card_desc.set_content(info.device_description or "—", "AT@1")

        if info.protocol is not None:
            mode = "Auto" if info.protocol.is_auto else "Fixed"
            self.card_proto.set_content(
                info.protocol.name,
                f"ATDPN: {info.protocol.raw_dpn or info.protocol.code} ({mode})",
            )
        else:
            self.card_proto.set_content("—", "")

        if info.voltage is not None:
            v_str = (
                f"{info.voltage.volts:.1f} V"
                if info.voltage.volts is not None
                else (info.voltage.raw_text or "—")
            )
            detail = (
                "⚠ Needs verification"
                if info.voltage.status == VoltageStatus.NEEDS_VERIFICATION
                else info.voltage.status.value.replace("_", " ").title()
            )
            self.card_volt.set_content(v_str, detail)
        else:
            self.card_volt.set_content("—", "")

        if info.warnings:
            self.show_banner("• " + "\n• ".join(info.warnings), error=False)
        else:
            self.hide_banner()

        # Populate initialization steps table
        self.init_table.setRowCount(len(info.init_steps))
        for row, step in enumerate(info.init_steps):
            self.init_table.setItem(row, 0, QTableWidgetItem(step.command))
            self.init_table.setItem(row, 1, QTableWidgetItem(step.label))
            status_item = QTableWidgetItem(step.status.value.upper())
            status_item.setForeground(self._status_color(step.success))
            self.init_table.setItem(row, 2, status_item)
            resp_preview = step.cleaned_response.replace("\n", " | ") or "(empty)"
            self.init_table.setItem(row, 3, QTableWidgetItem(resp_preview))
            self.init_table.setItem(row, 4, QTableWidgetItem(f"{step.elapsed_ms:.0f} ms"))

        # Populate capability matrix
        caps = info.capabilities
        cap_rows = [
            ("Firmware Identification (ATI)", caps.firmware_identified),
            ("Device Description (AT@1)", caps.device_description_at1),
            ("Echo Control (ATE0)", caps.echo_control),
            ("Linefeed Control (ATL0)", caps.linefeed_control),
            ("Space Control (ATS0)", caps.space_control),
            ("Header Control (ATH0/ATH1)", caps.header_control),
            ("Adaptive Timing (ATAT)", caps.adaptive_timing),
            ("Protocol Reporting (ATDP/N)", caps.protocol_selection),
            ("Voltage Sensing (ATRV)", caps.voltage_sensing),
            ("CAN Status / Config (ATCS)", caps.can_configuration),
        ]
        self.cap_table.setRowCount(len(cap_rows))
        for row, (label, val) in enumerate(cap_rows):
            self.cap_table.setItem(row, 0, QTableWidgetItem(label))
            text = (
                "Not tested"
                if val is None
                else ("Supported" if val else "Unsupported / Unverified")
            )
            item = QTableWidgetItem(text)
            if val is True:
                item.setForeground(self._status_color(True))
            elif val is False:
                item.setForeground(self._status_color(False))
            self.cap_table.setItem(row, 1, item)

