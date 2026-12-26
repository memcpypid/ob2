# ELM327 AT Commands (Phase 1)

All AT commands used in Phase 1 are validated by `obdscanner.utils.validators.normalize_at_command()`.

## Initialization Sequence

| Order | Command | Purpose | Required | Notes |
|---:|---|---|---|---|
| 1 | `ATZ` | Hardware/firmware reset | Optional | Configurable wait (`post_reset_delay`, default `1.2 s`, timeout `3.5 s`). Falls back gracefully if prompt is missed. |
| 2 | `ATE0` | Disable command echo | Optional | Parser still strips echo if `ATE0` is disabled or unsupported. |
| 3 | `ATL0` | Disable linefeeds | Optional | Keeps responses compact. |
| 4 | `ATS0` | Disable spaces | Optional | Simplifies future hex parsing (Phase 2). |
| 5 | `ATH0` / `ATH1` | Hide / show ECU headers | Optional | Controlled via Settings (`show_headers_ath1`). |
| 6 | `ATAT0` / `ATAT1` / `ATAT2` | Adaptive timing control | Optional | Default `ATAT1` (recommended auto timing). |
| 7 | `ATI` | Firmware identification | **Required** | Used to populate `firmware_version` and clone indicators. Falls back to `ATZ` banner if `ATI` returns empty. |
| 8 | `AT@1` | Device description | Optional | Typically returns `OBDII to RS232 Interpreter`. |
| 9 | `ATDP` | Describe current protocol | Optional | Human-readable protocol description. |
| 10 | `ATDPN` | Protocol number | Optional | Single hex digit `0`–`C`, optionally prefixed with `A` (auto). |
| 11 | `ATRV` | Read pin 16 voltage | Optional | Values `<= 0.5V` (including `0.0V`) are classified as `NEEDS_VERIFICATION`. |
| 12 | `ATCS` | CAN status counts | Optional | Read-only capability probe. Returned `?` on the tested physical ELM327 v1.5 adapter. |

## Additional Supported AT Terminal Commands

| Command | Description | Terminal Safety Rule |
|---|---|---|
| `ATWS`, `ATD`, `AT@2`, `ATIGN`, `ATCAF1`, `ATAL`, `ATM0`, `ATSP0` | General / read-only / session-volatile AT commands | Allowed directly when connected |
| `ATPP*`, `ATBRD*`, `ATBRT*` | Programmable parameters / baudrate divisor | Requires explicit user confirmation dialog |
| Raw OBD-II hex (`010C`, `04`, `08`, etc.) | Vehicle ECU requests | **Blocked** in Phase 1 AT Terminal (`04` Clear DTC and `08` Actuation explicitly called out) |

## Recognized ELM327 Error / Status Tokens

- `?` → `UNKNOWN_COMMAND`
- `NO DATA` → `NO_DATA`
- `UNABLE TO CONNECT` → `UNABLE_TO_CONNECT`
- `BUS INIT...ERROR` → `BUS_INIT_ERROR`
- `BUS ERROR` → `BUS_ERROR`
- `CAN ERROR` → `CAN_ERROR`
- `STOPPED` → `STOPPED`
- `BUFFER FULL` → `BUFFER_FULL`
- `SEARCHING...` → tracked via `searching_seen=True` (preserves trailing data or error status)
- `FB ERROR`, `DATA ERROR`, `ACT ALERT`, `LP ALERT`, `LV RESET`, `ERROR` → `ERROR`
- Empty with `>` → `EMPTY`
- Missing `>` at deadline → `TIMEOUT` (retains partial lines if received)

