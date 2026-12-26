"""ISO 9141-2 (5-baud init K-line) protocol parser."""

from __future__ import annotations

from obdscanner.protocols.base import (
    OBDFrame,
    OBDProtocol,
    ParsedProtocolPayload,
    ProtocolFamily,
    parse_hex_bytes,
    strip_searching_lines,
)


def _kline_checksum(data: bytes) -> int:
    return sum(data) & 0xFF


class ISO9141Protocol(OBDProtocol):
    """Parser for ISO 9141-2 (ATDPN code 3)."""

    def __init__(self, code: str = "3", name: str = "ISO 9141-2 (5 baud init, 10.4 kbaud)") -> None:
        super().__init__(code=code, name=name, family=ProtocolFamily.ISO_9141_2)

    def parse_lines(self, lines: tuple[str, ...] | list[str]) -> ParsedProtocolPayload:
        cleaned = strip_searching_lines(lines)
        result = ParsedProtocolPayload()

        for idx, line in enumerate(cleaned, start=1):
            raw = parse_hex_bytes(line)
            if raw is None:
                result.warnings.append(f"Unparseable ISO 9141-2 line: '{line}'")
                continue

            # With ATH1, ISO 9141-2 response frames start with 48 6B <SRC> ... <CS>
            if len(raw) >= 5 and raw[0] == 0x48 and raw[1] == 0x6B:
                ecu_addr = f"{raw[2]:02X}"
                header_raw = raw[:3].hex(" ").upper()
                expected_cs = _kline_checksum(raw[:-1])
                if raw[-1] != expected_cs:
                    result.warnings.append(
                        f"ECU {ecu_addr}: ISO 9141-2 checksum mismatch "
                        f"(expected 0x{expected_cs:02X}, got 0x{raw[-1]:02X})."
                    )
                payload = raw[3:-1]
                result.frames.append(
                    OBDFrame(
                        ecu_address=ecu_addr,
                        payload=payload,
                        header_raw=header_raw,
                        raw_line=line,
                    )
                )
                result.payload_by_ecu[ecu_addr] = payload
            else:
                ecu_addr = "ECU" if len(cleaned) == 1 else f"ECU_{idx}"
                result.frames.append(OBDFrame(ecu_address=ecu_addr, payload=raw, raw_line=line))
                result.payload_by_ecu[ecu_addr] = raw

        return result

