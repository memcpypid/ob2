# Development Roadmap

## Phase 1 — ELM327 Communication Foundation (Completed)
- Project scaffold, packaging config (`pyproject.toml`), virtual environment setup.
- Cross-platform serial enumeration & ELM327 auto-detection.
- Decoupled `SerialTransport` + `ELM327Client` command engine.
- Configurable initialization (`ATZ`, `ATE0`, `ATL0`, `ATS0`, `ATH0/1`, `ATAT0/1/2`, `ATI`, `AT@1`, `ATDP`, `ATDPN`, `ATRV`).
- Safe capability probing (`ATCS`) and `0.0V` verification classification.
- Raw TX/RX logging with TXT/CSV/JSONL export.
- PySide6 GUI with Dark/Light themes, `QThread` worker, Connection view, AT Terminal, Log Viewer, Settings, and About.
- Unit tests with `MockELM327Transport` + opt-in physical hardware integration tests.

## Phase 2 — OBD-II Protocol Engine (Completed — Fixture-Verified)
- `src/obdscanner/protocols/` (`base.py`, `can.py`, `isotp.py`, `iso15765.py`, `iso9141.py`, `iso14230.py`, `j1850.py`, `protocol_manager.py`).
- `src/obdscanner/obd2/` (`nrc.py`, `pid_catalog.py`, `services/mode01.py`).
- Protocol discovery with live `0100` ECU validation & multi-ECU response handling.
- Chained Mode 01 supported PID discovery (`0100` → `0120` → ... → `01C0`).
- `ECU Scan` GUI page + separate top-bar Adapter and ECU status badges.

## Phase 3 — Live Data Engine (Completed — Unit & GUI Tested)
- SAE J1979 PID decoder (`obd2/pid_decoder.py`) and `PIDManager` (`obd2/pid_manager.py`).
- Adaptive non-blocking `QTimer` polling scheduler running on worker `QThread`.
- Real-time PyQtGraph line charts, radial gauges (`AnalogGaugeWidget`), min/max/current table, pause/resume, bounded buffer, and CSV export (`services/live_data_service.py`, `gui/live_data.py`).

## Phase 4 — DTC Diagnostics & Readiness (Completed — Unit & GUI Tested)
- Modes 02 (Freeze Frame), 03 (Stored DTC), 07 (Pending DTC), 0A (Permanent DTC).
- Readiness monitor decoding (`0101` / `0141`) for Spark & Compression engines.
- SQLite database schema, WAL mode, foreign keys, idempotent migrations, repositories, and retention pruning (`src/obdscanner/database/`).
- Honest `Unknown DTC` fallback + licensed CSV import for `dtc_definitions` (no fabricated descriptions).
- Mode 04 (Clear DTC) strictly gated by explicit user confirmation dialog explaining readiness reset effects.
- GUI pages: `Trouble Codes`, `Freeze Frame`, and `Readiness Monitor`.

## Phase 5 — Advanced Diagnostics (Completed — Unit & GUI Tested)
- Mode 05 (O2 sensor monitoring, legacy non-CAN with explicit CAN notice).
- Mode 06 (On-board monitoring test results, CAN 9-byte parsing + UAS scaling).
- Mode 09 (Vehicle Information: VIN with ISO 3779 check digit, Calibration ID, CVN, ECU name via ISO-TP).
- Mode 08 explicitly guarded and documented as disabled for safety.
- GUI pages: `Vehicle Info` and `On-board Monitoring`.

## Phase 6 — Manufacturer-Specific Extensions (Framework Completed)
- Opt-in read-only plugin interface & registry (`src/obdscanner/manufacturers/`).
- Starts empty; no unverified OEM protocols or PIDs pre-loaded.
- Rejects non-read-only plugins and separates `verified_on_hardware` metadata.

## Phase 7 — Release & Packaging (Completed — Source & Spec Ready)
- Diagnostic History browser (`gui/history.py`) and Reports export (`services/report_service.py`, `gui/reports.py`).
- Full QA pass: 132 pytest passing, Ruff clean, MyPy strict clean across 81 files, 15-page GUI smoke test passing.
- PyInstaller spec (`packaging/universal_obd2_scanner.spec`), release notes (`docs/release_notes.md`), and updated documentation.
- Remaining before public binary release: live vehicle ECU testing across protocols + building/testing binaries on Linux, Windows, and macOS hosts.

