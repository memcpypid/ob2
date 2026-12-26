# Supported Protocols (Phase 2)

> **Important:** Protocol parsers below are implemented and verified against realistic **unit-test fixtures**. **No protocol is claimed as vehicle-ECU verified** until tested against a live vehicle with ignition ON and ~12V+ at OBD-II pin 16.

| Code | Protocol | Parser Module | Unit Test Status | Live Vehicle ECU Status |
|---|---|---|---|---|
| `0` | Automatic (`ATSP0`) | `protocol_manager.py` | Passed (auto → `A6` discovery & `NO DATA` fallback) | Adapter-side tested (`ATDPN: 0`, `ATRV: 0.0V`) |
| `1` | SAE J1850 PWM (41.6 kbaud) | `protocols/j1850.py` | Factory mapped | Untested on hardware |
| `2` | SAE J1850 VPW (10.4 kbaud) | `protocols/j1850.py` | Passed (`ATH1` fixture) | Untested on hardware |
| `3` | ISO 9141-2 (5 baud init) | `protocols/iso9141.py` | Passed (`ATH1` valid & bad checksum) | Untested on hardware |
| `4` | ISO 14230-4 KWP (5 baud init) | `protocols/iso14230.py` | Shares `ISO14230Protocol` parser | Untested on hardware |
| `5` | ISO 14230-4 KWP (fast init) | `protocols/iso14230.py` | Passed (`ATH1` checksum & `ATH0` fallback) | Untested on hardware |
| `6` | ISO 15765-4 CAN (11-bit, 500 kbaud) | `protocols/iso15765.py` | Passed (single, compact `ATS0`, multi-ECU, ISO-TP, NRC) | Reported by adapter `ATDP` (no live ECU link yet) |
| `7` | ISO 15765-4 CAN (29-bit, 500 kbaud) | `protocols/iso15765.py` | Passed (`18DAF110` `ATH1` fixture) | Untested on hardware |
| `8` | ISO 15765-4 CAN (11-bit, 250 kbaud) | `protocols/iso15765.py` | Shares `ISO15765Protocol` parser | Untested on hardware |
| `9` | ISO 15765-4 CAN (29-bit, 250 kbaud) | `protocols/iso15765.py` | Shares `ISO15765Protocol` (`is_29bit=True`) | Untested on hardware |
| `A`–`C` | J1939 / USER1 / USER2 CAN | Mapped in `PROTOCOL_MAP` | Display mapping only | Not yet implemented |
