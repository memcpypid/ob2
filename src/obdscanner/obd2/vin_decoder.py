"""VIN structural validation and ISO 3779 / 49 CFR 565 check-digit verification.

Note: This module intentionally does NOT guess vehicle make, model, model year,
engine, or transmission from a VIN without a validated external/local database.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# ISO 3779 forbids I, O, and Q to avoid confusion with 1 and 0.
_VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")

_TRANSLITERATION: dict[str, int] = {
    "A": 1,
    "B": 2,
    "C": 3,
    "D": 4,
    "E": 5,
    "F": 6,
    "G": 7,
    "H": 8,
    "J": 1,
    "K": 2,
    "L": 3,
    "M": 4,
    "N": 5,
    "P": 7,
    "R": 9,
    "S": 2,
    "T": 3,
    "U": 4,
    "V": 5,
    "W": 6,
    "X": 7,
    "Y": 8,
    "Z": 9,
    "0": 0,
    "1": 1,
    "2": 2,
    "3": 3,
    "4": 4,
    "5": 5,
    "6": 6,
    "7": 7,
    "8": 8,
    "9": 9,
}

_WEIGHTS: tuple[int, ...] = (8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2)


@dataclass(frozen=True)
class VINInfo:
    """Validated VIN structure (no speculative make/model inference)."""

    raw: str
    normalized: str
    is_valid_format: bool
    check_digit_valid: bool | None
    wmi: str = ""
    vds: str = ""
    vis: str = ""
    validation_note: str = ""


def compute_vin_check_digit(vin: str) -> str | None:
    """Compute the 9th-position ISO 3779 / North American check digit ('0'-'9' or 'X')."""
    norm = vin.strip().upper()
    if not _VIN_RE.match(norm):
        return None
    total = 0
    for ch, weight in zip(norm, _WEIGHTS, strict=True):
        total += _TRANSLITERATION[ch] * weight
    remainder = total % 11
    return "X" if remainder == 10 else str(remainder)


def validate_vin(raw_vin: str) -> VINInfo:
    """Validate VIN format and check digit without guessing vehicle identity."""
    cleaned = "".join(ch for ch in raw_vin.strip().upper() if ch.isprintable() and ch != "\x00")
    if not _VIN_RE.match(cleaned):
        return VINInfo(
            raw=raw_vin,
            normalized=cleaned,
            is_valid_format=False,
            check_digit_valid=None,
            validation_note=(
                "Invalid VIN format: expected 17 alphanumeric characters (excluding I, O, Q)."
            ),
        )

    expected = compute_vin_check_digit(cleaned)
    actual = cleaned[8]
    cd_valid = expected == actual
    note = (
        "Valid 17-character VIN and check digit matches ISO 3779."
        if cd_valid
        else (
            f"Valid 17-character format; check digit mismatch (expected '{expected}', "
            f"got '{actual}'). Non-North American VINs may not enforce position-9 check digits."
        )
    )
    return VINInfo(
        raw=raw_vin,
        normalized=cleaned,
        is_valid_format=True,
        check_digit_valid=cd_valid,
        wmi=cleaned[:3],
        vds=cleaned[3:9],
        vis=cleaned[9:17],
        validation_note=note,
    )

