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
                f"Version {__version__} — Phases 1–7 Complete (Fixture-Verified Release Candidate)",
            )
        )

        info_box = QGroupBox("Project Overview")
        info_layout = QVBoxLayout(info_box)
        info_label = QLabel(
            "Universal OBD2 Scanner is a modular Python + PySide6 desktop diagnostic application "
            "built on top of ELM327 USB-serial adapters.<br><br>"
            "<b>Implemented Scope (Phases 1–7):</b><br>"
            "• Cross-platform serial port enumeration &amp; auto-detection<br>"
            "• Thread-safe ELM327 command engine decoupled from PySerial<br>"
            "• Configurable initialization, capability probing &amp; voltage classification<br>"
            "• Raw TX/RX communication logging &amp; export (TXT / CSV / JSONL)<br>"
            "• Interactive AT Command Terminal with safety guardrails<br>"
            "• OBD-II Protocol Engine: ISO 15765-4 CAN (11/29-bit), ISO-TP reassembly, "
            "ISO 9141-2, ISO 14230 KWP2000, J1850 PWM/VPW, NRC 0x7F decoding<br>"
            "• ECU Scan page with 0100 validation probe &amp; Mode 01 supported PID discovery<br>"
            "• Live Data Engine: SAE J1979 PID decoder, adaptive polling scheduler, "
            "radial gauges, PyQtGraph line charts, min/max/current table &amp; CSV export<br>"
            "• DTC Diagnostics &amp; Readiness: Modes 02, 03, 07, 0A, Readiness (0101/0141), "
            "confirmed-only Mode 04 Clear DTC, SQLite database with migrations &amp; honest "
            "'Unknown DTC' fallback<br>"
            "• Advanced Diagnostics: Mode 05 (legacy O2), Mode 06 (On-board Monitoring Tests), "
            "Mode 09 (VIN with ISO 3779 check digit, CalID, CVN, ECU Name) &amp; Mode 08 guard<br>"
            "• Opt-in read-only Manufacturer Plugin Architecture<br>"
            "• Diagnostic History browser, JSON/Markdown/HTML Reports &amp; PyInstaller spec"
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

