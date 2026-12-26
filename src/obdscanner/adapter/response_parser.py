"""Parsers and classifiers for raw ELM327 serial responses."""

from __future__ import annotations

import re

from obdscanner.adapter.base import (
    ProtocolInfo,
    ResponseStatus,
    VoltageReading,
    VoltageStatus,
)
from obdscanner.adapter.commands import PROTOCOL_MAP

_VOLTAGE_RE = re.compile(r"([+-]?\d+(?:\.\d+)?)\s*V?", re.IGNORECASE)
_ELM_VERSION_RE = re.compile(r"ELM327\s+v?(\d+\.\d+[a-z]?)", re.IGNORECASE)
_STN_VERSION_RE = re.compile(r"STN\d+\s+v?(\d+\.\d+(?:\.\d+)?)", re.IGNORECASE)
_PROTOCOL_NUM_RE = re.compile(r"^(A)?([0-9A-C])$", re.IGNORECASE)


def decode_and_clean_response(
    raw_rx: bytes,
    sent_command: str = "",
) -> tuple[str, tuple[str, ...], bool]:
    """Decode raw bytes from ELM327 and split into cleaned response lines.

    Handles CR/LF normalization, NUL byte removal, prompt stripping, and
    removal of echoed command lines when echo is still active (e.g., before ATE0).
    """
    prompt_received = b">" in raw_rx
    text = raw_rx.decode("ascii", errors="replace")
    text = text.replace("\x00", "")
    # Remove trailing prompt marker(s)
    text = text.replace(">", "")
    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    raw_lines = [line.strip() for line in text.split("\n")]
    lines = [line for line in raw_lines if line]

    if sent_command and lines:
        norm_cmd = sent_command.strip().upper()
        # Only strip the first line if it matches the sent command verbatim (echo)
        if lines[0].upper() == norm_cmd:
            lines = lines[1:]

    cleaned_text = "\n".join(lines)
    return cleaned_text, tuple(lines), prompt_received


def classify_response(
    cleaned_lines: tuple[str, ...],
    prompt_received: bool,
    timed_out: bool = False,
) -> tuple[ResponseStatus, bool, str]:
    """Classify cleaned ELM327 response lines.

    Returns ``(status, searching_seen, error_message)``.
    """
    if timed_out and not cleaned_lines:
        return ResponseStatus.TIMEOUT, False, "Timed out waiting for ELM327 prompt '>'."

    if not cleaned_lines:
        if prompt_received:
            return ResponseStatus.EMPTY, False, "Adapter returned an empty response."
        return ResponseStatus.TIMEOUT, False, "No response received from adapter."

    searching_seen = False
    payload_lines: list[str] = []
    for line in cleaned_lines:
        upper = line.upper()
        if upper.startswith("SEARCHING"):
            searching_seen = True
            remainder = re.sub(r"^SEARCHING\.{0,3}\s*", "", line, flags=re.IGNORECASE).strip()
            if remainder:
                payload_lines.append(remainder)
        else:
            payload_lines.append(line)

    if not payload_lines:
        return ResponseStatus.SEARCHING, True, ""

    joined_upper = " ".join(payload_lines).upper()

    if "?" in payload_lines or any(line.strip() == "?" for line in payload_lines):
        return (
            ResponseStatus.UNKNOWN_COMMAND,
            searching_seen,
            "Command not recognized by adapter ('?').",
        )
    if "UNABLE TO CONNECT" in joined_upper:
        return ResponseStatus.UNABLE_TO_CONNECT, searching_seen, "Unable to connect to ECU."
    if "BUS INIT" in joined_upper and "ERROR" in joined_upper:
        return ResponseStatus.BUS_INIT_ERROR, searching_seen, "OBD-II bus initialization error."
    if "CAN ERROR" in joined_upper:
        return ResponseStatus.CAN_ERROR, searching_seen, "CAN bus communication error."
    if "BUS ERROR" in joined_upper:
        return ResponseStatus.BUS_ERROR, searching_seen, "Vehicle bus error."
    if "NO DATA" in joined_upper:
        return ResponseStatus.NO_DATA, searching_seen, "No data received from ECU."
    if "STOPPED" in joined_upper:
        return ResponseStatus.STOPPED, searching_seen, "Operation stopped by adapter."
    if "BUFFER FULL" in joined_upper:
        return ResponseStatus.BUFFER_FULL, searching_seen, "ELM327 receive buffer full."
    if any(
        token in joined_upper
        for token in ("FB ERROR", "DATA ERROR", "ACT ALERT", "LP ALERT", "LV RESET")
    ):
        return ResponseStatus.ERROR, searching_seen, f"Adapter error: {' '.join(payload_lines)}"
    if joined_upper == "ERROR":
        return ResponseStatus.ERROR, searching_seen, "Adapter returned ERROR."

    # Treat single "OK" (or trailing OK on simple AT commands) as OK status
    if payload_lines == ["OK"]:
        return ResponseStatus.OK, searching_seen, ""

    if timed_out and not prompt_received:
        return (
            ResponseStatus.TIMEOUT,
            searching_seen,
            "Partial response received before timeout (missing '>').",
        )

    return ResponseStatus.DATA, searching_seen, ""


def parse_voltage(raw_text: str) -> VoltageReading:
    """Parse and classify an ATRV voltage response.

    IMPORTANT: A reading of ``0.0V`` (or ``<= 0.5V``) is explicitly classified as
    ``VoltageStatus.NEEDS_VERIFICATION`` rather than a valid battery voltage.
    """
    cleaned = raw_text.strip()
    if not cleaned:
        return VoltageReading(
            volts=None,
            raw_text="",
            status=VoltageStatus.UNKNOWN,
            message="No voltage response returned by ATRV.",
        )

    match = _VOLTAGE_RE.search(cleaned)
    if not match:
        return VoltageReading(
            volts=None,
            raw_text=cleaned,
            status=VoltageStatus.UNKNOWN,
            message=f"Could not parse voltage from '{cleaned}'.",
        )

    volts = float(match.group(1))
    if volts <= 0.5:
        return VoltageReading(
            volts=volts,
            raw_text=cleaned,
            status=VoltageStatus.NEEDS_VERIFICATION,
            message=(
                f"{volts:.1f}V reported — verification required. Adapter may be disconnected "
                "from the vehicle OBD-II port, ignition may be off, or adapter voltage "
                "sensing hardware may be absent/uncalibrated."
            ),
        )
    if volts < 11.5:
        return VoltageReading(
            volts=volts,
            raw_text=cleaned,
            status=VoltageStatus.LOW,
            message=f"Low voltage ({volts:.1f}V) — verify battery charge state.",
        )
    if volts <= 13.0:
        return VoltageReading(
            volts=volts,
            raw_text=cleaned,
            status=VoltageStatus.NORMAL_ENGINE_OFF,
            message=f"Normal resting/ignition-on battery voltage ({volts:.1f}V).",
        )
    if volts <= 15.0:
        return VoltageReading(
            volts=volts,
            raw_text=cleaned,
            status=VoltageStatus.NORMAL_CHARGING,
            message=f"Normal charging/engine-running voltage ({volts:.1f}V).",
        )
    return VoltageReading(
        volts=volts,
        raw_text=cleaned,
        status=VoltageStatus.HIGH,
        message=f"High voltage ({volts:.1f}V) — check charging system or sensor calibration.",
    )


def parse_protocol(raw_dp: str, raw_dpn: str) -> ProtocolInfo:
    """Parse protocol description (ATDP) and numeric code (ATDPN)."""
    dp_clean = " ".join(line.strip() for line in raw_dp.splitlines() if line.strip())
    dpn_clean = " ".join(line.strip() for line in raw_dpn.splitlines() if line.strip()).upper()

    is_auto = False
    code = dpn_clean
    match = _PROTOCOL_NUM_RE.match(dpn_clean)
    if match:
        is_auto = match.group(1) is not None or match.group(2) == "0"
        code = match.group(2)
    elif dp_clean.upper().startswith("AUTO"):
        is_auto = True

    if dp_clean and dp_clean != "?":
        name = dp_clean
    elif code in PROTOCOL_MAP:
        name = PROTOCOL_MAP[code]
    else:
        name = "Unknown"

    if not code:
        code = "?"

    return ProtocolInfo(
        code=code,
        name=name,
        is_auto=is_auto,
        raw_dp=dp_clean,
        raw_dpn=dpn_clean,
    )


def parse_firmware_id(raw_ati: str) -> tuple[str, bool, list[str]]:
    """Extract firmware identification and heuristic clone indicators from ATI.

    Genuine Elm Electronics chips never released version ``v1.5`` (releases went
    from ``v1.4b`` directly to ``v2.0``). Flagging this is informational only,
    since many v1.5 adapters work reliably for standard OBD-II communication.
    """
    lines = [line.strip() for line in raw_ati.splitlines() if line.strip()]
    if not lines:
        return "Unknown", False, []

    firmware = lines[-1]
    for line in lines:
        if "ELM327" in line.upper() or "STN" in line.upper():
            firmware = line
            break

    indicators: list[str] = []
    stn_match = _STN_VERSION_RE.search(firmware)
    if stn_match:
        return firmware, False, []

    elm_match = _ELM_VERSION_RE.search(firmware)
    if elm_match:
        version = elm_match.group(1).lower()
        if version == "1.5":
            indicators.append(
                "Reports 'ELM327 v1.5' (version never officially released by Elm Electronics; "
                "commonly a PIC/clone firmware). Capability checks are used instead of assuming "
                "full command support."
            )
        elif version == "2.1":
            indicators.append(
                "Reports 'ELM327 v2.1' (verify AT command compatibility; some low-cost v2.1 "
                "clones omit commands or protocols)."
            )
    else:
        indicators.append(
            f"Unrecognized firmware banner '{firmware}'. Compatibility will be verified via "
            "capability probing."
        )

    return firmware, len(indicators) > 0, indicators

