"""Safe read-only vehicle health tests (Battery/Charging, Fuel Trim, Sensor Plausibility)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from obdscanner.adapter.base import ResponseStatus, VoltageStatus
from obdscanner.adapter.commands import AT_READ_VOLTAGE
from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.adapter.response_parser import parse_voltage
from obdscanner.obd2.pid_manager import PIDManager
from obdscanner.protocols.protocol_manager import ProtocolManager


class TestResultStatus(str, Enum):
    """Status classification for non-destructive health checks."""

    PASS = "pass"
    WARNING = "warning"
    FAIL = "fail"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class HealthCheckItem:
    """Single row in a diagnostic self-check report."""

    check_name: str
    measured: str
    reference_range: str
    status: TestResultStatus
    explanation: str


@dataclass
class BatteryTestReport:
    """Result of ATRV / Mode 01 0x42 battery & charging voltage test."""

    samples_volts: list[float] = field(default_factory=list)
    min_volts: float | None = None
    max_volts: float | None = None
    avg_volts: float | None = None
    ecu_voltage: float | None = None
    classification: VoltageStatus = VoltageStatus.UNKNOWN
    status: TestResultStatus = TestResultStatus.UNAVAILABLE
    summary: str = ""


@dataclass
class PowertrainCheckReport:
    """Result of read-only fuel trim & sensor plausibility test."""

    items: list[HealthCheckItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class SystemTestService:
    """Runs safe, read-only diagnostic health tests comparable to modern scan tools."""

    def __init__(self, client: ELM327Client, protocol_manager: ProtocolManager) -> None:
        self._client = client
        self._protocol_manager = protocol_manager

    def run_battery_charging_test(self, sample_count: int = 5) -> BatteryTestReport:
        """Capture multiple ATRV samples + optional PID 0x42 Control Module Voltage."""
        samples: list[float] = []
        last_status = VoltageStatus.UNKNOWN

        for _ in range(max(1, min(sample_count, 10))):
            ex = self._client.send_command(AT_READ_VOLTAGE)
            if ex.status == ResponseStatus.DATA:
                reading = parse_voltage(ex.cleaned_text)
                last_status = reading.status
                if reading.volts is not None:
                    samples.append(reading.volts)

        ecu_volts: float | None = None
        pm = PIDManager(self._protocol_manager)
        v_reads = pm.read_pid(0x42, timeout=2.0)
        for vr in v_reads:
            if not vr.is_error and vr.value is not None:
                ecu_volts = vr.value
                break

        if not samples:
            return BatteryTestReport(
                ecu_voltage=ecu_volts,
                classification=VoltageStatus.UNKNOWN,
                status=TestResultStatus.UNAVAILABLE,
                summary="No ATRV voltage samples returned by adapter.",
            )

        min_v = min(samples)
        max_v = max(samples)
        avg_v = sum(samples) / len(samples)

        if avg_v <= 0.5:
            t_status = TestResultStatus.WARNING
            summary = (
                f"{avg_v:.2f}V reported — verification required. Adapter may be unplugged or "
                "lacks voltage sensing hardware."
            )
        elif avg_v < 11.5:
            t_status = TestResultStatus.FAIL
            summary = (
                f"Low voltage ({avg_v:.2f}V). Battery may be discharged/weak; "
                "recharge or load-test before further diagnostics."
            )
        elif avg_v <= 12.9:
            t_status = TestResultStatus.PASS
            summary = (
                f"Normal resting / Key-ON Engine-OFF battery voltage ({avg_v:.2f}V). "
                "Start engine and re-run to verify alternator charging (~13.5–14.8V)."
            )
        elif avg_v <= 15.0:
            t_status = TestResultStatus.PASS
            summary = f"Normal charging / alternator voltage ({avg_v:.2f}V)."
        else:
            t_status = TestResultStatus.FAIL
            summary = (
                f"High voltage ({avg_v:.2f}V) — possible alternator regulator overcharge. "
                "Verify directly at battery terminals with a multimeter."
            )

        return BatteryTestReport(
            samples_volts=samples,
            min_volts=min_v,
            max_volts=max_v,
            avg_volts=avg_v,
            ecu_voltage=ecu_volts,
            classification=last_status,
            status=t_status,
            summary=summary,
        )

    def run_powertrain_health_check(self) -> PowertrainCheckReport:
        """Read fuel trims, temperatures, RPM, MAP, TPS & run plausibility checks."""
        pm = PIDManager(self._protocol_manager)
        items: list[HealthCheckItem] = []
        values: dict[int, float] = {}

        targets: tuple[tuple[int, str], ...] = (
            (0x0C, "Engine RPM"),
            (0x05, "Coolant Temp (ECT)"),
            (0x0F, "Intake Air Temp (IAT)"),
            (0x06, "STFT Bank 1"),
            (0x07, "LTFT Bank 1"),
            (0x08, "STFT Bank 2"),
            (0x09, "LTFT Bank 2"),
            (0x0B, "Intake MAP"),
            (0x11, "Throttle Position"),
            (0x42, "Control Module Voltage"),
        )

        for pid, _label in targets:
            reads = pm.read_pid(pid, timeout=1.5)
            good = next((r for r in reads if not r.is_error and r.value is not None), None)
            if good is not None and good.value is not None:
                values[pid] = good.value

        # 1. Fuel Trims (STFT/LTFT)
        trim_defs = (
            (0x06, "STFT Bank 1"),
            (0x07, "LTFT Bank 1"),
            (0x08, "STFT Bank 2"),
            (0x09, "LTFT Bank 2"),
        )
        for pid, name in trim_defs:
            if pid not in values:
                continue
            val = values[pid]
            if abs(val) <= 10.0:
                st = TestResultStatus.PASS
                exp = "Within typical ±10% closed-loop range."
            elif abs(val) <= 20.0:
                st = TestResultStatus.WARNING
                direction = "lean correction (+)" if val > 0 else "rich correction (−)"
                exp = f"Elevated {direction}; check vacuum leaks, MAF, injectors, or O2 sensors."
            else:
                st = TestResultStatus.FAIL
                direction = "severe lean (+)" if val > 0 else "severe rich (−)"
                exp = f"High {direction} fuel trim; investigate root cause promptly."
            items.append(HealthCheckItem(name, f"{val:+.1f} %", "−10% .. +10%", st, exp))

        # 2. Coolant Temp (ECT)
        if 0x05 in values:
            ect = values[0x05]
            if ect <= -35.0:
                st = TestResultStatus.FAIL
                exp = "Reads near −40°C (possible open ECT sensor circuit)."
            elif ect > 105.0:
                st = TestResultStatus.WARNING
                exp = "High coolant temperature; check cooling fan/level."
            else:
                st, exp = TestResultStatus.PASS, "Sensor reading within plausible operating range."
            items.append(
                HealthCheckItem(
                    "Coolant Temperature (ECT)", f"{ect:.0f} °C", "0 .. 105 °C", st, exp
                )
            )

        # 3. Intake Air Temp (IAT) & Cold-soak comparison
        if 0x0F in values:
            iat = values[0x0F]
            if iat <= -35.0:
                st = TestResultStatus.FAIL
                exp = "Reads near −40°C (possible open IAT sensor circuit)."
            elif iat > 75.0:
                st, exp = TestResultStatus.WARNING, "High intake air temperature."
            else:
                st, exp = TestResultStatus.PASS, "Sensor reading within plausible range."
            items.append(
                HealthCheckItem("Intake Air Temp (IAT)", f"{iat:.0f} °C", "−10 .. 75 °C", st, exp)
            )

        if 0x05 in values and 0x0F in values:
            diff = abs(values[0x05] - values[0x0F])
            if values[0x05] < 45.0:
                st = TestResultStatus.PASS if diff <= 12.0 else TestResultStatus.WARNING
                exp = (
                    "ECT & IAT agree closely (good cold-soak plausibility)."
                    if st == TestResultStatus.PASS
                    else f"ECT/IAT differ by {diff:.0f}°C on a cool engine; "
                    "recheck after full soak."
                )
                items.append(
                    HealthCheckItem(
                        "ECT vs IAT Plausibility",
                        f"Δ {diff:.0f} °C",
                        "≤ 12 °C (cold)",
                        st,
                        exp,
                    )
                )

        # 4. RPM check
        if 0x0C in values:
            rpm = values[0x0C]
            if rpm == 0:
                st, exp = TestResultStatus.PASS, "Engine appears OFF (KOEO)."
            elif 550 <= rpm <= 1050:
                st, exp = TestResultStatus.PASS, "Normal idle RPM range."
            else:
                st, exp = TestResultStatus.PASS, "Engine above idle speed."
            items.append(
                HealthCheckItem(
                    "Engine Speed (RPM)", f"{rpm:.0f} rpm", "0 or 550–1050 idle", st, exp
                )
            )

        # 5. Control Module Voltage
        if 0x42 in values:
            v = values[0x42]
            if 11.8 <= v <= 14.9:
                st, exp = TestResultStatus.PASS, "Nominal module supply voltage."
            elif v < 11.8:
                st = TestResultStatus.WARNING
                exp = "Low ECU supply voltage; inspect battery/grounds."
            else:
                st = TestResultStatus.WARNING
                exp = "High ECU supply voltage; inspect charging regulator."
            items.append(
                HealthCheckItem(
                    "Control Module Voltage (0142)",
                    f"{v:.2f} V",
                    "11.8 .. 14.9 V",
                    st,
                    exp,
                )
            )

        # 6. Throttle & MAP informational readout
        if 0x11 in values:
            tps = values[0x11]
            items.append(
                HealthCheckItem(
                    "Throttle Position (TPS)",
                    f"{tps:.1f} %",
                    "0 .. 100 %",
                    TestResultStatus.PASS,
                    "Informational readout (typically ~10–20% closed on drive-by-wire).",
                )
            )
        if 0x0B in values:
            map_kpa = values[0x0B]
            items.append(
                HealthCheckItem(
                    "Intake Manifold Pressure (MAP)",
                    f"{map_kpa:.0f} kPa",
                    "25–45 idle / ~100 KOEO",
                    TestResultStatus.PASS,
                    "Informational readout; compare against barometric pressure when engine OFF.",
                )
            )

        warnings: list[str] = []
        if not items:
            warnings.append("ECU did not return any live PIDs for health checking.")
        return PowertrainCheckReport(items=items, warnings=warnings)
