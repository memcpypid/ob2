# Development Roadmap

## Phase 1 — ELM327 Communication Foundation (Current)
- Project scaffold, packaging config (`pyproject.toml`), virtual environment setup.
- Cross-platform serial enumeration & ELM327 auto-detection.
- Decoupled `SerialTransport` + `ELM327Client` command engine.
- Configurable initialization (`ATZ`, `ATE0`, `ATL0`, `ATS0`, `ATH0/1`, `ATAT0/1/2`, `ATI`, `AT@1`, `ATDP`, `ATDPN`, `ATRV`).
- Safe capability probing (`ATCS`) and `0.0V` verification classification.
- Raw TX/RX logging with TXT/CSV/JSONL export.
- PySide6 GUI with Dark/Light themes, `QThread` worker, Connection view, AT Terminal, Log Viewer, Settings, and About.
- Unit tests with `MockELM327Transport` + opt-in physical hardware integration tests.

## Phase 2 — OBD-II Protocol Engine
- `src/obdscanner/protocols/` (base, protocol manager, ISO 9141-2, ISO 14230 KWP2000, ISO 15765-4 CAN, ISO-TP reassembly).
- ECU discovery and multi-ECU response handling.
- Mode 01 supported PID bitmap discovery (`0100`, `0120`, `0140`, etc.).
- Strict request/response validation and error classification.

## Phase 3 — Live Data Engine
- SAE J1979 PID decoder (`pid_manager.py`, `pid_decoder.py`).
- Adaptive polling scheduler running in background worker.
- Real-time PyQtGraph charts, gauges, data table (min/max/current), pause/resume, CSV export.

## Phase 4 — DTC Diagnostics & Readiness
- Modes 02 (Freeze Frame), 03 (Stored DTC), 07 (Pending DTC), 0A (Permanent DTC).
- Readiness monitor decoding (`0101` / `0141`).
- SQLite database schema & migrations; properly sourced and licensed local DTC database (`Unknown DTC` fallback).
- Mode 04 (Clear DTC) only with explicit user confirmation dialog explaining readiness reset effects.

## Phase 5 — Advanced Diagnostics
- Mode 05 (O2 sensor monitoring, protocol-dependent).
- Mode 06 (On-board monitoring test results).
- Mode 09 (Vehicle Information: VIN, Calibration ID, CVN, ECU name) with multi-frame ISO-TP parsing.
- Mode 08 remains disabled/documented for safety.

## Phase 6 — Manufacturer-Specific Extensions
- Plugin interface and registry under `src/obdscanner/manufacturers/`.
- Strictly opt-in, documented, and hardware-tested brand extensions.

## Phase 7 — Release & Packaging
- Full QA pass, performance profiling, PyInstaller builds (Linux/Windows/macOS), user guide, release notes.

