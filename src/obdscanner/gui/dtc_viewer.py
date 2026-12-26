"""Trouble Codes (DTC) page for Modes 03, 07, 0A, and confirmed Mode 04 clear."""

from __future__ import annotations

import csv
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from obdscanner.gui.widgets.status_widgets import InfoCard, PageHeader
from obdscanner.obd2.dtc_manager import DTCRecord, DTCStatusType


class TroubleCodesPage(QWidget):
    """Display Stored (03), Pending (07), and Permanent (0A) DTCs + safe Mode 04 Clear."""

    read_dtcs_requested = Signal()
    clear_dtcs_requested = Signal(bool)  # must be True after explicit confirmation
    import_dtc_csv_requested = Signal(str)

    def __init__(self, theme: str = "dark", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._connected = False
        self._records: list[DTCRecord] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            PageHeader(
                "Trouble Codes (DTC)",
                "Phase 4 — Read Stored (03), Pending (07), and Permanent (0A) trouble codes. "
                "Codes absent from the local database are displayed honestly as 'Unknown DTC'.",
            )
        )

        # Toolbar
        bar = QHBoxLayout()
        self.btn_read = QPushButton("Read DTCs (03 / 07 / 0A)")
        self.btn_read.setObjectName("PrimaryButton")
        self.btn_read.setEnabled(False)
        self.btn_read.clicked.connect(self.read_dtcs_requested.emit)

        self.btn_clear = QPushButton("Clear DTCs (Mode 04)...")
        self.btn_clear.setObjectName("DangerButton")
        self.btn_clear.setEnabled(False)
        self.btn_clear.clicked.connect(self._confirm_and_clear)

        self.filter_combo = QComboBox()
        self.filter_combo.addItem("All Types", "all")
        self.filter_combo.addItem("Stored (Mode 03)", DTCStatusType.STORED.value)
        self.filter_combo.addItem("Pending (Mode 07)", DTCStatusType.PENDING.value)
        self.filter_combo.addItem("Permanent (Mode 0A)", DTCStatusType.PERMANENT.value)
        self.filter_combo.currentIndexChanged.connect(self._refresh_table)

        btn_import = QPushButton("Import DTC CSV...")
        btn_import.clicked.connect(self._on_import_csv)

        btn_export = QPushButton("Export CSV")
        btn_export.clicked.connect(self._on_export_csv)

        bar.addWidget(self.btn_read)
        bar.addWidget(self.btn_clear)
        bar.addSpacing(8)
        bar.addWidget(QLabel("Filter:"))
        bar.addWidget(self.filter_combo)
        bar.addStretch(1)
        bar.addWidget(btn_import)
        bar.addWidget(btn_export)
        root.addLayout(bar)

        # Banner
        self.banner = QLabel("")
        self.banner.setObjectName("WarningBanner")
        self.banner.setWordWrap(True)
        self.banner.setVisible(False)
        root.addWidget(self.banner)

        # Summary cards
        cards = QGridLayout()
        cards.setSpacing(10)
        self.card_total = InfoCard("Total DTCs", "0", "—")
        self.card_stored = InfoCard("Stored (03)", "0", "Confirmed faults")
        self.card_pending = InfoCard("Pending (07)", "0", "Unconfirmed faults")
        self.card_permanent = InfoCard("Permanent (0A)", "0", "Cannot be cleared manually")
        cards.addWidget(self.card_total, 0, 0)
        cards.addWidget(self.card_stored, 0, 1)
        cards.addWidget(self.card_pending, 0, 2)
        cards.addWidget(self.card_permanent, 0, 3)
        root.addLayout(cards)

        # Table
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Code", "Status", "Category", "Description", "ECU", "Source"]
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        root.addWidget(self.table, 1)

    def set_theme(self, theme: str) -> None:
        self._theme = "light" if theme == "light" else "dark"
        self._refresh_table()

    def set_adapter_connected(self, connected: bool, busy: bool = False) -> None:
        self._connected = connected
        self.btn_read.setEnabled(connected and not busy)
        self.btn_clear.setEnabled(connected and not busy)

    def set_dtcs(self, records: list[DTCRecord]) -> None:
        self._records = list(records)
        stored = sum(1 for r in records if r.status_type == DTCStatusType.STORED)
        pending = sum(1 for r in records if r.status_type == DTCStatusType.PENDING)
        permanent = sum(1 for r in records if r.status_type == DTCStatusType.PERMANENT)
        unknown = sum(1 for r in records if not r.is_known)

        self.card_total.set_content(str(len(records)), f"{unknown} unknown in local DB")
        self.card_stored.set_content(str(stored), "Mode 03")
        self.card_pending.set_content(str(pending), "Mode 07")
        self.card_permanent.set_content(str(permanent), "Mode 0A")

        if records and unknown > 0:
            self.banner.setText(
                f"{unknown} DTC(s) are not present in the local database and are shown as "
                "'Unknown DTC'. Use 'Import DTC CSV...' to load a licensed DTC dictionary."
            )
            self.banner.setVisible(True)
        else:
            self.banner.setVisible(False)
        self._refresh_table()

    def show_clear_result(self, success: bool, message: str) -> None:
        self.banner.setObjectName("WarningBanner" if success else "ErrorBanner")
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)
        self.banner.setText(message)
        self.banner.setVisible(True)
        if success:
            QMessageBox.information(self, "Mode 04 Complete", message)
            self.read_dtcs_requested.emit()
        else:
            QMessageBox.warning(self, "Clear DTC Failed", message)

    def _status_color(self, status_type: DTCStatusType) -> QColor:
        if self._theme == "light":
            return {
                DTCStatusType.STORED: QColor("#cf222e"),
                DTCStatusType.PENDING: QColor("#9a6700"),
                DTCStatusType.PERMANENT: QColor("#8250df"),
            }[status_type]
        return {
            DTCStatusType.STORED: QColor("#ff7b72"),
            DTCStatusType.PENDING: QColor("#e3b341"),
            DTCStatusType.PERMANENT: QColor("#d2a8ff"),
        }[status_type]

    def _refresh_table(self) -> None:
        selected = str(self.filter_combo.currentData())
        items = (
            self._records
            if selected == "all"
            else [r for r in self._records if r.status_type.value == selected]
        )
        self.table.setRowCount(len(items))
        for row, rec in enumerate(items):
            self.table.setItem(row, 0, QTableWidgetItem(rec.code))
            status_item = QTableWidgetItem(rec.status_type.value.title())
            status_item.setForeground(self._status_color(rec.status_type))
            self.table.setItem(row, 1, status_item)
            self.table.setItem(row, 2, QTableWidgetItem(rec.category))
            self.table.setItem(row, 3, QTableWidgetItem(rec.description))
            self.table.setItem(row, 4, QTableWidgetItem(rec.ecu_address))
            self.table.setItem(row, 5, QTableWidgetItem(rec.source))

    def _confirm_and_clear(self) -> None:
        reply = QMessageBox.warning(
            self,
            "Confirm Clear DTCs (Mode 04)",
            "WARNING: Clearing DTCs (OBD-II Mode 04) will:\n\n"
            "• Erase stored and pending Diagnostic Trouble Codes\n"
            "• Turn off the Check Engine Light (MIL)\n"
            "• Erase Freeze Frame diagnostic data\n"
            "• Reset Readiness Monitors to 'Incomplete' / 'Not Ready'\n"
            "• NOT remove Permanent DTCs (Mode 0A) until drive cycles complete\n\n"
            "Only proceed with ignition ON and engine OFF. Do you explicitly confirm?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.clear_dtcs_requested.emit(True)

    def _on_import_csv(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Import Licensed DTC CSV",
            "",
            "CSV Files (*.csv)",
        )
        if filename:
            self.import_dtc_csv_requested.emit(filename)

    def _on_export_csv(self) -> None:
        if not self._records:
            QMessageBox.information(self, "No DTCs", "Read DTCs before exporting.")
            return
        filename, _ = QFileDialog.getSaveFileName(
            self, "Export DTCs CSV", "dtcs.csv", "CSV Files (*.csv)"
        )
        if not filename:
            return
        try:
            with Path(filename).open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["code", "status", "category", "description", "ecu", "source"])
                for r in self._records:
                    writer.writerow(
                        [
                            r.code,
                            r.status_type.value,
                            r.category,
                            r.description,
                            r.ecu_address,
                            r.source,
                        ]
                    )
        except OSError as exc:
            QMessageBox.critical(self, "Export Failed", f"Could not export CSV:\n{exc}")
