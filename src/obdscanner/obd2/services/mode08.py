"""OBD-II Mode 08 — Control of On-board System (intentionally disabled for safety)."""

from __future__ import annotations

from obdscanner.utils.exceptions import ValidationError

MODE08_SAFETY_NOTICE = (
    "Mode 08 (Control of On-board System / Component Actuation) is intentionally disabled "
    "in Universal OBD2 Scanner. Actuating valves, EVAP solenoids, fuel pumps, or other "
    "vehicle subsystems can cause unsafe mechanical or emissions states without "
    "manufacturer-specific procedures and verification."
)


class Mode08Service:
    """Explicit safety guard documenting why Mode 08 actuation is unavailable."""

    @staticmethod
    def is_enabled() -> bool:
        """Always returns False in read-only builds."""
        return False

    @staticmethod
    def request_control(*args: object, **kwargs: object) -> None:
        """Always raises ValidationError to guarantee Mode 08 cannot run."""
        del args, kwargs
        raise ValidationError(MODE08_SAFETY_NOTICE)

