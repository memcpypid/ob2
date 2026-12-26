"""Reports page for previewing and exporting JSON, Markdown, and HTML reports."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from obdscanner.gui.widgets.status_widgets import PageHeader
from obdscanner.services.report_service import DiagnosticReportData, ReportService


class ReportsPage(QWidget):
    """Generate and export structured diagnostic reports from the current session."""

    def __init__(
        self,
        data_provider: Callable[[], DiagnosticReportData],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._data_provider = data_provider
        self._service = ReportService()

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            PageHeader(
                "Reports",
                "Preview and export structured diagnostic session reports (JSON, Markdown, HTML).",
            )
        )

        bar = QHBoxLayout()
        btn_refresh = QPushButton("Generate Preview")
        btn_refresh.setObjectName("PrimaryButton")
        btn_refresh.clicked.connect(self.refresh_preview)

        btn_json = QPushButton("Export JSON")
        btn_json.clicked.connect(lambda: self._export("json"))
        btn_md = QPushButton("Export Markdown")
        btn_md.clicked.connect(lambda: self._export("md"))
        btn_html = QPushButton("Export HTML")
        btn_html.clicked.connect(lambda: self._export("html"))

        self.status_label = QLabel("")
        self.status_label.setObjectName("CardDetail")

        bar.addWidget(btn_refresh)
        bar.addWidget(btn_json)
        bar.addWidget(btn_md)
        bar.addWidget(btn_html)
        bar.addSpacing(8)
        bar.addWidget(self.status_label, 1)
        root.addLayout(bar)

        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        root.addWidget(self.preview, 1)

    def refresh_preview(self) -> None:
        data = self._data_provider()
        self.preview.setPlainText(self._service.render_markdown(data))
        self.status_label.setText("Preview refreshed from active session.")

    def _export(self, fmt: str) -> None:
        filters = {
            "json": ("JSON Report (*.json)", "diagnostic_report.json"),
            "md": ("Markdown Report (*.md)", "diagnostic_report.md"),
            "html": ("HTML Report (*.html)", "diagnostic_report.html"),
        }
        flt, default_name = filters[fmt]
        filename, _ = QFileDialog.getSaveFileName(self, f"Export {fmt.upper()}", default_name, flt)
        if not filename:
            return
        path = Path(filename)
        data = self._data_provider()
        try:
            if fmt == "json":
                self._service.export_json(path, data)
            elif fmt == "md":
                self._service.export_markdown(path, data)
            else:
                self._service.export_html(path, data)
            self.status_label.setText(f"Saved report to {path.name}.")
        except OSError as exc:
            QMessageBox.critical(self, "Export Failed", f"Could not save report:\n{exc}")

