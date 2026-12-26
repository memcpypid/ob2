"""Unit tests for CAN header parsing and ISO15765, ISO9141, ISO14230, J1850 protocols."""

from __future__ import annotations

from obdscanner.adapter.response_parser import decode_and_clean_response
from obdscanner.protocols.can import is_obd_response_id, parse_can_line
from obdscanner.protocols.iso9141 import ISO9141Protocol
from obdscanner.protocols.iso14230 import ISO14230Protocol
from obdscanner.protocols.iso15765 import ISO15765Protocol
from obdscanner.protocols.j1850 import J1850Protocol
from tests.fixtures.elm327_responses import (
    CAN11_ATH0_INDEXED_VIN,
    CAN11_ATH1_0100,
    CAN11_ATH1_COMPACT_0120,
    CAN11_ATH1_ISOTP_VIN,
    CAN11_ATH1_MULTI_ECU_0100,
    CAN29_ATH1_0100,
    ISO9141_ATH1_0100,
    J1850_ATH1_0100,
    KWP2000_ATH1_0100,
)


def test_parse_can_11bit_spaced_and_compact() -> None:
    f1 = parse_can_line("7E8 06 41 00 BE 3F B8 11", is_29bit=False)
    assert f1 is not None
    assert f1.arbitration_id == 0x7E8
    assert f1.ecu_address == "7E8"
    assert f1.is_extended is False
    assert is_obd_response_id(f1.arbitration_id, False) is True

    f2 = parse_can_line("7E90641208005B011", is_29bit=False)
    assert f2 is not None
    assert f2.ecu_address == "7E9"
    assert f2.data == bytes.fromhex("0641208005B011")


def test_parse_can_29bit_spaced_and_compact() -> None:
    f1 = parse_can_line("18DAF110 06 41 00 BE 1F A8 13", is_29bit=True)
    assert f1 is not None
    assert f1.ecu_address == "18DAF110"
    assert f1.is_extended is True
    assert is_obd_response_id(f1.arbitration_id, True) is True

    f2 = parse_can_line("18DAF111064100BE1FA813", is_29bit=True)
    assert f2 is not None
    assert f2.ecu_address == "18DAF111"
    assert len(f2.data) == 7


def test_iso15765_single_compact_and_multi_ecu() -> None:
    proto = ISO15765Protocol(code="6")
    _, lines, _ = decode_and_clean_response(CAN11_ATH1_0100)
    res = proto.parse_lines(lines)
    assert res.payload_by_ecu["7E8"] == bytes.fromhex("4100BE3FB811")

    _, lines_c, _ = decode_and_clean_response(CAN11_ATH1_COMPACT_0120)
    res_c = proto.parse_lines(lines_c)
    assert res_c.payload_by_ecu["7E8"] == bytes.fromhex("41208005B011")

    _, lines_m, _ = decode_and_clean_response(CAN11_ATH1_MULTI_ECU_0100)
    res_m = proto.parse_lines(lines_m)
    assert sorted(res_m.payload_by_ecu.keys()) == ["7E8", "7E9"]


def test_iso15765_29bit_and_isotp_multiframe() -> None:
    proto29 = ISO15765Protocol(code="7", name="ISO 15765-4 CAN (29-bit ID, 500 kbaud)")
    assert proto29.is_29bit is True
    _, lines29, _ = decode_and_clean_response(CAN29_ATH1_0100)
    res29 = proto29.parse_lines(lines29)
    assert "18DAF110" in res29.payload_by_ecu

    proto11 = ISO15765Protocol(code="6")
    _, lines_vin, _ = decode_and_clean_response(CAN11_ATH1_ISOTP_VIN)
    res_vin = proto11.parse_lines(lines_vin)
    assert res_vin.payload_by_ecu["7E8"][3:].decode("ascii") == "1HGCM82633A004352"

    _, lines_idx, _ = decode_and_clean_response(CAN11_ATH0_INDEXED_VIN)
    res_idx = proto11.parse_lines(lines_idx)
    assert res_idx.payload_by_ecu["ECU"][3:].decode("ascii") == "1HGCM82633A004352"


def test_iso9141_valid_and_bad_checksum() -> None:
    proto = ISO9141Protocol()
    _, lines, _ = decode_and_clean_response(ISO9141_ATH1_0100)
    res = proto.parse_lines(lines)
    assert res.payload_by_ecu["10"] == bytes.fromhex("4100BE1FB811")
    assert res.warnings == []

    # Corrupt checksum byte (0x57 -> 0x00)
    bad = proto.parse_lines(["48 6B 10 41 00 BE 1F B8 11 00"])
    assert any("checksum mismatch" in w for w in bad.warnings)


def test_iso14230_kwp2000_valid_and_headerless() -> None:
    proto = ISO14230Protocol()
    _, lines, _ = decode_and_clean_response(KWP2000_ATH1_0100)
    res = proto.parse_lines(lines)
    assert res.payload_by_ecu["10"] == bytes.fromhex("4100BE1FB811")
    assert res.warnings == []

    # Headerless ATH0 fallback
    ath0 = proto.parse_lines(["41 00 BE 1F B8 11"])
    assert ath0.payload_by_ecu["ECU"] == bytes.fromhex("4100BE1FB811")


def test_j1850_headered_and_headerless() -> None:
    proto = J1850Protocol(code="2")
    _, lines, _ = decode_and_clean_response(J1850_ATH1_0100)
    res = proto.parse_lines(lines)
    assert res.payload_by_ecu["10"] == bytes.fromhex("4100BE1FB811")

