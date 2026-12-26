"""Live data session tracking, adaptive polling scheduler, and CSV export."""

from __future__ import annotations

import csv
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from obdscanner.obd2.pid_decoder import DecodedPIDValue


@dataclass(frozen=True)
class LiveDataSample:
    """Single timestamped live data sample recorded for plotting and CSV export."""

    timestamp: datetime
    elapsed_s: float
    pid: int
    name: str
    value: float
    unit: str
    ecu_address: str
    raw_hex: str
    extra_text: str = ""

    @property
    def timestamp_iso(self) -> str:
        return self.timestamp.astimezone(timezone.utc).isoformat(timespec="milliseconds")


@dataclass
class PIDStats:
    """Aggregated min/max/current/error statistics for a monitored PID."""

    pid: int
    name: str
    unit: str
    precision: int = 1
    current: float | None = None
    min_value: float | None = None
    max_value: float | None = None
    sample_count: int = 0
    error_count: int = 0
    consecutive_errors: int = 0
    last_timestamp: datetime | None = None
    last_ecu: str = "—"
    extra_text: str = ""
    last_error: str = ""

    def format_num(self, value: float | None) -> str:
        if value is None:
            return "—"
        if self.precision == 0:
            return f"{value:.0f}"
        return f"{value:.{self.precision}f}"


class AdaptivePollScheduler:
    """Round-robin scheduler limiting request rate based on adapter latency."""

    def __init__(
        self,
        pids: list[int],
        target_cycle_ms: int = 500,
        min_request_gap_ms: int = 60,
        max_consecutive_errors: int = 5,
    ) -> None:
        self._pids = list(dict.fromkeys(pids))
        self._target_cycle_ms = max(100, target_cycle_ms)
        self._min_request_gap_ms = max(20, min_request_gap_ms)
        self._max_consecutive_errors = max(1, max_consecutive_errors)
        self._index = 0
        self._consecutive_errors: dict[int, int] = {}
        self._skip_cycles: dict[int, int] = {}
        self._ema_latency_ms: float | None = None

    @property
    def pids(self) -> list[int]:
        return list(self._pids)

    def set_pids(self, pids: list[int]) -> None:
        self._pids = list(dict.fromkeys(pids))
        self._index = 0
        self._consecutive_errors.clear()
        self._skip_cycles.clear()

    def next_pid(self) -> int | None:
        """Select the next PID to poll, applying lightweight backoff for failing PIDs."""
        if not self._pids:
            return None
        checked = 0
        while checked < len(self._pids):
            pid = self._pids[self._index % len(self._pids)]
            self._index = (self._index + 1) % len(self._pids)
            checked += 1
            remaining_skip = self._skip_cycles.get(pid, 0)
            if remaining_skip > 0:
                self._skip_cycles[pid] = remaining_skip - 1
                continue
            return pid
        # If every PID is currently in backoff, still probe the next PID in order
        pid = self._pids[self._index % len(self._pids)]
        self._index = (self._index + 1) % len(self._pids)
        self._skip_cycles[pid] = 0
        return pid

    def record_outcome(self, pid: int, success: bool, elapsed_ms: float) -> None:
        """Update latency estimate and per-PID error backoff counter."""
        if self._ema_latency_ms is None:
            self._ema_latency_ms = elapsed_ms
        else:
            self._ema_latency_ms = (0.3 * elapsed_ms) + (0.7 * self._ema_latency_ms)

        if success:
            self._consecutive_errors[pid] = 0
            self._skip_cycles[pid] = 0
        else:
            count = self._consecutive_errors.get(pid, 0) + 1
            self._consecutive_errors[pid] = count
            if count >= self._max_consecutive_errors:
                # Skip a few poll turns so a dead PID does not choke live ones
                self._skip_cycles[pid] = 3

    def next_delay_ms(self, last_elapsed_ms: float = 0.0) -> int:
        """Compute safe delay (ms) before issuing the next PID request."""
        count = max(1, len(self._pids))
        target_slot_ms = self._target_cycle_ms / count
        delay = target_slot_ms - last_elapsed_ms
        if self._ema_latency_ms is not None and self._ema_latency_ms > target_slot_ms:
            # Adapter is slower than target; keep a gentle breathing gap
            delay = max(delay, float(self._min_request_gap_ms))
        return int(max(float(self._min_request_gap_ms), delay))


class LiveDataService:
    """Thread-safe live data buffer, statistics aggregator, and CSV exporter."""

    def __init__(self, max_samples: int = 10_000, max_chart_points: int = 300) -> None:
        self._lock = threading.RLock()
        self._samples: deque[LiveDataSample] = deque(maxlen=max_samples)
        self._series: dict[int, tuple[deque[float], deque[float]]] = {}
        self._max_chart_points = max_chart_points
        self._stats: dict[int, PIDStats] = {}
        self._start_monotonic = time.monotonic()

    def reset(self) -> None:
        """Clear all recorded samples, plot series, and statistics."""
        with self._lock:
            self._samples.clear()
            self._series.clear()
            self._stats.clear()
            self._start_monotonic = time.monotonic()

    def record(self, reading: DecodedPIDValue) -> LiveDataSample | None:
        """Ingest one decoded PID reading (or error) and update stats/series."""
        with self._lock:
            stats = self._stats.get(reading.pid)
            if stats is None:
                stats = PIDStats(
                    pid=reading.pid,
                    name=reading.name,
                    unit=reading.unit,
                    precision=reading.precision,
                )
                self._stats[reading.pid] = stats

            stats.last_timestamp = reading.timestamp
            stats.last_ecu = reading.ecu_address

            if reading.is_error or reading.value is None:
                stats.error_count += 1
                stats.consecutive_errors += 1
                stats.last_error = reading.error_message
                return None

            elapsed_s = max(0.0, time.monotonic() - self._start_monotonic)
            stats.current = reading.value
            stats.min_value = (
                reading.value if stats.min_value is None else min(stats.min_value, reading.value)
            )
            stats.max_value = (
                reading.value if stats.max_value is None else max(stats.max_value, reading.value)
            )
            stats.sample_count += 1
            stats.consecutive_errors = 0
            stats.extra_text = reading.extra_text
            stats.last_error = ""

            sample = LiveDataSample(
                timestamp=reading.timestamp,
                elapsed_s=elapsed_s,
                pid=reading.pid,
                name=reading.name,
                value=reading.value,
                unit=reading.unit,
                ecu_address=reading.ecu_address,
                raw_hex=reading.raw_bytes.hex(" ").upper(),
                extra_text=reading.extra_text,
            )
            self._samples.append(sample)

            xs, ys = self._series.get(reading.pid, (None, None))
            if xs is None or ys is None:
                xs = deque(maxlen=self._max_chart_points)
                ys = deque(maxlen=self._max_chart_points)
                self._series[reading.pid] = (xs, ys)
            xs.append(elapsed_s)
            ys.append(reading.value)
            return sample

    def stats_snapshot(self) -> list[PIDStats]:
        """Return ordered snapshot copies of per-PID statistics."""
        with self._lock:
            return [PIDStats(**vars(self._stats[k])) for k in sorted(self._stats.keys())]

    def series_snapshot(self, pid: int) -> tuple[list[float], list[float]]:
        """Return ``(elapsed_times, values)`` copy for plotting ``pid``."""
        with self._lock:
            pair = self._series.get(pid)
            if pair is None:
                return [], []
            return list(pair[0]), list(pair[1])

    def sample_count(self) -> int:
        with self._lock:
            return len(self._samples)

    def export_csv(self, path: Path) -> int:
        """Export recorded live data samples to CSV; returns rows written."""
        with self._lock:
            items = list(self._samples)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                [
                    "timestamp_utc",
                    "elapsed_s",
                    "pid_hex",
                    "name",
                    "value",
                    "unit",
                    "ecu_address",
                    "raw_hex",
                    "extra",
                ]
            )
            for s in items:
                writer.writerow(
                    [
                        s.timestamp_iso,
                        f"{s.elapsed_s:.3f}",
                        f"0x{s.pid:02X}",
                        s.name,
                        f"{s.value:.4f}",
                        s.unit,
                        s.ecu_address,
                        s.raw_hex,
                        s.extra_text,
                    ]
                )
        return len(items)

