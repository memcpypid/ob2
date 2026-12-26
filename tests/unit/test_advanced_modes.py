"""Unit tests for Phase 5: VIN validation and Modes 05, 06, 08, and 09."""

from __future__ import annotations

import pytest

from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.obd2.services.mode05 import Mode05Service
from obdscanner.obd2.services.mode06 import Mode06Service, parse_mode06_can_payload
from obdscanner.obd2.services.mode08 import Mode08Service
from obdscanner.obd2.services.mode09 import (
    Mode09Service,
    parse_mode09_calibration_ids,
    parse_mode09_cvns,
    parse_mode09_ecu_name,
)
from obdscanner.obd2.vin_decoder import compute_vin_check_digit, validate_vin
from obdscanner.protocols.protocol_manager import ProtocolManager
from obdscanner.utils.exceptions import ValidationError
from tests.conftest import MockELM327Transport
from tests.fixtures.elm327_responses import CAN11_ATH1_ISOTP_VIN


def test_vin_validation_iso3779_check_digit() -> None:
    # Classic valid North American VIN (1HGCM82633A004352, check digit '3')
    assert compute_vin_check_digit("1HGCM82633A004352") == "3"
    info = validate_vin("1hgcm82633a004352")
    assert info.is_valid_format is True
    assert info.check_digit_valid is True
    assert info.wmi == "1HG"
    assert info.vds == "CM8263"
    assert info.vis == "3A004352"

    # Bad check digit still keeps valid 17-char format
    bad_cd = validate_vin("1HGCM82603A004352")
    assert bad_cd.is_valid_format is True
    assert bad_cd.check_digit_valid is False

    # Disallowed char 'I' / wrong length
    assert validate_vin("1HGCM826I3A004352").is_valid_format is False
    assert validate_vin("TOO_SHORT").is_valid_format is False


def test_mode05_can_unsupported_and_kline_valid() -> None:
    can_transport = MockELM327Transport(responses={"ATSP6": b"OK\r\r>"})
    can_client = ELM327Client(can_transport)
    can_client.connect()
    can_mgr = ProtocolManager(can_client)
    can_mgr.select_protocol("6")

    can_rep = Mode05Service(can_mgr).read_o2_monitoring()
    assert can_rep.supported_on_protocol is False
    assert can_rep.warnings

    # Legacy ISO 9141-2: 45 01 01 5A 50 64 (val=0.45V, min=0.40V, max=0.50V)
    k_transport = MockELM327Transport(
        responses={
            "ATSP3": b"OK\r\r>",
            "050101": b"45 01 01 5A 50 64\r\r>",
        }
    )
    k_client = ELM327Client(k_transport)
    k_client.connect()
    k_mgr = ProtocolManager(k_client)
    k_mgr.select_protocol("3")

    k_rep = Mode05Service(k_mgr).read_o2_monitoring(test_ids=(0x01,))
    assert k_rep.supported_on_protocol is True
    assert len(k_rep.results) == 1
    assert k_rep.results[0].value == pytest.approx(0.45)
    assert k_rep.results[0].unit == "V"


def test_mode06_parse_can_records_pass_and_fail() -> None:
    # OBDMID=0x01, TID=0x01, UASID=0x0B (0.001 V)
    # Record 1 (Pass): val=500 (0.500V), min=200 (0.200V), max=800 (0.800V)
    rec1 = bytes([0x01, 0x01, 0x0B, 0x01, 0xF4, 0x00, 0xC8, 0x03, 0x20])
    # Record 2 (Out of Range): val=900 (0.900V), min=200, max=800
    rec2 = bytes([0x21, 0x80, 0x0B, 0x03, 0x84, 0x00, 0xC8, 0x03, 0x20])
    results = parse_mode06_can_payload(b"\x46" + rec1 + rec2, ecu_address="7E8")
    assert len(results) == 2
    assert results[0].passed is True
    assert results[0].value == pytest.approx(0.5)
    assert results[0].unit == "V"
    assert results[1].passed is False
    assert results[1].status_label == "Out of Range"


def test_mode06_service_discovers_and_reads() -> None:
    # 0600 supports OBDMID 0x01 only (MSB = 0x80000000)
    rec = bytes([0x01, 0x01, 0x0B, 0x01, 0xF4, 0x00, 0xC8, 0x03, 0x20])
    ff = bytes([0x10, 1 + len(rec)]) + b"\x46" + rec[:5]
    cf = bytes([0x21]) + rec[5:].ljust(7, b"\x00")
    transport = MockELM327Transport(
        responses={
            "ATSP6": b"OK\r\r>",
            "0600": b"7E8 06 46 00 80 00 00 00\r\r>",
            "0601": f"7E8 {ff.hex(' ').upper()}\r7E8 {cf.hex(' ').upper()}\r\r>".encode("ascii"),
        }
    )
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)
    mgr.select_protocol("6")

    rep = Mode06Service(mgr).read_monitoring_tests()
    assert rep.supported_mids == [0x01]
    assert len(rep.results) == 1
    assert rep.results[0].passed is True


def test_mode08_is_strictly_disabled() -> None:
    assert Mode08Service.is_enabled() is False
    with pytest.raises(ValidationError):
        Mode08Service.request_control()


def test_mode09_parsers_and_service_isotp_vin() -> None:
    cal_payload = b"\x49\x04\x01" + b"ABC1234567890   "
    assert parse_mode09_calibration_ids(cal_payload) == ["ABC1234567890"]

    cvn_payload = b"\x49\x06\x01" + bytes.fromhex("DEADBEEF")
    assert parse_mode09_cvns(cvn_payload) == ["DEADBEEF"]

    name_payload = b"\x49\x0A\x01" + b"ECM-EngineControl\x00\x00\x00"
    assert parse_mode09_ecu_name(name_payload) == "ECM-EngineControl"

    # Build 0900 supporting PIDs 02, 04, 06, 0A -> 0x54400000
    cal_raw = cal_payload
    cal_ff = bytes([0x10, len(cal_raw)]) + cal_raw[:6]
    cal_cf1 = bytes([0x21]) + cal_raw[6:13]
    cal_cf2 = bytes([0x22]) + cal_raw[13:].ljust(7, b"\x00")

    transport = MockELM327Transport(
        responses={
            "ATSP6": b"OK\r\r>",
            "0900": b"7E8 06 49 00 54 40 00 00\r\r>",
            "0902": CAN11_ATH1_ISOTP_VIN,
            "0904": (
                f"7E8 {cal_ff.hex(' ').upper()}\r"
                f"7E8 {cal_cf1.hex(' ').upper()}\r"
                f"7E8 {cal_cf2.hex(' ').upper()}\r\r>"
            ).encode("ascii"),
            "0906": b"7E8 07 49 06 01 DE AD BE EF\r\r>",
            "090A": (
                b"7E8 10 17 49 0A 01 45 43 4D\r"
                b"7E8 21 2D 45 6E 67 69 6E 65\r"
                b"7E8 22 43 6F 6E 74 72 6F 6C\r"
                b"7E8 23 00 00 00 00 00 00 00\r\r>"
            ),
        }
    )
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)
    mgr.select_protocol("6")

    rep = Mode09Service(mgr).read_vehicle_info()
    assert rep.vin is not None
    assert rep.vin.normalized == "1HGCM82633A004352"
    assert rep.vin.check_digit_valid is True
    assert rep.calibration_ids == {"7E8": ["ABC1234567890"]}
    assert rep.cvns == {"7E8": ["DEADBEEF"]}
    assert rep.ecu_names == {"7E8": "ECM-EngineControl"}

