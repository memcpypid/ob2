"""Application configuration management using JSON."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from obdscanner.utils.exceptions import ConfigurationError
from obdscanner.utils.validators import validate_baudrate, validate_timeout

DEFAULT_CONFIG_PATH = Path("data") / "settings.json"


@dataclass
class SerialSettings:
    """Serial transport configuration."""

    last_port: str = ""
    baudrate: int = 38400
    read_timeout: float = 2.0
    write_timeout: float = 2.0
    reset_timeout: float = 3.5
    reconnect_attempts: int = 2
    reconnect_delay: float = 0.5
    auto_detect_baudrates: list[int] = field(default_factory=lambda: [38400, 115200, 9600, 57600])


@dataclass
class Elm327Settings:
    """ELM327 initialization behavior configuration."""

    enable_reset_atz: bool = True
    disable_echo_ate0: bool = True
    disable_linefeeds_atl0: bool = True
    disable_spaces_ats0: bool = True
    show_headers_ath1: bool = True  # Recommended for accurate multi-ECU CAN separation
    adaptive_timing_mode: int = 1  # 0=off, 1=auto1, 2=auto2
    query_protocol: bool = True
    query_voltage: bool = True
    probe_capabilities: bool = True
    post_open_delay: float = 0.3
    post_reset_delay: float = 1.2


@dataclass
class UiSettings:
    """GUI appearance and logging settings."""

    theme: str = "dark"  # "dark" or "light"
    max_log_entries: int = 5000
    save_raw_log_to_file: bool = False
    raw_log_directory: str = "data/logs"


@dataclass
class AppConfig:
    """Top-level persistent application configuration."""

    serial: SerialSettings = field(default_factory=SerialSettings)
    elm327: Elm327Settings = field(default_factory=Elm327Settings)
    ui: UiSettings = field(default_factory=UiSettings)

    def validate(self) -> None:
        """Validate configuration field values."""
        validate_baudrate(self.serial.baudrate)
        validate_timeout(self.serial.read_timeout, "read_timeout")
        validate_timeout(self.serial.write_timeout, "write_timeout")
        validate_timeout(self.serial.reset_timeout, "reset_timeout")
        if self.serial.reconnect_attempts < 0 or self.serial.reconnect_attempts > 10:
            raise ConfigurationError("reconnect_attempts must be between 0 and 10.")
        if self.serial.reconnect_delay < 0 or self.serial.reconnect_delay > 30:
            raise ConfigurationError("reconnect_delay must be between 0 and 30 seconds.")
        if self.elm327.adaptive_timing_mode not in (0, 1, 2):
            raise ConfigurationError("adaptive_timing_mode must be 0, 1, or 2.")
        if self.ui.theme not in ("dark", "light"):
            raise ConfigurationError("theme must be 'dark' or 'light'.")
        if self.ui.max_log_entries < 100 or self.ui.max_log_entries > 100_000:
            raise ConfigurationError("max_log_entries must be between 100 and 100000.")

    def to_dict(self) -> dict[str, Any]:
        """Serialize configuration to a plain dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppConfig:
        """Build AppConfig from a dictionary, ignoring unknown keys safely."""
        if not isinstance(data, dict):
            raise ConfigurationError("Configuration root must be a JSON object.")

        def _filter_dataclass(section: type[Any], raw: Any) -> dict[str, Any]:
            if not isinstance(raw, dict):
                return {}
            allowed = set(section.__dataclass_fields__.keys())
            return {k: v for k, v in raw.items() if k in allowed}

        cfg = cls(
            serial=SerialSettings(**_filter_dataclass(SerialSettings, data.get("serial"))),
            elm327=Elm327Settings(**_filter_dataclass(Elm327Settings, data.get("elm327"))),
            ui=UiSettings(**_filter_dataclass(UiSettings, data.get("ui"))),
        )
        cfg.validate()
        return cfg


def load_config(path: Path = DEFAULT_CONFIG_PATH) -> AppConfig:
    """Load configuration from JSON file, returning defaults if missing."""
    if not path.exists():
        return AppConfig()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return AppConfig.from_dict(raw)
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        raise ConfigurationError(f"Failed to load configuration from {path}: {exc}") from exc


def save_config(config: AppConfig, path: Path = DEFAULT_CONFIG_PATH) -> None:
    """Validate and save configuration atomically to JSON file."""
    config.validate()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".tmp")
        tmp_path.write_text(
            json.dumps(config.to_dict(), indent=2, sort_keys=False) + "\n",
            encoding="utf-8",
        )
        tmp_path.replace(path)
    except OSError as exc:
        raise ConfigurationError(f"Failed to save configuration to {path}: {exc}") from exc

