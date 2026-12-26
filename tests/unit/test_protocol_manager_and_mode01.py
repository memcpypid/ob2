"""Unit tests for ProtocolManager discovery, NRC decoding, and Mode 01 PID discovery."""

from __future__ import annotations

import pytest

from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.obd2.services.mode01 import Mode01Service, decode_supported_pid_bitmap
from obdscanner.protocols.base import ECUConnectionState
from obdscanner.protocols.protocol_manager import ProtocolManager
from obdscanner.utils.exceptions import ValidationError
from tests.conftest import MockELM327Transport
from tests.fixtures.elm327_responses import (
    CAN11_ATH1_0100,
    CAN11_ATH1_0140,
    CAN11_ATH1_COMPACT_0120,
    CAN11_ATH1_MULTI_ECU_0100,
    CAN11_ATH1_NRC_12,
    RAW_BUS_INIT_ERROR,
    RAW_NO_DATA,
)


def test_decode_supported_pid_bitmap_exact() -> None:
    # BE 1F A8 13 -> classic SAE J1979 example
    pids = decode_supported_pid_bitmap(0x00, bytes.fromhex("BE1FA813"))
    assert 0x01 in pids  # MSB
    assert 0x0C in pids  # RPM
    assert 0x0D in pids  # Speed
    assert 0x05 in pids  # Coolant temp
    assert 0x20 in pids  # LSB continuation bit
    assert 0x02 not in pids


def test_protocol_discovery_verifies_can11_ecu() -> None:
    responses = {
        "ATSP0": b"OK\r\r>",
        "0100": CAN11_ATH1_0100,
        "ATDP": b"AUTO, ISO 15765-4 (CAN 11/500)\r\r>",
        "ATDPN": b"A6\r\r>",
    }
    transport = MockELM327Transport(responses=responses)
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)

    disc = mgr.discover_protocol(preferred_code="0")
    assert disc.verified_by_ecu is True
    assert disc.ecu_state == ECUConnectionState.CONNECTED
    assert disc.protocol.code == "6"
    assert disc.ecu_addresses == ["7E8"]


def test_protocol_discovery_handles_no_data_and_bus_init_error() -> None:
    for err_raw in (RAW_NO_DATA, RAW_BUS_INIT_ERROR):
        transport = MockELM327Transport(
            responses={
                "ATSP0": b"OK\r\r>",
                "0100": err_raw,
                "ATDP": b"ISO 15765-4 (CAN 11/500)\r\r>",
                "ATDPN": b"0\r\r>",
            }
        )
        client = ELM327Client(transport)
        client.connect()
        mgr = ProtocolManager(client)
        disc = mgr.discover_protocol(preferred_code="0")
        assert disc.verified_by_ecu is False
        assert disc.ecu_state == ECUConnectionState.NOT_RESPONDING
        assert disc.warnings


def test_nrc_negative_response_is_decoded() -> None:
    transport = MockELM327Transport(
        responses={"ATSP6": b"OK\r\r>", "0199": CAN11_ATH1_NRC_12}
    )
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)
    mgr.select_protocol("6")

    resp = mgr.send_obd_request("0199")
    assert resp.is_valid is False
    assert len(resp.negative_responses) == 1
    assert resp.negative_responses[0].nrc == 0x12
    assert "not supported" in resp.error_message.lower()


def test_mode01_chained_supported_pid_discovery() -> None:
    transport = MockELM327Transport(
        responses={
            "ATSP6": b"OK\r\r>",
            "0100": CAN11_ATH1_0100,
            "0120": CAN11_ATH1_COMPACT_0120,
            "0140": CAN11_ATH1_0140,
        }
    )
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)
    mgr.select_protocol("6")
    svc = Mode01Service(mgr)

    res = svc.discover_supported_pids()
    assert res.queried_ranges == [0x00, 0x20, 0x40]
    assert 0x0C in res.all_pids
    assert 0x21 in res.all_pids
    assert 0x42 in res.all_pids
    assert 0x60 not in res.all_pids
    assert "7E8" in res.pids_by_ecu


def test_mode01_multi_ecu_pid_union() -> None:
    transport = MockELM327Transport(
        responses={
            "ATSP6": b"OK\r\r>",
            "0100": CAN11_ATH1_MULTI_ECU_0100,
            "0120": RAW_NO_DATA,
        }
    )
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)
    mgr.select_protocol("6")
    res = Mode01Service(mgr).discover_supported_pids()
    assert sorted(res.pids_by_ecu.keys()) == ["7E8", "7E9"]
    assert 0x0C in res.pids_by_ecu["7E8"]


def test_protocol_manager_blocks_mode04_and_mode08() -> None:
    transport = MockELM327Transport()
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)

    with pytest.raises(ValidationError):
        mgr.send_obd_request("04")
    with pytest.raises(ValidationError):
        mgr.send_obd_request("0801")
    with pytest.raises(ValidationError):
        mgr.select_protocol("Z")

