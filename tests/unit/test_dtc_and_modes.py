"""Unit tests for DTC decoding, Modes 02/03/04/07/0A, and Readiness monitors."""

from __future__ import annotations

import pytest

from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.obd2.dtc_manager import (
    DTCDefinition,
    DTCStatusType,
    classify_dtc_category,
    decode_dtc_pair,
    parse_dtc_payload,
)
from obdscanner.obd2.readiness import ReadinessService, decode_readiness_bytes
from obdscanner.obd2.services.mode0a import Mode0AService
from obdscanner.obd2.services.mode02 import Mode02Service
from obdscanner.obd2.services.mode03 import Mode03Service
from obdscanner.obd2.services.mode04 import Mode04Service
from obdscanner.obd2.services.mode07 import Mode07Service
from obdscanner.protocols.protocol_manager import ProtocolManager
from obdscanner.utils.exceptions import ValidationError
from tests.conftest import MockELM327Transport


@pytest.mark.parametrize(
    ("b1", "b2", "expected"),
    [
        (0x03, 0x01, "P0301"),
        (0x41, 0x23, "C0123"),
        (0x82, 0x45, "B0245"),
        (0xC1, 0x00, "U0100"),
        (0x13, 0x45, "P1345"),
        (0x00, 0x00, None),
    ],
)
def test_decode_dtc_pair(b1: int, b2: int, expected: str | None) -> None:
    assert decode_dtc_pair(b1, b2) == expected


def test_classify_dtc_category() -> None:
    assert classify_dtc_category("P0301") == "SAE Generic Powertrain"
    assert classify_dtc_category("P1234") == "Manufacturer-Specific Powertrain"
    assert classify_dtc_category("U0100") == "SAE Generic Network"


def test_parse_dtc_payload_can_and_kline() -> None:
    # CAN: 43 <count=02> 03 01 01 71 00 00
    can_codes = parse_dtc_payload(bytes.fromhex("4302030101710000"), expected_response_mode=0x43)
    assert can_codes == ["P0301", "P0171"]

    # K-line (no count byte): 43 03 01 01 71 00 00
    kline_codes = parse_dtc_payload(bytes.fromhex("43030101710000"), expected_response_mode=0x43)
    assert kline_codes == ["P0301", "P0171"]


def test_modes_03_07_0a_unknown_and_known_lookup() -> None:
    transport = MockELM327Transport(
        responses={
            "ATSP6": b"OK\r\r>",
            "03": b"7E8 06 43 02 03 01 01 71\r\r>",
            "07": b"7E8 04 47 01 04 20\r\r>",
            "0A": b"7E8 04 4A 01 03 01\r\r>",
        }
    )
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)
    mgr.select_protocol("6")

    def fake_lookup(code: str) -> DTCDefinition | None:
        if code == "P0301":
            return DTCDefinition(
                code="P0301",
                category="SAE Generic Powertrain",
                description="Test fixture entry",
                source="Unit Test",
            )
        return None

    stored = Mode03Service(mgr, lookup=fake_lookup).read_stored_dtcs()
    assert len(stored) == 2
    assert stored[0].code == "P0301"
    assert stored[0].is_known is True
    assert stored[0].status_type == DTCStatusType.STORED
    assert stored[1].code == "P0171"
    assert stored[1].description == "Unknown DTC"
    assert stored[1].is_known is False

    pending = Mode07Service(mgr).read_pending_dtcs()
    assert [r.code for r in pending] == ["P0420"]
    assert pending[0].status_type == DTCStatusType.PENDING

    permanent = Mode0AService(mgr).read_permanent_dtcs()
    assert [r.code for r in permanent] == ["P0301"]
    assert permanent[0].status_type == DTCStatusType.PERMANENT


def test_mode04_requires_explicit_confirmation() -> None:
    transport = MockELM327Transport(
        responses={"ATSP6": b"OK\r\r>", "04": b"7E8 01 44\r\r>"}
    )
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)
    mgr.select_protocol("6")
    svc = Mode04Service(mgr)

    with pytest.raises(ValidationError):
        svc.clear_dtcs(user_confirmed=False)
    assert "04" not in transport.sent_commands

    ok, msg = svc.clear_dtcs(user_confirmed=True)
    assert ok is True
    assert "7E8" in msg


def test_mode02_freeze_frame_snapshot() -> None:
    transport = MockELM327Transport(
        responses={
            "ATSP6": b"OK\r\r>",
            "020200": b"7E8 05 42 02 00 03 01\r\r>",  # P0301
            "020500": b"7E8 04 42 05 00 82\r\r>",  # Coolant 90°C
            "020C00": b"7E8 05 42 0C 00 0C 80\r\r>",  # RPM 800
        }
    )
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)
    mgr.select_protocol("6")

    snap = Mode02Service(mgr).read_freeze_frame(frame_number=0, pids=(0x05, 0x0C))
    assert snap.has_data is True
    assert snap.trigger_dtc == "P0301"
    assert snap.trigger_ecu == "7E8"
    assert len(snap.values) == 2
    assert snap.values[0].value == pytest.approx(90.0)
    assert snap.values[1].value == pytest.approx(800.0)


def test_readiness_spark_and_compression() -> None:
    # Byte A = 0x82 (MIL ON, 2 DTCs)
    # Byte B = 0x17 (Spark, Misfire/Fuel/Comp supported, Misfire incomplete)
    # Byte C = 0x21 (Catalyst + O2 Sensor supported)
    # Byte D = 0x01 (Catalyst incomplete, O2 Sensor complete)
    rep = decode_readiness_bytes(bytes([0x82, 0x17, 0x21, 0x01]), ecu_address="7E8")
    assert rep is not None
    assert rep.mil_on is True
    assert rep.dtc_count == 2
    assert rep.ignition_type == "Spark"
    by_name = {m.name: m for m in rep.monitors}
    assert by_name["Misfire"].status_label == "Incomplete"
    assert by_name["Fuel System"].status_label == "Complete"
    assert by_name["Catalyst"].status_label == "Incomplete"
    assert by_name["Oxygen Sensor"].status_label == "Complete"

    # Compression ignition bit 3 set in Byte B
    comp = decode_readiness_bytes(bytes([0x00, 0x0F, 0x40, 0x00]), ecu_address="7E8")
    assert comp is not None
    assert comp.ignition_type == "Compression"
    assert any(m.name == "PM Filter Monitoring" and m.complete for m in comp.monitors)


def test_readiness_service_merges_0101_and_0141() -> None:
    transport = MockELM327Transport(
        responses={
            "ATSP6": b"OK\r\r>",
            "0101": b"7E8 06 41 01 00 07 E1 00\r\r>",
            "0141": b"7E8 06 41 41 00 07 E1 00\r\r>",
        }
    )
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)
    mgr.select_protocol("6")

    reports = ReadinessService(mgr).read_readiness()
    assert len(reports) == 1
    cycles = {m.cycle for m in reports[0].monitors}
    assert cycles == {"Since DTCs Cleared", "This Drive Cycle"}

