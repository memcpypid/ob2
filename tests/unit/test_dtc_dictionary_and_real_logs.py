"""Regression tests built from real ELM327 v1.5 logs and built-in DTC dictionary."""

from __future__ import annotations

from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.database.connection import DatabaseManager
from obdscanner.database.repositories import DTCRepository
from obdscanner.obd2.dtc_manager import DTCDefinition
from obdscanner.obd2.services.mode0a import Mode0AService
from obdscanner.obd2.services.mode03 import Mode03Service
from obdscanner.protocols.iso15765 import ISO15765Protocol
from obdscanner.protocols.protocol_manager import ProtocolManager
from tests.conftest import MockELM327Transport


def test_builtin_dtc_seed_loads_and_preserves_custom_overrides() -> None:
    db = DatabaseManager(":memory:")
    repo = DTCRepository(db, auto_seed=False)
    assert repo.count_definitions() == 0

    # User custom override must NOT be overwritten by auto-seeding
    repo.upsert_definition(
        DTCDefinition(
            code="P0327",
            category="Custom",
            description="User custom P0327 note",
            source="User CSV",
        )
    )
    inserted = repo.seed_builtin_generic_dtcs()
    assert inserted >= 120

    # Built-in codes seen in real scan are present with rich descriptions
    for code in ("P0012", "P2009", "P2544", "P0300", "U0100"):
        defn = repo.lookup(code)
        assert defn is not None, f"Missing built-in code {code}"
        assert defn.description != ""
        assert defn.possible_meaning != ""
        assert defn.diagnostic_notes != ""

    # User override preserved
    custom = repo.lookup("P0327")
    assert custom is not None
    assert custom.description == "User custom P0327 note"
    assert custom.source == "User CSV"

    # Keyword search works
    hits = repo.search("knock")
    assert any(h.code == "P0325" for h in hits)

    # Re-seeding is idempotent
    assert repo.seed_builtin_generic_dtcs() == 0
    db.close()


def test_ath0_clone_interleaved_mode03_preserves_all_real_dtcs() -> None:
    # Real captured line from ELM327 v1.5 clone with ATH0 on dual-ECU CAN (7E8 + 7E9)
    proto = ISO15765Protocol(code="6")
    parsed = proto.parse_lines(["430203272009", "1: 04430125442009"])
    assert any("ATH1" in w for w in parsed.warnings)
    payloads = list(parsed.payload_by_ecu.values())
    assert bytes.fromhex("430203272009") in payloads
    assert bytes.fromhex("43012544") in payloads

    transport = MockELM327Transport(
        responses={
            "ATSP6": b"OK\r\r>",
            "03": b"430203272009\r1: 04430125442009\r\r>",
        }
    )
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)
    mgr.select_protocol("6")
    records = Mode03Service(mgr).read_stored_dtcs()
    codes = {r.code for r in records}
    assert codes == {"P0327", "P2009", "P2544"}


def test_mode0a_stale_0x47_response_emits_clear_warning() -> None:
    # Real clone behavior: '0A' echoed stale Mode 07 ('47') response
    transport = MockELM327Transport(
        responses={
            "ATSP6": b"OK\r\r>",
            "0A": b"7E8 04 47 01 25 44\r\r>",
        }
    )
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)
    mgr.select_protocol("6")

    records, warnings = Mode0AService(mgr).read_permanent_dtcs_with_warnings()
    assert records == []
    assert any("0x47" in w and "Mode 0A" in w for w in warnings)
