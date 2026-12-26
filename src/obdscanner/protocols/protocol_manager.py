"""Protocol discovery, selection, and OBD-II request/response orchestration."""

from __future__ import annotations

from dataclasses import dataclass, field

from obdscanner.adapter.base import ResponseStatus
from obdscanner.adapter.commands import (
    AT_DESCRIBE_PROTOCOL,
    AT_DESCRIBE_PROTOCOL_NUM,
    PROTOCOL_MAP,
)
from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.adapter.response_parser import parse_protocol
from obdscanner.protocols.base import (
    ECUConnectionState,
    NegativeResponse,
    OBDProtocol,
    OBDResponse,
    detect_negative_response,
)
from obdscanner.protocols.iso9141 import ISO9141Protocol
from obdscanner.protocols.iso14230 import ISO14230Protocol
from obdscanner.protocols.iso15765 import ISO15765Protocol
from obdscanner.protocols.j1850 import J1850Protocol
from obdscanner.utils.exceptions import ValidationError
from obdscanner.utils.logger import get_logger
from obdscanner.utils.validators import normalize_obd_command

logger = get_logger("protocols.manager")

SUPPORTED_SELECT_CODES: tuple[str, ...] = ("0", "1", "2", "3", "4", "5", "6", "7", "8", "9")


def build_protocol(code: str, name: str = "") -> OBDProtocol:
    """Instantiate the matching OBDProtocol parser for an ATDPN code."""
    clean_code = code.upper().lstrip("A") or "0"
    display_name = name or PROTOCOL_MAP.get(clean_code, "Unknown")

    if clean_code in ("1", "2"):
        return J1850Protocol(code=clean_code, name=display_name)
    if clean_code == "3":
        return ISO9141Protocol(code=clean_code, name=display_name)
    if clean_code in ("4", "5"):
        return ISO14230Protocol(code=clean_code, name=display_name)
    if clean_code in ("6", "7", "8", "9"):
        return ISO15765Protocol(code=clean_code, name=display_name)

    # Default to ISO 15765-4 parser when ATDPN is '0' (auto) and ATDP mentions CAN
    if "ISO 9141" in display_name.upper():
        return ISO9141Protocol(code=clean_code, name=display_name)
    if "14230" in display_name.upper() or "KWP" in display_name.upper():
        return ISO14230Protocol(code=clean_code, name=display_name)
    if "J1850" in display_name.upper():
        pcode = "1" if "PWM" in display_name.upper() else "2"
        return J1850Protocol(code=pcode, name=display_name)
    return ISO15765Protocol(code=clean_code, name=display_name)


@dataclass
class ProtocolDiscoveryResult:
    """Result of probing the vehicle ECU to validate the active OBD-II protocol."""

    protocol: OBDProtocol
    ecu_state: ECUConnectionState
    verified_by_ecu: bool
    raw_dp: str
    raw_dpn: str
    probe_response: OBDResponse | None = None
    ecu_addresses: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class ProtocolManager:
    """Coordinates ELM327 protocol selection, ECU validation, and OBD-II messaging."""

    def __init__(self, client: ELM327Client, default_obd_timeout: float = 5.0) -> None:
        self._client = client
        self._default_obd_timeout = default_obd_timeout
        self._active_protocol: OBDProtocol = build_protocol("0", "Automatic")
        self._ecu_state = ECUConnectionState.UNKNOWN

    @property
    def active_protocol(self) -> OBDProtocol:
        return self._active_protocol

    @property
    def ecu_state(self) -> ECUConnectionState:
        return self._ecu_state

    def select_protocol(self, code: str) -> bool:
        """Select a protocol via ``ATSP<code>`` (``0`` = Auto, ``1``–``9`` = fixed)."""
        normalized = code.strip().upper().lstrip("A")
        if normalized not in SUPPORTED_SELECT_CODES:
            raise ValidationError(
                f"Unsupported protocol code '{code}'. "
                f"Valid codes: {', '.join(SUPPORTED_SELECT_CODES)}."
            )
        exchange = self._client.send_command(f"ATSP{normalized}")
        ok = exchange.status == ResponseStatus.OK
        if ok:
            self._active_protocol = build_protocol(normalized)
            logger.info("Selected protocol ATSP%s (%s)", normalized, self._active_protocol.name)
        else:
            logger.warning("ATSP%s failed with status %s", normalized, exchange.status.value)
        return ok

    def query_adapter_protocol(self) -> tuple[OBDProtocol, str, str]:
        """Read current protocol info from adapter using ATDP and ATDPN."""
        ex_dp = self._client.send_command(AT_DESCRIBE_PROTOCOL)
        ex_dpn = self._client.send_command(AT_DESCRIBE_PROTOCOL_NUM)
        raw_dp = ex_dp.cleaned_text if ex_dp.status == ResponseStatus.DATA else ""
        raw_dpn = ex_dpn.cleaned_text if ex_dpn.status == ResponseStatus.DATA else ""
        info = parse_protocol(raw_dp, raw_dpn)
        proto = build_protocol(info.code, info.name)
        self._active_protocol = proto
        return proto, raw_dp, raw_dpn

    def discover_protocol(self, preferred_code: str | None = None) -> ProtocolDiscoveryResult:
        """Detect and validate the active OBD-II protocol against a real ECU reply.

        Sends a strictly read-only Mode 01 PID ``00`` probe (``0100``). A vehicle
        ECU is marked ``CONNECTED`` only if a positive ``41 00 ...`` response is
        parsed back.
        """
        warnings: list[str] = []
        self._ecu_state = ECUConnectionState.PROBING

        if preferred_code is not None:
            ok = self.select_protocol(preferred_code)
            if not ok:
                warnings.append(
                    f"Adapter did not accept ATSP{preferred_code}; continuing with current setting."
                )

        # Probe ECU using read-only Mode 01 Supported PIDs [01-20]
        probe_resp = self.send_obd_request("0100", timeout=max(self._default_obd_timeout, 6.0))

        # Re-read ATDP/ATDPN after probe so Auto mode reports negotiated protocol
        proto, raw_dp, raw_dpn = self.query_adapter_protocol()
        # Re-parse probe lines using newly discovered protocol if code changed
        if (
            probe_resp.raw_exchange is not None
            and probe_resp.raw_exchange.status == ResponseStatus.DATA
            and proto.code != probe_resp.protocol_code
        ):
            probe_resp = self._parse_exchange(
                request_hex="0100",
                exchange=probe_resp.raw_exchange,
                protocol=proto,
            )

        verified = False
        if probe_resp.is_valid:
            # Confirm at least one ECU answered Mode 01 (0x41) PID 0x00 with 4 bitmap bytes
            for payload in probe_resp.payload_by_ecu.values():
                if len(payload) >= 6 and payload[0] == 0x41 and payload[1] == 0x00:
                    verified = True
                    break

        if verified:
            self._ecu_state = ECUConnectionState.CONNECTED
        elif probe_resp.status in (
            ResponseStatus.NO_DATA,
            ResponseStatus.UNABLE_TO_CONNECT,
            ResponseStatus.BUS_INIT_ERROR,
            ResponseStatus.CAN_ERROR,
            ResponseStatus.TIMEOUT,
            ResponseStatus.EMPTY,
        ):
            self._ecu_state = ECUConnectionState.NOT_RESPONDING
            warnings.append(
                f"ECU did not respond to 0100 ({probe_resp.status.value}). "
                "Verify vehicle ignition is ON, OBD-II connector is seated, and adapter "
                "voltage is ~12V+."
            )
        else:
            self._ecu_state = ECUConnectionState.ERROR
            if probe_resp.error_message:
                warnings.append(probe_resp.error_message)

        return ProtocolDiscoveryResult(
            protocol=proto,
            ecu_state=self._ecu_state,
            verified_by_ecu=verified,
            raw_dp=raw_dp,
            raw_dpn=raw_dpn,
            probe_response=probe_resp,
            ecu_addresses=probe_resp.ecu_addresses if verified else [],
            warnings=warnings,
        )

    def send_obd_request(
        self,
        hex_command: str,
        timeout: float | None = None,
        allow_mode04: bool = False,
    ) -> OBDResponse:
        """Send a validated OBD-II request and parse single/multi-ECU responses."""
        normalized = normalize_obd_command(hex_command, allow_mode04=allow_mode04)
        exchange = self._client.send_obd_command(
            normalized,
            timeout=timeout or self._default_obd_timeout,
            allow_mode04=allow_mode04,
        )
        return self._parse_exchange(
            request_hex=normalized,
            exchange=exchange,
            protocol=self._active_protocol,
        )

    @staticmethod
    def _parse_exchange(
        request_hex: str,
        exchange: object,
        protocol: OBDProtocol,
    ) -> OBDResponse:
        from obdscanner.adapter.base import RawExchange

        assert isinstance(exchange, RawExchange)
        req_mode = int(request_hex[:2], 16)

        if exchange.status != ResponseStatus.DATA:
            return OBDResponse(
                request_hex=request_hex,
                status=exchange.status,
                protocol_code=protocol.code,
                raw_exchange=exchange,
                searching_seen=exchange.searching_seen,
                error_message=exchange.error_message,
            )

        parsed = protocol.parse_lines(exchange.cleaned_lines)
        positive_payloads: dict[str, bytes] = {}
        neg_responses: list[NegativeResponse] = []

        for ecu, payload in parsed.payload_by_ecu.items():
            nrc = detect_negative_response(payload, request_mode=req_mode, ecu_address=ecu)
            if nrc is not None:
                neg_responses.append(nrc)
            else:
                positive_payloads[ecu] = payload

        warnings = list(parsed.warnings)
        error_message = "; ".join(parsed.errors)
        if not positive_payloads and neg_responses:
            error_message = "; ".join(
                f"ECU {n.ecu_address} NRC 0x{n.nrc:02X}: {n.description}" for n in neg_responses
            )

        return OBDResponse(
            request_hex=request_hex,
            status=exchange.status,
            protocol_code=protocol.code,
            frames=parsed.frames,
            payload_by_ecu=positive_payloads,
            negative_responses=neg_responses,
            raw_exchange=exchange,
            searching_seen=exchange.searching_seen,
            warnings=warnings,
            error_message=error_message,
        )
