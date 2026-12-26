# Known Limitations (Phases 1–4)

1. **Pending Diagnostic Phases:** Modes 05 (O2 monitoring), 06 (On-board monitoring tests), and 09 (Vehicle Info: VIN, CalID, CVN, ECU name) belong to Phase 5. Manufacturer-specific plugins belong to Phase 6. Reports/history browser and PyInstaller packaging belong to Phase 7.
2. **Empty DTC Dictionary by Default:** To avoid fabricating or distributing unlicensed DTC descriptions, `dtc_definitions` starts empty. Unknown codes are displayed honestly as **`Unknown DTC`**. Users can import a legitimately licensed CSV (`code,description[,category,possible_meaning,diagnostic_notes]`) from the **Trouble Codes** page.
3. **Physical Hardware Test Without Vehicle Link:** The physical `ELM327 v1.5` USB adapter on `/dev/ttyUSB0` (CH340 `1A86:7523`, 38400 baud) passed adapter-side tests (`ATRV: 0.0V`). Live vehicle ECU testing (12V OBD-II power, `0100`, live PIDs, DTC reads, freeze frame, readiness) has **not** yet been performed; protocol parsers, decoders, and OBD-II services are verified against unit-test fixtures only.
4. **Clone Firmware Variability:** The tested adapter reports `ELM327 v1.5` and returns `?` for `ATCS`. Some clone adapters omit specific protocols or extended AT commands.
5. **Cross-Platform Host Testing:** Serial port enumeration uses cross-platform `pyserial`, but physical testing has only been done on Linux (`/dev/ttyUSB0`).
6. **GUI Headless Verification:** Visual layout inspection on a live desktop display has not been performed in this environment; GUI checks ran under `QT_QPA_PLATFORM=offscreen`.
7. **Safety Boundaries:** Mode `04` (Clear DTC) requires explicit confirmation in both UI and `Mode04Service`. Mode `08` (Control/Actuation) is unconditionally blocked.
