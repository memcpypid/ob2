"""Application settings page for theme, serial timeouts, and ELM327 init options."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from obdscanner.config import AppConfig
from obdscanner.gui.widgets.status_widgets import PageHeader
from obdscanner.utils.exceptions import ConfigurationError


class SettingsPage(QWidget):
    """Edit and save persistent JSON configuration."""

    settings_saved = Signal(object)  # AppConfig
    theme_changed = Signal(str)

    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = config

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            PageHeader(
                "Settings",
                "Configure theme, serial communication timeouts, "
                "and ELM327 initialization behavior.",
            )
        )

        # Appearance
        ui_group = QGroupBox("Appearance & Logging")
        ui_form = QFormLayout(ui_group)
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Dark Theme", "dark")
        self.theme_combo.addItem("Light Theme", "light")
        self.theme_combo.setCurrentIndex(0 if config.ui.theme == "dark" else 1)
        self.theme_combo.currentIndexChanged.connect(
            lambda: self.theme_changed.emit(str(self.theme_combo.currentData()))
        )
        ui_form.addRow("Theme:", self.theme_combo)

        self.max_logs_spin = QSpinBox()
        self.max_logs_spin.setRange(100, 100_000)
        self.max_logs_spin.setSingleStep(500)
        self.max_logs_spin.setValue(config.ui.max_log_entries)
        ui_form.addRow("Max Log Entries:", self.max_logs_spin)
        root.addWidget(ui_group)

        # Serial
        serial_group = QGroupBox("Serial Communication")
        serial_form = QFormLayout(serial_group)

        self.read_timeout_spin = QDoubleSpinBox()
        self.read_timeout_spin.setRange(0.2, 30.0)
        self.read_timeout_spin.setSingleStep(0.5)
        self.read_timeout_spin.setSuffix(" s")
        self.read_timeout_spin.setValue(config.serial.read_timeout)
        serial_form.addRow("Read Timeout:", self.read_timeout_spin)

        self.reset_timeout_spin = QDoubleSpinBox()
        self.reset_timeout_spin.setRange(0.5, 30.0)
        self.reset_timeout_spin.setSingleStep(0.5)
        self.reset_timeout_spin.setSuffix(" s")
        self.reset_timeout_spin.setValue(config.serial.reset_timeout)
        serial_form.addRow("ATZ Reset Timeout:", self.reset_timeout_spin)

        self.reconnect_attempts_spin = QSpinBox()
        self.reconnect_attempts_spin.setRange(0, 10)
        self.reconnect_attempts_spin.setValue(config.serial.reconnect_attempts)
        serial_form.addRow("Reconnect Attempts:", self.reconnect_attempts_spin)
        root.addWidget(serial_group)

        # ELM327 Init
        elm_group = QGroupBox("ELM327 Initialization Sequence")
        elm_layout = QVBoxLayout(elm_group)
        self.chk_atz = QCheckBox("Send ATZ (reset adapter on connect)")
        self.chk_atz.setChecked(config.elm327.enable_reset_atz)
        self.chk_ate0 = QCheckBox("Send ATE0 (disable echo)")
        self.chk_ate0.setChecked(config.elm327.disable_echo_ate0)
        self.chk_atl0 = QCheckBox("Send ATL0 (disable linefeeds)")
        self.chk_atl0.setChecked(config.elm327.disable_linefeeds_atl0)
        self.chk_ats0 = QCheckBox("Send ATS0 (disable spaces)")
        self.chk_ats0.setChecked(config.elm327.disable_spaces_ats0)
        self.chk_ath1 = QCheckBox("Send ATH1 (show ECU headers; off sends ATH0)")
        self.chk_ath1.setChecked(config.elm327.show_headers_ath1)
        self.chk_probe = QCheckBox("Probe safe CAN capability (ATCS)")
        self.chk_probe.setChecked(config.elm327.probe_capabilities)

        at_row = QFormLayout()
        self.adaptive_combo = QComboBox()
        self.adaptive_combo.addItem("ATAT0 — Off", 0)
        self.adaptive_combo.addItem("ATAT1 — Auto 1 (recommended)", 1)
        self.adaptive_combo.addItem("ATAT2 — Auto 2 (aggressive)", 2)
        self.adaptive_combo.setCurrentIndex(config.elm327.adaptive_timing_mode)
        at_row.addRow("Adaptive Timing:", self.adaptive_combo)

        for chk in (
            self.chk_atz,
            self.chk_ate0,
            self.chk_atl0,
            self.chk_ats0,
            self.chk_ath1,
            self.chk_probe,
        ):
            elm_layout.addWidget(chk)
        elm_layout.addLayout(at_row)
        root.addWidget(elm_group)

        btn_row = QHBoxLayout()
        btn_save = QPushButton("Save Settings")
        btn_save.setObjectName("PrimaryButton")
        btn_save.clicked.connect(self._save)
        btn_row.addWidget(btn_save)
        btn_row.addStretch(1)
        root.addLayout(btn_row)
        root.addStretch(1)

    def _save(self) -> None:
        self._config.ui.theme = str(self.theme_combo.currentData())
        self._config.ui.max_log_entries = int(self.max_logs_spin.value())
        self._config.serial.read_timeout = float(self.read_timeout_spin.value())
        self._config.serial.reset_timeout = float(self.reset_timeout_spin.value())
        self._config.serial.reconnect_attempts = int(self.reconnect_attempts_spin.value())
        self._config.elm327.enable_reset_atz = self.chk_atz.isChecked()
        self._config.elm327.disable_echo_ate0 = self.chk_ate0.isChecked()
        self._config.elm327.disable_linefeeds_atl0 = self.chk_atl0.isChecked()
        self._config.elm327.disable_spaces_ats0 = self.chk_ats0.isChecked()
        self._config.elm327.show_headers_ath1 = self.chk_ath1.isChecked()
        self._config.elm327.probe_capabilities = self.chk_probe.isChecked()
        self._config.elm327.adaptive_timing_mode = int(self.adaptive_combo.currentData())

        try:
            self._config.validate()
        except ConfigurationError as exc:
            QMessageBox.warning(self, "Invalid Settings", str(exc))
            return

        self.settings_saved.emit(self._config)
        QMessageBox.information(self, "Settings Saved", "Configuration updated successfully.")

