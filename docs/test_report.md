# Test Report — Phase 1 (ELM327 Communication Foundation)

**Date:** 2026-12-26  
**Environment:** Linux, Python 3.10.12, `.venv`  
**Installed Versions:** `pyserial 3.5`, `PySide6 6.12.1`, `pytest 9.2.0`, `ruff 0.17.8`, `mypy 2.5.0`, `types-pyserial 3.5.0.20261226`

## 1. Automated Test Summary

Command executed:

```bash
.venv/bin/pytest --run-hardware -v
```

| Suite | Passed | Failed | Skipped | Duration |
|---|---:|---:|---:|---:|
| Unit Tests (`tests/unit/`) | 65 | 0 | 0 | — |
| Hardware Integration (`tests/integration/`) | 2 | 0 | 0 | — |
| **Total** | **67** | **0** | **0** | **2.31 s** |

Default offline run (without `--run-hardware`):
- `65 passed, 2 skipped` (hardware tests are cleanly opt-in via `--run-hardware` or `OBD_HARDWARE_TEST=1`).

## 2. Static Analysis & Code Quality

| Check | Command | Result |
|---|---|---|
| Ruff Linter | `.venv/bin/ruff check src tests app.py` | **All checks passed** |
| MyPy (strict) | `.venv/bin/mypy src` | **Success: no issues found in 33 source files** |
| Bytecode Compile | `.venv/bin/python -m compileall -q app.py src tests` | **Clean** |

## 3. Physical Hardware Verification

**Device:** `/dev/ttyUSB0` — WCH CH340 USB-Serial (`USB VID:PID=1A86:7523`, `38400` baud)  
**Vehicle Connection:** Not connected / `ATRV: 0.0V` (vehicle ECU not tested in Phase 1).

Observed initialization sequence output:

| Command | Status | Latency | Response |
|---|---|---:|---|
| `ATZ` | `data` | `1501.4 ms` | `ELM327 v1.5` |
| `ATE0` | `ok` | `5.3 ms` | `OK` |
| `ATL0` | `ok` | `5.0 ms` | `OK` |
| `ATS0` | `ok` | `5.0 ms` | `OK` |
| `ATH0` | `ok` | `5.0 ms` | `OK` |
| `ATAT1` | `ok` | `5.1 ms` | `OK` |
| `ATI` | `data` | `17.5 ms` | `ELM327 v1.5` |
| `AT@1` | `data` | `11.3 ms` | `OBDII to RS232 Interpreter` |
| `ATDP` | `data` | `10.7 ms` | `ISO 15765-4 (CAN 11/500)` |
| `ATDPN` | `data` | `7.9 ms` | `0` |
| `ATRV` | `data` | `15.6 ms` | `0.0V` → classified as `needs_verification` |
| `ATCS` | `unknown_command` | `4.5 ms` | `?` |

Detected warnings:
- Reports `ELM327 v1.5` (informational clone firmware indicator).
- `0.0V` reported by `ATRV` flagged as **Verification Required**.
- `ATCS` unsupported (`?`), demonstrating why capability probing is required.

## 4. GUI Headless Smoke Test

Command executed with `QT_QPA_PLATFORM=offscreen`:
- Instantiated `MainWindow`
- Navigated across all 6 Phase 1 pages (`dashboard`, `connection`, `terminal`, `logs`, `settings`, `about`)
- Switched Dark ↔ Light themes
- Applied `ConnectionState.CONNECTED` and `AdapterInfo` with `0.0V` warning banner
- Closed cleanly (`QThread` shutdown completed without hanging)
- Result: **PASSED**

## 5. Bug Caught & Fixed During QA

- `validate_port_name()` previously stripped whitespace before checking for `\r`/`\n`, allowing trailing `\r` to pass validation. Fixed to reject `\r`, `\n`, and `\x00` before calling `.strip()`.

## 6. Phase 1 Acceptance Criteria Checklist

1. Detect `/dev/ttyUSB0` on Linux — **Verified on physical host**
2. Cross-platform serial enumeration (Windows/macOS via `pyserial`) — **Implemented** (not yet hardware-tested on Windows/macOS)
3. Connect at `38400` baud — **Verified on physical adapter**
4. Execute `ATZ` — **Verified on physical adapter**
5. Execute `ATI` — **Verified on physical adapter**
6. Read `ATDP` and `ATDPN` — **Verified on physical adapter**
7. Read `ATRV` and classify `0.0V` as needing verification — **Verified on physical adapter & unit tests**
8. Manual AT command execution — **Verified via engine, hardware test, and TerminalPage**
9. Non-blocking GUI (`QThread` worker) — **Implemented & verified via headless smoke test**
10. All unit tests passing — **65/65 unit + 2/2 hardware passed**
11. Installation & usage documentation — **Available in `README.md` and `docs/`**

