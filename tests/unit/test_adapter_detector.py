"""Unit tests for ELM327 AdapterDetector."""

from __future__ import annotations

from obdscanner.adapter.adapter_detector import AdapterDetector
from obdscanner.adapter.base import SerialPortInfo
from tests.conftest import MockELM327Transport
from tests.fixtures.elm327_responses import ELM327_V15_CAN11_PROFILE


def test_detect_finds_adapter_at_matching_baudrate() -> None:
    ports = [
        SerialPortInfo(device="/dev/ttyS0", description="n/a", is_likely_elm327=False),
        SerialPortInfo(device="/dev/ttyUSB0", description="USB2.0-Serial", is_likely_elm327=True),
    ]

    def factory(port: str, baudrate: int, timeout: float) -> MockELM327Transport:
        if port == "/dev/ttyUSB0" and baudrate == 38400:
            return MockELM327Transport(
                port=port,
                baudrate=baudrate,
                responses=ELM327_V15_CAN11_PROFILE,
            )
        return MockELM327Transport(port=port, baudrate=baudrate, responses={"ATI": b"\r\r>"})

    progress: list[str] = []
    detector = AdapterDetector(
        transport_factory=factory,
        port_lister=lambda: ports,
        probe_timeout=0.5,
    )
    results = detector.detect(
        baudrates=[115200, 38400],
        only_likely_ports=True,
        progress_callback=progress.append,
    )

    assert len(results) == 1
    assert results[0].port == "/dev/ttyUSB0"
    assert results[0].baudrate == 38400
    assert results[0].firmware_version == "ELM327 v1.5"
    assert any("38400" in msg for msg in progress)


def test_detect_returns_empty_when_no_adapter_responds() -> None:
    ports = [SerialPortInfo(device="/dev/ttyUSB1", is_likely_elm327=True)]

    def factory(port: str, baudrate: int, timeout: float) -> MockELM327Transport:
        return MockELM327Transport(port=port, baudrate=baudrate, fail_open=True)

    detector = AdapterDetector(transport_factory=factory, port_lister=lambda: ports)
    assert detector.detect(baudrates=[38400]) == []

