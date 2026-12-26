"""ISO 15765-4 CAN (11-bit and 29-bit) protocol parser using CAN + ISO-TP."""

from __future__ import annotations

from obdscanner.protocols.base import (
    OBDFrame,
    OBDProtocol,
    ParsedProtocolPayload,
    ProtocolFamily,
    parse_hex_bytes,
    strip_searching_lines,
)
from obdscanner.protocols.can import parse_can_line
from obdscanner.protocols.isotp import ISOTPReassembler, parse_elm_indexed_multiframe


class ISO15765Protocol(OBDProtocol):
    """Parser for ISO 15765-4 CAN protocols (ATDPN codes 6, 7, 8, 9)."""

    def __init__(
        self,
        code: str = "6",
        name: str = "ISO 15765-4 CAN (11-bit ID, 500 kbaud)",
    ) -> None:
        super().__init__(code=code, name=name, family=ProtocolFamily.ISO_15765_CAN)
        self._extended = self._code in ("7", "9") or "29" in name

    @property
    def is_29bit(self) -> bool:
        return self._extended

    def parse_lines(self, lines: tuple[str, ...] | list[str]) -> ParsedProtocolPayload:
        cleaned = strip_searching_lines(lines)
        result = ParsedProtocolPayload()
        if not cleaned:
            return result

        # 1. Try ELM327 ATH0 indexed multi-frame output first (e.g. '014', '0: ...', '1: ...')
        indexed = parse_elm_indexed_multiframe(cleaned)
        if indexed is not None:
            result.errors.extend(indexed.errors)
            result.warnings.extend(indexed.warnings)
            for ecu, payload in indexed.messages.items():
                result.payload_by_ecu[ecu] = payload
                result.frames.append(
                    OBDFrame(ecu_address=ecu, payload=payload, raw_line=f"{len(payload)} bytes")
                )
            if indexed.incomplete_ecus:
                result.warnings.append(
                    f"Incomplete ISO-TP response from ECU(s): {', '.join(indexed.incomplete_ecus)}"
                )
            return result

        # 2. Try parsing explicit CAN headers (ATH1) with full ISO-TP reassembly
        can_frames = [parse_can_line(line, is_29bit=self._extended) for line in cleaned]
        if any(f is not None for f in can_frames):
            reassembler = ISOTPReassembler()
            for line, frame in zip(cleaned, can_frames, strict=True):
                if frame is None:
                    result.warnings.append(f"Ignored non-CAN line: '{line}'")
                    continue
                result.frames.append(
                    OBDFrame(
                        ecu_address=frame.ecu_address,
                        payload=frame.data,
                        header_raw=frame.ecu_address,
                        raw_line=frame.raw_line,
                        is_extended_id=frame.is_extended,
                    )
                )
                reassembler.add_frame(frame.ecu_address, frame.data)

            iso_res = reassembler.finalize()
            result.payload_by_ecu.update(iso_res.messages)
            result.errors.extend(iso_res.errors)
            if iso_res.incomplete_ecus:
                result.warnings.append(
                    f"Incomplete ISO-TP transfer for ECU(s): {', '.join(iso_res.incomplete_ecus)}"
                )
            return result

        # 3. Fallback: headerless (ATH0) single-frame line(s), one ECU per line
        for idx, line in enumerate(cleaned, start=1):
            raw = parse_hex_bytes(line)
            if raw is None:
                result.warnings.append(f"Unparseable CAN response line: '{line}'")
                continue
            ecu = "ECU" if len(cleaned) == 1 else f"ECU_{idx}"
            result.frames.append(OBDFrame(ecu_address=ecu, payload=raw, raw_line=line))
            result.payload_by_ecu[ecu] = raw

        return result
