# Universal OBD2 Scanner

Modular desktop vehicle diagnostic software built on **ELM327** USB-serial adapters using **Python 3** and **PySide6**.

> **Current Stage:** `v0.1.0` — **Phases 1–7 Implemented** (Adapter-Verified on `/dev/ttyUSB0`; OBD-II services verified with unit-test fixtures)
>
> Vehicle compatibility is **not** guaranteed universally. Actual diagnostic support depends on the vehicle's ECU, model year, OBD-II protocol, ELM327 hardware, firmware version, and supported diagnostic services.

---

## Phase 1 Features

- **Cross-platform serial port enumeration** (Linux `/dev/ttyUSB*`, `/dev/ttyACM*`, `/dev/rfcomm*`; Windows `COM*`; macOS `/dev/cu.*`) ranking known USB-to-serial bridge chips (CH340, FTDI, CP210x, PL2303) first.
- **ELM327 auto-detection** across ports and configurable baudrates (`38400`, `115200`, `9600`, `57600`, `19200`, custom).
- **Layered communication engine** strictly separating PySerial transport (`serial_transport.py`) from AT protocol logic (`elm327.py`) and GUI (`gui/`).
- **Configurable initialization sequence**: `ATZ`, `ATE0`, `ATL0`, `ATS0`, `ATH0`/`ATH1`, `ATAT0`/`ATAT1`/`ATAT2`, `ATI`, `AT@1`, `ATDP`, `ATDPN`, `ATRV`, plus safe read-only capability probing (`ATCS`).
- **Voltage classification**: `ATRV` readings of `0.0V` (or `<= 0.5V`) are explicitly classified as **Verification Required (`NEEDS_VERIFICATION`)** rather than valid battery voltage.
- **Adapter capability & clone indicator detection**: non-destructive checks record which AT commands respond cleanly vs. `?`.
- **AT Command Terminal** with quick-command chips, command history (Up/Down), safety guardrails (blocking OBD-II Mode 04 / Mode 08 and warning on baudrate/PP-mutating AT commands), raw TX/RX output, timestamps, copy, and export.
- **Raw TX/RX Communication Logs** with filtering and export to **TXT**, **CSV**, and **JSONL**.
- **Responsive PySide6 GUI** with **Dark** and **Light** themes, theme-aware status table colors, and a dedicated `QThread` worker with thread-safe shutdown so serial I/O never freezes the UI.

## Phase 2 Features

- **Validated OBD-II request channel** (`ELM327Client.send_obd_command()` + `normalize_obd_command()`), blocking Mode `08` unconditionally and Mode `04` by default.
- **Modular protocol parsers** under `src/obdscanner/protocols/`:
  - `iso15765.py` + `can.py` — ISO 15765-4 CAN (11-bit & 29-bit, spaced & compact `ATS0` formats, multi-ECU)
  - `isotp.py` — ISO 15765-2 (ISO-TP) single-frame, multi-frame, wrap-around sequence checks, multi-ECU interleaving, and ELM327 `ATH0` indexed multi-frame output (`0: ...`, `1: ...`)
  - `iso9141.py` — ISO 9141-2 with `ATH1` checksum verification & `ATH0` fallback
  - `iso14230.py` — ISO 14230-4 KWP2000 (5-baud & fast init) with `ATH1` checksum verification & `ATH0` fallback
  - `j1850.py` — SAE J1850 PWM & VPW headered/headerless parsing
- **Negative Response Code (`7F <sid> <nrc>`) decoding** (`obd2/nrc.py`).
- **Protocol discovery & ECU validation** (`protocol_manager.py`): validates active protocol with a real read-only `0100` ECU probe instead of assuming adapter-reported `ATDP` means a live ECU link.
- **Mode 01 supported PID discovery** (`obd2/services/mode01.py` + `pid_catalog.py`): chains `0100` → `0120` → ... → `01C0` strictly from ECU bitmaps and tracks per-ECU support.
- **ECU Scan GUI page** (`gui/ecu_scan.py`) plus separate top-bar **Adapter** and **ECU** status badges.

## Phase 3 Features

- **SAE J1979 Mode 01 PID decoder** (`obd2/pid_decoder.py`): RPM, vehicle speed, coolant & intake/oil/ambient temperatures, engine load, throttle & pedal positions, MAF, MAP, fuel pressure, STFT/LTFT (Banks 1 & 2), O2 sensors (B1S1–B2S4 with voltage + STFT), timing advance, control module voltage, fuel rate, EGR, EVAP, fuel tank level, run time, distances, and equivalence ratio.
- **PID Manager** (`obd2/pid_manager.py`): ties ECU-discovered supported PIDs to decodable definitions without assuming universal support.
- **Adaptive Polling Scheduler & Live Data Service** (`services/live_data_service.py`): bounded ring buffer, min/max/current/error stats, non-blocking `QTimer`-driven round-robin polling on the worker `QThread`, latency-adaptive delay & failing-PID backoff, and **CSV export**.
- **Live Data GUI page** (`gui/live_data.py` + `gui/widgets/gauge_widget.py`): PID selector (marking ECU-verified PIDs), 4 custom radial gauges, multi-curve real-time **PyQtGraph** line chart with Light/Dark theme support, min/max/current table, Pause/Resume/Stop/Clear, and Export CSV.

## Phase 4 Features

- **DTC decoding & classification** (`obd2/dtc_manager.py`): SAE J2012 2-byte decoder (`P`, `C`, `B`, `U`), CAN count-byte & legacy K-line payload parsing, and honest **`Unknown DTC`** fallback (no fabricated descriptions).
- **OBD-II Services**:
  - `mode02.py` — Mode 02 Freeze Frame trigger DTC (`020200`) & sensor snapshot decoding
  - `mode03.py` — Mode 03 Stored DTCs
  - `mode04.py` — Mode 04 Clear DTCs (refuses to run without explicit `user_confirmed=True`)
  - `mode07.py` — Mode 07 Pending DTCs
  - `mode0a.py` — Mode 0A Permanent DTCs
- **Readiness Monitor decoding** (`obd2/readiness.py`): Mode 01 PID `0101` & `0141` MIL status, DTC count, Spark vs. Compression ignition monitors.
- **SQLite database & migrations** (`database/connection.py`, `migrations/001_initial.sql`, `repositories.py`): WAL mode, `PRAGMA foreign_keys = ON`, idempotent SQL migrations, 11 core tables (`adapters`, `vehicles`, `ecu_modules`, `diagnostic_sessions`, `dtc_definitions`, `diagnostic_trouble_codes`, `freeze_frames`, `live_data_records`, `scan_results`, `adapter_logs`, `application_settings`), retention pruning, and licensed CSV import for `dtc_definitions`.
- **GUI pages**: `Trouble Codes` (`gui/dtc_viewer.py`), `Freeze Frame` (`gui/freeze_frame.py`), and `Readiness Monitor` (`gui/readiness.py`).

## Phase 5 Features

- **Mode 05 — O2 Sensor Monitoring** (`obd2/services/mode05.py`): legacy non-CAN support with explicit CAN compatibility notice.
- **Mode 06 — On-board Monitoring Test Results** (`obd2/services/mode06.py`): OBDMID bitmap discovery, CAN 9-byte record parsing, UAS scaling subset, min/max limits, and Pass / Out of Range status.
- **Mode 08 — Disabled Safety Guard** (`obd2/services/mode08.py`): documents and enforces why actuation/control commands remain disabled.
- **Mode 09 — Vehicle Information** (`obd2/services/mode09.py` + `obd2/vin_decoder.py`): VIN (ISO-TP multi-frame + ISO 3779 check digit validation, without speculative make/model guessing), Calibration IDs, CVNs, and ECU names.
- **GUI pages**: `Vehicle Info` (`gui/vehicle_info.py`) and `On-board Monitoring` (`gui/onboard_monitoring.py`).

## Phase 6 & 7 Features

- **Manufacturer Plugin Architecture** (`src/obdscanner/manufacturers/`): opt-in, read-only `ManufacturerPlugin` ABC and `ManufacturerRegistry` (starts empty; rejects non-read-only plugins).
- **Diagnostic History** (`gui/history.py`): browse SQLite-persisted diagnostic sessions and DTC reads.
- **Reports** (`services/report_service.py` + `gui/reports.py`): preview and export structured session reports in **JSON**, **Markdown**, and escaped **HTML**.
- **Packaging**: cross-platform PyInstaller spec at `packaging/universal_obd2_scanner.spec`.

---

## Safety Policy

This software prioritizes **read-only** operations. The following are intentionally **not** implemented or enabled:
- Automatic DTC clearing (Mode 04)
- On-board system control / component actuation (Mode 08)
- ECU coding, flashing, transmission adaptation, or service resets
- Unvalidated raw OBD-II requests from the Phase 1 AT Terminal

---

## Project Structure

```text
universal-obd2-scanner/
├── app.py                              # Desktop launcher script
├── pyproject.toml                      # Project metadata, Ruff, MyPy, Pytest config
├── requirements.txt                    # Runtime dependencies
├── requirements-dev.txt                # Test, lint, and type-check dependencies
├── README.md
├── src/
│   └── obdscanner/
│       ├── __init__.py
│       ├── __main__.py                 # Main entrypoint
│       ├── config.py                   # JSON configuration dataclasses
│       ├── adapter/
│       │   ├── base.py                 # Transport ABC & data models
│       │   ├── commands.py             # AT command metadata, protocol map, VID/PID table
│       │   ├── response_parser.py      # Response cleaning, status, voltage, protocol, FW parsers
│       │   ├── serial_transport.py     # PySerial transport & cross-platform port enumeration
│       │   ├── elm327.py               # ELM327 command engine, init, capability probing
│       │   └── adapter_detector.py     # Port/baudrate auto-detection
│       ├── core/
│       │   ├── event_manager.py        # Thread-safe pub/sub event bus
│       │   └── session_manager.py      # Active session state & exchange routing
│       ├── services/
│       │   └── logging_service.py      # Bounded TX/RX history & TXT/CSV/JSONL export
│       ├── gui/
│       │   ├── main_window.py          # Responsive desktop shell & QThread lifecycle
│       │   ├── dashboard.py            # Phase 1 overview & roadmap transparency
│       │   ├── connection.py           # Port scan, connect, init steps & capabilities
│       │   ├── terminal.py             # AT Command Terminal
│       │   ├── log_viewer.py           # Raw TX/RX log viewer & exporter
│       │   ├── settings.py             # Theme, serial timeouts & init options
│       │   ├── about.py                # Safety & compatibility notice
│       │   ├── widgets/status_widgets.py
│       │   ├── workers/adapter_worker.py
│       │   └── themes/theme_manager.py # Dark & Light QSS themes
│       └── utils/
│           ├── exceptions.py           # Structured exception hierarchy
│           ├── logger.py               # App + raw communication rotating loggers
│           └── validators.py           # Port, baudrate, timeout, AT command validators
├── tests/
│   ├── conftest.py                     # MockELM327Transport & --run-hardware option
│   ├── fixtures/elm327_responses.py    # Realistic v1.5, CAN, ISO 9141, KWP2000 & error fixtures
│   ├── unit/                           # Fast offline unit tests
│   └── integration/                    # Opt-in physical ELM327 integration tests
├── docs/                               # Architecture, commands, protocols, reports, roadmap
└── data/                               # Runtime settings & logs (created automatically)
```

---

## Installation (Virtual Environment)

```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

```powershell
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

### Linux Serial Permissions

If `/dev/ttyUSB0` reports *Permission denied*, add your user to the `dialout` group (re-login required):

```bash
sudo usermod -aG dialout $USER
```

---

## Running the Application

```bash
.venv/bin/python app.py
```

Or via module execution:

```bash
PYTHONPATH=src .venv/bin/python -m obdscanner
```

---

## Running Tests & Code Quality Checks

```bash
# Unit tests (mock ELM327, no hardware required)
.venv/bin/pytest

# Physical hardware integration tests (requires ELM327 USB adapter)
.venv/bin/pytest --run-hardware tests/integration/test_elm327_hardware.py

# Optional custom port/baudrate
OBD_TEST_PORT=/dev/ttyUSB0 OBD_TEST_BAUD=38400 .venv/bin/pytest --run-hardware tests/integration/test_elm327_hardware.py

# Linting & static type checks
.venv/bin/ruff check src tests app.py
.venv/bin/mypy src
```

---

## Documentation

- [Architecture](docs/architecture.md)
- [ELM327 AT Commands](docs/elm327_commands.md)
- [Supported Protocols](docs/supported_protocols.md)
- [OBD-II Modes](docs/obd2_modes.md)
- [Test Report](docs/test_report.md)
- [Known Limitations](docs/known_limitations.md)
- [Release Notes](docs/release_notes.md)
- [Development Roadmap](docs/development_roadmap.md)

