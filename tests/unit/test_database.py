"""Unit tests for SQLite database migrations, DTC repo, history, and retention."""

from __future__ import annotations

from pathlib import Path

from obdscanner.database.connection import DatabaseManager
from obdscanner.database.repositories import DiagnosticHistoryRepository, DTCRepository
from obdscanner.obd2.dtc_manager import DTCDefinition, DTCStatusType, build_dtc_record
from obdscanner.obd2.freeze_frame import FreezeFrameSnapshot
from obdscanner.obd2.pid_decoder import decode_mode01_pid


def test_migrations_are_idempotent_and_foreign_keys_on(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    db = DatabaseManager(db_file)
    assert "001_initial" in db.apply_migrations() or db.apply_migrations() == []
    conn = db.connect()
    try:
        fk = conn.execute("PRAGMA foreign_keys;").fetchone()
        assert fk is not None and int(fk[0]) == 1
        tables = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        for required in (
            "adapters",
            "vehicles",
            "ecu_modules",
            "diagnostic_sessions",
            "dtc_definitions",
            "diagnostic_trouble_codes",
            "freeze_frames",
            "live_data_records",
            "scan_results",
            "adapter_logs",
            "application_settings",
        ):
            assert required in tables
    finally:
        conn.close()


def test_dtc_repository_empty_by_default_and_csv_import(tmp_path: Path) -> None:
    db = DatabaseManager(":memory:")
    repo = DTCRepository(db, bundled_db_path=tmp_path / "no_bundled.db")
    assert repo.count_definitions() == 0
    assert repo.lookup("P0301") is None

    csv_file = tmp_path / "sample_dtcs.csv"
    csv_file.write_text(
        "code,description,category\n"
        "P0301,Sample imported definition,SAE Generic Powertrain\n",
        encoding="utf-8",
    )
    imported = repo.import_csv(csv_file, source="sample_dtcs.csv", license_name="Test")
    assert imported == 1
    found = repo.lookup("p0301")
    assert found is not None
    assert found.description == "Sample imported definition"
    assert found.source == "sample_dtcs.csv"

    repo.upsert_definition(
        DTCDefinition(code="P0301", category="Powertrain", description="Updated", source="Test")
    )
    assert repo.lookup("P0301") is not None
    assert repo.lookup("P0301").description == "Updated"  # type: ignore[union-attr]
    db.close()


def test_history_repository_sessions_dtcs_freeze_frame_and_retention() -> None:
    db = DatabaseManager(":memory:")
    history = DiagnosticHistoryRepository(db)

    sid = history.create_session(protocol_name="CAN 11/500", protocol_code="6")
    assert sid > 0
    assert len(history.list_sessions()) == 1

    recs = [build_dtc_record("P0301", DTCStatusType.STORED, "7E8")]
    assert history.save_dtcs(recs, session_id=sid) == 1
    rows = history.list_dtcs()
    assert len(rows) == 1
    assert rows[0].description == "Unknown DTC"

    snap = FreezeFrameSnapshot(
        frame_number=0,
        trigger_dtc="P0301",
        trigger_ecu="7E8",
        values=[decode_mode01_pid(0x0C, b"\x0C\x80", ecu_address="7E8")],
    )
    assert history.save_freeze_frame(snap, session_id=sid) == 1
    history.save_scan_summary("ecu_scan", {"ecu_count": 1}, session_id=sid)

    # Seed 10 live_data_records and prune to keep latest 4
    conn = db.connect()
    conn.executemany(
        """
        INSERT INTO live_data_records (
            session_id, pid_hex, pid_name, value, unit, ecu_address, recorded_utc
        )
        VALUES (?, '0x0C', 'RPM', ?, 'rpm', '7E8', '2026-12-27T00:00:00Z')
        """,
        [(sid, float(i * 100)) for i in range(10)],
    )
    conn.commit()
    deleted = history.prune_live_data(keep_latest=4)
    assert deleted == 6
    remaining = conn.execute("SELECT COUNT(*) FROM live_data_records").fetchone()[0]
    assert remaining == 4
    db.close()
