# Test Report — Phases 1–4

**Date:** 2026-12-27  
**Environment:** Linux, Python 3.10.12, `.venv`  
**Installed Versions:** `pyserial 3.5`, `PySide6 6.12.1`, `pyqtgraph 0.14.0`, `numpy 2.2.6`, `pytest 9.2.0`, `ruff 0.17.8`, `mypy 2.5.0`, `types-pyserial 3.5.0.20261226`

## 1. Automated Test Summary

Command executed:

```bash
.venv/bin/pytest --run-hardware -v
```

| Suite | Passed | Failed | Skipped | Duration |
|---|---:|---:|---:|---:|
| Unit Tests (`tests/unit/`) | 122 | 0 | 0 | — |
| Hardware Integration (`tests/integration/`) | 2 | 0 | 0 | — |
| **Total** | **124** | **0** | **0** | **2.59 s** |

New Phase 4 unit test coverage (16 new tests):
- `test_dtc_and_modes.py` (13 tests): SAE J2012 DTC pair decoding (`P`/`C`/`B`/`U`, `P1xxx`, `0000` padding), category classification, CAN count-byte & legacy K-line payload parsing, Modes 03/07/0A with known lookup & `Unknown DTC` fallback, Mode 04 refusing execution without `user_confirmed=True`, Mode 02 Freeze Frame snapshot decoding, Readiness Spark & Compression decoding, and `0101`+`0141` merging.
- `test_database.py` (3 tests): idempotent migrations with `PRAGMA foreign_keys = ON` and all 11 core tables, empty default DTC repo + licensed CSV import + upsert, diagnostic session/DTC/freeze-frame/scan persistence, and `live_data_records` retention pruning.

## 2. Static Analysis & Code Quality

| Check | Command | Result |
|---|---|---|
| Ruff Linter | `.venv/bin/ruff check src tests app.py` | **All checks passed** |
| MyPy (strict) | `.venv/bin/mypy src` | **Success: no issues found in 68 source files** |

## 3. Physical Hardware Verification

**Device:** `/dev/ttyUSB0` — WCH CH340 USB-Serial (`USB VID:PID=1A86:7523`, `38400` baud)  
**Vehicle ECU Link:** Not connected (`ATRV: 0.0V` → flagged as `needs_verification`).

Verified adapter-side:
- `ATZ`, `ATE0`, `ATL0`, `ATS0`, `ATH0`, `ATAT1`, `ATI`, `AT@1`, `ATDP`, `ATDPN`, `ATRV` succeed cleanly.
- `ATCS` returns `?` (`unknown_command`), accurately captured by capability probing.

## 4. GUI Headless Smoke Test (`QT_QPA_PLATFORM=offscreen`)

- Instantiated `MainWindow(db_manager=DatabaseManager(':memory:'))` with all 11 pages (`dashboard`, `connection`, `ecu_scan`, `live_data`, `dtc`, `freeze_frame`, `readiness`, `terminal`, `logs`, `settings`, `about`).
- Switched Light ↔ Dark themes across theme-aware pages.
- Populated `TroubleCodesPage`, `FreezeFramePage`, and `ReadinessPage` with realistic records and closed cleanly via thread-safe `BlockingQueuedConnection` disconnect + DB close.
- Result: **PASSED**.
