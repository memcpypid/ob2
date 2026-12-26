"""Raw TX/RX communication log viewer page with filtering and export."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from obdscanner.adapter.base import RawExchange
from obdscanner.gui.widgets.status_widgets import PageHeader
from obdscanner.services.logging_service import CommunicationLogService


class LogViewerPage(QWidget):
    """Displays all raw serial TX/RX exchanges recorded during the session."""

    def __init__(
        self,
        comm_log: CommunicationLogService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._comm_log = comm_log

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(10)

        root.addWidget(
            PageHeader(
                "Communication Logs",
                "Inspect, filter, and export raw ELM327 TX/RX exchanges.",
            )
        )

        bar = QHBoxLayout()
        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Filter by command, response, or status...")
        self.filter_input.textChanged.connect(self.refresh)

        self.count_label = QLabel("0 entries")
        self.count_label.setObjectName("CardDetail")

        btn_export_csv = QPushButton("Export CSV")
        btn_export_csv.clicked.connect(lambda: self._export("csv"))
        btn_export_jsonl = QPushButton("Export JSONL")
        btn_export_jsonl.clicked.connect(lambda: self._export("jsonl"))
        btn_export_txt = QPushButton("Export TXT")
        btn_export_txt.clicked.connect(lambda: self._export("txt"))
        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(self._clear)

        bar.addWidget(self.filter_input, 1)
        bar.addWidget(self.count_label)
        bar.addWidget(btn_export_csv)
        bar.addWidget(btn_export_jsonl)
        bar.addWidget(btn_export_txt)
        bar.addWidget(btn_clear)
        root.addLayout(bar)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Timestamp (UTC)", "TX Command", "Raw RX", "Cleaned", "Status", "Time (ms)"]
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        root.addWidget(self.table, 1)

    def append_exchange(self, exchange: RawExchange) -> None:
        query = self.filter_input.text().strip().lower()
        if query and not self._matches(exchange, query):
            return
        self._append_row(exchange)
        self.count_label.setText(f"{self._comm_log.count()} entries")
        self.table.scrollToBottom()

    def refresh(self) -> None:
        query = self.filter_input.text().strip().lower()
        entries = self._comm_log.entries()
        filtered = [e for e in entries if self._matches(e, query)] if query else entries
        self.table.setRowCount(0)
        for ex in filtered:
            self._append_row(ex)
        self.count_label.setText(f"{len(filtered)} / {len(entries)} entries")

    def _append_row(self, ex: RawExchange) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        raw_rx_escaped = (
            ex.raw_rx.decode("ascii", errors="replace").replace("\r", "\\r").replace("\n", "\\n")
        )
        self.table.setItem(row, 0, QTableWidgetItem(ex.timestamp_iso))
        self.table.setItem(row, 1, QTableWidgetItem(ex.command))
        self.table.setItem(row, 2, QTableWidgetItem(raw_rx_escaped))
        self.table.setItem(row, 3, QTableWidgetItem(ex.cleaned_text.replace("\n", " | ")))
        self.table.setItem(row, 4, QTableWidgetItem(ex.status.value.upper()))
        self.table.setItem(row, 5, QTableWidgetItem(f"{ex.elapsed_ms:.1f}"))

    @staticmethod
    def _matches(ex: RawExchange, query: str) -> bool:
        haystack = f"{ex.command} {ex.cleaned_text} {ex.status.value} {ex.error_message}".lower()
        return query in haystack

    def _clear(self) -> None:
        self._comm_log.clear()
        self.table.setRowCount(0)
        self.count_label.setText("0 entries")

    def _export(self, fmt: str) -> None:
        default_name = f"elm327_comm_log.{fmt}"
        filename, _ = QFileDialog.getSaveFileName(
            self,
            f"Export Log as {fmt.upper()}",
            default_name,
            f"{fmt.upper()} Files (*.{fmt})",
        )
        if not filename:
            return
        path = Path(filename)
        try:
            if fmt == "csv":
                self._comm_log.export_csv(path)
            elif fmt == "jsonl":
                self._comm_log.export_jsonl(path)
            else:
                self._comm_log.export_txt(path)
        except OSError as exc:
            QMessageBox.critical(self, "Export Failed", f"Could not export log:\n{exc}")

