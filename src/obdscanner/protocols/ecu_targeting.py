"""ECU physical/functional addressing (ATSH / ATCRA) for multi-module CAN diagnostics."""

from __future__ import annotations

import re
from dataclasses import dataclass

from obdscanner.adapter.base import ResponseStatus
from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.utils.exceptions import ValidationError

_CAN_11BIT_RE = re.compile(r"^[0-9A-F]{3}$", re.IGNORECASE)
_CAN_29BIT_RE = re.compile(r"^[0-9A-F]{8}$", re.IGNORECASE)


@dataclass(frozen=True)
class ECUTarget:
    """Represents a selectable target ECU address on CAN (ISO 15765-4)."""

    target_id: str
    label: str
    tx_header: str
    rx_header: str = ""
    category: str = "Standard OBD-II"
    is_broadcast: bool = False
    notes: str = ""


STANDARD_ECU_TARGETS: tuple[ECUTarget, ...] = (
    ECUTarget(
        target_id="broadcast",
        label="All OBD-II ECUs (Broadcast 7DF)",
        tx_header="7DF",
        rx_header="",
        category="Broadcast",
        is_broadcast=True,
        notes="Queries all emissions-related powertrain ECUs (typically ECM 7E8 & TCM 7E9).",
    ),
    ECUTarget(
        target_id="7E0",
        label="ECM — Engine Control (7E0 → 7E8)",
        tx_header="7E0",
        rx_header="7E8",
        category="Powertrain",
        notes="Standard OBD-II physical address for Engine Control Module (ECM/PCM).",
    ),
    ECUTarget(
        target_id="7E1",
        label="TCM — Transmission Control (7E1 → 7E9)",
        tx_header="7E1",
        rx_header="7E9",
        category="Powertrain",
        notes="Standard OBD-II physical address for Transmission Control Module (TCM).",
    ),
    ECUTarget(
        target_id="7E2",
        label="OBD-II Module #3 (7E2 → 7EA)",
        tx_header="7E2",
        rx_header="7EA",
        category="Powertrain",
        notes="Additional emissions ECU slot (e.g., Hybrid/Battery/Secondary PCM).",
    ),
    ECUTarget(
        target_id="7E3",
        label="OBD-II Module #4 (7E3 → 7EB)",
        tx_header="7E3",
        rx_header="7EB",
        category="Powertrain",
        notes="Additional emissions ECU slot.",
    ),
    ECUTarget(
        target_id="7E4",
        label="OBD-II Module #5 (7E4 → 7EC)",
        tx_header="7E4",
        rx_header="7EC",
        category="Powertrain",
        notes="Additional emissions ECU slot.",
    ),
    ECUTarget(
        target_id="7E5",
        label="OBD-II Module #6 (7E5 → 7ED)",
        tx_header="7E5",
        rx_header="7ED",
        category="Powertrain",
        notes="Additional emissions ECU slot.",
    ),
    ECUTarget(
        target_id="7E6",
        label="OBD-II Module #7 (7E6 → 7EE)",
        tx_header="7E6",
        rx_header="7EE",
        category="Powertrain",
        notes="Additional emissions ECU slot.",
    ),
    ECUTarget(
        target_id="7E7",
        label="OBD-II Module #8 (7E7 → 7EF)",
        tx_header="7E7",
        rx_header="7EF",
        category="Powertrain",
        notes="Additional emissions ECU slot.",
    ),
)

_TARGET_BY_ID: dict[str, ECUTarget] = {t.target_id.upper(): t for t in STANDARD_ECU_TARGETS}

NON_EMISSIONS_ECU_NOTICE = (
    "Standard OBD-II (SAE J1979) only covers emissions-related powertrain modules "
    "(typically ECM 7E0→7E8 and TCM 7E1→7E9). Non-emissions modules such as ABS, BCM, "
    "EPS (Power Steering), SRS (Airbag), IPC (Cluster), and HVAC use manufacturer-specific "
    "CAN IDs and UDS services (ISO 14229: 0x19/0x22/0x10), which vary by OEM, model, and year."
)


def validate_can_header(header: str) -> str:
    """Validate an 11-bit (3 hex) or 29-bit (8 hex) CAN arbitration ID header."""
    cleaned = header.strip().upper().replace("0X", "")
    if _CAN_11BIT_RE.match(cleaned) or _CAN_29BIT_RE.match(cleaned):
        return cleaned
    raise ValidationError(
        f"Invalid CAN header '{header}'. Expected 3 hex chars (11-bit, e.g. 7E0) "
        "or 8 hex chars (29-bit, e.g. 18DA10F1)."
    )


def get_ecu_target(target_id: str) -> ECUTarget | None:
    """Look up a predefined standard OBD-II ECU target by ID."""
    return _TARGET_BY_ID.get(target_id.strip().upper())


def build_custom_ecu_target(
    tx_header: str,
    rx_header: str = "",
    label: str = "",
) -> ECUTarget:
    """Build a validated custom CAN target (e.g., for OEM module probing)."""
    tx = validate_can_header(tx_header)
    rx = validate_can_header(rx_header) if rx_header.strip() else ""
    display = label.strip() or (f"Custom ({tx} → {rx})" if rx else f"Custom ({tx})")
    return ECUTarget(
        target_id=f"custom:{tx}:{rx}",
        label=display,
        tx_header=tx,
        rx_header=rx,
        category="Custom",
        is_broadcast=False,
        notes=(
            "Custom CAN arbitration ID. Standard OBD-II modes may not apply "
            "to non-emissions ECUs."
        ),
    )


def apply_ecu_target(client: ELM327Client, target: ECUTarget) -> tuple[bool, list[str]]:
    """Configure ELM327 TX header (ATSH) and RX filter (ATCRA) for ``target``."""
    warnings: list[str] = []
    tx = validate_can_header(target.tx_header)

    ex_sh = client.send_command(f"ATSH{tx}")
    if ex_sh.status != ResponseStatus.OK:
        warnings.append(f"ATSH{tx} failed ({ex_sh.status.value}).")
        return False, warnings

    if target.rx_header:
        rx = validate_can_header(target.rx_header)
        ex_cra = client.send_command(f"ATCRA{rx}")
        if ex_cra.status != ResponseStatus.OK:
            warnings.append(
                f"ATCRA{rx} not accepted ({ex_cra.status.value}); "
                "relying on response header parsing."
            )
    else:
        # Clear any previous ATCRA receive filter when switching back to broadcast
        ex_cra_clr = client.send_command("ATCRA")
        if ex_cra_clr.status not in (ResponseStatus.OK, ResponseStatus.UNKNOWN_COMMAND):
            warnings.append(f"ATCRA reset returned {ex_cra_clr.status.value}.")

    return True, warnings


def reset_ecu_target(client: ELM327Client) -> None:
    """Restore standard CAN 11-bit OBD-II broadcast addressing (7DF, no RX filter)."""
    broadcast = STANDARD_ECU_TARGETS[0]
    apply_ecu_target(client, broadcast)
