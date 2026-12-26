# Release Notes — Universal OBD2 Scanner v0.1.0

**Date:** 2026-12-27  
**Status:** Phases 1–7 Implemented (Adapter-Verified & Unit-Test Fixture-Verified)

## Highlights

- **Phase 1 — ELM327 Communication Foundation:** Cross-platform serial enumeration, port/baudrate auto-detection, thread-safe `SerialTransport` + `ELM327Client`, configurable init sequence, capability probing (`ATCS`), `0.0V` verification classification, raw TX/RX logging (TXT/CSV/JSONL), AT Terminal with safety guardrails, Light/Dark PySide6 UI.
- **Phase 2 — OBD-II Protocol Engine:** CAN 11/29-bit parser (`ATS0`/`ATS1`), ISO-TP multi-frame reassembly (single, first, consecutive, wrap-around, multi-ECU interleaving, ELM327 `ATH0` indexed output), ISO 9141-2 & ISO 14230 KWP2000 (with checksum validation), J1850 PWM/VPW, NRC `0x7F` decoding, `0100` ECU verification, chained Mode 01 supported PID discovery, and **ECU Scan** page.
- **Phase 3 — Live Data Engine:** 43 SAE J1979 Mode 01 PID decoders, `PIDManager`, adaptive non-blocking `QTimer` polling scheduler on worker `QThread`, 4 custom radial gauges, multi-curve **PyQtGraph** chart, min/max/current table, Pause/Resume/Stop/Clear, and CSV export.
- **Phase 4 — DTC Diagnostics, Readiness & SQLite:** Modes 02 (Freeze Frame), 03 (Stored), 07 (Pending), 0A (Permanent), Readiness (`0101`/`0141` Spark & Compression), confirmed-only Mode 04 Clear DTC, SQLite database (WAL, foreign keys, idempotent migrations, 11 core tables, retention pruning), honest `Unknown DTC` fallback, and licensed CSV import.
- **Phase 5 — Advanced Diagnostics:** Mode 05 (legacy O2 monitoring + CAN notice), Mode 06 (CAN 9-byte record parsing + UAS scaling + Pass/Out of Range), Mode 08 safety guard (strictly disabled), Mode 09 (multi-frame ISO-TP VIN with ISO 3779 check digit, CalID, CVN, ECU Name), **Vehicle Info** and **On-board Monitoring** pages.
- **Phase 6 — Manufacturer Extensions:** Opt-in, read-only `ManufacturerPlugin` ABC & `ManufacturerRegistry` (`src/obdscanner/manufacturers/`), starting intentionally empty with no unverified OEM claims.
- **Phase 7 — History, Reports & Packaging:** **Diagnostic History** viewer (SQLite), **Reports** page & `ReportService` (JSON / Markdown / HTML export with safe escaping), and PyInstaller spec (`packaging/universal_obd2_scanner.spec`).

## Verification

- `pytest --run-hardware`: **132 passed, 0 failed, 0 skipped** (`2.62 s`).
- `ruff check src tests app.py`: **All checks passed**.
- `mypy src`: **Success: no issues found in 81 source files**.
- Headless GUI smoke test (`QT_QPA_PLATFORM=offscreen`): **15/15 pages PASSED**.

## Packaging Command

Install PyInstaller in your target platform's virtual environment and build:

```bash
pip install pyinstaller
pyinstaller packaging/universal_obd2_scanner.spec
```

*(Note: Packaging spec is provided; binary builds have not yet been executed on Windows/macOS/Linux targets in this environment.)*

