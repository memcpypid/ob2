"""Standard ISO 14229 / SAE J1979 negative response codes (service 0x7F)."""

from __future__ import annotations

NRC_DESCRIPTIONS: dict[int, str] = {
    0x10: "General reject",
    0x11: "Service not supported",
    0x12: "Sub-function / PID not supported",
    0x13: "Incorrect message length or invalid format",
    0x14: "Response too long",
    0x21: "Busy — repeat request",
    0x22: "Conditions not correct",
    0x24: "Request sequence error",
    0x31: "Request out of range",
    0x33: "Security access denied",
    0x78: "Request correctly received — response pending",
    0x7E: "Sub-function not supported in active session",
    0x7F: "Service not supported in active session",
}


def describe_nrc(nrc: int) -> str:
    """Return human-readable description for a negative response code."""
    return NRC_DESCRIPTIONS.get(nrc, f"Unknown NRC (0x{nrc:02X})")

