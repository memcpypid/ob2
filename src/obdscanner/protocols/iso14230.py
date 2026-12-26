"""ISO 14230-4 (KWP2000 5-baud and fast init) protocol parser."""

from __future__ import annotations

from obdscanner.protocols.base import (
    OBDFrame,
    OBDProtocol,
    ParsedProtocolPayload,
    ProtocolFamily,
    parse_hex_bytes,
    strip_searching_lines,
)


def _kwp_checksum(data: bytes) -> int:
    return sum(data) & 0xFF


class ISO14230Protocol(OBDProtocol):
    """Parser for ISO 14230-4 KWP2000 (ATDPN codes 4 and 5)."""

    def __init__(
        self,
        code: str = "5",
        name: str = "ISO 14230-4 KWP (fast init, 10.4 kbaud)",
    ) -> None:
        super().__init__(code=code, name=name, family=ProtocolFamily.ISO_14230_KWP)

    def parse_lines(self, lines: tuple[str, ...] | list[str]) -> ParsedProtocolPayload:
        cleaned = strip_searching_lines(lines)
        result = ParsedProtocolPayload()

        for idx, line in enumerate(cleaned, start=1):
            raw = parse_hex_bytes(line)
            if raw is None:
                result.warnings.append(f"Unparseable KWP2000 line: '{line}'")
                continue

            # With ATH1, KWP2000 header format byte is 0x80..0xBF (physical/no addr?) or 0xC0..0xFF
            fmt = raw[0] if raw else 0
            if len(raw) >= 5 and ((fmt & 0xC0) in (0x80, 0xC0)) and raw[1] == 0xF1:
                length_in_fmt = fmt & 0x3F
                header_len = 3 if length_in_fmt > 0 else 4
                if len(raw) <= header_len + 1:
                    result.warnings.append(f"Truncated KWP2000 frame: '{line}'")
                    continue
                ecu_addr = f"{raw[2]:02X}"
                header_raw = raw[:header_len].hex(" ").upper()
                expected_cs = _kwp_checksum(raw[:-1])
                if raw[-1] != expected_cs:
                    result.warnings.append(
                        f"ECU {ecu_addr}: KWP2000 checksum mismatch "
                        f"(expected 0x{expected_cs:02X}, got 0x{raw[-1]:02X})."
                    )
                payload = raw[header_len:-1]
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

