"""Structured diagnostic report generation and export (JSON, Markdown, HTML)."""

from __future__ import annotations

import html
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from obdscanner import __app_name__, __version__
from obdscanner.adapter.base import AdapterInfo
from obdscanner.obd2.dtc_manager import DTCRecord
from obdscanner.obd2.freeze_frame import FreezeFrameSnapshot
from obdscanner.obd2.readiness import ReadinessReport
from obdscanner.obd2.services.mode09 import VehicleInfoReport
from obdscanner.services.live_data_service import PIDStats


@dataclass
class DiagnosticReportData:
    """In-memory snapshot used to render diagnostic reports."""

    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    adapter_info: AdapterInfo | None = None
    vehicle_info: VehicleInfoReport | None = None
    dtcs: list[DTCRecord] = field(default_factory=list)
    freeze_frame: FreezeFrameSnapshot | None = None
    readiness_reports: list[ReadinessReport] = field(default_factory=list)
    live_stats: list[PIDStats] = field(default_factory=list)
    notes: str = ""


class ReportService:
    """Builds and exports honest, structured diagnostic reports."""

    @staticmethod
    def to_dict(data: DiagnosticReportData) -> dict[str, Any]:
        adapter_dict: dict[str, Any] | None = None
        if data.adapter_info is not None:
            ai = data.adapter_info
            adapter_dict = {
                "port": ai.port,
                "baudrate": ai.baudrate,
                "firmware_version": ai.firmware_version,
                "device_description": ai.device_description,
                "is_likely_clone": ai.is_likely_clone,
                "protocol": (
                    {
                        "code": ai.protocol.code,
                        "name": ai.protocol.name,
                        "is_auto": ai.protocol.is_auto,
                    }
                    if ai.protocol
                    else None
                ),
                "voltage": (
                    {
                        "volts": ai.voltage.volts,
                        "raw": ai.voltage.raw_text,
                        "status": ai.voltage.status.value,
                        "message": ai.voltage.message,
                    }
                    if ai.voltage
                    else None
                ),
                "warnings": list(ai.warnings),
            }

        vehicle_dict: dict[str, Any] | None = None
        if data.vehicle_info is not None:
            vi = data.vehicle_info
            vehicle_dict = {
                "vin": vi.vin.normalized if vi.vin else None,
                "vin_valid_format": vi.vin.is_valid_format if vi.vin else None,
                "vin_check_digit_valid": vi.vin.check_digit_valid if vi.vin else None,
                "calibration_ids": vi.calibration_ids,
                "cvns": vi.cvns,
                "ecu_names": vi.ecu_names,
            }

        return {
            "application": __app_name__,
            "version": __version__,
            "generated_at_utc": data.generated_at.astimezone(timezone.utc).isoformat(
                timespec="seconds"
            ),
            "disclaimer": (
                "Compatibility and accuracy depend on vehicle ECU, protocol, adapter hardware, "
                "firmware version, and supported OBD-II services. "
                "Unknown DTCs are never fabricated."
            ),
            "adapter": adapter_dict,
            "vehicle_info": vehicle_dict,
            "dtcs": [
                {
                    "code": r.code,
                    "status": r.status_type.value,
                    "category": r.category,
                    "description": r.description,
                    "ecu": r.ecu_address,
                    "source": r.source,
                    "known_in_local_db": r.is_known,
                }
                for r in data.dtcs
            ],
            "freeze_frame": (
                {
                    "frame_number": data.freeze_frame.frame_number,
                    "trigger_dtc": data.freeze_frame.trigger_dtc,
                    "trigger_ecu": data.freeze_frame.trigger_ecu,
                    "values": [
                        {
                            "pid": f"0x{v.pid:02X}",
                            "name": v.name,
                            "value": v.value,
                            "unit": v.unit,
                        }
                        for v in data.freeze_frame.values
                    ],
                }
                if data.freeze_frame is not None
                else None
            ),
            "readiness": [
                {
                    "ecu": rep.ecu_address,
                    "mil_on": rep.mil_on,
                    "dtc_count": rep.dtc_count,
                    "ignition_type": rep.ignition_type,
                    "monitors": [
                        {
                            "name": m.name,
                            "cycle": m.cycle,
                            "supported": m.supported,
                            "status": m.status_label,
                        }
                        for m in rep.monitors
                    ],
                }
                for rep in data.readiness_reports
            ],
            "live_data_summary": [
                {
                    "pid": f"0x{s.pid:02X}",
                    "name": s.name,
                    "current": s.current,
                    "min": s.min_value,
                    "max": s.max_value,
                    "unit": s.unit,
                    "samples": s.sample_count,
                    "errors": s.error_count,
                }
                for s in data.live_stats
            ],
            "notes": data.notes,
        }

    def render_markdown(self, data: DiagnosticReportData) -> str:
        """Render diagnostic report as clean GitHub-Flavored Markdown."""
        payload = self.to_dict(data)
        lines: list[str] = [
            f"# {__app_name__} — Diagnostic Report",
            "",
            f"- **Version:** `{__version__}`",
            f"- **Generated (UTC):** `{payload['generated_at_utc']}`",
            "",
            f"> {payload['disclaimer']}",
            "",
        ]

        ai = data.adapter_info
        lines.append("## Adapter")
        if ai is not None:
            lines.extend(
                [
                    f"- **Port / Baudrate:** `{ai.port}` @ `{ai.baudrate}`",
                    f"- **Firmware:** `{ai.firmware_version}`",
                    f"- **Protocol:** `{ai.protocol.name if ai.protocol else 'Unknown'}`",
                    f"- **Voltage (ATRV):** `{ai.voltage.raw_text if ai.voltage else 'n/a'}` "
                    f"(`{ai.voltage.status.value if ai.voltage else 'unknown'}`)",
                ]
            )
            for w in ai.warnings:
                lines.append(f"- **Warning:** {w}")
        else:
            lines.append("- Not connected.")
        lines.append("")

        lines.append("## Vehicle Information (Mode 09)")
        vi = data.vehicle_info
        if vi is not None and vi.vin is not None:
            lines.append(f"- **VIN:** `{vi.vin.normalized}` ({vi.vin.validation_note})")
        else:
            lines.append("- No Mode 09 VIN recorded in this session.")
        lines.append("")

        lines.append("## Diagnostic Trouble Codes (DTC)")
        if data.dtcs:
            lines.append("| Code | Status | Category | Description | ECU |")
            lines.append("|---|---|---|---|---|")
            for r in data.dtcs:
                lines.append(
                    f"| `{r.code}` | {r.status_type.value} | {r.category} | "
                    f"{r.description} | `{r.ecu_address}` |"
                )
        else:
            lines.append("- No DTCs recorded in this session.")
        lines.append("")

        if data.live_stats:
            lines.append("## Live Data Summary")
            lines.append("| PID | Name | Current | Min | Max | Unit | Samples |")
            lines.append("|---|---|---:|---:|---:|---|---:|")
            for s in data.live_stats:
                lines.append(
                    f"| `0x{s.pid:02X}` | {s.name} | {s.format_num(s.current)} | "
                    f"{s.format_num(s.min_value)} | {s.format_num(s.max_value)} | "
                    f"{s.unit} | {s.sample_count} |"
                )
            lines.append("")

        if data.notes.strip():
            lines.extend(["## Notes", data.notes.strip(), ""])

        return "\n".join(lines)

    def render_html(self, data: DiagnosticReportData) -> str:
        """Render diagnostic report as self-contained safe HTML (escaped)."""
        md_escaped = html.escape(self.render_markdown(data))
        return (
            "<!DOCTYPE html>\n"
            "<html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<title>{html.escape(__app_name__)} Diagnostic Report</title>"
            "<style>"
            "body{font-family:system-ui,-apple-system,sans-serif;max-width:900px;"
            "margin:2rem auto;padding:0 1rem;color:#1f2328;background:#f6f8fa;}"
            "pre{background:#fff;border:1px solid #d0d7de;border-radius:8px;"
            "padding:1.25rem;overflow-x:auto;white-space:pre-wrap;line-height:1.45;}"
            "</style></head><body>"
            f"<h1>{html.escape(__app_name__)} — Diagnostic Report</h1>"
            f"<pre>{md_escaped}</pre>"
            "</body></html>\n"
        )

    def export_json(self, path: Path, data: DiagnosticReportData) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(data), indent=2) + "\n", encoding="utf-8")

    def export_markdown(self, path: Path, data: DiagnosticReportData) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.render_markdown(data), encoding="utf-8")

    def export_html(self, path: Path, data: DiagnosticReportData) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.render_html(data), encoding="utf-8")
