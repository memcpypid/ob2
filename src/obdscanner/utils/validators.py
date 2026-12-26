"""Input validators for serial parameters, AT commands, and diagnostic values."""

from __future__ import annotations

import re

from obdscanner.utils.exceptions import ValidationError

COMMON_BAUDRATES: tuple[int, ...] = (9600, 19200, 38400, 57600, 115200, 230400, 500000)

# Strict printable ASCII command check; disallows control characters and line breaks.
_AT_COMMAND_RE = re.compile(r"^AT[\x20-\x7E]{0,30}$", re.IGNORECASE)
_OBD_HEX_RE = re.compile(r"^[0-9A-F]{2}(\s?[0-9A-F]{2})*$", re.IGNORECASE)


def validate_port_name(port: str) -> str:
    """Validate and strip a serial port name."""
    if not isinstance(port, str):
        raise ValidationError("Serial port name must be a string.")
    if any(ch in port for ch in ("\r", "\n", "\x00")):
        raise ValidationError("Serial port name contains invalid control characters.")
    cleaned = port.strip()
    if not cleaned:
        raise ValidationError("Serial port name cannot be empty.")
    return cleaned


def validate_baudrate(baudrate: int) -> int:
    """Validate serial baudrate."""
    if isinstance(baudrate, bool) or not isinstance(baudrate, int):
        raise ValidationError(f"Baudrate must be an integer, got {type(baudrate).__name__}.")
    if baudrate < 1200 or baudrate > 2_000_000:
        raise ValidationError(f"Baudrate {baudrate} is out of valid range (1200..2000000).")
    return baudrate


def validate_timeout(timeout: float, name: str = "timeout") -> float:
    """Validate timeout in seconds."""
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise ValidationError(f"{name} must be a number.")
    value = float(timeout)
    if value <= 0 or value > 60.0:
        raise ValidationError(f"{name} must be > 0 and <= 60 seconds, got {value}.")
    return value


def normalize_at_command(command: str) -> str:
    """Normalize and validate an AT command string.

    Ensures the command starts with ``AT`` and contains only printable ASCII
    characters with no embedded CR/LF/NUL bytes.
    """
    if not isinstance(command, str):
        raise ValidationError("AT command must be a string.")
    cleaned = command.strip().upper()
    if not cleaned:
        raise ValidationError("AT command cannot be empty.")
    if any(ch in command for ch in ("\r", "\n", "\x00")):
        raise ValidationError("AT command must not contain CR, LF, or NUL characters.")
    # Collapse repeated internal spaces for clean transmission while preserving exact tokens
    if not _AT_COMMAND_RE.match(cleaned):
        raise ValidationError(
            f"Invalid AT command '{command}'. Commands must start with 'AT' "
            "and contain only printable ASCII characters (max 32 chars)."
        )
    return cleaned


def validate_safe_terminal_command(command: str) -> tuple[str, bool, str]:
    """Validate a command entered in the AT terminal.

    Returns ``(normalized_command, requires_confirmation, warning_message)``.
    Blocks dangerous or state-changing OBD-II modes (e.g., Mode 04 Clear DTC,
    Mode 08 Actuation, arbitrary ECU flashing/coding) during Phase 1.
    """
    if not isinstance(command, str):
        raise ValidationError("Command must be a string.")
    if any(ch in command for ch in ("\r", "\n", "\x00")):
        raise ValidationError("Command must not contain CR, LF, or NUL characters.")

    cleaned = command.strip().upper()
    if not cleaned:
        raise ValidationError("Command cannot be empty.")

    if cleaned.startswith("AT"):
        normalized = normalize_at_command(cleaned)
        # Warn about commands that mutate adapter non-volatile state or baudrate
        if normalized in ("ATPP", "ATBRD") or normalized.startswith(("ATPP", "ATBRD", "ATBRT")):
            return (
                normalized,
                True,
                f"Command '{normalized}' may change adapter baudrate or programmable parameters.",
            )
        return normalized, False, ""

    # Block raw OBD-II vehicle requests in Phase 1 terminal to enforce read-only safety
    compact = cleaned.replace(" ", "")
    if _OBD_HEX_RE.match(cleaned):
        if compact.startswith("04"):
            raise ValidationError(
                "Mode 04 (Clear DTC) is blocked in Phase 1 terminal for safety. "
                "It will require explicit confirmation in Phase 4."
            )
        if compact.startswith("08"):
            raise ValidationError(
                "Mode 08 (On-board System Control / Actuation) is disabled for safety."
            )
        raise ValidationError(
            "Only AT commands are enabled in the Phase 1 AT Terminal. "
            "OBD-II vehicle protocol requests belong to Phase 2."
        )

    raise ValidationError(
        f"Unsupported command '{command}'. Enter an ELM327 AT command (e.g. ATI, ATDP, ATRV)."
    )


def normalize_obd_command(command: str, allow_mode04: bool = False) -> str:
    """Normalize and validate a hexadecimal OBD-II service request.

    Removes spaces and returns compact uppercase hex (e.g. ``'0100'``).
    Enforces read-only safety: Mode ``08`` (control/actuation) is always blocked,
    and Mode ``04`` (Clear DTC) is blocked unless ``allow_mode04=True``.
    """
    if not isinstance(command, str):
        raise ValidationError("OBD-II command must be a string.")
    if any(ch in command for ch in ("\r", "\n", "\x00")):
        raise ValidationError("OBD-II command must not contain CR, LF, or NUL characters.")

    stripped = command.strip().upper()
    if not stripped:
        raise ValidationError("OBD-II command cannot be empty.")
    if stripped.startswith("AT"):
        raise ValidationError(
            f"'{command}' is an AT command; use send_command() instead of send_obd_command()."
        )
    if not _OBD_HEX_RE.match(stripped):
        raise ValidationError(
            f"Invalid OBD-II hex command '{command}'. Expected even-length hexadecimal bytes "
            "(e.g. '0100' or '01 0C')."
        )

    compact = stripped.replace(" ", "")
    if len(compact) > 16:
        raise ValidationError(
            f"OBD-II command '{compact}' exceeds safe length limit (max 8 bytes / 16 hex chars)."
        )
    if compact.startswith("04") and not allow_mode04:
        raise ValidationError(
            "Mode 04 (Clear DTC) is disabled without explicit user confirmation."
        )
    if compact.startswith("08"):
        raise ValidationError(
            "Mode 08 (Control of On-board System / Actuation) is disabled for safety."
        )
    return compact

