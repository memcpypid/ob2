"""Unit tests for CommunicationLogService formatting and export."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from obdscanner.adapter.base import RawExchange, ResponseStatus
from obdscanner.services.logging_service import CommunicationLogService


def _sample_exchange(cmd: str = "ATI", text: str = "ELM327 v1.5") -> RawExchange:
    return RawExchange(
        timestamp=datetime(2026, 12, 26, 16, 0, 0, tzinfo=timezone.utc),
        command=cmd,
        raw_tx=(cmd + "\r").encode("ascii"),
        raw_rx=(text + "\r\r>").encode("ascii"),
        cleaned_text=text,
        cleaned_lines=(text,),
        elapsed_ms=42.5,
        status=ResponseStatus.DATA,
        prompt_received=True,
    )


def test_log_service_bounded_and_exports(tmp_path: Path) -> None:
    svc = CommunicationLogService(max_entries=10)
    for i in range(15):
        svc.record(_sample_exchange(cmd=f"AT{i}", text=f"RESP{i}"))
    assert svc.count() == 10
    assert svc.entries()[0].command == "AT5"

    txt_path = tmp_path / "log.txt"
    csv_path = tmp_path / "log.csv"
    jsonl_path = tmp_path / "log.jsonl"

    svc.export_txt(txt_path)
    svc.export_csv(csv_path)
    svc.export_jsonl(jsonl_path)

    assert "RESP14" in txt_path.read_text(encoding="utf-8")
    assert "raw_tx_hex" in csv_path.read_text(encoding="utf-8")
    lines = jsonl_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 10
    assert json.loads(lines[-1])["command"] == "AT14"

    svc.clear()
    assert svc.count() == 0

