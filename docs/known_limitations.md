# Known Limitations (Phases 1–5)

1. **Pending Phases:** Manufacturer-specific plugin architecture (Phase 6), Diagnostic History/Reports browser, and PyInstaller cross-platform packaging (Phase 7) are not yet implemented.
2. **Legacy Mode 06 Not Parsed:** CAN ISO 15765-4 9-byte Mode 06 records are parsed with a core UASID scaling subset; legacy non-CAN Mode 06 test IDs vary per OEM and are not parsed. Unknown UASIDs display raw scaled values with `raw(0xXX)` unit labels.
3. **No Speculative VIN Decoding:** `vin_decoder.py` validates format (17 chars, no `I`/`O`/`Q`) and position-9 ISO 3779 check digit, and splits WMI/VDS/VIS. It intentionally does **not** guess make, model, model year, engine, or transmission without a validated database.
4. **Empty DTC Dictionary by Default:** Unknown DTC codes display honestly as **`Unknown DTC`** until a legitimately licensed CSV is imported.
5. **Physical Hardware Test Without Vehicle Link:** The physical `ELM327 v1.5` USB adapter on `/dev/ttyUSB0` (CH340 `1A86:7523`, 38400 baud) passed adapter-side tests (`ATRV: 0.0V`). Live vehicle ECU testing has **not** yet been performed; Modes 01–0A services are verified against unit-test fixtures only.
6. **GUI Headless Verification:** Visual layout inspection on a live desktop display has not been performed in this environment; GUI checks ran under `QT_QPA_PLATFORM=offscreen`.
7. **Safety Boundaries:** Mode `04` (Clear DTC) requires explicit user confirmation. Mode `08` (Control/Actuation) is unconditionally disabled.
