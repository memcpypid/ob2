# Test Report — Phases 1–3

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
| Unit Tests (`tests/unit/`) | 106 | 0 | 0 | — |
| Hardware Integration (`tests/integration/`) | 2 | 0 | 0 | — |
| **Total** | **108** | **0** | **0** | **2.46 s** |

New Phase 3 unit test coverage (`test_pid_decoder_and_live_data.py`, 19 tests):
- SAE J1979 decoding formulas across 14 core PIDs (Load, Coolant, STFT/LTFT, Fuel Pressure, MAP, RPM, Speed, Timing Advance, Intake Temp, MAF, Throttle, Control Module Voltage, Fuel Rate).
- O2 sensor voltage + STFT decoding (including `0xFF` = `STFT: N/A`).
- Graceful failure on truncated payloads and unimplemented PIDs.
- `PIDManager` single-PID read & `NO DATA` error handling.
- `AdaptivePollScheduler` round-robin ordering, latency-bounded gap calculation, and failing-PID backoff.
- `LiveDataService` bounded ring buffer, bounded chart series, min/max/current/error statistics, and CSV export.

## 2. Static Analysis & Code Quality

| Check | Command | Result |
|---|---|---|
| Ruff Linter | `.venv/bin/ruff check src tests app.py` | **All checks passed** |
| MyPy (strict) | `.venv/bin/mypy src` | **Success: no issues found in 53 source files** |

## 3. Physical Hardware Verification

**Device:** `/dev/ttyUSB0` — WCH CH340 USB-Serial (`USB VID:PID=1A86:7523`, `38400` baud)  
**Vehicle ECU Link:** Not connected (`ATRV: 0.0V` → flagged as `needs_verification`).

Verified adapter-side:
- `ATZ`, `ATE0`, `ATL0`, `ATS0`, `ATH0`, `ATAT1`, `ATI`, `AT@1`, `ATDP`, `ATDPN`, `ATRV` succeed cleanly.
- `ATCS` returns `?` (`unknown_command`), accurately reflected by capability probing.

## 4. GUI Headless Smoke Test (`QT_QPA_PLATFORM=offscreen`)

- Verified `pyqtgraph` is active (`_HAS_PYQTGRAPH is True`).
- Instantiated `MainWindow` with all 8 pages (`dashboard`, `connection`, `ecu_scan`, `live_data`, `terminal`, `logs`, `settings`, `about`).
- Switched Light ↔ Dark themes (updating `ConnectionPage`, `EcuScanPage`, `LiveDataPage` chart axes/background, and `AnalogGaugeWidget`).
- Fed live RPM and Coolant Temp readings through `LiveDataPage.handle_reading()` updating gauges, PyQtGraph curves, and min/max/current table.
- Closed cleanly via thread-safe `BlockingQueuedConnection` disconnect and timer shutdown.
- Result: **PASSED**.
