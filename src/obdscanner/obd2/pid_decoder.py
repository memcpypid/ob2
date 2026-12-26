"""SAE J1979 Mode 01 PID decoder definitions and decoding functions."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

DecodeFunc = Callable[[bytes], tuple[float, str]]


@dataclass(frozen=True)
class PIDDefinition:
    """Complete SAE J1979 decoding specification for a Mode 01 PID."""

    pid: int
    name: str
    unit: str
    byte_count: int
    min_value: float
    max_value: float
    decoder: DecodeFunc
    precision: int = 1
    category: str = "General"


@dataclass(frozen=True)
class DecodedPIDValue:
    """Decoded value (or structured error) from a single ECU Mode 01 PID response."""

    pid: int
    name: str
    value: float | None
    unit: str
    raw_bytes: bytes
    ecu_address: str
    timestamp: datetime
    precision: int = 1
    extra_text: str = ""
    is_error: bool = False
    error_message: str = ""

    def format_value(self) -> str:
        """Return value formatted to the PID's display precision."""
        if self.value is None:
            return "—"
        if self.precision == 0:
            return f"{self.value:.0f}"
        return f"{self.value:.{self.precision}f}"


def _pct_a(data: bytes) -> tuple[float, str]:
    return (data[0] * 100.0) / 255.0, ""


def _temp_a(data: bytes) -> tuple[float, str]:
    return float(data[0] - 40), ""


def _fuel_trim_a(data: bytes) -> tuple[float, str]:
    return ((data[0] - 128) * 100.0) / 128.0, ""


def _raw_a(data: bytes) -> tuple[float, str]:
    return float(data[0]), ""


def _fuel_pressure_a(data: bytes) -> tuple[float, str]:
    return float(data[0] * 3), ""


def _rpm(data: bytes) -> tuple[float, str]:
    return ((data[0] * 256) + data[1]) / 4.0, ""


def _timing_advance(data: bytes) -> tuple[float, str]:
    return (data[0] / 2.0) - 64.0, ""


def _maf(data: bytes) -> tuple[float, str]:
    return ((data[0] * 256) + data[1]) / 100.0, ""


def _o2_voltage_stft(data: bytes) -> tuple[float, str]:
    voltage = data[0] / 200.0
    if data[1] == 0xFF:
        return voltage, "STFT: N/A"
    stft = ((data[1] - 128) * 100.0) / 128.0
    return voltage, f"STFT: {stft:+.1f}%"


def _uint16(data: bytes) -> tuple[float, str]:
    return float((data[0] * 256) + data[1]), ""


def _fuel_rail_rel(data: bytes) -> tuple[float, str]:
    return ((data[0] * 256) + data[1]) * 0.079, ""


def _fuel_rail_gauge(data: bytes) -> tuple[float, str]:
    return float(((data[0] * 256) + data[1]) * 10), ""


def _control_voltage(data: bytes) -> tuple[float, str]:
    return ((data[0] * 256) + data[1]) / 1000.0, ""


def _abs_load(data: bytes) -> tuple[float, str]:
    return (((data[0] * 256) + data[1]) * 100.0) / 255.0, ""


def _equiv_ratio(data: bytes) -> tuple[float, str]:
    return ((data[0] * 256) + data[1]) / 32768.0, ""


def _fuel_rate(data: bytes) -> tuple[float, str]:
    return ((data[0] * 256) + data[1]) / 20.0, ""


PID_DEFINITIONS: dict[int, PIDDefinition] = {
    0x04: PIDDefinition(0x04, "Calculated Engine Load", "%", 1, 0.0, 100.0, _pct_a, 1, "Engine"),
    0x05: PIDDefinition(
        0x05, "Coolant Temperature", "°C", 1, -40.0, 215.0, _temp_a, 0, "Temperature"
    ),
    0x06: PIDDefinition(
        0x06, "STFT Bank 1", "%", 1, -100.0, 99.2, _fuel_trim_a, 1, "Fuel"
    ),
    0x07: PIDDefinition(
        0x07, "LTFT Bank 1", "%", 1, -100.0, 99.2, _fuel_trim_a, 1, "Fuel"
    ),
    0x08: PIDDefinition(
        0x08, "STFT Bank 2", "%", 1, -100.0, 99.2, _fuel_trim_a, 1, "Fuel"
    ),
    0x09: PIDDefinition(
        0x09, "LTFT Bank 2", "%", 1, -100.0, 99.2, _fuel_trim_a, 1, "Fuel"
    ),
    0x0A: PIDDefinition(
        0x0A, "Fuel Pressure (Gauge)", "kPa", 1, 0.0, 765.0, _fuel_pressure_a, 0, "Fuel"
    ),
    0x0B: PIDDefinition(
        0x0B, "Intake Manifold Pressure (MAP)", "kPa", 1, 0.0, 255.0, _raw_a, 0, "Air"
    ),
    0x0C: PIDDefinition(0x0C, "Engine RPM", "rpm", 2, 0.0, 8000.0, _rpm, 0, "Engine"),
    0x0D: PIDDefinition(0x0D, "Vehicle Speed", "km/h", 1, 0.0, 255.0, _raw_a, 0, "Speed"),
    0x0E: PIDDefinition(
        0x0E, "Timing Advance", "°", 1, -64.0, 63.5, _timing_advance, 1, "Ignition"
    ),
    0x0F: PIDDefinition(
        0x0F, "Intake Air Temperature", "°C", 1, -40.0, 215.0, _temp_a, 0, "Temperature"
    ),
    0x10: PIDDefinition(0x10, "MAF Air Flow Rate", "g/s", 2, 0.0, 655.35, _maf, 2, "Air"),
    0x11: PIDDefinition(0x11, "Throttle Position", "%", 1, 0.0, 100.0, _pct_a, 1, "Air"),
    0x14: PIDDefinition(
        0x14, "O2 Sensor B1S1", "V", 2, 0.0, 1.275, _o2_voltage_stft, 3, "O2"
    ),
    0x15: PIDDefinition(
        0x15, "O2 Sensor B1S2", "V", 2, 0.0, 1.275, _o2_voltage_stft, 3, "O2"
    ),
    0x16: PIDDefinition(
        0x16, "O2 Sensor B1S3", "V", 2, 0.0, 1.275, _o2_voltage_stft, 3, "O2"
    ),
    0x17: PIDDefinition(
        0x17, "O2 Sensor B1S4", "V", 2, 0.0, 1.275, _o2_voltage_stft, 3, "O2"
    ),
    0x18: PIDDefinition(
        0x18, "O2 Sensor B2S1", "V", 2, 0.0, 1.275, _o2_voltage_stft, 3, "O2"
    ),
    0x19: PIDDefinition(
        0x19, "O2 Sensor B2S2", "V", 2, 0.0, 1.275, _o2_voltage_stft, 3, "O2"
    ),
    0x1A: PIDDefinition(
        0x1A, "O2 Sensor B2S3", "V", 2, 0.0, 1.275, _o2_voltage_stft, 3, "O2"
    ),
    0x1B: PIDDefinition(
        0x1B, "O2 Sensor B2S4", "V", 2, 0.0, 1.275, _o2_voltage_stft, 3, "O2"
    ),
    0x1F: PIDDefinition(
        0x1F, "Run Time Since Start", "s", 2, 0.0, 65535.0, _uint16, 0, "Engine"
    ),
    0x21: PIDDefinition(
        0x21, "Distance With MIL On", "km", 2, 0.0, 65535.0, _uint16, 0, "Diagnostics"
    ),
    0x22: PIDDefinition(
        0x22, "Fuel Rail Pressure (Rel)", "kPa", 2, 0.0, 5177.265, _fuel_rail_rel, 1, "Fuel"
    ),
    0x23: PIDDefinition(
        0x23, "Fuel Rail Gauge Pressure", "kPa", 2, 0.0, 655350.0, _fuel_rail_gauge, 0, "Fuel"
    ),
    0x2C: PIDDefinition(0x2C, "Commanded EGR", "%", 1, 0.0, 100.0, _pct_a, 1, "Emissions"),
    0x2E: PIDDefinition(0x2E, "Commanded EVAP Purge", "%", 1, 0.0, 100.0, _pct_a, 1, "Emissions"),
    0x2F: PIDDefinition(0x2F, "Fuel Tank Level", "%", 1, 0.0, 100.0, _pct_a, 1, "Fuel"),
    0x30: PIDDefinition(
        0x30, "Warm-ups Since Clear", "count", 1, 0.0, 255.0, _raw_a, 0, "Diagnostics"
    ),
    0x31: PIDDefinition(
        0x31, "Distance Since Clear", "km", 2, 0.0, 65535.0, _uint16, 0, "Diagnostics"
    ),
    0x33: PIDDefinition(0x33, "Barometric Pressure", "kPa", 1, 0.0, 255.0, _raw_a, 0, "Air"),
    0x42: PIDDefinition(
        0x42, "Control Module Voltage", "V", 2, 0.0, 65.535, _control_voltage, 2, "Electrical"
    ),
    0x43: PIDDefinition(
        0x43, "Absolute Load Value", "%", 2, 0.0, 25700.0, _abs_load, 1, "Engine"
    ),
    0x44: PIDDefinition(
        0x44, "Commanded Equiv. Ratio", "λ", 2, 0.0, 2.0, _equiv_ratio, 3, "Fuel"
    ),
    0x45: PIDDefinition(
        0x45, "Relative Throttle Position", "%", 1, 0.0, 100.0, _pct_a, 1, "Air"
    ),
    0x46: PIDDefinition(
        0x46, "Ambient Air Temperature", "°C", 1, -40.0, 215.0, _temp_a, 0, "Temperature"
    ),
    0x47: PIDDefinition(
        0x47, "Absolute Throttle Pos. B", "%", 1, 0.0, 100.0, _pct_a, 1, "Air"
    ),
    0x49: PIDDefinition(
        0x49, "Accelerator Pedal Pos. D", "%", 1, 0.0, 100.0, _pct_a, 1, "Throttle"
    ),
    0x4A: PIDDefinition(
        0x4A, "Accelerator Pedal Pos. E", "%", 1, 0.0, 100.0, _pct_a, 1, "Throttle"
    ),
    0x4C: PIDDefinition(
        0x4C, "Commanded Throttle Actuator", "%", 1, 0.0, 100.0, _pct_a, 1, "Throttle"
    ),
    0x5C: PIDDefinition(
        0x5C, "Engine Oil Temperature", "°C", 1, -40.0, 210.0, _temp_a, 0, "Temperature"
    ),
    0x5E: PIDDefinition(0x5E, "Engine Fuel Rate", "L/h", 2, 0.0, 3212.75, _fuel_rate, 2, "Fuel"),
}

DEFAULT_LIVE_PIDS: tuple[int, ...] = (0x0C, 0x0D, 0x05, 0x11)


def get_pid_definition(pid: int) -> PIDDefinition | None:
    """Return the SAE J1979 decoding definition for ``pid``, or None if unsupported."""
    return PID_DEFINITIONS.get(pid)


def list_decodable_pids() -> list[PIDDefinition]:
    """Return all Mode 01 PIDs with implemented SAE J1979 decoders sorted by PID."""
    return [PID_DEFINITIONS[p] for p in sorted(PID_DEFINITIONS.keys())]


def decode_mode01_pid(
    pid: int,
    data_bytes: bytes,
    ecu_address: str = "ECU",
    timestamp: datetime | None = None,
) -> DecodedPIDValue:
    """Decode raw Mode 01 PID data bytes (after stripping ``41 <pid>``)."""
    ts = timestamp or datetime.now(timezone.utc)
    defn = PID_DEFINITIONS.get(pid)
    if defn is None:
        return DecodedPIDValue(
            pid=pid,
            name=f"PID 0x{pid:02X}",
            value=None,
            unit="",
            raw_bytes=data_bytes,
            ecu_address=ecu_address,
            timestamp=ts,
            is_error=True,
            error_message=f"No SAE J1979 decoder implemented for PID 0x{pid:02X}.",
        )

    if len(data_bytes) < defn.byte_count:
        return DecodedPIDValue(
            pid=pid,
            name=defn.name,
            value=None,
            unit=defn.unit,
            raw_bytes=data_bytes,
            ecu_address=ecu_address,
            timestamp=ts,
            precision=defn.precision,
            is_error=True,
            error_message=(
                f"Truncated payload for PID 0x{pid:02X}: "
                f"expected {defn.byte_count} byte(s), got {len(data_bytes)}."
            ),
        )

    value, extra = defn.decoder(data_bytes[: defn.byte_count])
    return DecodedPIDValue(
        pid=pid,
        name=defn.name,
        value=value,
        unit=defn.unit,
        raw_bytes=data_bytes[: defn.byte_count],
        ecu_address=ecu_address,
        timestamp=ts,
        precision=defn.precision,
        extra_text=extra,
    )

