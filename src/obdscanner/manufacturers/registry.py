"""Registry managing opt-in manufacturer-specific diagnostic plugins."""

from __future__ import annotations

from obdscanner.manufacturers.base import ManufacturerPlugin
from obdscanner.utils.exceptions import ValidationError


class ManufacturerRegistry:
    """In-memory registry for explicitly registered ManufacturerPlugin instances.

    Starts intentionally empty: no unverified OEM-specific protocols or PIDs
    are pre-loaded or claimed as compatible by default.
    """

    def __init__(self) -> None:
        self._plugins: dict[str, ManufacturerPlugin] = {}

    def register(self, plugin: ManufacturerPlugin) -> None:
        """Register a plugin after basic metadata and read-only safety checks."""
        meta = plugin.metadata
        if not meta.plugin_id.strip():
            raise ValidationError("Plugin metadata.plugin_id cannot be empty.")
        if not meta.read_only:
            raise ValidationError(
                f"Plugin '{meta.plugin_id}' refused: only read-only plugins are permitted "
                "under the current safety policy."
            )
        if meta.plugin_id in self._plugins:
            raise ValidationError(f"Plugin '{meta.plugin_id}' is already registered.")
        self._plugins[meta.plugin_id] = plugin

    def unregister(self, plugin_id: str) -> bool:
        """Remove a plugin by ID; returns True if it existed."""
        return self._plugins.pop(plugin_id, None) is not None

    def get(self, plugin_id: str) -> ManufacturerPlugin | None:
        """Retrieve a registered plugin by ID."""
        return self._plugins.get(plugin_id)

    def list_plugins(self) -> list[ManufacturerPlugin]:
        """Return registered plugins ordered by plugin_id."""
        return [self._plugins[k] for k in sorted(self._plugins.keys())]

    def find_by_wmi(self, wmi: str) -> list[ManufacturerPlugin]:
        """Return plugins declaring support for a 3-character WMI prefix."""
        return [p for p in self.list_plugins() if p.matches_wmi(wmi)]

    def count(self) -> int:
        return len(self._plugins)

