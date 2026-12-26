"""Freeze Frame (Mode 02) viewer page."""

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
from obdscanner.obd2.freeze_frame import FreezeFrameSnapshot


class FreezeFramePage(QWidget):
    """Display Mode 02 Freeze Frame snapshot data captured when a DTC occurred."""

    read_freeze_frame_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            PageHeader(
                "Freeze Frame (Mode 02)",
                "Phase 4 — View engine sensor snapshot recorded by the ECU when a fault occurred.",
            )
        )

        bar = QHBoxLayout()
        self.btn_read = QPushButton("Read Freeze Frame (Mode 02)")
        self.btn_read.setObjectName("PrimaryButton")
        self.btn_read.setEnabled(False)
        self.btn_read.clicked.connect(self.read_freeze_frame_requested.emit)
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
        self.card_dtc = InfoCard("Trigger DTC (020200)", "—", "Frame 0")
        self.card_ecu = InfoCard("ECU Address", "—", "")
        self.card_count = InfoCard("Captured PIDs", "0", "")
        cards.addWidget(self.card_dtc, 0, 0)
        cards.addWidget(self.card_ecu, 0, 1)
        cards.addWidget(self.card_count, 0, 2)
        root.addLayout(cards)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["PID", "Name", "Value", "Unit", "ECU"])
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

    def set_adapter_connected(self, connected: bool, busy: bool = False) -> None:
        self.btn_read.setEnabled(connected and not busy)

    def set_snapshot(self, snapshot: FreezeFrameSnapshot) -> None:
        self.card_dtc.set_content(snapshot.trigger_dtc or "None", f"Frame {snapshot.frame_number}")
        self.card_ecu.set_content(snapshot.trigger_ecu or "—", "")
        self.card_count.set_content(str(len(snapshot.values)), "Decoded values")

        if snapshot.warnings:
            self.banner.setText("• " + "\n• ".join(snapshot.warnings))
            self.banner.setVisible(True)
        else:
            self.banner.setVisible(False)

        self.table.setRowCount(len(snapshot.values))
        for row, v in enumerate(snapshot.values):
            self.table.setItem(row, 0, QTableWidgetItem(f"0x{v.pid:02X}"))
            self.table.setItem(row, 1, QTableWidgetItem(v.name))
            self.table.setItem(row, 2, QTableWidgetItem(v.format_value()))
            self.table.setItem(row, 3, QTableWidgetItem(v.unit))
            self.table.setItem(row, 4, QTableWidgetItem(v.ecu_address))

