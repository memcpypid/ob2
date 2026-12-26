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

