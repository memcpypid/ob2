"""About page describing version, safety boundaries, and compatibility disclaimer."""

from __future__ import annotations

from PySide6.QtWidgets import QGroupBox, QLabel, QVBoxLayout, QWidget

from obdscanner import __app_name__, __version__
from obdscanner.gui.widgets.status_widgets import PageHeader


class AboutPage(QWidget):
    """Application metadata, safety notice, and compatibility disclaimer."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        root.addWidget(
            PageHeader(
                f"About {__app_name__}",
                f"Version {__version__} — Phase 1 (ELM327 Communication Foundation)",
            )
        )

        info_box = QGroupBox("Project Overview")
        info_layout = QVBoxLayout(info_box)
        info_label = QLabel(
            "Universal OBD2 Scanner is a modular Python + PySide6 desktop diagnostic application "
            "built on top of ELM327 USB-serial adapters.<br><br>"
            "<b>Current Release Scope (Phase 1):</b><br>"
            "• Cross-platform serial port enumeration & auto-detection<br>"
            "• Thread-safe ELM327 command engine decoupled from PySerial<br>"
            "• Configurable initialization & capability probing<br>"
            "• Voltage classification (0.0V flagged as requiring verification)<br>"
            "• Raw TX/RX communication logging & export (TXT / CSV / JSONL)<br>"
            "• Interactive AT Command Terminal with safety guardrails"
        )
        info_label.setWordWrap(True)
        info_layout.addWidget(info_label)
        root.addWidget(info_box)

        safety_box = QGroupBox("Safety & Compatibility Notice")
        safety_layout = QVBoxLayout(safety_box)
        safety_label = QLabel(
            "• This software prioritizes read-only diagnostic operations.<br>"
            "• ECU coding, flashing, component actuation, transmission adaptation, service resets, "
            "and automatic DTC clearing are NOT performed.<br>"
            "• Vehicle compatibility is never guaranteed universally: support depends on vehicle "
            "model year, ECU, OBD-II protocol, adapter hardware, and firmware implementation.<br>"
            "• Many low-cost ELM327 v1.5 / v2.1 clones omit certain AT commands or protocols; "
            "this application probes adapter capabilities rather than assuming full support."
        )
        safety_label.setWordWrap(True)
        safety_layout.addWidget(safety_label)
        root.addWidget(safety_box)

        root.addStretch(1)

