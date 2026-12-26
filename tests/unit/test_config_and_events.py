"""Unit tests for configuration persistence and EventManager."""

from __future__ import annotations

from pathlib import Path

import pytest

from obdscanner.config import AppConfig, load_config, save_config
from obdscanner.core.event_manager import EventManager
from obdscanner.utils.exceptions import ConfigurationError


def test_config_roundtrip_and_missing_defaults(tmp_path: Path) -> None:
    missing = tmp_path / "missing.json"
    default_cfg = load_config(missing)
    assert default_cfg.serial.baudrate == 38400
    assert default_cfg.ui.theme == "dark"

    cfg_path = tmp_path / "settings.json"
    default_cfg.serial.last_port = "/dev/ttyUSB0"
    default_cfg.ui.theme = "light"
    save_config(default_cfg, cfg_path)

    loaded = load_config(cfg_path)
    assert loaded.serial.last_port == "/dev/ttyUSB0"
    assert loaded.ui.theme == "light"


def test_config_validation_rejects_invalid_theme() -> None:
    cfg = AppConfig()
    cfg.ui.theme = "neon"
    with pytest.raises(ConfigurationError):
        cfg.validate()


def test_event_manager_subscribe_publish_unsubscribe() -> None:
    bus = EventManager()
    seen: list[tuple[str, object]] = []

    def handler(event: str, payload: object) -> None:
        seen.append((event, payload))

    bus.subscribe("test.evt", handler)
    bus.subscribe("test.evt", handler)  # idempotent
    bus.publish("test.evt", 123)
    assert seen == [("test.evt", 123)]

    bus.unsubscribe("test.evt", handler)
    bus.publish("test.evt", 456)
    assert seen == [("test.evt", 123)]

