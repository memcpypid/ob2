# Universal OBD2 Scanner

Modular desktop vehicle diagnostic software built on **ELM327** USB-serial adapters using **Python 3** and **PySide6**.

> **Current Stage:** Phase 1 — **ELM327 Communication Foundation** (`v0.1.0`)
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
- **Responsive PySide6 GUI** with **Dark** and **Light** themes and a dedicated `QThread` worker so serial I/O never freezes the UI.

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
- [Test Report](docs/test_report.md)
- [Known Limitations](docs/known_limitations.md)
- [Development Roadmap](docs/development_roadmap.md)

