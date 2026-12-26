# Test Report — Phases 1–5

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
| Unit Tests (`tests/unit/`) | 128 | 0 | 0 | — |
| Hardware Integration (`tests/integration/`) | 2 | 0 | 0 | — |
| **Total** | **130** | **0** | **0** | **2.55 s** |

New Phase 5 unit test coverage (`test_advanced_modes.py`, 6 tests):
- ISO 3779 VIN validation (valid check digit, mismatch warning, invalid charset/length).
- Mode 05 explicit CAN protocol rejection + legacy ISO 9141-2 parsing.
- Mode 06 CAN 9-byte parsing (Pass & Out of Range limits) + OBDMID discovery over multi-frame ISO-TP.
- Mode 08 strictly disabled safety guard.
- Mode 09 multi-frame ISO-TP VIN, Calibration ID, CVN, and ECU Name parsing & service orchestration.

## 2. Static Analysis & Code Quality

| Check | Command | Result |
|---|---|---|
| Ruff Linter | `.venv/bin/ruff check src tests app.py` | **All checks passed** |
| MyPy (strict) | `.venv/bin/mypy src` | **Success: no issues found in 75 source files** |

## 3. Physical Hardware Verification

**Device:** `/dev/ttyUSB0` — WCH CH340 USB-Serial (`USB VID:PID=1A86:7523`, `38400` baud)  
**Vehicle ECU Link:** Not connected (`ATRV: 0.0V` → flagged as `needs_verification`).

Verified adapter-side:
- `ATZ`, `ATE0`, `ATL0`, `ATS0`, `ATH0`, `ATAT1`, `ATI`, `AT@1`, `ATDP`, `ATDPN`, `ATRV` succeed cleanly.
- `ATCS` returns `?` (`unknown_command`), accurately captured by capability probing.

## 4. GUI Headless Smoke Test (`QT_QPA_PLATFORM=offscreen`)

- Instantiated `MainWindow(db_manager=DatabaseManager(':memory:'))` with all 13 pages (`dashboard`, `connection`, `vehicle_info`, `ecu_scan`, `live_data`, `dtc`, `freeze_frame`, `readiness`, `monitoring`, `terminal`, `logs`, `settings`, `about`).
- Switched Light ↔ Dark themes across theme-aware pages.
- Populated `VehicleInfoPage` and `OnboardMonitoringPage` (Mode 06 + Mode 05 CAN notice) and closed cleanly.
- Result: **PASSED**.
