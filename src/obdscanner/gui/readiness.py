"""Readiness Monitor page (Mode 01 PIDs 0x01 and 0x41)."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from obdscanner.gui.widgets.status_widgets import InfoCard, PageHeader
from obdscanner.obd2.readiness import ReadinessReport


class ReadinessPage(QWidget):
    """Display MIL status, stored DTC count, ignition type, and monitor readiness."""

    read_readiness_requested = Signal()

    def __init__(self, theme: str = "dark", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._reports: list[ReadinessReport] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            PageHeader(
                "Readiness Monitor",
                "Phase 4 — Check MIL status and emissions readiness monitors "
                "(Mode 01 PIDs 01 / 41).",
            )
        )

        bar = QHBoxLayout()
        self.btn_read = QPushButton("Read Readiness Monitors")
        self.btn_read.setObjectName("PrimaryButton")
        self.btn_read.setEnabled(False)
        self.btn_read.clicked.connect(self.read_readiness_requested.emit)
        bar.addWidget(self.btn_read)
        bar.addStretch(1)
        root.addLayout(bar)

        cards = QGridLayout()
        cards.setSpacing(10)
        self.card_mil = InfoCard("MIL Status", "—", "Check Engine Light")
        self.card_dtc_count = InfoCard("ECU DTC Count", "—", "Reported by PID 0101")
        self.card_ignition = InfoCard("Ignition Type", "—", "Spark / Compression")
        cards.addWidget(self.card_mil, 0, 0)
        cards.addWidget(self.card_dtc_count, 0, 1)
        cards.addWidget(self.card_ignition, 0, 2)
        root.addLayout(cards)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["ECU", "Monitor", "Cycle", "Supported", "Status"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        root.addWidget(self.table, 1)

    def set_theme(self, theme: str) -> None:
        self._theme = "light" if theme == "light" else "dark"
        if self._reports:
            self.set_reports(self._reports)

    def set_adapter_connected(self, connected: bool, busy: bool = False) -> None:
        self.btn_read.setEnabled(connected and not busy)

    def _status_color(self, supported: bool, complete: bool) -> QColor:
        if not supported:
            return QColor("#656d76" if self._theme == "light" else "#8b949e")
        if complete:
            return QColor("#1a7f37" if self._theme == "light" else "#56d364")
        return QColor("#9a6700" if self._theme == "light" else "#e3b341")

    def set_reports(self, reports: list[ReadinessReport]) -> None:
        self._reports = list(reports)
        if not reports:
            self.card_mil.set_content("—", "No readiness data")
            self.card_dtc_count.set_content("—", "")
            self.card_ignition.set_content("—", "")
            self.table.setRowCount(0)
            return

        primary = reports[0]
        self.card_mil.set_content("ON" if primary.mil_on else "OFF", primary.ecu_address)
        self.card_dtc_count.set_content(str(primary.dtc_count), "Stored count")
        self.card_ignition.set_content(primary.ignition_type, f"{len(reports)} ECU(s)")

        rows = [(r.ecu_address, m) for r in reports for m in r.monitors]
        self.table.setRowCount(len(rows))
        for row, (ecu, mon) in enumerate(rows):
            self.table.setItem(row, 0, QTableWidgetItem(ecu))
            self.table.setItem(row, 1, QTableWidgetItem(mon.name))
            self.table.setItem(row, 2, QTableWidgetItem(mon.cycle))
            self.table.setItem(row, 3, QTableWidgetItem("Yes" if mon.supported else "No"))
            st_item = QTableWidgetItem(mon.status_label)
            st_item.setForeground(self._status_color(mon.supported, mon.complete))
            self.table.setItem(row, 4, st_item)
