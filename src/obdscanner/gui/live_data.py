"""Live Data monitoring page with gauges, PyQtGraph line chart, table, and CSV export."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from obdscanner.gui.widgets.gauge_widget import AnalogGaugeWidget
from obdscanner.gui.widgets.status_widgets import PageHeader
from obdscanner.obd2.pid_decoder import (
    DEFAULT_LIVE_PIDS,
    DecodedPIDValue,
    get_pid_definition,
    list_decodable_pids,
)
from obdscanner.services.live_data_service import LiveDataService

try:
    import pyqtgraph as pg

    _HAS_PYQTGRAPH = True
except ImportError:
    pg = None
    _HAS_PYQTGRAPH = False

_CURVE_COLORS: tuple[str, ...] = (
    "#58a6ff",
    "#3fb950",
    "#f78166",
    "#d2a8ff",
    "#ffa657",
    "#79c0ff",
    "#e3b341",
    "#ff7b72",
)


class LiveDataPage(QWidget):
    """Real-time OBD-II Mode 01 monitoring with gauges, chart, table, and CSV export."""

    start_polling_requested = Signal(list, int)  # list[int] pids, target_cycle_ms
    pause_polling_requested = Signal(bool)  # True=pause, False=resume
    stop_polling_requested = Signal()

    def __init__(
        self,
        live_service: LiveDataService,
        theme: str = "dark",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._service = live_service
        self._theme = theme
        self._adapter_connected = False
        self._polling = False
        self._paused = False
        self._supported_pids: set[int] = set()
        self._curves: dict[int, Any] = {}
        self._gauge_pids: list[int] = list(DEFAULT_LIVE_PIDS)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(10)

        root.addWidget(
            PageHeader(
                "Live Data",
                "Phase 3 — Adaptive Mode 01 polling with radial gauges, real-time PyQtGraph "
                "charts, min/max/current table, and CSV export.",
            )
        )

        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("Target Cycle:"))
        self.cycle_spin = QSpinBox()
        self.cycle_spin.setRange(200, 5000)
        self.cycle_spin.setSingleStep(100)
        self.cycle_spin.setSuffix(" ms")
        self.cycle_spin.setValue(600)
        toolbar.addWidget(self.cycle_spin)

        self.btn_start = QPushButton("Start")
        self.btn_start.setObjectName("PrimaryButton")
        self.btn_start.setEnabled(False)
        self.btn_start.clicked.connect(self._on_start_clicked)

        self.btn_pause = QPushButton("Pause")
        self.btn_pause.setEnabled(False)
        self.btn_pause.clicked.connect(self._on_pause_clicked)

        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setObjectName("DangerButton")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.stop_polling_requested.emit)

        self.btn_clear = QPushButton("Clear")
        self.btn_clear.clicked.connect(self._on_clear_clicked)

        self.btn_export = QPushButton("Export CSV")
        self.btn_export.clicked.connect(self._on_export_csv)

        self.status_label = QLabel("Idle — connect adapter and select PIDs.")
        self.status_label.setObjectName("CardDetail")

        toolbar.addWidget(self.btn_start)
        toolbar.addWidget(self.btn_pause)
        toolbar.addWidget(self.btn_stop)
        toolbar.addWidget(self.btn_clear)
        toolbar.addWidget(self.btn_export)
        toolbar.addSpacing(8)
        toolbar.addWidget(self.status_label, 1)
        root.addLayout(toolbar)

        # Top gauges row
        gauges_layout = QGridLayout()
        gauges_layout.setSpacing(10)
        self._gauges: list[AnalogGaugeWidget] = []
        for idx, pid in enumerate(self._gauge_pids):
            defn = get_pid_definition(pid)
            gauge = AnalogGaugeWidget(
                title=defn.name if defn else f"PID 0x{pid:02X}",
                unit=defn.unit if defn else "",
                min_value=defn.min_value if defn else 0.0,
                max_value=defn.max_value if defn else 100.0,
                precision=defn.precision if defn else 0,
                theme=theme,
            )
            self._gauges.append(gauge)
            gauges_layout.addWidget(gauge, 0, idx)
        root.addLayout(gauges_layout)

        # Main splitter: left PID selector, right chart + table
        splitter = QSplitter(Qt.Orientation.Horizontal)

        pid_group = QGroupBox("Select PIDs")
        pid_layout = QVBoxLayout(pid_group)
        self.pid_list = QListWidget()
        self.pid_list.setMinimumWidth(240)
        self._populate_pid_list()
        pid_layout.addWidget(self.pid_list)

        pid_btns = QHBoxLayout()
        btn_sel_default = QPushButton("Defaults")
        btn_sel_default.clicked.connect(self._select_default_pids)
        btn_sel_none = QPushButton("None")
        btn_sel_none.clicked.connect(self._clear_pid_selection)
        pid_btns.addWidget(btn_sel_default)
        pid_btns.addWidget(btn_sel_none)
        pid_layout.addLayout(pid_btns)
        splitter.addWidget(pid_group)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        # PyQtGraph real-time chart
        chart_group = QGroupBox("Real-Time Chart")
        chart_layout = QVBoxLayout(chart_group)
        if _HAS_PYQTGRAPH and pg is not None:
            self.plot_widget: Any = pg.PlotWidget()
            self.plot_widget.showGrid(x=True, y=True, alpha=0.25)
            self.plot_widget.addLegend(offset=(10, 10))
            self.plot_widget.setLabel("bottom", "Elapsed Time", units="s")
            self.plot_widget.setLabel("left", "Value")
            self.plot_widget.setMinimumHeight(200)
            chart_layout.addWidget(self.plot_widget)
        else:
            self.plot_widget = None
            fallback = QLabel(
                "PyQtGraph is not installed. Install with: pip install pyqtgraph"
            )
            fallback.setAlignment(Qt.AlignmentFlag.AlignCenter)
            chart_layout.addWidget(fallback)
        right_layout.addWidget(chart_group, 3)

        # Data table
        table_group = QGroupBox("Live Readings (Current / Min / Max)")
        table_layout = QVBoxLayout(table_group)
        self.data_table = QTableWidget(0, 9)
        self.data_table.setHorizontalHeaderLabels(
            ["PID", "Name", "Current", "Min", "Max", "Unit", "Extra", "ECU", "Samples / Err"]
        )
        self.data_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.data_table.setAlternatingRowColors(True)
        self.data_table.verticalHeader().setVisible(False)
        hdr = self.data_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for col in (2, 3, 4, 5, 6, 7, 8):
            hdr.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        table_layout.addWidget(self.data_table)
        right_layout.addWidget(table_group, 2)

        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        root.addWidget(splitter, 1)

        self._apply_chart_theme()

    def _populate_pid_list(self) -> None:
        self.pid_list.clear()
        for defn in list_decodable_pids():
            tag = " [ECU ✓]" if defn.pid in self._supported_pids else ""
            item = QListWidgetItem(f"0x{defn.pid:02X} — {defn.name} ({defn.unit}){tag}")
            item.setData(Qt.ItemDataRole.UserRole, defn.pid)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            checked = (
                defn.pid in DEFAULT_LIVE_PIDS
                if not self._supported_pids
                else (defn.pid in DEFAULT_LIVE_PIDS and defn.pid in self._supported_pids)
            )
            item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            self.pid_list.addItem(item)

    def set_supported_pids(self, pids: set[int]) -> None:
        """Annotate PID list with ECU-verified supported PIDs from Phase 2 scan."""
        self._supported_pids = set(pids)
        self._populate_pid_list()

    def selected_pids(self) -> list[int]:
        pids: list[int] = []
        for row in range(self.pid_list.count()):
            item = self.pid_list.item(row)
            if item is not None and item.checkState() == Qt.CheckState.Checked:
                pids.append(int(item.data(Qt.ItemDataRole.UserRole)))
        return pids

    def _select_default_pids(self) -> None:
        for row in range(self.pid_list.count()):
            item = self.pid_list.item(row)
            if item is None:
                continue
            pid = int(item.data(Qt.ItemDataRole.UserRole))
            want = pid in DEFAULT_LIVE_PIDS
            item.setCheckState(Qt.CheckState.Checked if want else Qt.CheckState.Unchecked)

    def _clear_pid_selection(self) -> None:
        for row in range(self.pid_list.count()):
            item = self.pid_list.item(row)
            if item is not None:
                item.setCheckState(Qt.CheckState.Unchecked)

    def set_adapter_connected(self, connected: bool) -> None:
        self._adapter_connected = connected
        if not connected:
            self._polling = False
            self._paused = False
        self._sync_buttons()

    def set_polling_state(self, polling: bool, paused: bool = False) -> None:
        self._polling = polling
        self._paused = paused
        self._sync_buttons()
        if polling and not paused:
            self.status_label.setText(
                f"Polling {len(self._gauge_pids)} active PID(s) | "
                f"{self._service.sample_count()} samples"
            )
        elif polling and paused:
            self.status_label.setText("Paused — click Resume to continue polling.")
        else:
            self.status_label.setText(
                f"Stopped — {self._service.sample_count()} sample(s) recorded."
            )

    def _sync_buttons(self) -> None:
        self.btn_start.setEnabled(self._adapter_connected and not self._polling)
        self.btn_pause.setEnabled(self._polling)
        self.btn_pause.setText("Resume" if self._paused else "Pause")
        self.btn_stop.setEnabled(self._polling)
        self.pid_list.setEnabled(not self._polling)
        self.cycle_spin.setEnabled(not self._polling)

    def _on_start_clicked(self) -> None:
        pids = self.selected_pids()
        if not pids:
            QMessageBox.information(
                self, "No PIDs Selected", "Select at least one Mode 01 PID to monitor."
            )
            return
        self._configure_gauges(pids)
        self.start_polling_requested.emit(pids, int(self.cycle_spin.value()))

    def _on_pause_clicked(self) -> None:
        self.pause_polling_requested.emit(not self._paused)

    def _on_clear_clicked(self) -> None:
        self._service.reset()
        self.data_table.setRowCount(0)
        for gauge in self._gauges:
            gauge.set_value(None)
        if self.plot_widget is not None:
            for curve in self._curves.values():
                curve.setData([], [])
            self.plot_widget.clear()
            self._curves.clear()
        self.status_label.setText("Cleared live data buffer.")

    def _configure_gauges(self, pids: list[int]) -> None:
        chosen = pids[:4]
        while len(chosen) < 4 and len(DEFAULT_LIVE_PIDS) > len(chosen):
            fallback = DEFAULT_LIVE_PIDS[len(chosen)]
            if fallback not in chosen:
                chosen.append(fallback)
            else:
                break
        self._gauge_pids = chosen
        for idx, gauge in enumerate(self._gauges):
            if idx < len(chosen):
                defn = get_pid_definition(chosen[idx])
                if defn is not None:
                    gauge.configure(
                        defn.name, defn.unit, defn.min_value, defn.max_value, defn.precision
                    )
            else:
                gauge.configure("—", "", 0.0, 100.0, 0)

    def handle_reading(self, reading: DecodedPIDValue) -> None:
        """Update buffer, gauges, chart curve, and table for a new reading."""
        sample = self._service.record(reading)

        if sample is not None and sample.pid in self._gauge_pids:
            idx = self._gauge_pids.index(sample.pid)
            self._gauges[idx].set_value(sample.value)

        if sample is not None and self.plot_widget is not None and pg is not None:
            curve = self._curves.get(sample.pid)
            if curve is None:
                color = _CURVE_COLORS[len(self._curves) % len(_CURVE_COLORS)]
                pen = pg.mkPen(color=color, width=2)
                curve = self.plot_widget.plot(name=f"{sample.name} ({sample.unit})", pen=pen)
                self._curves[sample.pid] = curve
            xs, ys = self._service.series_snapshot(sample.pid)
            curve.setData(xs, ys)

        self._refresh_table()
        self.status_label.setText(
            f"{'Paused' if self._paused else 'Live'} — "
            f"{self._service.sample_count()} sample(s) recorded"
        )

    def _refresh_table(self) -> None:
        stats = self._service.stats_snapshot()
        self.data_table.setRowCount(len(stats))
        for row, st in enumerate(stats):
            self.data_table.setItem(row, 0, QTableWidgetItem(f"0x{st.pid:02X}"))
            self.data_table.setItem(row, 1, QTableWidgetItem(st.name))
            self.data_table.setItem(row, 2, QTableWidgetItem(st.format_num(st.current)))
            self.data_table.setItem(row, 3, QTableWidgetItem(st.format_num(st.min_value)))
            self.data_table.setItem(row, 4, QTableWidgetItem(st.format_num(st.max_value)))
            self.data_table.setItem(row, 5, QTableWidgetItem(st.unit))
            self.data_table.setItem(row, 6, QTableWidgetItem(st.extra_text or "—"))
            self.data_table.setItem(row, 7, QTableWidgetItem(st.last_ecu))
            self.data_table.setItem(
                row, 8, QTableWidgetItem(f"{st.sample_count} / {st.error_count}")
            )

    def _on_export_csv(self) -> None:
        if self._service.sample_count() == 0:
            QMessageBox.information(
                self, "No Data", "Record at least one live data sample before exporting CSV."
            )
            return
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Export Live Data CSV",
            "live_data.csv",
            "CSV Files (*.csv)",
        )
        if not filename:
            return
        try:
            count = self._service.export_csv(Path(filename))
            self.status_label.setText(f"Exported {count} sample(s) to {Path(filename).name}.")
        except OSError as exc:
            QMessageBox.critical(self, "Export Failed", f"Could not export CSV:\n{exc}")

    def set_theme(self, theme: str) -> None:
        self._theme = "light" if theme == "light" else "dark"
        for gauge in self._gauges:
            gauge.set_theme(self._theme)
        self._apply_chart_theme()

    def _apply_chart_theme(self) -> None:
        if self.plot_widget is None:
            return
        is_light = self._theme == "light"
        bg = "#ffffff" if is_light else "#0d1117"
        fg = "#1f2328" if is_light else "#e6edf3"
        self.plot_widget.setBackground(bg)
        for axis_name in ("bottom", "left"):
            axis = self.plot_widget.getAxis(axis_name)
            axis.setPen(fg)
            axis.setTextPen(fg)
