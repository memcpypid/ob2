"""SQLite connection manager with WAL mode, foreign keys, and SQL migrations."""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB_PATH = Path("data") / "obdscanner.db"
MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


class DatabaseManager:
    """Manages SQLite connections and applies ordered schema migrations."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self._db_path = Path(db_path) if str(db_path) != ":memory:" else Path(":memory:")
        self._is_memory = str(db_path) == ":memory:"
        self._lock = threading.RLock()
        self._memory_conn: sqlite3.Connection | None = None
        if not self._is_memory:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self.apply_migrations()

    @property
    def db_path(self) -> Path:
        return self._db_path

    def connect(self) -> sqlite3.Connection:
        """Open a configured SQLite connection with foreign keys enabled."""
        if self._is_memory:
            if self._memory_conn is None:
                conn = sqlite3.connect(":memory:", check_same_thread=False)
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA foreign_keys = ON;")
                self._memory_conn = conn
            return self._memory_conn

        conn = sqlite3.connect(self._db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def close(self) -> None:
        """Close persistent in-memory connection if present."""
        with self._lock:
            if self._memory_conn is not None:
                self._memory_conn.close()
                self._memory_conn = None

    def apply_migrations(self) -> list[str]:
        """Apply pending ``*.sql`` migrations from ``migrations/`` in sorted order."""
        applied: list[str] = []
        with self._lock:
            conn = self.connect()
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS schema_migrations (
                        version TEXT PRIMARY KEY,
                        applied_utc TEXT NOT NULL
                    )
                    """
                )
                existing = {
                    row["version"]
                    for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
                }
                for sql_file in sorted(MIGRATIONS_DIR.glob("*.sql")):
                    version = sql_file.stem
                    if version in existing:
                        continue
                    script = sql_file.read_text(encoding="utf-8")
                    conn.executescript(script)
                    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
                    conn.execute(
                        "INSERT INTO schema_migrations (version, applied_utc) VALUES (?, ?)",
                        (version, now),
                    )
                    conn.commit()
                    applied.append(version)
            finally:
                if not self._is_memory:
                    conn.close()
        return applied

