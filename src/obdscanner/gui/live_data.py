"""Live Data page with dynamic multi-gauge grid, Dial/Arc/Digital styles & PyQtGraph."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from obdscanner.gui.widgets.gauge_widget import AnalogGaugeWidget, GaugeStyle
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
    "#56d4dd",
    "#a5d6ff",
)

_BASIC_PRESET_PIDS: tuple[int, ...] = (0x0C, 0x0D, 0x05, 0x11, 0x04, 0x0F, 0x0B, 0x42)


class LiveDataPage(QWidget):
    """Real-time Mode 01 monitor with dynamic unlimited gauges, Dial/Arc/Digital, & charts."""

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
        self._theme = "light" if theme == "light" else "dark"
        self._gauge_style = GaugeStyle.DIAL
        self._adapter_connected = False
        self._polling = False
        self._paused = False
        self._supported_pids: set[int] = set()
        self._curves: dict[int, Any] = {}
        self._gauges_by_pid: dict[int, AnalogGaugeWidget] = {}
        self._gauge_order: list[int] = []
        self._pid_colors: dict[int, str] = {}
        self._last_cols = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(8)

        root.addWidget(
            PageHeader(
                "Live Data",
                "Dynamic Mode 01 instrument cluster — unlimited PID gauges, Dial / Arc / Digital "
                "styles, real-time PyQtGraph charts, and CSV export.",
            )
        )

        # Toolbar row 1: Polling controls + Style & Layout selectors
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        toolbar.addWidget(QLabel("Cycle:"))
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

        toolbar.addWidget(self.btn_start)
        toolbar.addWidget(self.btn_pause)
        toolbar.addWidget(self.btn_stop)
        toolbar.addWidget(self.btn_clear)
        toolbar.addWidget(self.btn_export)

        toolbar.addSpacing(10)
        toolbar.addWidget(QLabel("Style:"))
        self.style_combo = QComboBox()
        self.style_combo.addItem("Radial Dial", GaugeStyle.DIAL.value)
        self.style_combo.addItem("Arc Gauge", GaugeStyle.ARC.value)
        self.style_combo.addItem("Digital Tile", GaugeStyle.DIGITAL.value)
        self.style_combo.currentIndexChanged.connect(self._on_style_changed)
        toolbar.addWidget(self.style_combo)

        toolbar.addWidget(QLabel("View:"))
        self.view_combo = QComboBox()
        self.view_combo.addItem("Split View", "split")
        self.view_combo.addItem("Cluster (Gauges Focus)", "gauges")
        self.view_combo.addItem("Charts & Table", "charts")
        self.view_combo.currentIndexChanged.connect(self._on_view_mode_changed)
        toolbar.addWidget(self.view_combo)

        toolbar.addStretch(1)
        root.addLayout(toolbar)

        self.status_label = QLabel("Idle — select any PIDs below and click Start.")
        self.status_label.setObjectName("CardDetail")
        root.addWidget(self.status_label)

        # Horizontal splitter: PID selector on left, gauges/chart/table on right
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)

        pid_group = QGroupBox("Select PIDs")
        pid_layout = QVBoxLayout(pid_group)
        self.pid_list = QListWidget()
        self.pid_list.setMinimumWidth(235)
        self.pid_list.itemChanged.connect(self._on_pid_check_changed)
        pid_layout.addWidget(self.pid_list)

        pid_btns = QHBoxLayout()
        btn_sel_default = QPushButton("4 Core")
        btn_sel_default.clicked.connect(lambda: self._apply_pid_preset(DEFAULT_LIVE_PIDS))
        btn_sel_8 = QPushButton("8 Cluster")
        btn_sel_8.clicked.connect(lambda: self._apply_pid_preset(_BASIC_PRESET_PIDS))
        btn_sel_none = QPushButton("None")
        btn_sel_none.clicked.connect(self._clear_pid_selection)
        pid_btns.addWidget(btn_sel_default)
        pid_btns.addWidget(btn_sel_8)
        pid_btns.addWidget(btn_sel_none)
        pid_layout.addLayout(pid_btns)
        self.main_splitter.addWidget(pid_group)

        # Right vertical splitter: scrollable gauge cluster on top, chart+table below
        self.content_splitter = QSplitter(Qt.Orientation.Vertical)

        self.gauge_scroll = QScrollArea()
        self.gauge_scroll.setWidgetResizable(True)
        self.gauge_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.gauge_scroll.setMinimumHeight(170)

        self.gauge_container = QWidget()
        self.gauge_grid = QGridLayout(self.gauge_container)
        self.gauge_grid.setContentsMargins(4, 4, 4, 4)
        self.gauge_grid.setSpacing(10)
        self.gauge_grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.gauge_scroll.setWidget(self.gauge_container)
        self.content_splitter.addWidget(self.gauge_scroll)

        # Lower panel: PyQtGraph chart + stats table
        self.lower_panel = QWidget()
        lower_layout = QVBoxLayout(self.lower_panel)
        lower_layout.setContentsMargins(0, 0, 0, 0)
        lower_layout.setSpacing(8)

        chart_group = QGroupBox("Real-Time Chart")
        chart_layout = QVBoxLayout(chart_group)
        if _HAS_PYQTGRAPH and pg is not None:
            self.plot_widget: Any = pg.PlotWidget()
            self.plot_widget.showGrid(x=True, y=True, alpha=0.25)
            self.plot_widget.addLegend(offset=(10, 10))
            self.plot_widget.setLabel("bottom", "Elapsed Time", units="s")
            self.plot_widget.setLabel("left", "Value")
            self.plot_widget.setMinimumHeight(150)
            chart_layout.addWidget(self.plot_widget)
        else:
            self.plot_widget = None
            fallback = QLabel("PyQtGraph is not installed. Install with: pip install pyqtgraph")
            fallback.setAlignment(Qt.AlignmentFlag.AlignCenter)
            chart_layout.addWidget(fallback)
        lower_layout.addWidget(chart_group, 3)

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
        lower_layout.addWidget(table_group, 2)

        self.content_splitter.addWidget(self.lower_panel)
        self.content_splitter.setStretchFactor(0, 3)
        self.content_splitter.setStretchFactor(1, 2)

        self.main_splitter.addWidget(self.content_splitter)
        self.main_splitter.setStretchFactor(0, 1)
        self.main_splitter.setStretchFactor(1, 4)
        root.addWidget(self.main_splitter, 1)

        self._populate_pid_list()
        self._apply_chart_theme()
        self._rebuild_gauges(self.selected_pids())

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        cols = self._compute_column_count()
        if cols != self._last_cols and self._gauge_order:
            self._relayout_gauges(cols)

    def _compute_column_count(self) -> int:
        avail = max(self.gauge_scroll.viewport().width(), 400)
        card_min = 205 if self._gauge_style == GaugeStyle.DIAL else 195
        return max(1, min(6, avail // card_min))

    def _color_for_pid(self, pid: int) -> str:
        color = self._pid_colors.get(pid)
        if color is None:
            color = _CURVE_COLORS[len(self._pid_colors) % len(_CURVE_COLORS)]
            self._pid_colors[pid] = color
        return color

    def _populate_pid_list(self) -> None:
        self.pid_list.blockSignals(True)
        self.pid_list.clear()
        for defn in list_decodable_pids():
            tag = " [ECU ✓]" if defn.pid in self._supported_pids else ""
            item = QListWidgetItem(f"0x{defn.pid:02X} — {defn.name} ({defn.unit}){tag}")
            item.setData(Qt.ItemDataRole.UserRole, defn.pid)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            checked = (
                defn.pid in DEFAULT_LIVE_PIDS
                if not self._supported_pids
                else (defn.pid in _BASIC_PRESET_PIDS and defn.pid in self._supported_pids)
            )
            item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            self.pid_list.addItem(item)
        self.pid_list.blockSignals(False)

    def set_supported_pids(self, pids: set[int]) -> None:
        """Annotate PID list with ECU-verified supported PIDs and refresh gauge grid."""
        self._supported_pids = set(pids)
        self._populate_pid_list()
        if not self._polling:
            self._rebuild_gauges(self.selected_pids())

    def selected_pids(self) -> list[int]:
        pids: list[int] = []
        for row in range(self.pid_list.count()):
            item = self.pid_list.item(row)
            if item is not None and item.checkState() == Qt.CheckState.Checked:
                pids.append(int(item.data(Qt.ItemDataRole.UserRole)))
        return pids

    def gauge_count(self) -> int:
        """Return current number of visible gauge widgets."""
        return len(self._gauges_by_pid)

    def _on_pid_check_changed(self, _item: QListWidgetItem) -> None:
        if not self._polling:
            pids = self.selected_pids()
            self._rebuild_gauges(pids)
            self.status_label.setText(
                f"{len(pids)} PID(s) selected — click Start to monitor."
                if pids
                else "No PIDs selected."
            )

    def _apply_pid_preset(self, preset: tuple[int, ...]) -> None:
        if self._polling:
            return
        self.pid_list.blockSignals(True)
        for row in range(self.pid_list.count()):
            item = self.pid_list.item(row)
            if item is None:
                continue
            pid = int(item.data(Qt.ItemDataRole.UserRole))
            allow = (not self._supported_pids) or (pid in self._supported_pids)
            want = pid in preset and allow
            item.setCheckState(Qt.CheckState.Checked if want else Qt.CheckState.Unchecked)
        self.pid_list.blockSignals(False)
        pids = self.selected_pids()
        self._rebuild_gauges(pids)
        self.status_label.setText(f"Preset applied — {len(pids)} gauge(s) ready.")

    def _clear_pid_selection(self) -> None:
        if self._polling:
            return
        self.pid_list.blockSignals(True)
        for row in range(self.pid_list.count()):
            item = self.pid_list.item(row)
            if item is not None:
                item.setCheckState(Qt.CheckState.Unchecked)
        self.pid_list.blockSignals(False)
        self._rebuild_gauges([])

    def _on_style_changed(self) -> None:
        style_val = str(self.style_combo.currentData())
        self.set_gauge_style(style_val)

    def set_gauge_style(self, style: GaugeStyle | str) -> None:
        """Switch all gauges live between Dial, Arc, and Digital Tile styles."""
        self._gauge_style = style if isinstance(style, GaugeStyle) else GaugeStyle(style)
        idx = self.style_combo.findData(self._gauge_style.value)
        if idx >= 0 and self.style_combo.currentIndex() != idx:
            self.style_combo.blockSignals(True)
            self.style_combo.setCurrentIndex(idx)
            self.style_combo.blockSignals(False)
        for gauge in self._gauges_by_pid.values():
            gauge.set_style(self._gauge_style)
        self._relayout_gauges(self._compute_column_count())

    def _on_view_mode_changed(self) -> None:
        mode = str(self.view_combo.currentData())
        if mode == "gauges":
            self.gauge_scroll.setVisible(True)
            self.lower_panel.setVisible(False)
        elif mode == "charts":
            self.gauge_scroll.setVisible(False)
            self.lower_panel.setVisible(True)
        else:
            self.gauge_scroll.setVisible(True)
            self.lower_panel.setVisible(True)
        self._relayout_gauges(self._compute_column_count())

    def _rebuild_gauges(self, pids: list[int]) -> None:
        # Remove old widgets from grid
        while self.gauge_grid.count():
            child = self.gauge_grid.takeAt(0)
            if child is not None:
                widget = child.widget()
                if widget is not None:
                    widget.hide()
                    widget.setParent(None)
                    widget.deleteLater()
        self._gauges_by_pid.clear()
        self._gauge_order = list(dict.fromkeys(pids))

        for pid in self._gauge_order:
            defn = get_pid_definition(pid)
            color = self._color_for_pid(pid)
            gauge = AnalogGaugeWidget(
                title=defn.name if defn else f"PID 0x{pid:02X}",
                unit=defn.unit if defn else "",
                min_value=defn.min_value if defn else 0.0,
                max_value=defn.max_value if defn else 100.0,
                precision=defn.precision if defn else 0,
                theme=self._theme,
                style=self._gauge_style,
                accent_color=color,
            )
            self._gauges_by_pid[pid] = gauge

        self._relayout_gauges(self._compute_column_count())

    def _relayout_gauges(self, cols: int) -> None:
        while self.gauge_grid.count():
            self.gauge_grid.takeAt(0)
        cols = max(1, cols)
        self._last_cols = cols
        for idx, pid in enumerate(self._gauge_order):
            gauge = self._gauges_by_pid.get(pid)
            if gauge is not None:
                self.gauge_grid.addWidget(gauge, idx // cols, idx % cols)
        for c in range(cols):
            self.gauge_grid.setColumnStretch(c, 1)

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
                f"Live — polling {len(self._gauge_order)} PID(s) | "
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
        self._rebuild_gauges(pids)
        self.start_polling_requested.emit(pids, int(self.cycle_spin.value()))

    def _on_pause_clicked(self) -> None:
        self.pause_polling_requested.emit(not self._paused)

    def _on_clear_clicked(self) -> None:
        self._service.reset()
        self.data_table.setRowCount(0)
        for gauge in self._gauges_by_pid.values():
            gauge.reset_value()
        if self.plot_widget is not None:
            for curve in self._curves.values():
                curve.setData([], [])
            self.plot_widget.clear()
            self._curves.clear()
        self.status_label.setText("Cleared live data buffer.")

    def handle_reading(self, reading: DecodedPIDValue) -> None:
        """Update buffer, matching dynamic gauge, chart curve, and table."""
        sample = self._service.record(reading)

        if sample is not None:
            gauge = self._gauges_by_pid.get(sample.pid)
            if gauge is None:
                # Dynamically add a gauge if a reading arrives for an untracked PID
                self._gauge_order.append(sample.pid)
                defn = get_pid_definition(sample.pid)
                gauge = AnalogGaugeWidget(
                    title=defn.name if defn else sample.name,
                    unit=defn.unit if defn else sample.unit,
                    min_value=defn.min_value if defn else 0.0,
                    max_value=defn.max_value if defn else max(100.0, sample.value * 1.5),
                    precision=defn.precision if defn else 1,
                    theme=self._theme,
                    style=self._gauge_style,
                    accent_color=self._color_for_pid(sample.pid),
                )
                self._gauges_by_pid[sample.pid] = gauge
                self._relayout_gauges(self._compute_column_count())
            gauge.set_value(sample.value)

        if sample is not None and self.plot_widget is not None and pg is not None:
            curve = self._curves.get(sample.pid)
            if curve is None:
                pen = pg.mkPen(color=self._color_for_pid(sample.pid), width=2)
                curve = self.plot_widget.plot(name=f"{sample.name} ({sample.unit})", pen=pen)
                self._curves[sample.pid] = curve
            xs, ys = self._service.series_snapshot(sample.pid)
            curve.setData(xs, ys)

        self._refresh_table()
        self.status_label.setText(
            f"{'Paused' if self._paused else 'Live'} — {len(self._gauge_order)} PID(s) | "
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
        for gauge in self._gauges_by_pid.values():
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
