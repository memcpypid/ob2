"""ISO 15765-2 (ISO-TP) single-frame and multi-frame message reassembly."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

from obdscanner.protocols.base import parse_hex_bytes

_INDEXED_LINE_RE = re.compile(r"^([0-9A-F]):\s*(.+)$", re.IGNORECASE)
_LENGTH_LINE_RE = re.compile(r"^[0-9A-F]{3}$", re.IGNORECASE)


class ISOTPFrameType(str, Enum):
    """ISO-TP Protocol Control Information (PCI) frame types."""

    SINGLE = "single"
    FIRST = "first"
    CONSECUTIVE = "consecutive"
    FLOW_CONTROL = "flow_control"
    UNKNOWN = "unknown"


@dataclass
class _ReassemblyBuffer:
    expected_length: int
    next_seq: int
    data: bytearray = field(default_factory=bytearray)


@dataclass
class ISOTPReassemblyResult:
    """Output of ISO-TP reassembly across one or more ECUs."""

    messages: dict[str, bytes] = field(default_factory=dict)
    incomplete_ecus: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def get_frame_type(data: bytes) -> ISOTPFrameType:
    """Return the ISO-TP PCI frame type from the upper nibble of byte 0."""
    if not data:
        return ISOTPFrameType.UNKNOWN
    pci_type = (data[0] >> 4) & 0x0F
    if pci_type == 0x0:
        return ISOTPFrameType.SINGLE
    if pci_type == 0x1:
        return ISOTPFrameType.FIRST
    if pci_type == 0x2:
        return ISOTPFrameType.CONSECUTIVE
    if pci_type == 0x3:
        return ISOTPFrameType.FLOW_CONTROL
    return ISOTPFrameType.UNKNOWN


class ISOTPReassembler:
    """Reassembles ISO-TP payloads independently for multiple interleaved ECUs."""

    def __init__(self) -> None:
        self._buffers: dict[str, _ReassemblyBuffer] = {}
        self._completed: dict[str, bytes] = {}
        self._errors: list[str] = []

    def add_frame(self, ecu_address: str, data: bytes) -> bytes | None:
        """Process one CAN frame's payload bytes for ``ecu_address``.

        Returns the completed reassembled payload when a message finishes,
        otherwise ``None``.
        """
        if not data:
            self._errors.append(f"{ecu_address}: Empty ISO-TP frame.")
            return None

        frame_type = get_frame_type(data)
        if frame_type == ISOTPFrameType.SINGLE:
            length = data[0] & 0x0F
            if length == 0 or length > len(data) - 1:
                self._errors.append(
                    f"{ecu_address}: Invalid Single Frame length {length} "
                    f"(available {len(data) - 1} bytes)."
                )
                return None
            payload = bytes(data[1 : 1 + length])
            self._completed[ecu_address] = payload
            return payload

        if frame_type == ISOTPFrameType.FIRST:
            if len(data) < 2:
                self._errors.append(f"{ecu_address}: Truncated First Frame header.")
                return None
            total_len = ((data[0] & 0x0F) << 8) | data[1]
            if total_len < 8:
                self._errors.append(
                    f"{ecu_address}: Invalid First Frame total length {total_len}."
                )
                return None
            chunk = data[2:]
            buf = _ReassemblyBuffer(expected_length=total_len, next_seq=1)
            buf.data.extend(chunk)
            if len(buf.data) >= total_len:
                payload = bytes(buf.data[:total_len])
                self._completed[ecu_address] = payload
                self._buffers.pop(ecu_address, None)
                return payload
            self._buffers[ecu_address] = buf
            return None

        if frame_type == ISOTPFrameType.CONSECUTIVE:
            buf_opt = self._buffers.get(ecu_address)
            if buf_opt is None:
                self._errors.append(
                    f"{ecu_address}: Consecutive Frame received without preceding First Frame."
                )
                return None
            seq = data[0] & 0x0F
            if seq != buf_opt.next_seq:
                self._errors.append(
                    f"{ecu_address}: Sequence mismatch (expected {buf_opt.next_seq}, got {seq})."
                )
                self._buffers.pop(ecu_address, None)
                return None
            buf_opt.data.extend(data[1:])
            buf_opt.next_seq = (buf_opt.next_seq + 1) & 0x0F
            if len(buf_opt.data) >= buf_opt.expected_length:
                payload = bytes(buf_opt.data[: buf_opt.expected_length])
                self._completed[ecu_address] = payload
                self._buffers.pop(ecu_address, None)
                return payload
            return None

        if frame_type == ISOTPFrameType.FLOW_CONTROL:
            return None

        self._errors.append(f"{ecu_address}: Unknown ISO-TP PCI byte 0x{data[0]:02X}.")
        return None

    def finalize(self) -> ISOTPReassemblyResult:
        """Return completed messages, incomplete ECU IDs, and collected errors."""
        return ISOTPReassemblyResult(
            messages=dict(self._completed),
            incomplete_ecus=sorted(self._buffers.keys()),
            errors=list(self._errors),
        )


def _strip_optional_sf_length(data: bytes) -> bytes:
    """Strip a leading ISO-TP Single Frame length byte when it matches length."""
    if len(data) >= 3 and (data[0] & 0xF0) == 0x00:
        sf_len = data[0] & 0x0F
        if 1 <= sf_len <= 7 and sf_len == len(data) - 1:
            return data[1:]
    return data


def parse_elm_indexed_multiframe(
    lines: list[str],
    default_ecu_prefix: str = "ECU",
) -> ISOTPReassemblyResult | None:
    """Parse ELM327 headerless (``ATH0``) indexed multi-frame output.

    Example format::

        014
        0: 49 02 01 31 48 47
        1: 43 4D 38 32 36 33 33
        2: 41 30 30 34 33 35 32

    Also defends against mixed multi-ECU ``ATH0`` responses produced by some
    ELM327 v1.5 clones (e.g., ``430203272009`` followed by ``1: 04430125442009``
    or ``0: 470300120327`` followed by ``47012544``). Unprefixed lines are
    preserved as standalone ECU payloads instead of being dropped or fused into
    a multi-frame buffer.

    Returns ``None`` if no ``N:`` indexed lines are present.
    """
    if not any(_INDEXED_LINE_RE.match(line.strip()) for line in lines):
        return None

    messages: dict[str, bytes] = {}
    incomplete: list[str] = []
    errors: list[str] = []
    warnings: list[str] = []

    current_len: int | None = None
    current_data = bytearray()
    current_index = 0
    ecu_counter = 0

    def _next_key() -> str:
        nonlocal ecu_counter
        ecu_counter += 1
        return default_ecu_prefix if ecu_counter == 1 else f"{default_ecu_prefix}_{ecu_counter}"

    def _flush() -> None:
        nonlocal current_len, current_data, current_index
        if not current_data:
            return
        key = _next_key()
        if current_len is not None:
            if len(current_data) < current_len:
                incomplete.append(key)
                errors.append(
                    f"{key}: Incomplete multi-frame payload "
                    f"({len(current_data)}/{current_len} bytes)."
                )
            messages[key] = bytes(current_data[:current_len])
        else:
            messages[key] = _strip_optional_sf_length(bytes(current_data))
        current_len = None
        current_data = bytearray()
        current_index = 0

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if _LENGTH_LINE_RE.match(stripped):
            _flush()
            current_len = int(stripped, 16)
            continue
        match = _INDEXED_LINE_RE.match(stripped)
        if match:
            frame_idx = int(match.group(1), 16)
            chunk = parse_hex_bytes(match.group(2))
            if chunk is None:
                errors.append(f"Invalid hex bytes in multi-frame line '{stripped}'.")
                continue

            # Detect clone ATH0 quirk: a standalone single-frame ECU reply
            # mistakenly prefixed with '1:' (e.g., '1: 06410098188013' or '1: 04430125442009').
            if (
                current_len is None
                and frame_idx > 0
                and len(chunk) >= 3
                and (chunk[0] & 0xF0) == 0x00
                and 1 <= (chunk[0] & 0x0F) <= len(chunk) - 1
                and chunk[1] in (0x41, 0x42, 0x43, 0x47, 0x49, 0x4A)
            ):
                _flush()
                sf_len = chunk[0] & 0x0F
                messages[_next_key()] = chunk[1 : 1 + sf_len]
                warnings.append(
                    "Detected interleaved ATH0 multi-ECU CAN frames; enable ATH1 in Settings "
                    "for reliable per-ECU decoding."
                )
                continue

            if frame_idx == 0 and current_data:
                _flush()
            if frame_idx != current_index:
                errors.append(
                    f"Multi-frame index mismatch (expected {current_index}, got {frame_idx}). "
                    "Enable ATH1 in Settings if multiple ECUs are responding."
                )
            current_data.extend(chunk)
            current_index = (frame_idx + 1) & 0x0F
            continue

        # Unprefixed hex line mixed alongside indexed lines -> separate ECU frame
        standalone = parse_hex_bytes(stripped)
        if standalone is not None:
            _flush()
            messages[_next_key()] = _strip_optional_sf_length(standalone)
        else:
            errors.append(f"Unparseable line in multi-frame response: '{stripped}'.")

    _flush()
    return ISOTPReassemblyResult(
        messages=messages,
        incomplete_ecus=incomplete,
        errors=errors,
        warnings=warnings,
    )

