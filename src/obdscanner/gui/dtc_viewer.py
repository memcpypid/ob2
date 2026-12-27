"""Trouble Codes (DTC) page with detail panel, dictionary search, and safe Mode 04."""

from __future__ import annotations

import csv
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from obdscanner.database.repositories import DTCRepository
from obdscanner.gui.widgets.status_widgets import InfoCard, PageHeader
from obdscanner.obd2.dtc_manager import DTCDefinition, DTCRecord, DTCStatusType


class TroubleCodesPage(QWidget):
    """Display Stored (03), Pending (07), Permanent (0A) DTCs, details, and dictionary."""

    read_dtcs_requested = Signal()
    clear_dtcs_requested = Signal(bool)  # must be True after explicit confirmation
    import_dtc_csv_requested = Signal(str)

    def __init__(
        self,
        theme: str = "dark",
        dtc_repo: DTCRepository | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme = theme
        self._dtc_repo = dtc_repo
        self._connected = False
        self._records: list[DTCRecord] = []
        self._filtered_records: list[DTCRecord] = []
        self._extra_warnings: list[str] = []
        self._dict_results: list[DTCDefinition] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(10)

        root.addWidget(
            PageHeader(
                "Trouble Codes (DTC)",
                "Read Stored (03), Pending (07), and Permanent (0A) codes. Use the top-bar "
                "'Target ECU' dropdown to query All ECUs (7DF), ECM (7E0→7E8), or TCM (7E1→7E9). "
                "BCM/ABS/EPS/SRS require OEM-specific UDS CAN IDs.",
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

        self.mfr_combo = QComboBox()
        self.mfr_combo.addItem("Generic / Auto", "")
        if self._dtc_repo is not None:
            for brand in self._dtc_repo.list_manufacturers():
                self.mfr_combo.addItem(brand, brand)
        self.mfr_combo.setToolTip(
            "Select vehicle make to resolve manufacturer-specific P1xxx DTCs "
            "from the bundled 18,655-code MIT database."
        )
        self.mfr_combo.currentIndexChanged.connect(self._on_manufacturer_changed)

        btn_import = QPushButton("Import DTC CSV...")
        btn_import.clicked.connect(self._on_import_csv)

        btn_export = QPushButton("Export CSV")
        btn_export.clicked.connect(self._on_export_csv)

        bar.addWidget(self.btn_read)
        bar.addWidget(self.btn_clear)
        bar.addSpacing(8)
        bar.addWidget(QLabel("Filter:"))
        bar.addWidget(self.filter_combo)
        bar.addWidget(QLabel("Brand DB:"))
        bar.addWidget(self.mfr_combo)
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

        # Tabs: Scan Results vs Built-in Dictionary Lookup
        self.tabs = QTabWidget()

        # --- Tab 1: Active Scan Results ---
        scan_tab = QWidget()
        scan_layout = QVBoxLayout(scan_tab)
        scan_layout.setContentsMargins(6, 8, 6, 6)
        scan_layout.setSpacing(10)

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
        scan_layout.addLayout(cards)

        splitter = QSplitter(Qt.Orientation.Vertical)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Code", "Status", "Category", "Description", "ECU", "Source"]
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.itemSelectionChanged.connect(self._on_dtc_selected)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        splitter.addWidget(self.table)

        detail_group = QGroupBox("Selected DTC Details (Possible Causes & Diagnostic Notes)")
        detail_layout = QVBoxLayout(detail_group)
        self.detail_view = QPlainTextEdit()
        self.detail_view.setReadOnly(True)
        self.detail_view.setPlaceholderText(
            "Select a DTC row above to inspect its full description, possible causes, "
            "and diagnostic notes."
        )
        self.detail_view.setMaximumHeight(150)
        detail_layout.addWidget(self.detail_view)
        splitter.addWidget(detail_group)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        scan_layout.addWidget(splitter, 1)
        self.tabs.addTab(scan_tab, "Scan Results")

        # --- Tab 2: Offline DTC Dictionary Search ---
        dict_tab = QWidget()
        dict_layout = QVBoxLayout(dict_tab)
        dict_layout.setContentsMargins(6, 8, 6, 6)
        dict_layout.setSpacing(8)

        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Search DTC code or keyword (e.g. P0327, P2544, knock, intake, misfire)..."
        )
        self.search_input.textChanged.connect(self.refresh_dictionary)
        self.dict_count_label = QLabel("")
        self.dict_count_label.setObjectName("CardDetail")
        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(self.dict_count_label)
        dict_layout.addLayout(search_row)

        dict_splitter = QSplitter(Qt.Orientation.Vertical)
        self.dict_table = QTableWidget(0, 4)
        self.dict_table.setHorizontalHeaderLabels(["Code", "Category", "Description", "Source"])
        self.dict_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.dict_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.dict_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.dict_table.setAlternatingRowColors(True)
        self.dict_table.verticalHeader().setVisible(False)
        self.dict_table.itemSelectionChanged.connect(self._on_dict_selected)
        dh = self.dict_table.horizontalHeader()
        dh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        dh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        dh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        dh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        dict_splitter.addWidget(self.dict_table)

        dict_detail_group = QGroupBox("Dictionary Entry Details")
        dd_layout = QVBoxLayout(dict_detail_group)
        self.dict_detail_view = QPlainTextEdit()
        self.dict_detail_view.setReadOnly(True)
        self.dict_detail_view.setMaximumHeight(140)
        dd_layout.addWidget(self.dict_detail_view)
        dict_splitter.addWidget(dict_detail_group)
        dict_splitter.setStretchFactor(0, 3)
        dict_splitter.setStretchFactor(1, 1)
        dict_layout.addWidget(dict_splitter, 1)
        self.tabs.addTab(dict_tab, "DTC Dictionary")

        root.addWidget(self.tabs, 1)
        self.refresh_dictionary()

    def set_theme(self, theme: str) -> None:
        self._theme = "light" if theme == "light" else "dark"
        self._refresh_table()

    def set_adapter_connected(self, connected: bool, busy: bool = False) -> None:
        self._connected = connected
        self.btn_read.setEnabled(connected and not busy)
        self.btn_clear.setEnabled(connected and not busy)

    def set_warnings(self, warnings: list[str]) -> None:
        self._extra_warnings = list(warnings)
        self._update_banner()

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

        self._update_banner()
        self._refresh_table()

    def _update_banner(self) -> None:
        messages = list(self._extra_warnings)
        unknown = sum(1 for r in self._records if not r.is_known)
        if self._records and unknown > 0:
            messages.append(
                f"{unknown} DTC(s) are not in the built-in generic dictionary "
                "(likely manufacturer-specific) and are shown as 'Unknown DTC'. "
                "Use 'Import DTC CSV...' to add a licensed OEM dictionary."
            )
        if messages:
            self.banner.setObjectName("WarningBanner")
            self.banner.style().unpolish(self.banner)
            self.banner.style().polish(self.banner)
            self.banner.setText("• " + "\n• ".join(messages))
            self.banner.setVisible(True)
        else:
            self.banner.setVisible(False)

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

    def _on_manufacturer_changed(self) -> None:
        if self._dtc_repo is not None:
            self._dtc_repo.set_preferred_manufacturer(str(self.mfr_combo.currentData()))
        self.refresh_dictionary()

    def refresh_dictionary(self) -> None:
        if self._dtc_repo is None:
            self.dict_count_label.setText("Dictionary unavailable")
            self.dict_table.setRowCount(0)
            return
        query = self.search_input.text().strip()
        local_total = self._dtc_repo.count_definitions()
        bundled_total = self._dtc_repo.bundled_count()
        active_mfr = str(self.mfr_combo.currentData()) if hasattr(self, "mfr_combo") else ""
        results = self._dtc_repo.search(query=query, limit=300, manufacturer=active_mfr)
        self._dict_results = results
        self.dict_count_label.setText(
            f"{len(results)} shown | {local_total} local + {bundled_total:,} bundled (MIT)"
        )
        self.dict_table.setRowCount(len(results))
        for row, d in enumerate(results):
            self.dict_table.setItem(row, 0, QTableWidgetItem(d.code))
            self.dict_table.setItem(row, 1, QTableWidgetItem(d.category))
            self.dict_table.setItem(row, 2, QTableWidgetItem(d.description))
            self.dict_table.setItem(row, 3, QTableWidgetItem(d.source))
        self.dict_detail_view.clear()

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
        self._filtered_records = items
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
        if items:
            self.table.selectRow(0)
        else:
            self.detail_view.clear()

    def _on_dtc_selected(self) -> None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._filtered_records):
            self.detail_view.clear()
            return
        r = self._filtered_records[row]
        lines = [
            f"Code        : {r.code} ({r.status_type.value.title()} — ECU {r.ecu_address})",
            f"Category    : {r.category}",
            f"Description : {r.description}",
            f"Possible    : {r.possible_meaning or '—'}",
            f"Notes       : {r.diagnostic_notes or '—'}",
            f"Source      : {r.source}",
        ]
        self.detail_view.setPlainText("\n".join(lines))

    def _on_dict_selected(self) -> None:
        row = self.dict_table.currentRow()
        if row < 0 or row >= len(self._dict_results):
            self.dict_detail_view.clear()
            return
        d = self._dict_results[row]
        lines = [
            f"Code        : {d.code}",
            f"Category    : {d.category}",
            f"Description : {d.description}",
            f"Possible    : {d.possible_meaning or '—'}",
            f"Notes       : {d.diagnostic_notes or '—'}",
            f"Source      : {d.source}",
        ]
        self.dict_detail_view.setPlainText("\n".join(lines))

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
                writer.writerow(
                    [
                        "code",
                        "status",
                        "category",
                        "description",
                        "possible_meaning",
                        "diagnostic_notes",
                        "ecu",
                        "source",
                    ]
                )
                for r in self._records:
                    writer.writerow(
                        [
                            r.code,
                            r.status_type.value,
                            r.category,
                            r.description,
                            r.possible_meaning,
                            r.diagnostic_notes,
                            r.ecu_address,
                            r.source,
                        ]
                    )
        except OSError as exc:
            QMessageBox.critical(self, "Export Failed", f"Could not export CSV:\n{exc}")
