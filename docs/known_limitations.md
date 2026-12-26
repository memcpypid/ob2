# Known Limitations (Phases 1–3)

1. **Pending Diagnostic Phases:** DTC reading/clearing, Freeze Frame, Readiness (Phase 4), Modes 05/06/09 (Phase 5), Manufacturer Extensions (Phase 6), and SQLite persistence are not yet implemented.
2. **Physical Hardware Test Without Vehicle Link:** The physical `ELM327 v1.5` USB adapter on `/dev/ttyUSB0` (CH340 `1A86:7523`, 38400 baud) passed adapter-side tests (`ATRV: 0.0V`). Live vehicle ECU testing (12V OBD-II power, `0100` positive response, real-time PID polling on a running engine) has **not** yet been performed; protocol parsers and PID decoders are verified against unit-test fixtures.
3. **Clone Firmware Variability:** The tested adapter reports `ELM327 v1.5` and returns `?` for `ATCS`. Some clone adapters omit specific protocols or extended AT commands, and polling throughput depends strongly on adapter latency and vehicle bus speed.
4. **Cross-Platform Host Testing:** Serial port enumeration uses cross-platform `pyserial`, but physical testing has only been done on Linux (`/dev/ttyUSB0`).
5. **GUI Headless Verification:** Visual layout inspection on a live desktop display has not been performed in this environment; GUI checks ran under `QT_QPA_PLATFORM=offscreen`.
6. **Raw Terminal Scope:** Raw OBD-II hex requests remain blocked in the AT Terminal; ECU probing and Live Data run through validated `ProtocolManager` / `PIDManager` services.
7. **Safety Boundaries:** Mode `04` (Clear DTC) is blocked by default, and Mode `08` (Control/Actuation) is unconditionally blocked.
