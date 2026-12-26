# Final Test Report — Phases 1–7 (`v0.1.0`)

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
| Unit Tests (`tests/unit/`) | 130 | 0 | 0 | — |
| Hardware Integration (`tests/integration/`) | 2 | 0 | 0 | — |
| **Total** | **132** | **0** | **0** | **2.62 s** |

## 2. Static Analysis & Code Quality

| Check | Command | Result |
|---|---|---|
| Ruff Linter | `.venv/bin/ruff check src tests app.py` | **All checks passed** |
| MyPy (strict) | `.venv/bin/mypy src` | **Success: no issues found in 81 source files** |

## 3. Physical Hardware Verification

**Device:** `/dev/ttyUSB0` — WCH CH340 USB-Serial (`USB VID:PID=1A86:7523`, `38400` baud)  
**Vehicle ECU Link:** Not connected (`ATRV: 0.0V` → flagged as `needs_verification`).

Verified adapter-side:
- `ATZ`, `ATE0`, `ATL0`, `ATS0`, `ATH0`, `ATAT1`, `ATI`, `AT@1`, `ATDP`, `ATDPN`, `ATRV` succeed cleanly.
- `ATCS` returns `?` (`unknown_command`), accurately captured by capability probing.

## 4. GUI Headless Smoke Test (`QT_QPA_PLATFORM=offscreen`)

- Instantiated `MainWindow(db_manager=DatabaseManager(':memory:'))` with all **15** pages: `dashboard`, `connection`, `vehicle_info`, `ecu_scan`, `live_data`, `dtc`, `freeze_frame`, `readiness`, `monitoring`, `terminal`, `history`, `reports`, `logs`, `settings`, `about`.
- Switched Light ↔ Dark themes across theme-aware pages.
- Refreshed `DiagnosticHistoryPage` and `ReportsPage` preview cleanly.
- Result: **PASSED**.
