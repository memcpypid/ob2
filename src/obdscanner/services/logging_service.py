"""Structured raw TX/RX communication log storage and export service."""

from __future__ import annotations

import csv
import json
import threading
from collections import deque
from pathlib import Path

from obdscanner.adapter.base import RawExchange


class CommunicationLogService:
    """Thread-safe bounded history of ELM327 TX/RX exchanges."""

    def __init__(self, max_entries: int = 5000) -> None:
        self._lock = threading.RLock()
        self._entries: deque[RawExchange] = deque(maxlen=max_entries)

    def set_max_entries(self, max_entries: int) -> None:
        """Resize bounded log buffer while preserving newest entries."""
        if max_entries < 10:
            raise ValueError("max_entries must be >= 10")
        with self._lock:
            self._entries = deque(self._entries, maxlen=max_entries)

    def record(self, exchange: RawExchange) -> None:
        """Append a TX/RX exchange."""
        with self._lock:
            self._entries.append(exchange)

    def entries(self) -> list[RawExchange]:
        """Return a snapshot copy of all recorded exchanges."""
        with self._lock:
            return list(self._entries)

    def clear(self) -> None:
        """Remove all recorded exchanges."""
        with self._lock:
            self._entries.clear()

    def count(self) -> int:
        """Return the number of recorded exchanges."""
        with self._lock:
            return len(self._entries)

    def format_as_text(self, entries: list[RawExchange] | None = None) -> str:
        """Format communication entries as readable plain text."""
        items = self.entries() if entries is None else entries
        lines: list[str] = []
        for ex in items:
            raw_rx_repr = ex.raw_rx.decode("ascii", errors="replace").replace("\r", "\\r").replace(
                "\n", "\\n"
            )
            lines.append(
                f"[{ex.timestamp_iso}] TX: {ex.command} | "
                f"RX: {raw_rx_repr} | "
                f"STATUS: {ex.status.value} | "
                f"{ex.elapsed_ms:.1f} ms"
            )
        return "\n".join(lines)

    def export_txt(self, path: Path, entries: list[RawExchange] | None = None) -> None:
        """Export log entries to a plain text file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.format_as_text(entries) + "\n", encoding="utf-8")

    def export_csv(self, path: Path, entries: list[RawExchange] | None = None) -> None:
        """Export log entries to CSV."""
        items = self.entries() if entries is None else entries
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                [
                    "timestamp_utc",
                    "command",
                    "raw_tx_hex",
                    "raw_rx_text",
                    "cleaned_text",
                    "status",
                    "prompt_received",
                    "elapsed_ms",
                    "error_message",
                ]
            )
            for ex in items:
                writer.writerow(
                    [
                        ex.timestamp_iso,
                        ex.command,
                        ex.raw_tx.hex(" "),
                        ex.raw_rx.decode("ascii", errors="replace"),
                        ex.cleaned_text,
                        ex.status.value,
                        ex.prompt_received,
                        f"{ex.elapsed_ms:.2f}",
                        ex.error_message,
                    ]
                )

    def export_jsonl(self, path: Path, entries: list[RawExchange] | None = None) -> None:
        """Export log entries to JSON Lines format."""
        items = self.entries() if entries is None else entries
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as handle:
            for ex in items:
                record = {
                    "timestamp_utc": ex.timestamp_iso,
                    "command": ex.command,
                    "raw_tx_hex": ex.raw_tx.hex(" "),
                    "raw_rx_text": ex.raw_rx.decode("ascii", errors="replace"),
                    "cleaned_text": ex.cleaned_text,
                    "status": ex.status.value,
                    "prompt_received": ex.prompt_received,
                    "searching_seen": ex.searching_seen,
                    "elapsed_ms": round(ex.elapsed_ms, 2),
                    "error_message": ex.error_message,
                }
                handle.write(json.dumps(record) + "\n")

