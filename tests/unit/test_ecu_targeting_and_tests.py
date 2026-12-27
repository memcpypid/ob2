"""Unit tests for ECU targeting (ATSH/ATCRA), ModuleScanner, and SystemTestService."""

from __future__ import annotations

import pytest

from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.protocols.ecu_targeting import (
    apply_ecu_target,
    build_custom_ecu_target,
    get_ecu_target,
    reset_ecu_target,
    validate_can_header,
)
from obdscanner.protocols.module_scanner import ModuleScanner
from obdscanner.protocols.protocol_manager import ProtocolManager
from obdscanner.services.system_test_service import SystemTestService, TestResultStatus
from obdscanner.utils.exceptions import ValidationError
from tests.conftest import MockELM327Transport


def test_validate_and_build_ecu_targets() -> None:
    assert validate_can_header("7e0") == "7E0"
    assert validate_can_header("0x18DA10F1") == "18DA10F1"
    with pytest.raises(ValidationError):
        validate_can_header("7E0\rATZ")
    with pytest.raises(ValidationError):
        validate_can_header("ZZZZ")

    tcm = get_ecu_target("7E1")
    assert tcm is not None
    assert tcm.tx_header == "7E1"
    assert tcm.rx_header == "7E9"

    custom = build_custom_ecu_target("760", "768", "Custom ABS Probe")
    assert custom.tx_header == "760"
    assert custom.rx_header == "768"


def test_apply_and_reset_ecu_target_commands() -> None:
    transport = MockELM327Transport(
        responses={
            "ATSH7E1": b"OK\r\r>",
            "ATCRA7E9": b"OK\r\r>",
            "ATSH7DF": b"OK\r\r>",
            "ATCRA": b"OK\r\r>",
        }
    )
    client = ELM327Client(transport)
    client.connect()

    tcm = get_ecu_target("7E1")
    assert tcm is not None
    ok, warnings = apply_ecu_target(client, tcm)
    assert ok is True
    assert warnings == []
    assert "ATSH7E1" in transport.sent_commands
    assert "ATCRA7E9" in transport.sent_commands

    reset_ecu_target(client)
    assert transport.sent_commands[-2:] == ["ATSH7DF", "ATCRA"]


def test_module_scanner_detects_ecm_tcm_and_restores_broadcast() -> None:
    class _AddressAwareMock(MockELM327Transport):
        def __init__(self) -> None:
            super().__init__(
                responses={
                    "ATDP": b"AUTO, ISO 15765-4 (CAN 11/500)\r\r>",
                    "ATDPN": b"A6\r\r>",
                    "ATCRA": b"OK\r\r>",
                }
            )
            self._tx = "7DF"

        def write_bytes(self, data: bytes) -> None:
            cmd = data.decode("ascii").strip().upper()
            self.sent_commands.append(cmd)
            if cmd.startswith("ATSH"):
                self._tx = cmd[4:]
                self._pending_response = b"OK\r\r>"
            elif cmd.startswith("ATCRA"):
                self._pending_response = b"OK\r\r>"
            elif cmd == "0100":
                if self._tx == "7E0":
                    self._pending_response = b"7E8 06 41 00 BE 3F A8 13\r\r>"
                elif self._tx == "7E1":
                    self._pending_response = b"7E9 06 41 00 98 18 80 13\r\r>"
                else:
                    self._pending_response = b"NO DATA\r\r>"
            elif cmd == "3E00" and self._tx == "760":
                self._pending_response = b"768 02 7E 00\r\r>"
            else:
                self._pending_response = self._responses.get(cmd, b"NO DATA\r\r>")

    transport = _AddressAwareMock()
    client = ELM327Client(transport)
    client.connect()

    report = ModuleScanner(client).scan_standard_obd2_modules()
    assert report.responding_count == 2
    by_tx = {r.tx_header: r for r in report.results}
    assert by_tx["7E0"].responded is True
    assert by_tx["7E1"].responded is True
    assert by_tx["7E2"].responded is False
    # Broadcast restored in finally block
    assert transport.sent_commands[-2:] == ["ATSH7DF", "ATCRA"]

    uds_report = ModuleScanner(client).scan_standard_obd2_modules(
        extra_targets=[("760", "768", "Custom Probe")],
        use_uds_tester_present=True,
    )
    assert any(r.tx_header == "760" and r.responded for r in uds_report.results)


def test_system_test_service_battery_and_powertrain_checks() -> None:
    transport = MockELM327Transport(
        responses={
            "ATSP6": b"OK\r\r>",
            "ATRV": b"14.1V\r\r>",
            "0142": b"7E8 04 41 42 36 B0\r\r>",  # 14.00V
            "010C": b"7E8 04 41 0C 0C 80\r\r>",  # 800 rpm
            "0105": b"7E8 03 41 05 82\r\r>",  # 90 C
            "010F": b"7E8 03 41 0F 46\r\r>",  # 30 C
            "0106": b"7E8 03 41 06 A0\r\r>",  # +25% severe lean
            "0107": b"7E8 03 41 07 80\r\r>",  # 0.0%
            "0108": b"NO DATA\r\r>",
            "0109": b"NO DATA\r\r>",
            "010B": b"7E8 03 41 0B 21\r\r>",  # 33 kPa
            "0111": b"7E8 03 41 11 28\r\r>",  # ~15.7%
        }
    )
    client = ELM327Client(transport)
    client.connect()
    mgr = ProtocolManager(client)
    mgr.select_protocol("6")
    svc = SystemTestService(client, mgr)

    batt = svc.run_battery_charging_test(sample_count=3)
    assert batt.status == TestResultStatus.PASS
    assert batt.avg_volts == pytest.approx(14.1)
    assert batt.ecu_voltage == pytest.approx(14.0)

    pt = svc.run_powertrain_health_check()
    by_name = {i.check_name: i for i in pt.items}
    assert by_name["STFT Bank 1"].status == TestResultStatus.FAIL
    assert by_name["LTFT Bank 1"].status == TestResultStatus.PASS
    assert by_name["Coolant Temperature (ECT)"].status == TestResultStatus.PASS
    assert by_name["Engine Speed (RPM)"].status == TestResultStatus.PASS

