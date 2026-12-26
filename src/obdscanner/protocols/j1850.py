"""SAE J1850 PWM and VPW protocol parsers (headered ATH1 and headerless ATH0)."""

from __future__ import annotations

from obdscanner.protocols.base import (
    OBDFrame,
    OBDProtocol,
    ParsedProtocolPayload,
    ProtocolFamily,
    parse_hex_bytes,
    strip_searching_lines,
)


class J1850Protocol(OBDProtocol):
    """Parser for SAE J1850 PWM (code 1) and SAE J1850 VPW (code 2)."""

    def __init__(self, code: str = "2", name: str = "SAE J1850 VPW (10.4 kbaud)") -> None:
        family = ProtocolFamily.J1850_PWM if code == "1" else ProtocolFamily.J1850_VPW
        super().__init__(code=code, name=name, family=family)

    def parse_lines(self, lines: tuple[str, ...] | list[str]) -> ParsedProtocolPayload:
        cleaned = strip_searching_lines(lines)
        result = ParsedProtocolPayload()

        for idx, line in enumerate(cleaned, start=1):
            raw = parse_hex_bytes(line)
            if raw is None:
                result.warnings.append(f"Unparseable J1850 line: '{line}'")
                continue

            # Standard J1850 OBD response with ATH1: 48 6B <SRC> <DATA...> <CRC>
            if len(raw) >= 5 and raw[0] == 0x48 and raw[1] == 0x6B:
                ecu_addr = f"{raw[2]:02X}"
                header_raw = raw[:3].hex(" ").upper()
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

