# Standard OBD-II Services (Modes 01–0A)

| Mode | Name | Module | Status | Safety / Protocol Notes |
|---|---|---|---|---|
| `01` | Current Powertrain Data | `obd2/services/mode01.py`, `pid_decoder.py`, `readiness.py` | Implemented (fixture-tested) | Read-only. Supports chained PID discovery (`0100`–`01C0`), 43 SAE J1979 decoders, and readiness (`0101`/`0141`). |
| `02` | Freeze Frame Data | `obd2/services/mode02.py`, `freeze_frame.py` | Implemented (fixture-tested) | Read-only. Reads trigger DTC (`020200`) and snapshot PIDs. |
| `03` | Stored DTCs | `obd2/services/mode03.py` | Implemented (fixture-tested) | Read-only. Uses local `dtc_definitions` DB or falls back to `Unknown DTC`. |
| `04` | Clear DTCs | `obd2/services/mode04.py` | Implemented (gated) | **Never runs automatically.** Requires explicit `user_confirmed=True` and confirmation dialog explaining readiness monitor reset. |
| `05` | Oxygen Sensor Monitoring | `obd2/services/mode05.py` | Implemented (fixture-tested) | Legacy non-CAN only (ISO 9141-2, KWP2000, J1850). Reports unsupported on CAN where Mode 06 replaced it. |
| `06` | On-board Monitoring Tests | `obd2/services/mode06.py` | Implemented (fixture-tested) | Read-only. CAN 9-byte record parsing (`OBDMID`, `TID`, `UASID`, value/min/max/pass-fail). Legacy non-CAN Mode 06 is manufacturer-specific and not yet parsed. |
| `07` | Pending DTCs | `obd2/services/mode07.py` | Implemented (fixture-tested) | Read-only. |
| `08` | Control of On-board System | `obd2/services/mode08.py` | **Disabled** | Intentionally blocked at validator, client, and service layers due to actuation safety risks. |
| `09` | Vehicle Information | `obd2/services/mode09.py`, `vin_decoder.py` | Implemented (fixture-tested) | Read-only. Supports `0900`, `0902` (VIN via ISO-TP + ISO 3779 check digit), `0904` (CalID), `0906` (CVN), and `090A` (ECU Name). Does not guess make/model/year without a validated DB. |
| `0A` | Permanent DTCs | `obd2/services/mode0a.py` | Implemented (fixture-tested) | Read-only. Permanent DTCs are not cleared by Mode 04. |

