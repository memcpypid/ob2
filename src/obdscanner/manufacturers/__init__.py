"""Extensible manufacturer-specific diagnostic plugin architecture (Phase 6)."""

from obdscanner.manufacturers.base import (
    ExtendedPIDSpec,
    ManufacturerPlugin,
    PluginMetadata,
)
from obdscanner.manufacturers.registry import ManufacturerRegistry

__all__ = [
    "ExtendedPIDSpec",
    "ManufacturerPlugin",
    "ManufacturerRegistry",
    "PluginMetadata",
]

