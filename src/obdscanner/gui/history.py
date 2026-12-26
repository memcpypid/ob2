"""Diagnostic History page displaying SQLite-persisted sessions and DTC records."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from obdscanner.database.repositories import DiagnosticHistoryRepository
from obdscanner.gui.widgets.status_widgets import PageHeader


class DiagnosticHistoryPage(QWidget):
    """Browse historical diagnostic sessions and DTC reads stored in SQLite."""

    def __init__(
        self,
        history_repo: DiagnosticHistoryRepository,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._repo = history_repo

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            PageHeader(
                "Diagnostic History",
                "Browse persisted diagnostic sessions and DTC reads stored in SQLite.",
            )
        )

        bar = QHBoxLayout()
        btn_refresh = QPushButton("Refresh History")
        btn_refresh.setObjectName("PrimaryButton")
        btn_refresh.clicked.connect(self.refresh)
        self.status_label = QLabel("")
        self.status_label.setObjectName("CardDetail")
        bar.addWidget(btn_refresh)
        bar.addSpacing(8)
        bar.addWidget(self.status_label, 1)
        root.addLayout(bar)

        splitter = QSplitter()

        sess_group = QGroupBox("Diagnostic Sessions")
        sess_layout = QVBoxLayout(sess_group)
        self.sessions_table = QTableWidget(0, 4)
        self.sessions_table.setHorizontalHeaderLabels(["ID", "Started (UTC)", "Protocol", "Notes"])
        self.sessions_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.sessions_table.setAlternatingRowColors(True)
        self.sessions_table.verticalHeader().setVisible(False)
        sh = self.sessions_table.horizontalHeader()
        sh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        sh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        sh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        sh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        sess_layout.addWidget(self.sessions_table)
        splitter.addWidget(sess_group)

        dtc_group = QGroupBox("Recorded Trouble Codes")
        dtc_layout = QVBoxLayout(dtc_group)
        self.dtcs_table = QTableWidget(0, 5)
        self.dtcs_table.setHorizontalHeaderLabels(
            ["Recorded (UTC)", "Code", "Status", "Description", "ECU"]
        )
        self.dtcs_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.dtcs_table.setAlternatingRowColors(True)
        self.dtcs_table.verticalHeader().setVisible(False)
        dh = self.dtcs_table.horizontalHeader()
        dh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        dh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        dh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        dh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        dh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        dtc_layout.addWidget(self.dtcs_table)
        splitter.addWidget(dtc_group)

        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        root.addWidget(splitter, 1)

    def refresh(self) -> None:
        sessions = self._repo.list_sessions(limit=50)
        dtcs = self._repo.list_dtcs(limit=200)

        self.sessions_table.setRowCount(len(sessions))
        for row, s in enumerate(sessions):
            self.sessions_table.setItem(row, 0, QTableWidgetItem(str(s.id)))
            self.sessions_table.setItem(row, 1, QTableWidgetItem(s.started_utc))
            self.sessions_table.setItem(row, 2, QTableWidgetItem(s.protocol_name or "—"))
            self.sessions_table.setItem(row, 3, QTableWidgetItem(s.notes))

        self.dtcs_table.setRowCount(len(dtcs))
        for row, d in enumerate(dtcs):
            self.dtcs_table.setItem(row, 0, QTableWidgetItem(d.recorded_utc))
            self.dtcs_table.setItem(row, 1, QTableWidgetItem(d.code))
            self.dtcs_table.setItem(row, 2, QTableWidgetItem(d.status_type))
            self.dtcs_table.setItem(row, 3, QTableWidgetItem(d.description))
            self.dtcs_table.setItem(row, 4, QTableWidgetItem(d.ecu_address))

        self.status_label.setText(
            f"Loaded {len(sessions)} session(s) and {len(dtcs)} recorded DTC entry(ies)."
        )

