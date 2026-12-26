"""Abstract interfaces for opt-in, documented manufacturer diagnostic plugins."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class PluginMetadata:
    """Metadata describing a manufacturer-specific plugin."""

    plugin_id: str
    manufacturer: str
    version: str
    description: str
    wmi_prefixes: tuple[str, ...] = ()
    supported_protocols: tuple[str, ...] = ()
    read_only: bool = True
    verified_on_hardware: bool = False
    documentation_ref: str = ""


@dataclass(frozen=True)
class ExtendedPIDSpec:
    """Specification for a documented manufacturer-specific read-only PID."""

    service_hex: str
    pid_hex: str
    name: str
    unit: str = ""
    notes: str = ""


@dataclass
class PluginCatalog:
    """Optional extended definitions provided by a manufacturer plugin."""

    extended_pids: list[ExtendedPIDSpec] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


class ManufacturerPlugin(ABC):
    """Base class that manufacturer-specific extensions must implement.

    Safety policy:
    - Plugins MUST default to read-only diagnostics.
    - Plugins MUST NOT implement ECU flashing, coding, or component actuation.
    - Do not claim ``verified_on_hardware=True`` unless actually tested on the
      target vehicle model/year and adapter.
    """

    @property
    @abstractmethod
    def metadata(self) -> PluginMetadata:
        """Return static metadata describing this plugin."""

    @abstractmethod
    def catalog(self) -> PluginCatalog:
        """Return documented read-only extended definitions."""

    def matches_wmi(self, wmi: str) -> bool:
        """Return True if the 3-character World Manufacturer Identifier matches."""
        norm = wmi.strip().upper()
        if len(norm) < 3:
            return False
        return norm[:3] in {p.strip().upper() for p in self.metadata.wmi_prefixes}

