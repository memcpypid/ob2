"""Community-documented read-only UDS CAN module address profiles (Phase 6 plugins)."""

from __future__ import annotations

from obdscanner.manufacturers.base import ManufacturerPlugin, PluginCatalog, PluginMetadata
from obdscanner.manufacturers.registry import ManufacturerRegistry
from obdscanner.protocols.ecu_targeting import ECUTarget

# Common Ford/Mazda HS-CAN community-documented module arbitration IDs.
# Always verify against your specific model/year/adapter — marked unverified until tested!
FORD_MAZDA_UDS_MODULES: tuple[ECUTarget, ...] = (
    ECUTarget("7E0", "ECM — Engine Control (7E0 → 7E8)", "7E0", "7E8", "Powertrain"),
    ECUTarget("7E1", "TCM — Transmission Control (7E1 → 7E9)", "7E1", "7E9", "Powertrain"),
    ECUTarget("760", "ABS / DSC — Brakes & Stability (760 → 768)", "760", "768", "Chassis"),
    ECUTarget("737", "RCM / SRS — Airbag Restraints (737 → 73F)", "737", "73F", "Safety"),
    ECUTarget("720", "IC / IPC — Instrument Cluster (720 → 728)", "720", "728", "Body"),
    ECUTarget("730", "EPS / PSCM — Power Steering (730 → 738)", "730", "738", "Chassis"),
    ECUTarget("726", "BCM / GEM — Body Control Module (726 → 72E)", "726", "72E", "Body"),
)

# Common Toyota/Lexus community-documented CAN IDs (verify per model/year)
TOYOTA_LEXUS_UDS_MODULES: tuple[ECUTarget, ...] = (
    ECUTarget("7E0", "ECM — Engine Control (7E0 → 7E8)", "7E0", "7E8", "Powertrain"),
    ECUTarget("7E1", "TCM — Transmission Control (7E1 → 7E9)", "7E1", "7E9", "Powertrain"),
    ECUTarget("7B0", "ABS / VSC — Brakes (7B0 → 7B8)", "7B0", "7B8", "Chassis"),
    ECUTarget("780", "SRS — Airbag Center (780 → 788)", "780", "788", "Safety"),
    ECUTarget("7C0", "IC — Combination Meter (7C0 → 7C8)", "7C0", "7C8", "Body"),
    ECUTarget("7A1", "EPS — Electric Power Steering (7A1 → 7A9)", "7A1", "7A9", "Chassis"),
    ECUTarget("750", "BCM / Main Body (750 → 758)", "750", "758", "Body"),
)


class FordMazdaProfilePlugin(ManufacturerPlugin):
    """Read-only Ford/Mazda community CAN module map (unverified until tested per car)."""

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="ford-mazda-uds-readonly",
            manufacturer="Mazda / Ford",
            version="0.1.0",
            description="Community-documented HS-CAN module addresses for read-only UDS probes.",
            wmi_prefixes=("JM1", "JM3", "JM6", "JM7", "1FA", "1FM", "1FT", "3FA"),
            supported_protocols=("ISO 15765-4 CAN (11-bit ID, 500 kbaud)",),
            read_only=True,
            verified_on_hardware=False,
            documentation_ref="Community FORScan HS-CAN address table",
        )

    def catalog(self) -> PluginCatalog:
        return PluginCatalog(
            notes=[
                "Some Ford/Mazda models place BCM/RCM/IPC on MS-CAN (125 kbaud), which requires "
                "an HS/MS-CAN switchable adapter (e.g. ELM327 v1.5 modified or OBDLink EX)."
            ]
        )


class ToyotaLexusProfilePlugin(ManufacturerPlugin):
    """Read-only Toyota/Lexus community CAN module map (unverified until tested per car)."""

    @property
    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id="toyota-lexus-uds-readonly",
            manufacturer="Toyota / Lexus",
            version="0.1.0",
            description="Community-documented CAN module addresses for read-only UDS probes.",
            wmi_prefixes=("JT2", "JT3", "JTD", "JTM", "4T1", "5TD", "MHF"),
            supported_protocols=("ISO 15765-4 CAN (11-bit ID, 500 kbaud)",),
            read_only=True,
            verified_on_hardware=False,
            documentation_ref="Community Toyota/Lexus CAN address table",
        )

    def catalog(self) -> PluginCatalog:
        return PluginCatalog(
            notes=[
                "Verify module IDs and UDS service availability for your specific model/year."
            ]
        )


def build_default_profile_registry() -> ManufacturerRegistry:
    """Create a registry pre-loaded with opt-in read-only UDS module address profiles."""
    registry = ManufacturerRegistry()
    registry.register(FordMazdaProfilePlugin())
    registry.register(ToyotaLexusProfilePlugin())
    return registry


def get_profile_modules(profile_name: str) -> tuple[ECUTarget, ...]:
    """Return community-documented module targets for a selected profile key."""
    key = profile_name.strip().lower()
    if "mazda" in key or "ford" in key:
        return FORD_MAZDA_UDS_MODULES
    if "toyota" in key or "lexus" in key:
        return TOYOTA_LEXUS_UDS_MODULES
    return FORD_MAZDA_UDS_MODULES[:2]

