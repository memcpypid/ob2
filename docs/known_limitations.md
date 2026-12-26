# Known Limitations (`v0.1.0`)

1. **No Live Vehicle ECU Test Yet:** The physical `ELM327 v1.5` USB adapter on `/dev/ttyUSB0` (CH340 `1A86:7523`, 38400 baud) passed adapter-side initialization and manual AT command tests (`ATRV: 0.0V` → flagged as `needs_verification`). Vehicle ECU communication (12V OBD-II power, `0100`, live PIDs, DTC reads, Mode 02/05/06/09) is verified against realistic unit-test fixtures only.
2. **Legacy Mode 06 Not Parsed:** CAN ISO 15765-4 9-byte Mode 06 records are parsed with a core UASID scaling subset; legacy non-CAN Mode 06 test IDs vary per OEM and are not parsed.
3. **No Speculative VIN Decoding:** `vin_decoder.py` validates format and ISO 3779 check digit without guessing make, model, model year, engine, or transmission.
4. **Empty DTC Dictionary by Default:** Unknown DTC codes display honestly as **`Unknown DTC`** until a legitimately licensed CSV is imported.
5. **Empty Manufacturer Plugin Registry:** `ManufacturerRegistry` starts empty; no unverified brand-specific PIDs or protocols are bundled.
6. **PyInstaller Binaries Not Built in This Environment:** `packaging/universal_obd2_scanner.spec` is ready, but `pyinstaller` is not installed in `.venv` and cross-platform builds on Windows/macOS/Linux hosts have not yet been executed.
7. **GUI Headless Verification:** Visual layout inspection on a live desktop display was not run in this environment; all 15 pages passed under `QT_QPA_PLATFORM=offscreen`.
8. **Safety Boundaries:** Mode `04` (Clear DTC) requires explicit user confirmation. Mode `08` (Control/Actuation) and non-read-only manufacturer plugins are strictly blocked.
