"""Standard SAE J1979 Mode 01 PID metadata catalog (Phase 2 discovery metadata)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PIDMetadata:
    """Metadata describing a standard SAE J1979 Mode 01 PID."""

    pid: int
    name: str
    unit: str = ""
    category: str = "General"


MODE01_PID_CATALOG: dict[int, PIDMetadata] = {
    0x00: PIDMetadata(0x00, "Supported PIDs [01–20]", "bitmap", "Support"),
    0x01: PIDMetadata(0x01, "Monitor status since DTCs cleared", "bitmap", "Readiness"),
    0x02: PIDMetadata(0x02, "Freeze frame DTC", "code", "Diagnostics"),
    0x03: PIDMetadata(0x03, "Fuel system status", "enum", "Fuel"),
    0x04: PIDMetadata(0x04, "Calculated engine load", "%", "Engine"),
    0x05: PIDMetadata(0x05, "Engine coolant temperature", "°C", "Temperature"),
    0x06: PIDMetadata(0x06, "Short-term fuel trim — Bank 1", "%", "Fuel"),
    0x07: PIDMetadata(0x07, "Long-term fuel trim — Bank 1", "%", "Fuel"),
    0x08: PIDMetadata(0x08, "Short-term fuel trim — Bank 2", "%", "Fuel"),
    0x09: PIDMetadata(0x09, "Long-term fuel trim — Bank 2", "%", "Fuel"),
    0x0A: PIDMetadata(0x0A, "Fuel pressure (gauge)", "kPa", "Fuel"),
    0x0B: PIDMetadata(0x0B, "Intake manifold absolute pressure", "kPa", "Air"),
    0x0C: PIDMetadata(0x0C, "Engine RPM", "rpm", "Engine"),
    0x0D: PIDMetadata(0x0D, "Vehicle speed", "km/h", "Speed"),
    0x0E: PIDMetadata(0x0E, "Timing advance", "°", "Ignition"),
    0x0F: PIDMetadata(0x0F, "Intake air temperature", "°C", "Temperature"),
    0x10: PIDMetadata(0x10, "Mass air flow (MAF) rate", "g/s", "Air"),
    0x11: PIDMetadata(0x11, "Throttle position", "%", "Air"),
    0x12: PIDMetadata(0x12, "Commanded secondary air status", "enum", "Emissions"),
    0x13: PIDMetadata(0x13, "Oxygen sensors present (2 banks)", "bitmap", "O2"),
    0x14: PIDMetadata(0x14, "O2 Sensor 1 (Bank 1) voltage / STFT", "V / %", "O2"),
    0x15: PIDMetadata(0x15, "O2 Sensor 2 (Bank 1) voltage / STFT", "V / %", "O2"),
    0x16: PIDMetadata(0x16, "O2 Sensor 3 (Bank 1) voltage / STFT", "V / %", "O2"),
    0x17: PIDMetadata(0x17, "O2 Sensor 4 (Bank 1) voltage / STFT", "V / %", "O2"),
    0x18: PIDMetadata(0x18, "O2 Sensor 1 (Bank 2) voltage / STFT", "V / %", "O2"),
    0x19: PIDMetadata(0x19, "O2 Sensor 2 (Bank 2) voltage / STFT", "V / %", "O2"),
    0x1A: PIDMetadata(0x1A, "O2 Sensor 3 (Bank 2) voltage / STFT", "V / %", "O2"),
    0x1B: PIDMetadata(0x1B, "O2 Sensor 4 (Bank 2) voltage / STFT", "V / %", "O2"),
    0x1C: PIDMetadata(0x1C, "OBD standards this vehicle conforms to", "enum", "System"),
    0x1D: PIDMetadata(0x1D, "Oxygen sensors present (4 banks)", "bitmap", "O2"),
    0x1E: PIDMetadata(0x1E, "Auxiliary input status", "bool", "System"),
    0x1F: PIDMetadata(0x1F, "Run time since engine start", "s", "Engine"),
    0x20: PIDMetadata(0x20, "Supported PIDs [21–40]", "bitmap", "Support"),
    0x21: PIDMetadata(0x21, "Distance traveled with MIL on", "km", "Diagnostics"),
    0x22: PIDMetadata(0x22, "Fuel rail pressure (relative to manifold)", "kPa", "Fuel"),
    0x23: PIDMetadata(0x23, "Fuel rail gauge pressure", "kPa", "Fuel"),
    0x2C: PIDMetadata(0x2C, "Commanded EGR", "%", "Emissions"),
    0x2D: PIDMetadata(0x2D, "EGR error", "%", "Emissions"),
    0x2E: PIDMetadata(0x2E, "Commanded evaporative purge", "%", "Emissions"),
    0x2F: PIDMetadata(0x2F, "Fuel tank level input", "%", "Fuel"),
    0x30: PIDMetadata(0x30, "Warm-ups since codes cleared", "count", "Diagnostics"),
    0x31: PIDMetadata(0x31, "Distance traveled since codes cleared", "km", "Diagnostics"),
    0x33: PIDMetadata(0x33, "Absolute barometric pressure", "kPa", "Air"),
    0x40: PIDMetadata(0x40, "Supported PIDs [41–60]", "bitmap", "Support"),
    0x41: PIDMetadata(0x41, "Monitor status this drive cycle", "bitmap", "Readiness"),
    0x42: PIDMetadata(0x42, "Control module voltage", "V", "Electrical"),
    0x43: PIDMetadata(0x43, "Absolute load value", "%", "Engine"),
    0x44: PIDMetadata(0x44, "Commanded air-fuel equivalence ratio", "λ", "Fuel"),
    0x45: PIDMetadata(0x45, "Relative throttle position", "%", "Air"),
    0x46: PIDMetadata(0x46, "Ambient air temperature", "°C", "Temperature"),
    0x47: PIDMetadata(0x47, "Absolute throttle position B", "%", "Air"),
    0x49: PIDMetadata(0x49, "Accelerator pedal position D", "%", "Throttle"),
    0x4A: PIDMetadata(0x4A, "Accelerator pedal position E", "%", "Throttle"),
    0x4C: PIDMetadata(0x4C, "Commanded throttle actuator", "%", "Throttle"),
    0x51: PIDMetadata(0x51, "Fuel type", "enum", "Fuel"),
    0x5C: PIDMetadata(0x5C, "Engine oil temperature", "°C", "Temperature"),
    0x5E: PIDMetadata(0x5E, "Engine fuel rate", "L/h", "Fuel"),
    0x60: PIDMetadata(0x60, "Supported PIDs [61–80]", "bitmap", "Support"),
    0x80: PIDMetadata(0x80, "Supported PIDs [81–A0]", "bitmap", "Support"),
    0xA0: PIDMetadata(0xA0, "Supported PIDs [A1–C0]", "bitmap", "Support"),
    0xC0: PIDMetadata(0xC0, "Supported PIDs [C1–E0]", "bitmap", "Support"),
}


def get_pid_metadata(pid: int) -> PIDMetadata:
    """Return metadata for a Mode 01 PID, falling back cleanly for unknown PIDs."""
    return MODE01_PID_CATALOG.get(
        pid,
        PIDMetadata(
            pid=pid,
            name=f"Manufacturer / Standard PID 0x{pid:02X}",
            unit="",
            category="Other",
        ),
    )
