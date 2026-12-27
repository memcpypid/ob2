# Bundled Data Licenses & Attribution

## 1. `dtc_codes.db` (18,655 DTC definitions across 33 manufacturers)

- **Source:** https://github.com/Wal33D/dtc-database (`data/dtc_codes.db`)
- **License:** MIT License (see `LICENSE_wal33d_dtc_database.txt`)
- **Copyright:** Copyright (c) 2024 Wal33D (Waleed Judah)
- **Usage note:** Always verify fault descriptions and repair procedures against the official OEM service manual for your specific vehicle model, year, and engine.

## 2. `generic_dtcs.json` (202 enriched SAE J2012 generic definitions)

- Contains supplementary `possible_meaning` and `diagnostic_notes` fields for common generic OBD-II codes.
- Used as an enrichment layer on top of `dtc_codes.db` and never overwrites user-imported custom CSV definitions.

