"""OBD-II Mode 04 — Clear DTCs (requires explicit user confirmation)."""

from __future__ import annotations

from obdscanner.protocols.protocol_manager import ProtocolManager
from obdscanner.utils.exceptions import ValidationError


class Mode04Service:
    """Clears stored/pending DTCs, freeze frame, and resets readiness monitors.

    SAFETY: ``clear_dtcs()`` refuses to run unless ``user_confirmed=True``.
    It must NEVER be invoked automatically.
    """

    def __init__(self, protocol_manager: ProtocolManager) -> None:
        self._protocol_manager = protocol_manager

    def clear_dtcs(self, user_confirmed: bool = False) -> tuple[bool, str]:
        """Execute Mode 04 only after explicit user confirmation."""
        if not user_confirmed:
            raise ValidationError(
                "Mode 04 (Clear DTC) requires explicit user confirmation because it erases "
                "diagnostic trouble codes, freeze frames, and resets readiness monitors."
            )

        response = self._protocol_manager.send_obd_request("04", allow_mode04=True)
        if not response.is_valid:
            reason = response.error_message or response.status.value
            return False, f"Clear DTC request failed: {reason}"

        confirmed_ecus = [
            ecu
            for ecu, payload in response.payload_by_ecu.items()
            if payload and payload[0] == 0x44
        ]
        if confirmed_ecus:
            ecu_list = ", ".join(sorted(confirmed_ecus))
            return True, f"DTCs cleared successfully on ECU(s): {ecu_list}."
        return False, "ECU did not return a positive Mode 04 confirmation (0x44)."
