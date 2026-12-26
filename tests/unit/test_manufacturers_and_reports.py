"""Unit tests for Phase 6 ManufacturerRegistry and Phase 7 ReportService."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from obdscanner.adapter.base import AdapterInfo, ProtocolInfo, VoltageReading, VoltageStatus
from obdscanner.manufacturers.base import (
    ExtendedPIDSpec,
    ManufacturerPlugin,
    PluginCatalog,
    PluginMetadata,
)
from obdscanner.manufacturers.registry import ManufacturerRegistry
from obdscanner.obd2.dtc_manager import DTCStatusType, build_dtc_record
from obdscanner.obd2.services.mode09 import VehicleInfoReport
from obdscanner.obd2.vin_decoder import validate_vin
from obdscanner.services.live_data_service import PIDStats
from obdscanner.services.report_service import DiagnosticReportData, ReportService
from obdscanner.utils.exceptions import ValidationError


class _DummyReadOnlyPlugin(ManufacturerPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="example-ro",
            manufacturer="Example Motors",
            version="0.1.0",
            description="Sample read-only plugin for testing.",
            wmi_prefixes=("1HG",),
            read_only=True,
            verified_on_hardware=False,
        )

    def catalog(self) -> PluginCatalog:
        return PluginCatalog(
            extended_pids=[ExtendedPIDSpec("22", "1234", "Sample Temp", "°C")],
        )


class _DummyWritePlugin(ManufacturerPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="unsafe-write",
            manufacturer="Unsafe",
            version="0.1.0",
            description="Should be rejected.",
            read_only=False,
        )

    def catalog(self) -> PluginCatalog:
        return PluginCatalog()


def test_manufacturer_registry_lifecycle_and_safety() -> None:
    registry = ManufacturerRegistry()
    assert registry.count() == 0

    plugin = _DummyReadOnlyPlugin()
    registry.register(plugin)
    assert registry.count() == 1
    assert registry.get("example-ro") is plugin
    assert len(registry.find_by_wmi("1HG")) == 1
    assert registry.find_by_wmi("XYZ") == []

    # Duplicate registration rejected
    with pytest.raises(ValidationError):
        registry.register(plugin)

    # Non-read-only plugins rejected
    with pytest.raises(ValidationError):
        registry.register(_DummyWritePlugin())

    assert registry.unregister("example-ro") is True
    assert registry.unregister("example-ro") is False
    assert registry.count() == 0


def test_report_service_exports_json_markdown_and_html(tmp_path: Path) -> None:
    data = DiagnosticReportData(
        adapter_info=AdapterInfo(
            port="/dev/ttyUSB0",
            baudrate=38400,
            firmware_version="ELM327 v1.5",
            protocol=ProtocolInfo("0", "ISO 15765-4 (CAN 11/500)", True, "CAN", "0"),
            voltage=VoltageReading(
                0.0,
                "0.0V",
                VoltageStatus.NEEDS_VERIFICATION,
                "Verification required.",
            ),
            warnings=["0.0V reported — verification required."],
        ),
        vehicle_info=VehicleInfoReport(vin=validate_vin("1HGCM82633A004352")),
        dtcs=[build_dtc_record("P0301", DTCStatusType.STORED, "7E8")],
        live_stats=[
            PIDStats(
                pid=0x0C,
                name="Engine RPM",
                unit="rpm",
                precision=0,
                current=850.0,
                min_value=780.0,
                max_value=1400.0,
                sample_count=10,
            )
        ],
        notes="Test report <script>alert(1)</script>",
    )

    svc = ReportService()
    j_path = tmp_path / "report.json"
    m_path = tmp_path / "report.md"
    h_path = tmp_path / "report.html"

    svc.export_json(j_path, data)
    svc.export_markdown(m_path, data)
    svc.export_html(h_path, data)

    parsed = json.loads(j_path.read_text(encoding="utf-8"))
    assert parsed["adapter"]["firmware_version"] == "ELM327 v1.5"
    assert parsed["vehicle_info"]["vin"] == "1HGCM82633A004352"
    assert parsed["dtcs"][0]["description"] == "Unknown DTC"

    md = m_path.read_text(encoding="utf-8")
    assert "ELM327 v1.5" in md
    assert "P0301" in md
    assert "Engine RPM" in md

    html_text = h_path.read_text(encoding="utf-8")
    assert "<script>" not in html_text  # Escaped safely
    assert "&lt;script&gt;" in html_text

