-- Initial schema for Universal OBD2 Scanner (Phase 4)
-- Foreign keys must be enabled per connection via PRAGMA foreign_keys = ON.

CREATE TABLE IF NOT EXISTS adapters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    port TEXT NOT NULL,
    baudrate INTEGER NOT NULL,
    firmware_version TEXT NOT NULL,
    device_description TEXT DEFAULT '',
    is_likely_clone INTEGER NOT NULL DEFAULT 0,
    capabilities_json TEXT DEFAULT '{}',
    last_seen_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS vehicles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vin TEXT UNIQUE,
    manufacturer TEXT DEFAULT '',
    model TEXT DEFAULT '',
    model_year INTEGER,
    engine TEXT DEFAULT '',
    fuel_type TEXT DEFAULT '',
    transmission TEXT DEFAULT '',
    protocol TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    created_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ecu_modules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vehicle_id INTEGER,
    address TEXT NOT NULL,
    name TEXT DEFAULT '',
    protocol TEXT DEFAULT '',
    last_seen_utc TEXT NOT NULL,
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS diagnostic_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    adapter_id INTEGER,
    vehicle_id INTEGER,
    protocol_name TEXT DEFAULT '',
    protocol_code TEXT DEFAULT '',
    started_utc TEXT NOT NULL,
    ended_utc TEXT,
    notes TEXT DEFAULT '',
    FOREIGN KEY (adapter_id) REFERENCES adapters(id) ON DELETE SET NULL,
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE SET NULL
);

-- Local DTC definition dictionary (populated only from licensed sources; no fabricated text).
CREATE TABLE IF NOT EXISTS dtc_definitions (
    code TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    possible_meaning TEXT DEFAULT '',
    diagnostic_notes TEXT DEFAULT '',
    source TEXT NOT NULL,
    license TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS diagnostic_trouble_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER,
    code TEXT NOT NULL,
    status_type TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    ecu_address TEXT NOT NULL,
    source TEXT DEFAULT '',
    recorded_utc TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES diagnostic_sessions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS freeze_frames (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER,
    frame_number INTEGER NOT NULL DEFAULT 0,
    trigger_dtc TEXT NOT NULL,
    ecu_address TEXT NOT NULL,
    pid_hex TEXT NOT NULL,
    pid_name TEXT NOT NULL,
    value REAL,
    unit TEXT DEFAULT '',
    recorded_utc TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES diagnostic_sessions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS live_data_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER,
    pid_hex TEXT NOT NULL,
    pid_name TEXT NOT NULL,
    value REAL NOT NULL,
    unit TEXT DEFAULT '',
    ecu_address TEXT DEFAULT '',
    recorded_utc TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES diagnostic_sessions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS scan_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER,
    scan_type TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    recorded_utc TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES diagnostic_sessions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS adapter_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER,
    command TEXT NOT NULL,
    raw_rx TEXT NOT NULL,
    status TEXT NOT NULL,
    elapsed_ms REAL NOT NULL,
    recorded_utc TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES diagnostic_sessions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS application_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_utc TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_dtc_session ON diagnostic_trouble_codes(session_id);
CREATE INDEX IF NOT EXISTS idx_ff_session ON freeze_frames(session_id);
CREATE INDEX IF NOT EXISTS idx_live_recorded ON live_data_records(recorded_utc);

