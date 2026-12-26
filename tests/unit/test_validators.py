"""Unit tests for serial, baudrate, timeout, and AT command validators."""

from __future__ import annotations

import pytest

from obdscanner.utils.exceptions import ValidationError
from obdscanner.utils.validators import (
    normalize_at_command,
    normalize_obd_command,
    validate_baudrate,
    validate_port_name,
    validate_safe_terminal_command,
    validate_timeout,
)


def test_validate_port_name_valid() -> None:
    assert validate_port_name(" /dev/ttyUSB0 ") == "/dev/ttyUSB0"
    assert validate_port_name("COM3") == "COM3"


@pytest.mark.parametrize("bad_port", ["", "   ", "/dev/ttyUSB0\r", "COM1\x00"])
def test_validate_port_name_invalid(bad_port: str) -> None:
    with pytest.raises(ValidationError):
        validate_port_name(bad_port)


@pytest.mark.parametrize("baud", [9600, 38400, 115200, 500000])
def test_validate_baudrate_valid(baud: int) -> None:
    assert validate_baudrate(baud) == baud


@pytest.mark.parametrize("bad_baud", [0, -9600, 300, 3_000_000, True])
def test_validate_baudrate_invalid(bad_baud: int) -> None:
    with pytest.raises(ValidationError):
        validate_baudrate(bad_baud)


def test_validate_timeout_bounds() -> None:
    assert validate_timeout(2) == 2.0
    assert validate_timeout(0.5) == 0.5
    with pytest.raises(ValidationError):
        validate_timeout(0)
    with pytest.raises(ValidationError):
        validate_timeout(120)
    with pytest.raises(ValidationError):
        validate_timeout(False)  # type: ignore[arg-type]


def test_normalize_at_command() -> None:
    assert normalize_at_command(" ati ") == "ATI"
    assert normalize_at_command("atdpn") == "ATDPN"
    assert normalize_at_command("at@1") == "AT@1"
    with pytest.raises(ValidationError):
        normalize_at_command("")
    with pytest.raises(ValidationError):
        normalize_at_command("010C")
    with pytest.raises(ValidationError):
        normalize_at_command("ATI\r\nATZ")


def test_validate_safe_terminal_command_allows_readonly_at() -> None:
    cmd, confirm, warning = validate_safe_terminal_command("atrv")
    assert cmd == "ATRV"
    assert confirm is False
    assert warning == ""


def test_validate_safe_terminal_command_warns_mutating_at() -> None:
    cmd, confirm, warning = validate_safe_terminal_command("ATBRD 68")
    assert cmd == "ATBRD 68"
    assert confirm is True
    assert "baudrate" in warning.lower()


@pytest.mark.parametrize("obd_cmd", ["04", "08", "0801", "010C", "01 0C", "0902"])
def test_validate_safe_terminal_command_blocks_raw_obd_modes(obd_cmd: str) -> None:
    with pytest.raises(ValidationError):
        validate_safe_terminal_command(obd_cmd)


def test_normalize_obd_command_safety_and_format() -> None:
    assert normalize_obd_command(" 01 0c ") == "010C"
    assert normalize_obd_command("0902") == "0902"
    with pytest.raises(ValidationError):
        normalize_obd_command("04")
    assert normalize_obd_command("04", allow_mode04=True) == "04"
    with pytest.raises(ValidationError):
        normalize_obd_command("08")
    with pytest.raises(ValidationError):
        normalize_obd_command("08", allow_mode04=True)
    with pytest.raises(ValidationError):
        normalize_obd_command("ATI")
    with pytest.raises(ValidationError):
        normalize_obd_command("010")

