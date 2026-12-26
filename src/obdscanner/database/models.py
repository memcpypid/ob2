"""Typed record models for SQLite persistence."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DiagnosticSessionRow:
    """Stored diagnostic session summary."""

    id: int
    protocol_name: str
    protocol_code: str
    started_utc: str
    ended_utc: str | None = None
    notes: str = ""


@dataclass(frozen=True)
class StoredDTCHistoryRow:
    """Historical DTC entry linked to a diagnostic session."""

    id: int
    session_id: int | None
    code: str
    status_type: str
    category: str
    description: str
    ecu_address: str
    source: str
    recorded_utc: str

