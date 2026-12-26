"""Unit tests for SAE J1979 PID decoding, PIDManager, scheduler, and LiveDataService."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.obd2.pid_decoder import DecodedPIDValue, decode_mode01_pid
from obdscanner.obd2.pid_manager import PIDManager
from obdscanner.protocols.protocol_manager import ProtocolManager
from obdscanner.services.live_data_service import AdaptivePollScheduler, LiveDataService
from tests.conftest import MockELM327Transport
from tests.fixtures.elm327_responses import RAW_NO_DATA


@pytest.mark.parametrize(
    ("pid", "payload", "expected"),
    [
        (0x04, b"\x80", 128 * 100.0 / 255.0),  # Engine load ~50.2%
        (0x05, b"\x82", 90.0),  # Coolant temp 130 - 40 = 90°C
        (0x06, b"\x80", 0.0),  # STFT Bank 1 = 0%
        (0x07, b"\x90", 12.5),  # LTFT Bank 1 = +12.5%
        (0x0A, b"\x64", 300.0),  # Fuel pressure 100 * 3 = 300 kPa
        (0x0B, b"\x23", 35.0),  # MAP = 35 kPa
        (0x0C, b"\x0C\x80", 800.0),  # RPM = 3200 / 4 = 800 rpm
        (0x0D, b"\x50", 80.0),  # Speed = 80 km/h
        (0x0E, b"\x94", 10.0),  # Timing advance = 148/2 - 64 = 10°
        (0x0F, b"\x46", 30.0),  # Intake air temp = 70 - 40 = 30°C
        (0x10, b"\x01\x90", 4.0),  # MAF = 400 / 100 = 4.0 g/s
        (0x11, b"\xFF", 100.0),  # Throttle = 100%
        (0x42, b"\x36\xB0", 14.0),  # Control module voltage = 14000 / 1000 = 14.0V
        (0x5E, b"\x00\x28", 2.0),  # Fuel rate = 40 / 20 = 2.0 L/h
    ],
)
def test_decode_mode01_pid_sae_j1979_formulas(
    pid: int,
    payload: bytes,
    expected: float,
) -> None:
    res = decode_mode01_pid(pid, payload, ecu_address="7E8")
    assert res.is_error is False
    assert res.value is not None
    assert res.value == pytest.approx(expected, rel=1e-4)


def test_decode_o2_sensor_voltage_and_stft() -> None:
    res = decode_mode01_pid(0x14, bytes([100, 128]))
    assert res.is_error is False
    assert res.value == pytest.approx(0.5)
    assert "+0.0%" in res.extra_text

    res_na = decode_mode01_pid(0x14, bytes([120, 0xFF]))
    assert res_na.extra_text == "STFT: N/A"


def test_decode_truncated_or_unknown_pid_fails_gracefully() -> None:
    trunc = decode_mode01_pid(0x0C, b"\x0C")
    assert trunc.is_error is True
    assert "Truncated" in trunc.error_message

    unk = decode_mode01_pid(0xEE, b"\x01")
    assert unk.is_error is True
    assert "No SAE J1979 decoder" in unk.error_message


def test_pid_manager_reads_single_and_handles_no_data() -> None:
    transport = MockELM327Transport(
        responses={
            "ATSP6": b"OK\r\r>",
            "010C": b"7E8 04 41 0C 0F A0\r\r>",  # 4000 / 4 = 1000 rpm
            "010D": RAW_NO_DATA,
        }
    )
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)
    mgr.select_protocol("6")
    pm = PIDManager(mgr)

    rpm = pm.read_pid(0x0C)
    assert len(rpm) == 1
    assert rpm[0].is_error is False
    assert rpm[0].value == pytest.approx(1000.0)
    assert rpm[0].ecu_address == "7E8"

    speed = pm.read_pid(0x0D)
    assert len(speed) == 1
    assert speed[0].is_error is True


def test_adaptive_scheduler_round_robin_and_backoff() -> None:
    sched = AdaptivePollScheduler(
        pids=[0x0C, 0x0D],
        target_cycle_ms=600,
        min_request_gap_ms=50,
        max_consecutive_errors=2,
    )
    assert sched.next_pid() == 0x0C
    assert sched.next_pid() == 0x0D
    sched.record_outcome(0x0D, success=False, elapsed_ms=100.0)
    sched.record_outcome(0x0D, success=False, elapsed_ms=100.0)
    # 0x0D should now be skipped in favor of 0x0C
    assert sched.next_pid() == 0x0C
    assert sched.next_pid() == 0x0C
    assert sched.next_delay_ms(last_elapsed_ms=20.0) >= 50


def test_live_data_service_stats_bounded_and_csv_export(tmp_path: Path) -> None:
    svc = LiveDataService(max_samples=5, max_chart_points=3)
    ts = datetime(2026, 12, 27, 0, 0, 0, tzinfo=timezone.utc)
    for val in (700.0, 900.0, 1100.0, 800.0, 1200.0, 1000.0):
        svc.record(
            DecodedPIDValue(
                pid=0x0C,
                name="Engine RPM",
                value=val,
                unit="rpm",
                raw_bytes=b"\x00\x00",
                ecu_address="7E8",
                timestamp=ts,
                precision=0,
            )
        )
    svc.record(
        DecodedPIDValue(
            pid=0x0C,
            name="Engine RPM",
            value=None,
            unit="rpm",
            raw_bytes=b"",
            ecu_address="7E8",
            timestamp=ts,
            is_error=True,
            error_message="NO DATA",
        )
    )

    assert svc.sample_count() == 5
    xs, ys = svc.series_snapshot(0x0C)
    assert len(xs) == 3
    assert ys == [800.0, 1200.0, 1000.0]

    stats = svc.stats_snapshot()
    assert len(stats) == 1
    assert stats[0].min_value == 700.0
    assert stats[0].max_value == 1200.0
    assert stats[0].current == 1000.0
    assert stats[0].sample_count == 6
    assert stats[0].error_count == 1

    csv_path = tmp_path / "live.csv"
    written = svc.export_csv(csv_path)
    assert written == 5
    content = csv_path.read_text(encoding="utf-8")
    assert "timestamp_utc" in content
    assert "Engine RPM" in content

