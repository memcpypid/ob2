"""Unit tests for ELM327Client initialization, capabilities, and error handling."""

from __future__ import annotations

import pytest

from obdscanner.adapter.base import RawExchange, ResponseStatus, VoltageStatus
from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.config import Elm327Settings
from obdscanner.utils.exceptions import AdapterInitializationError, SerialDisconnectedError
from tests.conftest import MockELM327Transport
from tests.fixtures.elm327_responses import (
    ELM327_CAN29_PROFILE,
    ELM327_ISO9141_PROFILE,
    ELM327_KWP2000_PROFILE,
    ELM327_V15_CAN11_PROFILE,
)


def test_initialize_v15_flags_zero_voltage_and_clone_note() -> None:
    transport = MockELM327Transport(responses=ELM327_V15_CAN11_PROFILE)
    recorded: list[RawExchange] = []
    client = ELM327Client(transport, on_exchange=recorded.append)
    client.connect()

    settings = Elm327Settings(post_reset_delay=0.0)
    info = client.initialize(settings)

    assert info.firmware_version == "ELM327 v1.5"
    assert info.device_description == "OBDII to RS232 Interpreter"
    assert info.is_likely_clone is True
    assert info.protocol is not None
    assert info.protocol.name == "ISO 15765-4 (CAN 11/500)"
    assert info.protocol.code == "0"
    assert info.voltage is not None
    assert info.voltage.volts == 0.0
    assert info.voltage.status == VoltageStatus.NEEDS_VERIFICATION
    assert info.capabilities.firmware_identified is True
    assert info.capabilities.echo_control is True
    assert info.capabilities.can_configuration is False  # ATCS returned '?'
    assert len(info.warnings) >= 2  # Clone note + 0.0V verification warning
    assert len(recorded) == len(info.init_steps)


def test_initialize_can29_normal_battery() -> None:
    transport = MockELM327Transport(responses=ELM327_CAN29_PROFILE)
    client = ELM327Client(transport)
    client.connect()

    info = client.initialize(Elm327Settings(post_reset_delay=0.0))

    assert info.firmware_version == "ELM327 v1.4b"
    assert info.is_likely_clone is False
    assert info.protocol is not None
    assert info.protocol.code == "7"
    assert info.protocol.is_auto is True
    assert info.voltage is not None
    assert info.voltage.status == VoltageStatus.NORMAL_ENGINE_OFF
    assert info.capabilities.can_configuration is True
    assert info.capabilities.voltage_sensing is True


def test_initialize_iso9141_charging_voltage() -> None:
    transport = MockELM327Transport(responses=ELM327_ISO9141_PROFILE)
    client = ELM327Client(transport)
    client.connect()

    info = client.initialize(Elm327Settings(post_reset_delay=0.0))
    assert info.protocol is not None
    assert info.protocol.name == "ISO 9141-2"
    assert info.voltage is not None
    assert info.voltage.status == VoltageStatus.NORMAL_CHARGING


def test_send_command_kwp2000_low_voltage() -> None:
    transport = MockELM327Transport(responses=ELM327_KWP2000_PROFILE)
    client = ELM327Client(transport)
    client.connect()

    ex = client.send_command("ATDP")
    assert ex.status == ResponseStatus.DATA
    assert "KWP" in ex.cleaned_text

    ex_v = client.send_command("ATRV")
    assert ex_v.cleaned_text == "11.2V"


def test_initialize_raises_when_ati_returns_empty() -> None:
    transport = MockELM327Transport(
        responses={"ATZ": b"\r\r>", "ATI": b"\r\r>", "ATE0": b"OK\r\r>"}
    )
    client = ELM327Client(transport)
    client.connect()

    with pytest.raises(AdapterInitializationError):
        client.initialize(Elm327Settings(post_reset_delay=0.0))


def test_send_command_while_disconnected_raises() -> None:
    transport = MockELM327Transport()
    client = ELM327Client(transport)

    with pytest.raises(SerialDisconnectedError):
        client.send_command("ATI")


def test_disconnect_mid_command_propagates() -> None:
    transport = MockELM327Transport(disconnect_on_command="ATRV")
    client = ELM327Client(transport)
    client.connect()

    with pytest.raises(SerialDisconnectedError):
        client.send_command("ATRV")
    assert client.is_connected is False

