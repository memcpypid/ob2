# Supported Protocols

> **Important:** Phase 1 implements **ELM327 protocol reporting and identification (`ATDP` / `ATDPN`) only**. Actual vehicle ECU communication, protocol negotiation testing, and OBD-II service parsing begin in **Phase 2**.

## ELM327 Protocol Number Mapping (`ATDPN`)

| Code | Protocol | Phase 1 Status | Vehicle Test Status |
|---|---|---|---|
| `0` | Automatic | Parsed (`is_auto=True`) | Observed on physical `/dev/ttyUSB0` (no vehicle link verified yet) |
| `1` | SAE J1850 PWM (41.6 kbaud) | Mapped in `PROTOCOL_MAP` | Untested on hardware |
| `2` | SAE J1850 VPW (10.4 kbaud) | Mapped in `PROTOCOL_MAP` | Untested on hardware |
| `3` | ISO 9141-2 (5 baud init, 10.4 kbaud) | Unit-tested via mock fixture | Untested on hardware |
| `4` | ISO 14230-4 KWP (5 baud init, 10.4 kbaud) | Mapped in `PROTOCOL_MAP` | Untested on hardware |
| `5` | ISO 14230-4 KWP (fast init, 10.4 kbaud) | Unit-tested via mock fixture | Untested on hardware |
| `6` | ISO 15765-4 CAN (11-bit ID, 500 kbaud) | Unit-tested via mock fixture | Reported by `ATDP` on physical adapter (not yet vehicle-ECU tested) |
| `7` | ISO 15765-4 CAN (29-bit ID, 500 kbaud) | Unit-tested via mock fixture | Untested on hardware |
| `8` | ISO 15765-4 CAN (11-bit ID, 250 kbaud) | Mapped in `PROTOCOL_MAP` | Untested on hardware |
| `9` | ISO 15765-4 CAN (29-bit ID, 250 kbaud) | Mapped in `PROTOCOL_MAP` | Untested on hardware |
| `A` | SAE J1939 CAN (29-bit ID, 250 kbaud) | Mapped in `PROTOCOL_MAP` | Untested on hardware |
| `B` | USER1 CAN (11-bit ID, 125 kbaud) | Mapped in `PROTOCOL_MAP` | Untested on hardware |
| `C` | USER2 CAN (11-bit ID, 50 kbaud) | Mapped in `PROTOCOL_MAP` | Untested on hardware |

No protocol is claimed as verified on a live vehicle until ECU request/response testing is completed in Phase 2+.

