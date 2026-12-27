"""SQLite repositories for DTC definitions, diagnostic history, and retention."""

from __future__ import annotations

import csv
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from obdscanner.database.connection import DatabaseManager
from obdscanner.database.models import DiagnosticSessionRow, StoredDTCHistoryRow
from obdscanner.obd2.dtc_manager import DTCDefinition, DTCRecord, classify_dtc_category
from obdscanner.obd2.freeze_frame import FreezeFrameSnapshot


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


DEFAULT_DTC_SEED_PATH = (
    Path(__file__).resolve().parent.parent / "obd2" / "data" / "generic_dtcs.json"
)
BUNDLED_DTC_DB_PATH = (
    Path(__file__).resolve().parent.parent / "obd2" / "data" / "dtc_codes.db"
)


class DTCRepository:
    """3-tier DTC lookup: local custom DB -> bundled OEM (18,655 MIT DB) -> generic."""

    def __init__(
        self,
        db: DatabaseManager,
        auto_seed: bool = False,
        bundled_db_path: Path | None = None,
    ) -> None:
        self._db = db
        self._bundled_path = (
            bundled_db_path if bundled_db_path is not None else BUNDLED_DTC_DB_PATH
        )
        self._preferred_manufacturer: str = ""
        if auto_seed:
            self.seed_builtin_generic_dtcs()

    @property
    def preferred_manufacturer(self) -> str:
        return self._preferred_manufacturer

    def set_preferred_manufacturer(self, manufacturer: str) -> None:
        """Set active OEM name for P1xxx/brand-specific lookups (e.g. 'MAZDA')."""
        cleaned = manufacturer.strip().upper()
        self._preferred_manufacturer = "" if cleaned in ("", "GENERIC", "AUTO") else cleaned

    def has_bundled_db(self) -> bool:
        return self._bundled_path.exists()

    def _open_bundled(self) -> sqlite3.Connection | None:
        if not self._bundled_path.exists():
            return None
        uri = f"file:{self._bundled_path.resolve()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=5.0)
        conn.row_factory = sqlite3.Row
        return conn

    def list_manufacturers(self) -> list[str]:
        """Return sorted list of OEM brand names present in the bundled DTC database."""
        bconn = self._open_bundled()
        if bconn is None:
            return []
        try:
            rows = bconn.execute(
                """
                SELECT DISTINCT manufacturer FROM statistics
                WHERE manufacturer NOT IN ('GENERIC', 'OTHER')
                ORDER BY manufacturer ASC
                """
            ).fetchall()
            return [str(r["manufacturer"]) for r in rows]
        except sqlite3.Error:
            return []
        finally:
            bconn.close()

    def bundled_count(self) -> int:
        """Return total number of definitions in the bundled read-only DTC DB."""
        bconn = self._open_bundled()
        if bconn is None:
            return 0
        try:
            row = bconn.execute("SELECT COUNT(*) AS cnt FROM dtc_definitions").fetchone()
            return int(row["cnt"]) if row else 0
        except sqlite3.Error:
            return 0
        finally:
            bconn.close()

    def _lookup_bundled(self, code: str, manufacturer: str = "") -> DTCDefinition | None:
        bconn = self._open_bundled()
        if bconn is None:
            return None
        try:
            order_mfr = manufacturer.strip().upper() or self._preferred_manufacturer
            row: sqlite3.Row | None = None
            if order_mfr:
                row = bconn.execute(
                    """
                    SELECT code, manufacturer, description, type, is_generic
                    FROM dtc_definitions
                    WHERE code = ? AND manufacturer = ?
                    LIMIT 1
                    """,
                    (code, order_mfr),
                ).fetchone()
            if row is None:
                row = bconn.execute(
                    """
                    SELECT code, manufacturer, description, type, is_generic
                    FROM dtc_definitions
                    WHERE code = ? AND manufacturer = 'GENERIC'
                    LIMIT 1
                    """,
                    (code,),
                ).fetchone()
            if row is None:
                row = bconn.execute(
                    """
                    SELECT code, manufacturer, description, type, is_generic
                    FROM dtc_definitions
                    WHERE code = ? AND manufacturer = 'OTHER'
                    LIMIT 1
                    """,
                    (code,),
                ).fetchone()
            if row is None:
                return None
            mfr = str(row["manufacturer"])
            src_label = (
                "Wal33D DTC DB (MIT — Generic)"
                if mfr in ("GENERIC", "OTHER")
                else f"Wal33D DTC DB (MIT — {mfr})"
            )
            return DTCDefinition(
                code=str(row["code"]),
                category=classify_dtc_category(str(row["code"])),
                description=str(row["description"]).strip(),
                source=src_label,
            )
        except sqlite3.Error:
            return None
        finally:
            bconn.close()

    def seed_builtin_generic_dtcs(self, seed_path: Path = DEFAULT_DTC_SEED_PATH) -> int:
        """Load built-in generic SAE J2012 definitions using INSERT OR IGNORE.

        Never overwrites user-imported or custom definitions.
        Returns number of newly inserted rows.
        """
        if not seed_path.exists():
            return 0
        payload = json.loads(seed_path.read_text(encoding="utf-8"))
        source = str(payload.get("source", "SAE J2012 Standard Generic OBD-II Reference"))
        license_name = str(payload.get("license", ""))
        codes = payload.get("codes", [])
        if not isinstance(codes, list):
            return 0

        conn = self._db.connect()
        try:
            before = int(
                conn.execute("SELECT COUNT(*) AS cnt FROM dtc_definitions").fetchone()["cnt"]
            )
            rows: list[tuple[str, str, str, str, str, str, str]] = []
            for entry in codes:
                if not isinstance(entry, dict):
                    continue
                code = str(entry.get("code", "")).strip().upper()
                desc = str(entry.get("description", "")).strip()
                if not code or not desc:
                    continue
                cat = str(entry.get("category", "")).strip() or classify_dtc_category(code)
                meaning = str(entry.get("possible_meaning", "")).strip()
                notes = str(entry.get("diagnostic_notes", "")).strip()
                rows.append((code, cat, desc, meaning, notes, source, license_name))
            conn.executemany(
                """
                INSERT OR IGNORE INTO dtc_definitions (
                    code, category, description, possible_meaning,
                    diagnostic_notes, source, license
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            conn.commit()
            after = int(
                conn.execute("SELECT COUNT(*) AS cnt FROM dtc_definitions").fetchone()["cnt"]
            )
            return max(0, after - before)
        finally:
            self._close_if_needed(conn)

    def search(
        self,
        query: str = "",
        limit: int = 300,
        manufacturer: str = "",
    ) -> list[DTCDefinition]:
        """Search local enriched DB and bundled 18,655-code MIT DB by code/keyword."""
        cleaned = query.strip()
        seen: dict[str, DTCDefinition] = {}
        active_mfr = manufacturer.strip().upper() or self._preferred_manufacturer

        # 1. Local enriched/custom DB (takes precedence for notes & custom overrides)
        conn = self._db.connect()
        try:
            if not cleaned:
                rows = conn.execute(
                    """
                    SELECT code, category, description, possible_meaning, diagnostic_notes, source
                    FROM dtc_definitions ORDER BY code ASC LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            else:
                pattern = f"%{cleaned}%"
                rows = conn.execute(
                    """
                    SELECT code, category, description, possible_meaning, diagnostic_notes, source
                    FROM dtc_definitions
                    WHERE code LIKE ? OR description LIKE ? OR category LIKE ?
                          OR possible_meaning LIKE ?
                    ORDER BY code ASC LIMIT ?
                    """,
                    (pattern, pattern, pattern, pattern, limit),
                ).fetchall()
            for r in rows:
                code_str = str(r["code"])
                seen[code_str] = DTCDefinition(
                    code=code_str,
                    category=str(r["category"]),
                    description=str(r["description"]),
                    possible_meaning=str(r["possible_meaning"] or ""),
                    diagnostic_notes=str(r["diagnostic_notes"] or ""),
                    source=str(r["source"]),
                )
        finally:
            self._close_if_needed(conn)

        # 2. Bundled 18,655-code MIT DB
        if len(seen) < limit:
            bconn = self._open_bundled()
            if bconn is not None:
                try:
                    mfr_filter = (
                        (active_mfr, "GENERIC", "OTHER")
                        if active_mfr
                        else ("GENERIC", "OTHER")
                    )
                    placeholders = ", ".join("?" for _ in mfr_filter)
                    remaining = max(1, limit - len(seen))
                    if not cleaned:
                        brows = bconn.execute(
                            f"""
                            SELECT code, manufacturer, description
                            FROM dtc_definitions
                            WHERE manufacturer IN ({placeholders})
                            ORDER BY code ASC LIMIT ?
                            """,
                            (*mfr_filter, remaining * 2),
                        ).fetchall()
                    else:
                        pattern = f"%{cleaned}%"
                        brows = bconn.execute(
                            f"""
                            SELECT code, manufacturer, description
                            FROM dtc_definitions
                            WHERE manufacturer IN ({placeholders})
                              AND (code LIKE ? OR description LIKE ?)
                            ORDER BY code ASC LIMIT ?
                            """,
                            (*mfr_filter, pattern, pattern, remaining * 2),
                        ).fetchall()
                    for br in brows:
                        c = str(br["code"])
                        if c in seen:
                            continue
                        m = str(br["manufacturer"])
                        src_label = (
                            "Wal33D DTC DB (MIT — Generic)"
                            if m in ("GENERIC", "OTHER")
                            else f"Wal33D DTC DB (MIT — {m})"
                        )
                        seen[c] = DTCDefinition(
                            code=c,
                            category=classify_dtc_category(c),
                            description=str(br["description"]).strip(),
                            source=src_label,
                        )
                        if len(seen) >= limit:
                            break
                except sqlite3.Error:
                    pass
                finally:
                    bconn.close()

        return [seen[k] for k in sorted(seen.keys())][:limit]

    def lookup(self, code: str, manufacturer: str = "") -> DTCDefinition | None:
        """Look up a DTC definition: local override -> bundled OEM -> bundled generic."""
        norm = code.strip().upper()
        active_mfr = manufacturer.strip().upper() or self._preferred_manufacturer

        local_def: DTCDefinition | None = None
        conn = self._db.connect()
        try:
            row = conn.execute(
                """
                SELECT code, category, description, possible_meaning, diagnostic_notes, source
                FROM dtc_definitions WHERE code = ?
                """,
                (norm,),
            ).fetchone()
            if row is not None:
                local_def = DTCDefinition(
                    code=str(row["code"]),
                    category=str(row["category"]),
                    description=str(row["description"]),
                    possible_meaning=str(row["possible_meaning"] or ""),
                    diagnostic_notes=str(row["diagnostic_notes"] or ""),
                    source=str(row["source"]),
                )
        finally:
            self._close_if_needed(conn)

        # If a specific OEM is selected and local entry is only generic, prefer OEM description
        if active_mfr and (
            local_def is None
            or local_def.source.startswith("SAE J2012 Standard Generic")
        ):
            oem_def = self._lookup_bundled(norm, manufacturer=active_mfr)
            if oem_def is not None and active_mfr in oem_def.source:
                if local_def is not None:
                    return DTCDefinition(
                        code=oem_def.code,
                        category=local_def.category or oem_def.category,
                        description=oem_def.description,
                        possible_meaning=local_def.possible_meaning,
                        diagnostic_notes=local_def.diagnostic_notes,
                        source=f"{oem_def.source} + notes",
                    )
                return oem_def

        if local_def is not None:
            return local_def

        return self._lookup_bundled(norm, manufacturer=active_mfr)

    def upsert_definition(self, definition: DTCDefinition, license_name: str = "") -> None:
        """Insert or update a single DTC definition from a legitimate source."""
        conn = self._db.connect()
        try:
            conn.execute(
                """
                INSERT INTO dtc_definitions (
                    code, category, description, possible_meaning,
                    diagnostic_notes, source, license
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(code) DO UPDATE SET
                    category = excluded.category,
                    description = excluded.description,
                    possible_meaning = excluded.possible_meaning,
                    diagnostic_notes = excluded.diagnostic_notes,
                    source = excluded.source,
                    license = excluded.license
                """,
                (
                    definition.code.strip().upper(),
                    definition.category or classify_dtc_category(definition.code),
                    definition.description.strip(),
                    definition.possible_meaning.strip(),
                    definition.diagnostic_notes.strip(),
                    definition.source.strip(),
                    license_name.strip(),
                ),
            )
            conn.commit()
        finally:
            self._close_if_needed(conn)

    def import_csv(self, csv_path: Path, source: str, license_name: str = "") -> int:
        """Import DTC definitions from a CSV with columns ``code,description``."""
        count = 0
        with csv_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                code = (row.get("code") or "").strip().upper()
                desc = (row.get("description") or "").strip()
                if not code or not desc:
                    continue
                self.upsert_definition(
                    DTCDefinition(
                        code=code,
                        category=(row.get("category") or "").strip() or classify_dtc_category(code),
                        description=desc,
                        possible_meaning=(row.get("possible_meaning") or "").strip(),
                        diagnostic_notes=(row.get("diagnostic_notes") or "").strip(),
                        source=source,
                    ),
                    license_name=license_name,
                )
                count += 1
        return count

    def count_definitions(self) -> int:
        conn = self._db.connect()
        try:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM dtc_definitions").fetchone()
            return int(row["cnt"]) if row else 0
        finally:
            self._close_if_needed(conn)

    def _close_if_needed(self, conn: sqlite3.Connection) -> None:
        if not self._db._is_memory:
            conn.close()


class DiagnosticHistoryRepository:
    """Persists sessions, DTC reads, freeze frames, scans, and retention pruning."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def create_session(
        self,
        protocol_name: str = "",
        protocol_code: str = "",
        notes: str = "",
    ) -> int:
        conn = self._db.connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO diagnostic_sessions (protocol_name, protocol_code, started_utc, notes)
                VALUES (?, ?, ?, ?)
                """,
                (protocol_name, protocol_code, _utc_now(), notes),
            )
            conn.commit()
            return int(cur.lastrowid or 0)
        finally:
            self._close_if_needed(conn)

    def list_sessions(self, limit: int = 50) -> list[DiagnosticSessionRow]:
        conn = self._db.connect()
        try:
            rows = conn.execute(
                """
                SELECT id, protocol_name, protocol_code, started_utc, ended_utc, notes
                FROM diagnostic_sessions ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [
                DiagnosticSessionRow(
                    id=int(r["id"]),
                    protocol_name=str(r["protocol_name"]),
                    protocol_code=str(r["protocol_code"]),
                    started_utc=str(r["started_utc"]),
                    ended_utc=str(r["ended_utc"]) if r["ended_utc"] else None,
                    notes=str(r["notes"]),
                )
                for r in rows
            ]
        finally:
            self._close_if_needed(conn)

    def save_dtcs(self, records: list[DTCRecord], session_id: int | None = None) -> int:
        if not records:
            return 0
        now = _utc_now()
        conn = self._db.connect()
        try:
            conn.executemany(
                """
                INSERT INTO diagnostic_trouble_codes (
                    session_id, code, status_type, category,
                    description, ecu_address, source, recorded_utc
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        session_id,
                        r.code,
                        r.status_type.value,
                        r.category,
                        r.description,
                        r.ecu_address,
                        r.source,
                        now,
                    )
                    for r in records
                ],
            )
            conn.commit()
            return len(records)
        finally:
            self._close_if_needed(conn)

    def list_dtcs(self, limit: int = 200) -> list[StoredDTCHistoryRow]:
        conn = self._db.connect()
        try:
            rows = conn.execute(
                """
                SELECT id, session_id, code, status_type, category, description,
                       ecu_address, source, recorded_utc
                FROM diagnostic_trouble_codes ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [
                StoredDTCHistoryRow(
                    id=int(r["id"]),
                    session_id=int(r["session_id"]) if r["session_id"] is not None else None,
                    code=str(r["code"]),
                    status_type=str(r["status_type"]),
                    category=str(r["category"]),
                    description=str(r["description"]),
                    ecu_address=str(r["ecu_address"]),
                    source=str(r["source"]),
                    recorded_utc=str(r["recorded_utc"]),
                )
                for r in rows
            ]
        finally:
            self._close_if_needed(conn)

    def save_freeze_frame(
        self,
        snapshot: FreezeFrameSnapshot,
        session_id: int | None = None,
    ) -> int:
        if not snapshot.values:
            return 0
        now = _utc_now()
        conn = self._db.connect()
        try:
            conn.executemany(
                """
                INSERT INTO freeze_frames
                    (session_id, frame_number, trigger_dtc, ecu_address,
                     pid_hex, pid_name, value, unit, recorded_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        session_id,
                        snapshot.frame_number,
                        snapshot.trigger_dtc,
                        v.ecu_address,
                        f"0x{v.pid:02X}",
                        v.name,
                        v.value,
                        v.unit,
                        now,
                    )
                    for v in snapshot.values
                ],
            )
            conn.commit()
            return len(snapshot.values)
        finally:
            self._close_if_needed(conn)

    def save_scan_summary(
        self,
        scan_type: str,
        summary: dict[str, object],
        session_id: int | None = None,
    ) -> None:
        conn = self._db.connect()
        try:
            conn.execute(
                """
                INSERT INTO scan_results (session_id, scan_type, summary_json, recorded_utc)
                VALUES (?, ?, ?, ?)
                """,
                (session_id, scan_type, json.dumps(summary), _utc_now()),
            )
            conn.commit()
        finally:
            self._close_if_needed(conn)

    def prune_live_data(self, keep_latest: int = 50_000) -> int:
        """Delete oldest live_data_records beyond ``keep_latest`` rows."""
        conn = self._db.connect()
        try:
            cur = conn.execute(
                """
                DELETE FROM live_data_records
                WHERE id NOT IN (
                    SELECT id FROM live_data_records ORDER BY id DESC LIMIT ?
                )
                """,
                (max(0, keep_latest),),
            )
            conn.commit()
            return int(cur.rowcount or 0)
        finally:
            self._close_if_needed(conn)

    def _close_if_needed(self, conn: sqlite3.Connection) -> None:
        if not self._db._is_memory:
            conn.close()
