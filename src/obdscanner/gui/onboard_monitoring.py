"""On-board Monitoring page (Mode 06, legacy Mode 05, and Mode 08 safety notice)."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from obdscanner.gui.widgets.status_widgets import PageHeader
from obdscanner.obd2.services.mode05 import Mode05Report
from obdscanner.obd2.services.mode06 import Mode06Report
from obdscanner.obd2.services.mode08 import MODE08_SAFETY_NOTICE


class OnboardMonitoringPage(QWidget):
    """View Mode 06 test results, Mode 05 O2 monitoring, and Mode 08 safety policy."""

    read_mode06_requested = Signal()
    read_mode05_requested = Signal()

    def __init__(self, theme: str = "dark", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._last_m6: Mode06Report | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            PageHeader(
                "On-board Monitoring (Modes 05 / 06)",
                "Phase 5 — Inspect ECU self-test values, min/max limits, and O2 monitoring tests.",
            )
        )

        self.tabs = QTabWidget()

        # Tab 1: Mode 06
        tab6 = QWidget()
        l6 = QVBoxLayout(tab6)
        bar6 = QHBoxLayout()
        self.btn_read_m6 = QPushButton("Read Mode 06 Tests")
        self.btn_read_m6.setObjectName("PrimaryButton")
        self.btn_read_m6.setEnabled(False)
        self.btn_read_m6.clicked.connect(self.read_mode06_requested.emit)
        bar6.addWidget(self.btn_read_m6)
        bar6.addStretch(1)
        l6.addLayout(bar6)

        self.banner_m6 = QLabel("")
        self.banner_m6.setObjectName("WarningBanner")
        self.banner_m6.setWordWrap(True)
        self.banner_m6.setVisible(False)
        l6.addWidget(self.banner_m6)

        self.table_m6 = QTableWidget(0, 7)
        self.table_m6.setHorizontalHeaderLabels(
            ["OBDMID", "Monitor / Test", "Value", "Min", "Max", "Unit", "Status"]
        )
        self.table_m6.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_m6.setAlternatingRowColors(True)
        self.table_m6.verticalHeader().setVisible(False)
        h6 = self.table_m6.horizontalHeader()
        h6.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        h6.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for col in (2, 3, 4, 5, 6):
            h6.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        l6.addWidget(self.table_m6, 1)
        self.tabs.addTab(tab6, "Mode 06 — On-Board Tests")

        # Tab 2: Mode 05
        tab5 = QWidget()
        l5 = QVBoxLayout(tab5)
        bar5 = QHBoxLayout()
        self.btn_read_m5 = QPushButton("Read Mode 05 O2 Monitoring")
        self.btn_read_m5.setObjectName("PrimaryButton")
        self.btn_read_m5.setEnabled(False)
        self.btn_read_m5.clicked.connect(self.read_mode05_requested.emit)
        bar5.addWidget(self.btn_read_m5)
        bar5.addStretch(1)
        l5.addLayout(bar5)

        self.banner_m5 = QLabel("")
        self.banner_m5.setObjectName("WarningBanner")
        self.banner_m5.setWordWrap(True)
        self.banner_m5.setVisible(False)
        l5.addWidget(self.banner_m5)

        self.table_m5 = QTableWidget(0, 7)
        self.table_m5.setHorizontalHeaderLabels(
            ["TID", "Sensor", "Description", "Value", "Min", "Max", "Unit"]
        )
        self.table_m5.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_m5.setAlternatingRowColors(True)
        self.table_m5.verticalHeader().setVisible(False)
        h5 = self.table_m5.horizontalHeader()
        h5.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        h5.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        h5.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for col in (3, 4, 5, 6):
            h5.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        l5.addWidget(self.table_m5, 1)
        self.tabs.addTab(tab5, "Mode 05 — O2 Sensor (Legacy)")

        root.addWidget(self.tabs, 1)

        # Safety notice for disabled Mode 08
        m8_box = QGroupBox("Mode 08 — Disabled for Safety")
        m8_layout = QVBoxLayout(m8_box)
        m8_label = QLabel(MODE08_SAFETY_NOTICE)
        m8_label.setObjectName("CardDetail")
        m8_label.setWordWrap(True)
        m8_layout.addWidget(m8_label)
        root.addWidget(m8_box)

    def set_theme(self, theme: str) -> None:
        self._theme = "light" if theme == "light" else "dark"
        if self._last_m6 is not None:
            self.set_mode06_report(self._last_m6)

    def set_adapter_connected(self, connected: bool, busy: bool = False) -> None:
        self.btn_read_m6.setEnabled(connected and not busy)
        self.btn_read_m5.setEnabled(connected and not busy)

    def _status_color(self, passed: bool) -> QColor:
        if self._theme == "light":
            return QColor("#1a7f37") if passed else QColor("#cf222e")
        return QColor("#56d364") if passed else QColor("#ff7b72")

    def set_mode06_report(self, report: Mode06Report) -> None:
        self._last_m6 = report
        if report.warnings:
            self.banner_m6.setText("• " + "\n• ".join(report.warnings))
            self.banner_m6.setVisible(True)
        else:
            self.banner_m6.setVisible(False)

        self.table_m6.setRowCount(len(report.results))
        for row, r in enumerate(report.results):
            self.table_m6.setItem(row, 0, QTableWidgetItem(f"0x{r.obdmid:02X}"))
            self.table_m6.setItem(row, 1, QTableWidgetItem(r.name))
            self.table_m6.setItem(row, 2, QTableWidgetItem(f"{r.value:.3f}"))
            self.table_m6.setItem(row, 3, QTableWidgetItem(f"{r.min_limit:.3f}"))
            self.table_m6.setItem(row, 4, QTableWidgetItem(f"{r.max_limit:.3f}"))
            self.table_m6.setItem(row, 5, QTableWidgetItem(r.unit))
            st_item = QTableWidgetItem(r.status_label)
            st_item.setForeground(self._status_color(r.passed))
            self.table_m6.setItem(row, 6, st_item)

    def set_mode05_report(self, report: Mode05Report) -> None:
        if report.warnings:
            self.banner_m5.setText("• " + "\n• ".join(report.warnings))
            self.banner_m5.setVisible(True)
        else:
            self.banner_m5.setVisible(False)

        self.table_m5.setRowCount(len(report.results))
        for row, r in enumerate(report.results):
            val = "—" if r.value is None else f"{r.value:.3f}"
            mn = "—" if r.min_limit is None else f"{r.min_limit:.3f}"
            mx = "—" if r.max_limit is None else f"{r.max_limit:.3f}"
            self.table_m5.setItem(row, 0, QTableWidgetItem(f"0x{r.test_id:02X}"))
            self.table_m5.setItem(row, 1, QTableWidgetItem(f"0x{r.sensor_id:02X}"))
            self.table_m5.setItem(row, 2, QTableWidgetItem(r.description))
            self.table_m5.setItem(row, 3, QTableWidgetItem(val))
            self.table_m5.setItem(row, 4, QTableWidgetItem(mn))
            self.table_m5.setItem(row, 5, QTableWidgetItem(mx))
            self.table_m5.setItem(row, 6, QTableWidgetItem(r.unit))

