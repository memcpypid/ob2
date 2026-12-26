"""Unit tests for AT command registry and protocol definitions."""

from __future__ import annotations

from obdscanner.adapter.commands import (
    COMMON_AT_COMMANDS,
    KNOWN_USB_SERIAL_VID_PIDS,
    PROTOCOL_MAP,
)


def test_protocol_map_contains_core_obd2_protocols() -> None:
    for code in ("0", "1", "2", "3", "4", "5", "6", "7", "8", "9"):
        assert code in PROTOCOL_MAP


def test_known_vid_pid_includes_ch340() -> None:
    assert (0x1A86, 0x7523) in KNOWN_USB_SERIAL_VID_PIDS


def test_common_commands_have_valid_timeouts() -> None:
    for key, spec in COMMON_AT_COMMANDS.items():
        assert key == spec.command
        assert spec.default_timeout > 0

