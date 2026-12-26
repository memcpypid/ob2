"""Shared pytest configuration, hardware option, and MockELM327Transport."""

from __future__ import annotations

import os
from collections.abc import Mapping

import pytest

from obdscanner.adapter.base import SerialTransportProtocol
from obdscanner.utils.exceptions import SerialConnectionError, SerialDisconnectedError
from tests.fixtures.elm327_responses import ELM327_V15_CAN11_PROFILE


class MockELM327Transport(SerialTransportProtocol):
    """Deterministic in-memory mock implementing SerialTransportProtocol."""

    def __init__(
        self,
        port: str = "/dev/ttyUSB0",
        baudrate: int = 38400,
        responses: Mapping[str, bytes] | None = None,
        fail_open: bool = False,
        disconnect_on_command: str | None = None,
    ) -> None:
        self._port = port
        self._baudrate = baudrate
        self._responses: dict[str, bytes] = dict(
            responses if responses is not None else ELM327_V15_CAN11_PROFILE
        )
        self._fail_open = fail_open
        self._disconnect_on_command = (
            disconnect_on_command.upper() if disconnect_on_command else None
        )
        self._is_open = False
        self.sent_commands: list[str] = []
        self._pending_response: bytes = b""
        self.open_count = 0
        self.close_count = 0

    @property
    def port(self) -> str:
        return self._port

    @property
    def baudrate(self) -> int:
        return self._baudrate

    @property
    def is_open(self) -> bool:
        return self._is_open

    def open(self) -> None:
        if self._fail_open:
            raise SerialConnectionError(f"Mock failed to open {self._port}")
        self._is_open = True
        self.open_count += 1

    def close(self) -> None:
        self._is_open = False
        self.close_count += 1

    def reset_buffers(self) -> None:
        if not self._is_open:
            raise SerialDisconnectedError("Port closed")
        self._pending_response = b""

    def write_bytes(self, data: bytes) -> None:
        if not self._is_open:
            raise SerialDisconnectedError("Port closed")
        cmd = data.decode("ascii", errors="replace").strip().upper()
        self.sent_commands.append(cmd)
        if self._disconnect_on_command and cmd == self._disconnect_on_command:
            self._is_open = False
            raise SerialDisconnectedError(f"Simulated disconnect during {cmd}")
        self._pending_response = self._responses.get(cmd, b"?\r\r>")

    def read_until_prompt(
        self,
        prompt: bytes = b">",
        timeout: float = 2.0,
    ) -> tuple[bytes, bool]:
        if not self._is_open:
            raise SerialDisconnectedError("Port closed")
        data = self._pending_response
        self._pending_response = b""
        return data, prompt in data


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--run-hardware",
        action="store_true",
        default=False,
        help="Run hardware integration tests against a physical ELM327 adapter.",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    run_hw = bool(config.getoption("--run-hardware")) or os.getenv("OBD_HARDWARE_TEST") == "1"
    if run_hw:
        return
    skip_marker = pytest.mark.skip(
        reason="Skipped physical hardware test (pass --run-hardware or set OBD_HARDWARE_TEST=1)."
    )
    for item in items:
        if "hardware" in item.keywords:
            item.add_marker(skip_marker)


@pytest.fixture
def mock_v15_transport() -> MockELM327Transport:
    """Return a mock transport modeled after ELM327 v1.5."""
    return MockELM327Transport()

