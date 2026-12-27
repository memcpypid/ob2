"""Unit tests for bundled 18,655-code DTC DB, UDS read-only client, profiles, and Autoscan."""

from __future__ import annotations

import pytest

from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.database.connection import DatabaseManager
from obdscanner.database.repositories import DTCRepository
from obdscanner.manufacturers.uds_profiles import (
    build_default_profile_registry,
    get_profile_modules,
)
from obdscanner.protocols.ecu_targeting import ECUTarget
from obdscanner.protocols.uds import (
    UDSClient,
    decode_uds_status_byte,
    parse_uds_1902_payload,
)
from obdscanner.services.autoscan_service import AutoscanService
from obdscanner.utils.exceptions import ValidationError
from tests.conftest import MockELM327Transport
from tests.fixtures.elm327_responses import CAN11_ATH1_ISOTP_VIN


def test_bundled_mit_dtc_database_lookup_and_oem_resolution() -> None:
    db = DatabaseManager(":memory:")
    repo = DTCRepository(db, auto_seed=True)
    assert repo.has_bundled_db() is True
    assert repo.bundled_count() >= 18_000

    brands = repo.list_manufacturers()
    for expected in ("MAZDA", "TOYOTA", "HONDA", "FORD", "BMW", "VOLKSWAGEN"):
        assert expected in brands

    # Generic code outside the small 202-code JSON should now resolve via bundled MIT DB!
    p0174_like = repo.lookup("U0415")
    assert p0174_like is not None
    assert "ABS" in p0174_like.description or "Anti-Lock" in p0174_like.description

    # OEM-specific Mazda P1xxx lookup
    repo.set_preferred_manufacturer("MAZDA")
    mazda_hits = repo.search("P1", manufacturer="MAZDA", limit=20)
    assert any("MAZDA" in h.source for h in mazda_hits)
    sample_mazda_code = next(h.code for h in mazda_hits if "MAZDA" in h.source)
    looked_up = repo.lookup(sample_mazda_code)
    assert looked_up is not None
    assert "MAZDA" in looked_up.source
    db.close()


def test_uds_status_and_1902_parsing() -> None:
    flags = decode_uds_status_byte(0x8D)  # TestFailed(01) + Pending(04) + Confirmed(08) + MIL(80)
    assert "TestFailed" in flags
    assert "Pending" in flags
    assert "Confirmed" in flags
    assert "MIL/Warning" in flags

    # 59 02 FF | 03 27 11 89 (P0327-11, MIL+Confirmed+TestFailed) | 40 35 13 08 (C0035-13)
    payload = bytes.fromhex("5902FF0327118940351308")
    avail, records = parse_uds_1902_payload(payload, ecu_address="768")
    assert avail == 0xFF
    assert len(records) == 2
    assert records[0].full_code == "P0327-11"
    assert "Confirmed" in records[0].status_flags
    assert records[1].full_code == "C0035-13"


def test_uds_client_reads_dtc_did_and_blocks_writes() -> None:
    class _UDSMock(MockELM327Transport):
        def write_bytes(self, data: bytes) -> None:
            cmd = data.decode("ascii").strip().upper()
            self.sent_commands.append(cmd)
            if cmd.startswith(("ATSH", "ATCRA")):
                self._pending_response = b"OK\r\r>"
            elif cmd == "1902FF":
                self._pending_response = b"768 07 59 02 FF 40 35 13 08\r\r>"
            elif cmd == "22F190":
                self._pending_response = b"768 07 62 F1 90 31 32 33 34\r\r>"
            else:
                self._pending_response = b"NO DATA\r\r>"

    transport = _UDSMock()
    client = ELM327Client(transport)
    client.connect()
    uds = UDSClient(client)
    target = ECUTarget("760", "ABS/DSC", "760", "768")

    dtc_rep = uds.read_dtcs_by_status_mask(target, status_mask=0xFF)
    assert dtc_rep.error_message == ""
    assert len(dtc_rep.records) == 1
    assert dtc_rep.records[0].code == "C0035"
    assert transport.sent_commands[-2:] == ["ATSH7DF", "ATCRA"]

    did_res = uds.read_did(target, "F190")
    assert did_res.success is True
    assert did_res.ascii_preview == "1234"

    # Mutating services strictly blocked
    for forbidden_sid in (0x11, 0x14, 0x27, 0x2E, 0x2F, 0x31, 0x34):
        with pytest.raises(ValidationError):
            uds._ensure_read_only_sid(forbidden_sid)


def test_default_uds_profile_registry() -> None:
    reg = build_default_profile_registry()
    assert reg.count() == 2
    matches = reg.find_by_wmi("JM6")
    assert len(matches) == 1
    assert matches[0].metadata.verified_on_hardware is False
    assert matches[0].metadata.read_only is True

    mazda_mods = get_profile_modules("mazda")
    tx_ids = {m.tx_header for m in mazda_mods}
    assert {"7E0", "7E1", "760", "737", "720", "730", "726"}.issubset(tx_ids)


def test_full_autoscan_orchestrates_all_read_only_modes() -> None:
    db = DatabaseManager(":memory:")
    repo = DTCRepository(db, auto_seed=True)
    transport = MockELM327Transport(
        responses={
            "ATRV": b"12.3V\r\r>",
            "ATSP0": b"OK\r\r>",
            "ATDP": b"AUTO, ISO 15765-4 (CAN 11/500)\r\r>",
            "ATDPN": b"A6\r\r>",
            "0100": b"7E8 06 41 00 BE 3F A8 13\r\r>",
            "0120": b"NO DATA\r\r>",
            "0142": b"7E8 04 41 42 30 0C\r\r>",
            "0101": b"7E8 06 41 01 81 07 E0 E0\r\r>",
            "0141": b"7E8 06 41 41 00 07 E0 E0\r\r>",
            "0900": b"7E8 06 49 00 40 00 00 00\r\r>",
            "0902": CAN11_ATH1_ISOTP_VIN,
            "03": b"7E8 04 43 01 03 27\r\r>",
            "07": b"NO DATA\r\r>",
            "0A": b"NO DATA\r\r>",
            "020200": b"7E8 05 42 02 00 03 27\r\r>",
            "020500": b"7E8 04 42 05 00 82\r\r>",
        }
    )
    client = ELM327Client(transport)
    client.connect()

    steps: list[str] = []
    res = AutoscanService(client, lookup=repo.lookup).run_full_scan(progress=steps.append)
    assert len(steps) == 6
    assert res.discovery is not None and res.discovery.verified_by_ecu is True
    assert res.battery_report is not None and res.battery_report.avg_volts == pytest.approx(12.3)
    assert res.vehicle_info is not None and res.vehicle_info.vin is not None
    assert res.vehicle_info.vin.normalized == "1HGCM82633A004352"
    assert len(res.readiness_reports) == 1
    assert len(res.dtcs) == 1
    assert res.dtcs[0].code == "P0327"
    assert res.dtcs[0].is_known is True
    assert res.freeze_frame is not None and res.freeze_frame.trigger_dtc == "P0327"
    db.close()

