"""Vehicle Information (Mode 09) page: VIN validation, CalID, CVN, and ECU Name."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGridLayout,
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
from obdscanner.obd2.services.mode09 import VehicleInfoReport


class VehicleInfoPage(QWidget):
    """Display Mode 09 identification (no speculative make/model guessing from VIN)."""

    read_vehicle_info_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            PageHeader(
                "Vehicle Information (Mode 09)",
                "Phase 5 — Read VIN (with ISO 3779 check-digit validation), Calibration IDs, "
                "CVNs, and ECU names via multi-frame ISO-TP.",
            )
        )

        bar = QHBoxLayout()
        self.btn_read = QPushButton("Read Vehicle Info (Mode 09)")
        self.btn_read.setObjectName("PrimaryButton")
        self.btn_read.setEnabled(False)
        self.btn_read.clicked.connect(self.read_vehicle_info_requested.emit)
        bar.addWidget(self.btn_read)
        bar.addStretch(1)
        root.addLayout(bar)

        self.banner = QLabel("")
        self.banner.setObjectName("WarningBanner")
        self.banner.setWordWrap(True)
        self.banner.setVisible(False)
        root.addWidget(self.banner)

        cards = QGridLayout()
        cards.setSpacing(10)
        self.card_vin = InfoCard("VIN (0902)", "—", "Not read yet")
        self.card_check = InfoCard("ISO 3779 Check", "—", "Position-9 check digit")
        self.card_parts = InfoCard("WMI / VDS / VIS", "—", "Structural sections only")
        self.card_ecu = InfoCard("VIN Source ECU", "—", "")
        cards.addWidget(self.card_vin, 0, 0)
        cards.addWidget(self.card_check, 0, 1)
        cards.addWidget(self.card_parts, 0, 2)
        cards.addWidget(self.card_ecu, 0, 3)
        root.addLayout(cards)

        note = QLabel(
            "<i>Note: Manufacturer, model, year, and engine are intentionally not guessed from "
            "the VIN without a validated local/external vehicle database.</i>"
        )
        note.setObjectName("CardDetail")
        note.setWordWrap(True)
        root.addWidget(note)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["ECU", "Field", "Value"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, 1)

    def set_adapter_connected(self, connected: bool, busy: bool = False) -> None:
        self.btn_read.setEnabled(connected and not busy)

    def set_report(self, report: VehicleInfoReport) -> None:
        if report.vin is not None:
            self.card_vin.set_content(report.vin.normalized, report.vin.validation_note)
            if not report.vin.is_valid_format:
                self.card_check.set_content("Invalid Format", "Expected 17 valid chars")
            elif report.vin.check_digit_valid:
                self.card_check.set_content("Valid", "ISO 3779 check digit OK")
            else:
                self.card_check.set_content("Mismatch", "Non-NA VIN or bad digit")
            parts = (
                f"{report.vin.wmi} / {report.vin.vds} / {report.vin.vis}"
                if report.vin.is_valid_format
                else "—"
            )
            self.card_parts.set_content(parts, "WMI / VDS / VIS")
            self.card_ecu.set_content(report.vin_ecu or "—", "Mode 09 PID 02")
        else:
            self.card_vin.set_content("—", "VIN not returned")
            self.card_check.set_content("—", "")
            self.card_parts.set_content("—", "")
            self.card_ecu.set_content("—", "")

        if report.warnings:
            self.banner.setText("• " + "\n• ".join(report.warnings))
            self.banner.setVisible(True)
        else:
            self.banner.setVisible(False)

        rows: list[tuple[str, str, str]] = []
        if report.supported_pids:
            pid_list = ", ".join(f"0x{p:02X}" for p in report.supported_pids)
            rows.append(("ALL", "Supported Mode 09 PIDs", pid_list))
        for ecu, name in sorted(report.ecu_names.items()):
            rows.append((ecu, "ECU Name (090A)", name))
        for ecu, cals in sorted(report.calibration_ids.items()):
            for idx, cid in enumerate(cals, start=1):
                rows.append((ecu, f"Calibration ID #{idx} (0904)", cid))
        for ecu, cvns in sorted(report.cvns.items()):
            for idx, cvn in enumerate(cvns, start=1):
                rows.append((ecu, f"CVN #{idx} (0906)", cvn))

        self.table.setRowCount(len(rows))
        for r_idx, (ecu, field_name, val) in enumerate(rows):
            self.table.setItem(r_idx, 0, QTableWidgetItem(ecu))
            self.table.setItem(r_idx, 1, QTableWidgetItem(field_name))
            self.table.setItem(r_idx, 2, QTableWidgetItem(val))

