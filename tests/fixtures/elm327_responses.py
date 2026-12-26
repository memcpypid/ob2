"""Realistic ELM327 response fixtures for unit and mock integration tests."""

from __future__ import annotations

# Standard ELM327 v1.5 profile matching hardware observed on /dev/ttyUSB0 @ 38400
ELM327_V15_CAN11_PROFILE: dict[str, bytes] = {
    "ATZ": b"\r\rELM327 v1.5\r\r>",
    "ATE0": b"ATE0\rOK\r\r>",
    "ATL0": b"OK\r\r>",
    "ATS0": b"OK\r\r>",
    "ATH0": b"OK\r\r>",
    "ATH1": b"OK\r\r>",
    "ATAT0": b"OK\r\r>",
    "ATAT1": b"OK\r\r>",
    "ATAT2": b"OK\r\r>",
    "ATI": b"ELM327 v1.5\r\r>",
    "AT@1": b"OBDII to RS232 Interpreter\r\r>",
    "ATDP": b"ISO 15765-4 (CAN 11/500)\r\r>",
    "ATDPN": b"0\r\r>",
    "ATRV": b"0.0V\r\r>",
    "ATCS": b"?\r\r>",
    "ATIGN": b"ON\r\r>",
}

# Realistic CAN 29-bit adapter profile (e.g., genuine STN / ELM v1.4b connected to vehicle)
ELM327_CAN29_PROFILE: dict[str, bytes] = {
    "ATZ": b"\r\rELM327 v1.4b\r\r>",
    "ATE0": b"ATE0\rOK\r\r>",
    "ATL0": b"OK\r\r>",
    "ATS0": b"OK\r\r>",
    "ATH0": b"OK\r\r>",
    "ATH1": b"OK\r\r>",
    "ATAT1": b"OK\r\r>",
    "ATI": b"ELM327 v1.4b\r\r>",
    "AT@1": b"OBDII to RS232 Interpreter\r\r>",
    "ATDP": b"AUTO, ISO 15765-4 (CAN 29/500)\r\r>",
    "ATDPN": b"A7\r\r>",
    "ATRV": b"12.6V\r\r>",
    "ATCS": b"0000 0000\r\r>",
}

# Realistic ISO 9141-2 profile (older vehicle, engine running / charging)
ELM327_ISO9141_PROFILE: dict[str, bytes] = {
    "ATZ": b"\r\rELM327 v1.5\r\r>",
    "ATE0": b"OK\r\r>",
    "ATL0": b"OK\r\r>",
    "ATS0": b"OK\r\r>",
    "ATH0": b"OK\r\r>",
    "ATAT1": b"OK\r\r>",
    "ATI": b"ELM327 v1.5\r\r>",
    "AT@1": b"OBDII to RS232 Interpreter\r\r>",
    "ATDP": b"ISO 9141-2\r\r>",
    "ATDPN": b"3\r\r>",
    "ATRV": b"14.1V\r\r>",
    "ATCS": b"?\r\r>",
}

# Realistic KWP2000 (ISO 14230-4 fast init) profile
ELM327_KWP2000_PROFILE: dict[str, bytes] = {
    "ATI": b"ELM327 v1.5\r\r>",
    "ATDP": b"ISO 14230-4 (KWP FAST)\r\r>",
    "ATDPN": b"A5\r\r>",
    "ATRV": b"11.2V\r\r>",
}

# Standard ELM327 error / status raw responses
RAW_NO_DATA = b"NO DATA\r\r>"
RAW_BUS_INIT_ERROR = b"BUS INIT: ...ERROR\r\r>"
RAW_UNABLE_TO_CONNECT = b"UNABLE TO CONNECT\r\r>"
RAW_STOPPED = b"STOPPED\r\r>"
RAW_CAN_ERROR = b"CAN ERROR\r\r>"
RAW_SEARCHING_ONLY = b"SEARCHING...\r\r>"
RAW_SEARCHING_THEN_UNABLE = b"SEARCHING...\rUNABLE TO CONNECT\r\r>"
RAW_SEARCHING_THEN_DATA = b"SEARCHING...\rISO 15765-4 (CAN 11/500)\r\r>"
RAW_UNKNOWN_COMMAND = b"?\r\r>"
RAW_EMPTY_PROMPT = b"\r\r>"
RAW_TRUNCATED_NO_PROMPT = b"ELM327 v1.5\r"
RAW_BUFFER_FULL = b"BUFFER FULL\r\r>"

# --- Phase 2 OBD-II ECU response fixtures ---

# CAN 11-bit ATH1 single-ECU (7E8) supporting PIDs [01..20] including 0x20 continuation
CAN11_ATH1_0100 = b"7E8 06 41 00 BE 3F B8 11\r\r>"
# CAN 11-bit ATH1 ATS0 compact format supporting PIDs [21..40] with 0x40 continuation
CAN11_ATH1_COMPACT_0120 = b"7E80641208005B011\r\r>"
# CAN 11-bit ATH1 PIDs [41..60] without continuation
CAN11_ATH1_0140 = b"7E8 06 41 40 FE D0 04 00\r\r>"

# CAN 11-bit ATH1 multi-ECU (Engine 7E8 + Transmission 7E9)
CAN11_ATH1_MULTI_ECU_0100 = (
    b"7E8 06 41 00 BE 3F B8 11\r"
    b"7E9 06 41 00 98 18 00 00\r\r>"
)

# CAN 29-bit ATH1 (18DAF110)
CAN29_ATH1_0100 = b"18DAF110 06 41 00 BE 1F A8 13\r\r>"

# CAN 11-bit ATH1 ISO-TP multi-frame (Mode 09 PID 02 VIN = 17 ASCII chars: 1HGCM82633A004352)
# Total payload = 3 header bytes (49 02 01) + 17 VIN bytes = 20 bytes (0x014)
CAN11_ATH1_ISOTP_VIN = (
    b"7E8 10 14 49 02 01 31 48 47\r"
    b"7E8 21 43 4D 38 32 36 33 33\r"
    b"7E8 22 41 30 30 34 33 35 32\r\r>"
)

# ELM327 ATH0 indexed multi-frame VIN format
CAN11_ATH0_INDEXED_VIN = (
    b"014\r"
    b"0: 49 02 01 31 48 47\r"
    b"1: 43 4D 38 32 36 33 33\r"
    b"2: 41 30 30 34 33 35 32\r\r>"
)

# CAN 11-bit ATH1 Negative Response (7F 01 12 — Sub-function/PID not supported)
CAN11_ATH1_NRC_12 = b"7E8 03 7F 01 12 AA AA AA AA\r\r>"

# ISO 9141-2 ATH1 with checksum (48 6B 10 41 00 BE 1F B8 11 -> sum & 0xFF = 0xAA)
ISO9141_ATH1_0100 = b"48 6B 10 41 00 BE 1F B8 11 AA\r\r>"

# KWP2000 (ISO 14230-4) ATH1 length in format byte (0x86 = 6 data bytes) + checksum
# 86 F1 10 41 00 BE 1F B8 11 -> sum & 0xFF = 0x6E
KWP2000_ATH1_0100 = b"86 F1 10 41 00 BE 1F B8 11 6E\r\r>"

# J1850 VPW ATH1 (48 6B 10 41 00 BE 1F B8 11 <CRC>)
J1850_ATH1_0100 = b"48 6B 10 41 00 BE 1F B8 11 AA\r\r>"


