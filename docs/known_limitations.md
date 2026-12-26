# Known Limitations (Phase 1)

1. **No Vehicle ECU Communication Yet:** Phase 1 covers ELM327 adapter communication, initialization, capability probing, logging, and manual AT commands. OBD-II Modes 01–0A, PID decoding, DTCs, freeze frame, readiness, and ISO-TP belong to Phases 2–5.
2. **Physical Hardware Test Without Vehicle Link:** The physical `ELM327 v1.5` USB adapter on `/dev/ttyUSB0` (CH340 `1A86:7523`, 38400 baud) responded cleanly to AT commands, reported `ATDP: ISO 15765-4 (CAN 11/500)`, `ATDPN: 0`, and `ATRV: 0.0V`. Because `ATRV` returned `0.0V`, vehicle-side power/OBD-II pin 16 and live ECU communication have **not** yet been verified.
3. **Clone Firmware Variability:** The tested adapter reports `ELM327 v1.5` and returns `?` for `ATCS`. Other clone adapters (especially low-cost `v2.1` variants) may omit additional AT commands or hardware protocols (e.g., J1850 PWM/VPW).
4. **USB-Serial Port Enumeration Across OS:** While `serial.tools.list_ports` is cross-platform, physical testing has only been performed on Linux (`/dev/ttyUSB0`). Windows (`COM*`) and macOS (`/dev/cu.*`) enumeration rely on PySerial's standard implementation and have not yet been tested on real Windows/macOS hosts.
5. **GUI Headless Verification:** On headless environments without a display server (`$DISPLAY` unset), launching the full GUI requires X11/Wayland or `QT_QPA_PLATFORM=offscreen`.
6. **Raw Terminal Scope:** Raw OBD-II hex requests (e.g., `010C`, `03`, `04`, `08`) are intentionally blocked in the Phase 1 AT Terminal to preserve safety and phase discipline.
7. **No Database Persistence Yet:** Session history and raw logs are kept in bounded memory and optionally exported to TXT/CSV/JSONL or written to rotating log files under `data/logs/`. SQLite storage and migrations will be introduced in later phases.

