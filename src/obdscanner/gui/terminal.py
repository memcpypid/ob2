"""AT Command Terminal page with raw TX/RX output, timestamps, copy, and log export."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QGuiApplication, QKeyEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from obdscanner.adapter.base import RawExchange
from obdscanner.gui.widgets.status_widgets import PageHeader
from obdscanner.services.logging_service import CommunicationLogService
from obdscanner.utils.exceptions import ValidationError
from obdscanner.utils.validators import validate_safe_terminal_command

_QUICK_COMMANDS = ("ATI", "AT@1", "ATDP", "ATDPN", "ATRV", "ATCS", "ATIGN", "ATZ")


class TerminalPage(QWidget):
    """Interactive ELM327 AT command terminal."""

    send_command_requested = Signal(str)

    def __init__(
        self,
        comm_log: CommunicationLogService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._comm_log = comm_log
        self._connected = False
        self._history: list[str] = []
        self._history_index = -1

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(10)

        root.addWidget(
            PageHeader(
                "AT Command Terminal",
                "Send manual ELM327 AT commands and inspect raw TX/RX responses with timestamps.",
            )
        )

        # Quick command chips
        chips_group = QGroupBox("Quick AT Commands")
        chips_layout = QHBoxLayout(chips_group)
        chips_layout.setSpacing(6)
        for cmd in _QUICK_COMMANDS:
            chip = QPushButton(cmd)
            chip.setObjectName("ChipButton")
            chip.clicked.connect(lambda _checked=False, c=cmd: self._submit_command(c))
            chips_layout.addWidget(chip)
        chips_layout.addStretch(1)
        root.addWidget(chips_group)

        # Terminal output
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText(
            "Connect to an ELM327 adapter and send AT commands (e.g. ATI, ATDP, ATRV)."
        )
        root.addWidget(self.output, 1)

        # Input row
        input_row = QHBoxLayout()
        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText("Enter AT command (e.g. ATI, AT@1, ATDP, ATRV)...")
        self.cmd_input.returnPressed.connect(self._on_send_clicked)
        self.cmd_input.installEventFilter(self)

        self.btn_send = QPushButton("Send")
        self.btn_send.setObjectName("PrimaryButton")
        self.btn_send.setEnabled(False)
        self.btn_send.clicked.connect(self._on_send_clicked)

        input_row.addWidget(self.cmd_input, 1)
        input_row.addWidget(self.btn_send)
        root.addLayout(input_row)

        # Toolbar row
        tools_row = QHBoxLayout()
        self.status_hint = QLabel("Disconnected — connect an adapter to send commands.")
        self.status_hint.setObjectName("CardDetail")
        btn_copy = QPushButton("Copy Output")
        btn_copy.clicked.connect(self._copy_output)
        btn_save = QPushButton("Save Log...")
        btn_save.clicked.connect(self._save_log)
        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(self.output.clear)

        tools_row.addWidget(self.status_hint, 1)
        tools_row.addWidget(btn_copy)
        tools_row.addWidget(btn_save)
        tools_row.addWidget(btn_clear)
        root.addLayout(tools_row)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.cmd_input and event.type() == QEvent.Type.KeyPress:
            key_event = event
            if isinstance(key_event, QKeyEvent):
                if key_event.key() == Qt.Key.Key_Up and self._history:
                    if self._history_index < len(self._history) - 1:
                        self._history_index += 1
                    self.cmd_input.setText(self._history[-(self._history_index + 1)])
                    return True
                if key_event.key() == Qt.Key.Key_Down and self._history:
                    if self._history_index > 0:
                        self._history_index -= 1
                        self.cmd_input.setText(self._history[-(self._history_index + 1)])
                    else:
                        self._history_index = -1
                        self.cmd_input.clear()
                    return True
        return super().eventFilter(watched, event)

    def set_connected(self, connected: bool, busy: bool = False) -> None:
        self._connected = connected
        self.btn_send.setEnabled(connected and not busy)
        if connected:
            self.status_hint.setText(
                "Connected — read-only AT commands enabled (OBD-II Modes 04/08 blocked)."
            )
        else:
            self.status_hint.setText("Disconnected — connect an adapter to send commands.")

    def _on_send_clicked(self) -> None:
        text = self.cmd_input.text().strip()
        if not text:
            return
        if self._submit_command(text):
            self.cmd_input.clear()

    def _submit_command(self, raw_command: str) -> bool:
        if not self._connected:
            QMessageBox.information(
                self, "Not Connected", "Connect to an ELM327 adapter before sending AT commands."
            )
            return False

        try:
            normalized, needs_confirm, warning = validate_safe_terminal_command(raw_command)
        except ValidationError as exc:
            QMessageBox.warning(self, "Command Blocked", str(exc))
            return False

        if needs_confirm:
            reply = QMessageBox.warning(
                self,
                "Confirm Adapter Command",
                f"{warning}\n\nSend '{normalized}' anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return False

        if not self._history or self._history[-1] != normalized:
            self._history.append(normalized)
        self._history_index = -1

        self.send_command_requested.emit(normalized)
        return True

    def append_exchange(self, exchange: RawExchange) -> None:
        raw_rx_escaped = (
            exchange.raw_rx.decode("ascii", errors="replace")
            .replace("\r", "\\r")
            .replace("\n", "\\n")
        )
        block = (
            f"[{exchange.timestamp_iso}] >> {exchange.command}\n"
            f"  RAW RX : {raw_rx_escaped!r}\n"
            f"  PARSED : {exchange.cleaned_text or '(empty)'}\n"
            f"  STATUS : {exchange.status.value.upper()} ({exchange.elapsed_ms:.1f} ms)"
        )
        if exchange.error_message:
            block += f" — {exchange.error_message}"
        self.output.appendPlainText(block + "\n")

    def _copy_output(self) -> None:
        text = self.output.toPlainText()
        if text:
            QGuiApplication.clipboard().setText(text)
            self.status_hint.setText("Terminal output copied to clipboard.")

    def _save_log(self) -> None:
        filename, selected_filter = QFileDialog.getSaveFileName(
            self,
            "Save Communication Log",
            "elm327_log.txt",
            "Text Log (*.txt);;CSV Log (*.csv);;JSON Lines (*.jsonl)",
        )
        if not filename:
            return
        path = Path(filename)
        try:
            if selected_filter.startswith("CSV") or path.suffix.lower() == ".csv":
                self._comm_log.export_csv(path)
            elif selected_filter.startswith("JSON") or path.suffix.lower() == ".jsonl":
                self._comm_log.export_jsonl(path)
            else:
                self._comm_log.export_txt(path)
            self.status_hint.setText(f"Saved communication log to {path.name}.")
        except OSError as exc:
            QMessageBox.critical(self, "Save Failed", f"Could not save log file:\n{exc}")

