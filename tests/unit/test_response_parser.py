"""Unit tests for ELM327 response parsing, classification, voltage, and protocol ID."""

from __future__ import annotations

import pytest

from obdscanner.adapter.base import ResponseStatus, VoltageStatus
from obdscanner.adapter.response_parser import (
    classify_response,
    decode_and_clean_response,
    parse_firmware_id,
    parse_protocol,
    parse_voltage,
)
from tests.fixtures.elm327_responses import (
    RAW_BUFFER_FULL,
    RAW_BUS_INIT_ERROR,
    RAW_CAN_ERROR,
    RAW_EMPTY_PROMPT,
    RAW_NO_DATA,
    RAW_SEARCHING_ONLY,
    RAW_SEARCHING_THEN_DATA,
    RAW_SEARCHING_THEN_UNABLE,
    RAW_STOPPED,
    RAW_TRUNCATED_NO_PROMPT,
    RAW_UNABLE_TO_CONNECT,
    RAW_UNKNOWN_COMMAND,
)


def test_decode_strips_echo_and_prompt() -> None:
    text, lines, prompt = decode_and_clean_response(b"ATE0\rOK\r\r>", sent_command="ATE0")
    assert prompt is True
    assert text == "OK"
    assert lines == ("OK",)


def test_decode_handles_truncated_response() -> None:
    text, lines, prompt = decode_and_clean_response(RAW_TRUNCATED_NO_PROMPT, sent_command="ATI")
    assert prompt is False
    assert text == "ELM327 v1.5"
    assert lines == ("ELM327 v1.5",)


@pytest.mark.parametrize(
    ("raw", "expected_status", "expected_searching"),
    [
        (RAW_NO_DATA, ResponseStatus.NO_DATA, False),
        (RAW_BUS_INIT_ERROR, ResponseStatus.BUS_INIT_ERROR, False),
        (RAW_UNABLE_TO_CONNECT, ResponseStatus.UNABLE_TO_CONNECT, False),
        (RAW_STOPPED, ResponseStatus.STOPPED, False),
        (RAW_CAN_ERROR, ResponseStatus.CAN_ERROR, False),
        (RAW_BUFFER_FULL, ResponseStatus.BUFFER_FULL, False),
        (RAW_UNKNOWN_COMMAND, ResponseStatus.UNKNOWN_COMMAND, False),
        (RAW_EMPTY_PROMPT, ResponseStatus.EMPTY, False),
        (RAW_SEARCHING_ONLY, ResponseStatus.SEARCHING, True),
        (RAW_SEARCHING_THEN_UNABLE, ResponseStatus.UNABLE_TO_CONNECT, True),
        (RAW_SEARCHING_THEN_DATA, ResponseStatus.DATA, True),
    ],
)
def test_classify_realistic_elm_responses(
    raw: bytes,
    expected_status: ResponseStatus,
    expected_searching: bool,
) -> None:
    _, lines, prompt = decode_and_clean_response(raw)
    status, searching_seen, _ = classify_response(lines, prompt_received=prompt, timed_out=False)
    assert status == expected_status
    assert searching_seen is expected_searching


def test_classify_timeout_empty_and_partial() -> None:
    status, _, _ = classify_response((), prompt_received=False, timed_out=True)
    assert status == ResponseStatus.TIMEOUT

    status_partial, _, msg = classify_response(
        ("ELM327 v1.5",), prompt_received=False, timed_out=True
    )
    assert status_partial == ResponseStatus.TIMEOUT
    assert "Partial" in msg


def test_parse_voltage_zero_requires_verification() -> None:
    reading = parse_voltage("0.0V")
    assert reading.volts == 0.0
    assert reading.status == VoltageStatus.NEEDS_VERIFICATION
    assert "verification" in reading.message.lower()


@pytest.mark.parametrize(
    ("raw", "expected_volts", "expected_status"),
    [
        ("0.0V", 0.0, VoltageStatus.NEEDS_VERIFICATION),
        ("0.2V", 0.2, VoltageStatus.NEEDS_VERIFICATION),
        ("11.2V", 11.2, VoltageStatus.LOW),
        ("12.6V", 12.6, VoltageStatus.NORMAL_ENGINE_OFF),
        ("14.1V", 14.1, VoltageStatus.NORMAL_CHARGING),
        ("15.4V", 15.4, VoltageStatus.HIGH),
        ("", None, VoltageStatus.UNKNOWN),
        ("N/A", None, VoltageStatus.UNKNOWN),
    ],
)
def test_parse_voltage_classifications(
    raw: str,
    expected_volts: float | None,
    expected_status: VoltageStatus,
) -> None:
    reading = parse_voltage(raw)
    assert reading.volts == expected_volts
    assert reading.status == expected_status


def test_parse_protocol_variants() -> None:
    p_can11 = parse_protocol("ISO 15765-4 (CAN 11/500)", "0")
    assert p_can11.code == "0"
    assert p_can11.is_auto is True
    assert p_can11.name == "ISO 15765-4 (CAN 11/500)"

    p_can29 = parse_protocol("AUTO, ISO 15765-4 (CAN 29/500)", "A7")
    assert p_can29.code == "7"
    assert p_can29.is_auto is True

    p_iso = parse_protocol("ISO 9141-2", "3")
    assert p_iso.code == "3"
    assert p_iso.is_auto is False

    p_fallback = parse_protocol("", "5")
    assert "ISO 14230-4 KWP" in p_fallback.name


def test_parse_firmware_id() -> None:
    fw_v15, is_clone, notes = parse_firmware_id("ELM327 v1.5")
    assert fw_v15 == "ELM327 v1.5"
    assert is_clone is True
    assert len(notes) == 1

    fw_v14b, is_clone_14b, notes_14b = parse_firmware_id("ELM327 v1.4b")
    assert fw_v14b == "ELM327 v1.4b"
    assert is_clone_14b is False
    assert notes_14b == []

    fw_stn, is_clone_stn, _ = parse_firmware_id("STN1110 v4.0.2")
    assert fw_stn == "STN1110 v4.0.2"
    assert is_clone_stn is False

