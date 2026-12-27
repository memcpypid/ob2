"""Unit/widget tests for multi-style AnalogGaugeWidget and dynamic LiveDataPage cluster."""

from __future__ import annotations

import os
from datetime import datetime, timezone

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from obdscanner.gui.live_data import LiveDataPage  # noqa: E402
from obdscanner.gui.widgets.gauge_widget import AnalogGaugeWidget, GaugeStyle  # noqa: E402
from obdscanner.obd2.pid_decoder import DecodedPIDValue  # noqa: E402
from obdscanner.services.live_data_service import LiveDataService  # noqa: E402


@pytest.fixture(scope="module")
def qt_app() -> QApplication:
    existing = QApplication.instance()
    if isinstance(existing, QApplication):
        return existing
    return QApplication([])


def test_analog_gauge_styles_and_minmax_tracking(qt_app: QApplication) -> None:
    del qt_app
    gauge = AnalogGaugeWidget(
        title="Engine RPM",
        unit="rpm",
        min_value=0.0,
        max_value=8000.0,
        precision=0,
        theme="dark",
        style=GaugeStyle.DIAL,
    )
    assert gauge.gauge_style == GaugeStyle.DIAL

    gauge.set_value(1200.0)
    gauge.set_value(3500.0)
    gauge.set_value(900.0)
    assert gauge._min_seen == 900.0
    assert gauge._max_seen == 3500.0

    for style in (GaugeStyle.ARC, GaugeStyle.DIGITAL, GaugeStyle.DIAL):
        gauge.set_style(style)
        assert gauge.gauge_style == style
        for theme in ("dark", "light"):
            gauge.set_theme(theme)
            pm = gauge.grab()
            assert not pm.isNull()

    gauge.reset_value()
    assert gauge._value is None
    assert gauge._min_seen is None
    assert gauge._max_seen is None


def test_live_data_dynamic_gauges_more_than_four_and_style_switch(qt_app: QApplication) -> None:
    del qt_app
    svc = LiveDataService()
    page = LiveDataPage(svc, theme="dark")
    page.resize(1280, 820)

    # Default is 4 core PIDs
    assert page.gauge_count() == 4

    # 8-gauge preset must render 8 gauges (not capped at 4)
    page._apply_pid_preset((0x0C, 0x0D, 0x05, 0x11, 0x04, 0x0F, 0x0B, 0x42))
    assert page.gauge_count() == 8

    # Receiving a reading for an unselected PID dynamically adds a 9th gauge
    now = datetime.now(timezone.utc)
    page.handle_reading(
        DecodedPIDValue(
            pid=0x10,
            name="MAF Air Flow Rate",
            value=8.4,
            unit="g/s",
            raw_bytes=b"\x03\x48",
            ecu_address="7E8",
            timestamp=now,
            precision=2,
        )
    )
    assert page.gauge_count() == 9

    # Style switching syncs combo box and all child gauges
    page.set_gauge_style(GaugeStyle.ARC)
    assert page.style_combo.currentData() == GaugeStyle.ARC.value
    page.set_gauge_style(GaugeStyle.DIGITAL)
    assert page.style_combo.currentData() == GaugeStyle.DIGITAL.value
    page.set_gauge_style(GaugeStyle.DIAL)
    assert page.style_combo.currentData() == GaugeStyle.DIAL.value

    # Clear resets values & table
    page._on_clear_clicked()
    assert svc.sample_count() == 0
    page.close()

