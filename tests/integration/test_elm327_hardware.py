"""Opt-in hardware integration tests against a physical ELM327 USB adapter.

Run with:
    pytest --run-hardware tests/integration/test_elm327_hardware.py
"""

from __future__ import annotations

import os

import pytest

from obdscanner.adapter.base import ResponseStatus, VoltageStatus
from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.adapter.serial_transport import SerialTransport, list_serial_ports
from obdscanner.config import Elm327Settings

DEFAULT_PORT = os.getenv("OBD_TEST_PORT", "/dev/ttyUSB0")
DEFAULT_BAUD = int(os.getenv("OBD_TEST_BAUD", "38400"))


@pytest.mark.hardware
def test_physical_elm327_port_enumeration() -> None:
    ports = list_serial_ports()
    devices = [p.device for p in ports]
    assert DEFAULT_PORT in devices, f"Expected {DEFAULT_PORT} in {devices}"


@pytest.mark.hardware
def test_physical_elm327_initialize_and_identify() -> None:
    transport = SerialTransport(
        port=DEFAULT_PORT,
        baudrate=DEFAULT_BAUD,
        read_timeout=3.0,
        write_timeout=3.0,
        post_open_delay=0.5,
    )
    client = ELM327Client(transport, default_timeout=3.0, reset_timeout=4.0)
    try:
        client.connect(reconnect_attempts=1)
        info = client.initialize(Elm327Settings(post_reset_delay=1.5))

        assert info.firmware_version != "Unknown"
        assert info.capabilities.firmware_identified is True
        assert info.protocol is not None
        assert info.voltage is not None

        if info.voltage.volts is not None and info.voltage.volts <= 0.5:
            assert info.voltage.status == VoltageStatus.NEEDS_VERIFICATION

        # Verify manual AT command roundtrip
        ex = client.send_command("ATI")
        assert ex.status == ResponseStatus.DATA
        assert ex.cleaned_text != ""
    finally:
        client.disconnect()

