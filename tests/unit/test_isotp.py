"""Unit tests for ISO 15765-2 (ISO-TP) single- and multi-frame reassembly."""

from __future__ import annotations

from obdscanner.protocols.isotp import (
    ISOTPFrameType,
    ISOTPReassembler,
    get_frame_type,
    parse_elm_indexed_multiframe,
)


def test_get_frame_type_all_pci_types() -> None:
    assert get_frame_type(bytes.fromhex("064100BE3FB811")) == ISOTPFrameType.SINGLE
    assert get_frame_type(bytes.fromhex("1014490201314847")) == ISOTPFrameType.FIRST
    assert get_frame_type(bytes.fromhex("21434D3832363333")) == ISOTPFrameType.CONSECUTIVE
    assert get_frame_type(bytes.fromhex("3000000000000000")) == ISOTPFrameType.FLOW_CONTROL
    assert get_frame_type(b"") == ISOTPFrameType.UNKNOWN


def test_single_frame_reassembly() -> None:
    r = ISOTPReassembler()
    msg = r.add_frame("7E8", bytes.fromhex("064100BE3FB81100"))
    assert msg == bytes.fromhex("4100BE3FB811")
    res = r.finalize()
    assert res.messages == {"7E8": bytes.fromhex("4100BE3FB811")}
    assert res.errors == []
    assert res.incomplete_ecus == []


def test_multiframe_vin_reassembly() -> None:
    r = ISOTPReassembler()
    assert r.add_frame("7E8", bytes.fromhex("1014490201314847")) is None
    assert r.add_frame("7E8", bytes.fromhex("21434D3832363333")) is None
    done = r.add_frame("7E8", bytes.fromhex("2241303034333532"))
    assert done is not None
    assert done[:3] == b"\x49\x02\x01"
    assert done[3:].decode("ascii") == "1HGCM82633A004352"
    res = r.finalize()
    assert res.incomplete_ecus == []
    assert res.errors == []


def test_multi_ecu_interleaved_multiframe() -> None:
    r = ISOTPReassembler()
    r.add_frame("7E8", bytes.fromhex("100A410011223344"))
    r.add_frame("7E9", bytes.fromhex("100A4100AABBCCDD"))
    # Interleaved consecutive frames
    r.add_frame("7E9", bytes.fromhex("21EEFF1122000000"))
    r.add_frame("7E8", bytes.fromhex("2155667788000000"))
    res = r.finalize()
    assert res.errors == []
    assert res.messages["7E8"] == bytes.fromhex("41001122334455667788")
    assert res.messages["7E9"] == bytes.fromhex("4100AABBCCDDEEFF1122")


def test_sequence_wrap_around_over_15_frames() -> None:
    # Total length = 6 (FF) + 17 * 7 (CF) = 125 bytes (exercises wrap 0xF -> 0x0 -> 0x1)
    payload = bytes(range(125))
    r = ISOTPReassembler()
    ff = bytes([0x10, 125]) + payload[:6]
    assert r.add_frame("7E8", ff) is None
    pos = 6
    seq = 1
    while pos < len(payload):
        chunk = payload[pos : pos + 7]
        cf = bytes([0x20 | (seq & 0x0F)]) + chunk.ljust(7, b"\x00")
        r.add_frame("7E8", cf)
        pos += 7
        seq = (seq + 1) & 0x0F
    res = r.finalize()
    assert res.errors == []
    assert res.messages["7E8"] == payload


def test_sequence_error_and_incomplete_detection() -> None:
    r = ISOTPReassembler()
    r.add_frame("7E8", bytes.fromhex("1014490201314847"))
    r.add_frame("7E8", bytes.fromhex("23434D3832363333"))  # wrong seq (expected 1)
    r.add_frame("7E9", bytes.fromhex("1010490201314847"))  # never completed
    res = r.finalize()
    assert any("Sequence mismatch" in e for e in res.errors)
    assert res.incomplete_ecus == ["7E9"]


def test_parse_elm_indexed_multiframe_ath0() -> None:
    lines = [
        "014",
        "0: 49 02 01 31 48 47",
        "1: 43 4D 38 32 36 33 33",
        "2: 41 30 30 34 33 35 32",
    ]
    res = parse_elm_indexed_multiframe(lines)
    assert res is not None
    assert res.errors == []
    assert res.messages["ECU"][3:].decode("ascii") == "1HGCM82633A004352"
    assert parse_elm_indexed_multiframe(["41 00 BE 3F B8 11"]) is None

