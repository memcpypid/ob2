"""Mode 02 Freeze Frame data structures."""

from __future__ import annotations

from dataclasses import dataclass, field

from obdscanner.obd2.pid_decoder import DecodedPIDValue


@dataclass
class FreezeFrameSnapshot:
    """Snapshot of Mode 02 freeze frame 0 returned by ECU(s)."""

    frame_number: int = 0
    trigger_dtc: str = ""
    trigger_ecu: str = ""
    values: list[DecodedPIDValue] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def has_data(self) -> bool:
        return bool(self.trigger_dtc) or any(not v.is_error for v in self.values)

