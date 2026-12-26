# Known Limitations (Phases 1 & 2)

1. **No Live Data Charts or DTC Decoding Yet:** Phase 2 implements protocol parsing, ISO-TP reassembly, NRC `7F` decoding, `0100` ECU validation, and Mode 01 supported PID discovery. PID value decoding/charts (Phase 3), DTC/freeze-frame/readiness (Phase 4), Modes 05/06/09 (Phase 5), and SQLite persistence are not yet implemented.
2. **Physical Hardware Test Without Vehicle Link:** The physical `ELM327 v1.5` USB adapter on `/dev/ttyUSB0` (CH340 `1A86:7523`, 38400 baud) passed adapter-side tests (`ATRV: 0.0V`). Live vehicle ECU testing (12V OBD-II power, `0100` positive response) has **not** yet been performed; protocol parsers are currently verified against unit-test fixtures only.
3. **Clone Firmware Variability:** The tested adapter reports `ELM327 v1.5` and returns `?` for `ATCS`. Some clone adapters omit specific protocols (e.g., J1850 PWM/VPW) or extended AT commands.
4. **Cross-Platform Host Testing:** Serial port enumeration uses cross-platform `pyserial`, but physical testing has only been done on Linux (`/dev/ttyUSB0`).
5. **GUI Headless Verification:** Visual inspection on a live desktop display has not been performed in this environment; GUI checks ran under `QT_QPA_PLATFORM=offscreen`.
6. **Raw Terminal Scope:** Raw OBD-II hex requests remain blocked in the AT Terminal; ECU probing runs through the validated `ECU Scan` page and `ProtocolManager`.
7. **Safety Boundaries:** Mode `04` (Clear DTC) is blocked by default, and Mode `08` (Control/Actuation) is unconditionally blocked.

