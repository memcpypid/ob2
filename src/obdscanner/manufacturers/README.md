# Manufacturer-Specific Extensions (Phase 6)

This directory defines the opt-in plugin interface for documented, tested, **read-only** manufacturer-specific diagnostic extensions (e.g., enhanced UDS / Mode `22` PIDs or brand-specific DTC dictionaries).

## Policy

1. **No Unverified Built-ins:** `ManufacturerRegistry` starts **empty**. Do not ship guessed, scraped, or unverified OEM PID formulas or protocols.
2. **Read-Only Enforcement:** `ManufacturerRegistry.register()` rejects plugins where `metadata.read_only` is `False`. ECU coding, flashing, service resets, and component actuation are out of scope.
3. **Honest Verification Flag:** Set `verified_on_hardware=True` only after physical verification against the specific vehicle model, year, engine, ECU, and ELM327 adapter.

## Minimal Plugin Example

```python
from obdscanner.manufacturers import (
    ManufacturerPlugin,
    ManufacturerRegistry,
    PluginCatalog,
    PluginMetadata,
)


class ExampleBrandPlugin(ManufacturerPlugin):
    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="example-brand",
            manufacturer="Example Motors",
            version="0.1.0",
            description="Documented read-only PID extension",
            wmi_prefixes=("1EX",),
            supported_protocols=("ISO 15765-4 CAN (11-bit ID, 500 kbaud)",),
            read_only=True,
            verified_on_hardware=False,
            documentation_ref="Internal spec ref",
        )

    def catalog(self) -> PluginCatalog:
        return PluginCatalog(extended_pids=[], notes=["Awaiting hardware verification"])


registry = ManufacturerRegistry()
registry.register(ExampleBrandPlugin())
```

