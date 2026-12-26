# Architecture — Universal OBD2 Scanner (Phase 1)

## Design Principles

1. **Strict Layered Separation:** Hardware I/O (`adapter/serial_transport.py`), ELM327 command logic (`adapter/elm327.py`, `adapter/response_parser.py`), session/service orchestration (`core/`, `services/`), and PySide6 UI (`gui/`) are decoupled via abstract interfaces and typed dataclasses.
2. **Testability Without Hardware:** `ELM327Client` and `AdapterDetector` depend on `SerialTransportProtocol`, allowing deterministic unit tests with `MockELM327Transport`.
3. **Non-Blocking GUI:** All blocking serial operations execute inside `AdapterWorker` running on a dedicated `QThread`. The GUI interacts exclusively through queued Qt signals/slots.
4. **No Fake Compatibility:** Every adapter capability is probed at runtime; unsupported commands (`?`) and ambiguous readings (`0.0V`) are surfaced clearly rather than masked.
5. **No Empty Placeholders:** Future Phase 2–6 packages (`protocols/`, `obd2/`, `manufacturers/`, `database/`) will be introduced when their corresponding phases begin.

## Layer Diagram

```text
+-----------------------------------------------------------------------+
|  GUI Layer (PySide6)                                                  |
|  MainWindow | Dashboard | Connection | AT Terminal | Logs | Settings  |
+------------------------------+----------------------------------------+
                               | Qt signals / slots
                               v
+-----------------------------------------------------------------------+
|  Background Worker (QThread)                                          |
|  AdapterWorker                                                        |
+------------------------------+----------------------------------------+
                               |
                               v
+-----------------------------------------------------------------------+
|  Core & Services                                                      |
|  SessionManager | EventManager | CommunicationLogService | AppConfig  |
+------------------------------+----------------------------------------+
                               |
                               v
+-----------------------------------------------------------------------+
|  Adapter Engine                                                       |
|  AdapterDetector | ELM327Client | response_parser | commands          |
+------------------------------+----------------------------------------+
                               | SerialTransportProtocol (ABC)
                               v
+-----------------------------------------------------------------------+
|  Transport Layer                                                      |
|  SerialTransport (PySerial)    |    MockELM327Transport (Tests)       |
+-----------------------------------------------------------------------+
```

## Key Architectural Decisions (ADR Summary)

| ID | Decision | Rationale |
|---|---|---|
| ADR-001 | Use JSON (`data/settings.json`) for Phase 1 configuration | Built-in standard library support in Python 3.10+ (no extra TOML write dependency needed) with atomic writes via temp file rename. |
| ADR-002 | Read serial chunks until `>` prompt or monotonic deadline | Handles slow responses, fragmented USB-UART packets, and missing prompts (truncated reads) accurately without fixed blind sleeps. |
| ADR-003 | Flag `ATRV <= 0.5V` as `NEEDS_VERIFICATION` | Many USB adapters report `0.0V` when unplugged from OBD-II pin 16 or lacking sensing circuitry; treating it as valid would mislead users. |
| ADR-004 | Flag `ELM327 v1.5` as an informational clone indicator | Elm Electronics never officially released v1.5, so capability probing is used instead of assuming full command support. |
| ADR-005 | Block raw OBD-II hex commands in Phase 1 AT Terminal | Enforces safety and phase boundaries; vehicle ECU requests belong to Phase 2 with proper protocol framing and validation. |
| ADR-006 | Omit empty placeholder folders for Phases 2–6 | Prevents misleading stub modules and keeps the repository honest and maintainable. |

## Data Flow on Connect & Initialize

1. User clicks **Connect & Initialize** in `ConnectionPage`.
2. `MainWindow` persists `last_port`/`baudrate` and emits `_sig_connect` to `AdapterWorker` (on `QThread`).
3. `AdapterWorker` opens `SerialTransport` (8N1, no flow control, configurable timeouts).
4. `ELM327Client.initialize()` runs the configurable AT command sequence (`ATZ` → `ATE0` → `ATL0` → `ATS0` → `ATH0/1` → `ATAT0/1/2` → `ATI` → `AT@1` → `ATDP` → `ATDPN` → `ATRV` → optional `ATCS`).
5. Each exchange is cleaned, classified, logged to `CommunicationLogService` and rotating file log (`data/logs/elm327_comm.log`), and emitted to the UI.
6. Final `AdapterInfo` (including capability map, warnings, voltage classification, and init step timings) updates `DashboardPage`, `ConnectionPage`, and top status badges.

