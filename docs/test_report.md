# Test Report — Phases 1 & 2

**Date:** 2026-12-27  
**Environment:** Linux, Python 3.10.12, `.venv`  
**Installed Versions:** `pyserial 3.5`, `PySide6 6.12.1`, `pytest 9.2.0`, `ruff 0.17.8`, `mypy 2.5.0`, `types-pyserial 3.5.0.20261226`

## 1. Automated Test Summary

Command executed:

```bash
.venv/bin/pytest --run-hardware -v
```

| Suite | Passed | Failed | Skipped | Duration |
|---|---:|---:|---:|---:|
| Unit Tests (`tests/unit/`) | 87 | 0 | 0 | — |
| Hardware Integration (`tests/integration/`) | 2 | 0 | 0 | — |
| **Total** | **89** | **0** | **0** | **2.33 s** |

New Phase 2 unit test coverage:
- `test_isotp.py` (7 tests): PCI classification, single frame, multi-frame VIN, multi-ECU interleaving, sequence wrap-around (> 15 frames), sequence error & incomplete detection, ELM327 `ATH0` indexed multi-frame output.
- `test_can_and_protocols.py` (7 tests): CAN 11-bit & 29-bit (spaced & compact `ATS0`), multi-ECU, ISO-TP multi-frame, ISO 9141-2 valid & corrupt checksum, ISO 14230-4 KWP2000 valid checksum & `ATH0`, J1850 VPW.
- `test_protocol_manager_and_mode01.py` (7 tests): supported PID bitmap decoding, protocol discovery with `0100` ECU verification, `NO DATA` / `BUS INIT ERROR` handling, NRC `7F 01 12` decoding, chained `0100`→`0120`→`0140` discovery, multi-ECU PID union, safety blocking of `04` and `08`.
- `test_validators.py`: added `normalize_obd_command()` safety and format test.

## 2. Static Analysis & Code Quality

| Check | Command | Result |
|---|---|---|
| Ruff Linter | `.venv/bin/ruff check src tests app.py` | **All checks passed** |
| MyPy (strict) | `.venv/bin/mypy src` | **Success: no issues found in 48 source files** |

## 3. Physical Hardware Verification

**Device:** `/dev/ttyUSB0` — WCH CH340 USB-Serial (`USB VID:PID=1A86:7523`, `38400` baud)  
**Vehicle ECU Link:** Not connected (`ATRV: 0.0V` → flagged as `needs_verification`).

Verified adapter-side:
- `ATZ`, `ATE0`, `ATL0`, `ATS0`, `ATH0`, `ATAT1`, `ATI`, `AT@1`, `ATDP`, `ATDPN`, `ATRV` all succeed cleanly (`4.5–17.5 ms` per command after `ATZ`).
- `ATCS` returns `?` (`unknown_command`), confirming clone capability probing works accurately.

## 4. GUI Headless Smoke Test (`QT_QPA_PLATFORM=offscreen`)

- Instantiated `MainWindow` with all 7 pages (`dashboard`, `connection`, `ecu_scan`, `terminal`, `logs`, `settings`, `about`).
- Switched Light ↔ Dark theme (verified theme-aware table color updates in `ConnectionPage` and `EcuScanPage`).
- Applied mock `AdapterInfo` (`0.0V` warning banner), `ProtocolDiscoveryResult`, and multi-ECU `SupportedPIDsResult`.
- Closed cleanly via thread-safe `BlockingQueuedConnection` disconnect to `AdapterWorker`.
- Result: **PASSED**.

## 5. Issues Found & Fixed

- **Phase 1 fix:** `validate_port_name()` now rejects `\r`, `\n`, `\x00` *before* calling `.strip()`.
- **Phase 1 polish:** Replaced dim `Qt.GlobalColor.darkGreen` / `darkYellow` table text with theme-aware `QColor` palettes across `ConnectionPage` and `EcuScanPage`.
- **Phase 1 polish:** `MainWindow.closeEvent()` now routes `disconnect_adapter` onto the worker thread via `QMetaObject.invokeMethod(..., BlockingQueuedConnection)`.
- **Phase 2 fixture fix:** Corrected two test fixture checksum bytes (`0x57` → `0xAA` for ISO 9141-2, `0x62` → `0x6E` for KWP2000) caught by our protocol checksum validator.
