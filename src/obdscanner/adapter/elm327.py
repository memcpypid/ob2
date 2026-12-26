"""ELM327 communication engine, initialization sequence, and capability probing."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone

from obdscanner.adapter.base import (
    AdapterCapabilities,
    AdapterInfo,
    InitStepResult,
    RawExchange,
    ResponseStatus,
    SerialTransportProtocol,
    VoltageStatus,
)
from obdscanner.adapter.commands import (
    AT_ADAPTIVE_TIMING_0,
    AT_ADAPTIVE_TIMING_1,
    AT_ADAPTIVE_TIMING_2,
    AT_CAN_STATUS,
    AT_DESCRIBE_DEVICE,
    AT_DESCRIBE_PROTOCOL,
    AT_DESCRIBE_PROTOCOL_NUM,
    AT_ECHO_OFF,
    AT_HEADERS_OFF,
    AT_HEADERS_ON,
    AT_IDENTIFY,
    AT_LINEFEEDS_OFF,
    AT_READ_VOLTAGE,
    AT_RESET,
    AT_SPACES_OFF,
    COMMON_AT_COMMANDS,
)
from obdscanner.adapter.response_parser import (
    classify_response,
    decode_and_clean_response,
    parse_firmware_id,
    parse_protocol,
    parse_voltage,
)
from obdscanner.config import Elm327Settings
from obdscanner.utils.exceptions import (
    AdapterInitializationError,
    SerialDisconnectedError,
)
from obdscanner.utils.logger import get_comm_logger, get_logger
from obdscanner.utils.validators import normalize_at_command, normalize_obd_command

logger = get_logger("adapter.elm327")
comm_logger = get_comm_logger()

ExchangeCallback = Callable[[RawExchange], None]


class ELM327Client:
    """High-level ELM327 AT command engine decoupled from serial implementation."""

    def __init__(
        self,
        transport: SerialTransportProtocol,
        default_timeout: float = 2.0,
        reset_timeout: float = 3.5,
        on_exchange: ExchangeCallback | None = None,
    ) -> None:
        self._transport = transport
        self._default_timeout = default_timeout
        self._reset_timeout = reset_timeout
        self._on_exchange = on_exchange
        self._lock = threading.RLock()
        self._adapter_info: AdapterInfo | None = None

    @property
    def transport(self) -> SerialTransportProtocol:
        return self._transport

    @property
    def is_connected(self) -> bool:
        return self._transport.is_open

    @property
    def adapter_info(self) -> AdapterInfo | None:
        return self._adapter_info

    def set_exchange_callback(self, callback: ExchangeCallback | None) -> None:
        """Register or clear a callback invoked for every TX/RX exchange."""
        self._on_exchange = callback

    def connect(self, reconnect_attempts: int = 1, reconnect_delay: float = 0.5) -> None:
        """Open transport with bounded retry handling."""
        last_error: Exception | None = None
        total_tries = max(1, reconnect_attempts + 1)
        for attempt in range(1, total_tries + 1):
            try:
                self._transport.open()
                return
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "Connect attempt %d/%d failed on %s: %s",
                    attempt,
                    total_tries,
                    self._transport.port,
                    exc,
                )
                if attempt < total_tries and reconnect_delay > 0:
                    time.sleep(reconnect_delay)
        if last_error is not None:
            raise last_error

    def disconnect(self) -> None:
        """Close the transport cleanly."""
        with self._lock:
            self._transport.close()
            self._adapter_info = None

    def send_command(
        self,
        command: str,
        timeout: float | None = None,
        post_write_delay: float = 0.0,
        clear_buffers: bool = True,
    ) -> RawExchange:
        """Send a validated AT command and wait for the ELM327 ``>`` prompt."""
        normalized = normalize_at_command(command)
        spec = COMMON_AT_COMMANDS.get(normalized)
        effective_timeout = timeout or (spec.default_timeout if spec else self._default_timeout)
        raw_tx = (normalized + "\r").encode("ascii")

        with self._lock:
            if not self._transport.is_open:
                raise SerialDisconnectedError(
                    f"Cannot send '{normalized}': transport is not connected."
                )

            if clear_buffers:
                self._transport.reset_buffers()

            start = time.monotonic()
            timestamp = datetime.now(timezone.utc)
            self._transport.write_bytes(raw_tx)

            if post_write_delay > 0:
                time.sleep(post_write_delay)

            raw_rx, prompt_received = self._transport.read_until_prompt(
                prompt=b">",
                timeout=effective_timeout,
            )
            elapsed_ms = (time.monotonic() - start) * 1000.0

        cleaned_text, cleaned_lines, _ = decode_and_clean_response(raw_rx, sent_command=normalized)
        timed_out = not prompt_received
        status, searching_seen, error_msg = classify_response(
            cleaned_lines=cleaned_lines,
            prompt_received=prompt_received,
            timed_out=timed_out,
        )

        exchange = RawExchange(
            timestamp=timestamp,
            command=normalized,
            raw_tx=raw_tx,
            raw_rx=raw_rx,
            cleaned_text=cleaned_text,
            cleaned_lines=cleaned_lines,
            elapsed_ms=elapsed_ms,
            status=status,
            prompt_received=prompt_received,
            searching_seen=searching_seen,
            error_message=error_msg,
        )

        comm_logger.debug(
            "TX=%r | RX=%r | status=%s | %.1fms",
            raw_tx,
            raw_rx,
            status.value,
            elapsed_ms,
        )

        if self._on_exchange is not None:
            self._on_exchange(exchange)

        return exchange

    def send_obd_command(
        self,
        command: str,
        timeout: float = 5.0,
        clear_buffers: bool = True,
        allow_mode04: bool = False,
    ) -> RawExchange:
        """Send a validated hexadecimal OBD-II request and wait for prompt ``>``.

        Strictly enforces read-only safety checks via ``normalize_obd_command()``.
        """
        normalized = normalize_obd_command(command, allow_mode04=allow_mode04)
        raw_tx = (normalized + "\r").encode("ascii")

        with self._lock:
            if not self._transport.is_open:
                raise SerialDisconnectedError(
                    f"Cannot send OBD-II request '{normalized}': transport is not connected."
                )

            if clear_buffers:
                self._transport.reset_buffers()

            start = time.monotonic()
            timestamp = datetime.now(timezone.utc)
            self._transport.write_bytes(raw_tx)

            raw_rx, prompt_received = self._transport.read_until_prompt(
                prompt=b">",
                timeout=timeout,
            )
            elapsed_ms = (time.monotonic() - start) * 1000.0

        cleaned_text, cleaned_lines, _ = decode_and_clean_response(raw_rx, sent_command=normalized)
        status, searching_seen, error_msg = classify_response(
            cleaned_lines=cleaned_lines,
            prompt_received=prompt_received,
            timed_out=not prompt_received,
        )

        exchange = RawExchange(
            timestamp=timestamp,
            command=normalized,
            raw_tx=raw_tx,
            raw_rx=raw_rx,
            cleaned_text=cleaned_text,
            cleaned_lines=cleaned_lines,
            elapsed_ms=elapsed_ms,
            status=status,
            prompt_received=prompt_received,
            searching_seen=searching_seen,
            error_message=error_msg,
        )

        comm_logger.debug(
            "OBD TX=%r | RX=%r | status=%s | %.1fms",
            raw_tx,
            raw_rx,
            status.value,
            elapsed_ms,
        )

        if self._on_exchange is not None:
            self._on_exchange(exchange)

        return exchange

    def initialize(self, settings: Elm327Settings | None = None) -> AdapterInfo:
        """Run configurable safe ELM327 initialization and capability detection."""
        cfg = settings or Elm327Settings()
        if not self._transport.is_open:
            raise AdapterInitializationError("Transport must be opened before initialization.")

        steps: list[InitStepResult] = []
        warnings: list[str] = []
        capabilities = AdapterCapabilities()

        def _run_step(
            command: str,
            label: str,
            optional: bool = True,
            timeout: float | None = None,
            delay: float = 0.0,
        ) -> RawExchange:
            ex = self.send_command(command, timeout=timeout, post_write_delay=delay)
            ok = ex.status in (ResponseStatus.OK, ResponseStatus.DATA)
            capabilities.command_support[command] = ok
            steps.append(
                InitStepResult(
                    command=command,
                    label=label,
                    success=ok,
                    optional=optional,
                    status=ex.status,
                    raw_response=ex.raw_rx.decode("ascii", errors="replace"),
                    cleaned_response=ex.cleaned_text,
                    elapsed_ms=ex.elapsed_ms,
                    note=ex.error_message,
                )
            )
            if not ok and optional:
                warnings.append(f"{command} ({label}) did not succeed: {ex.status.value}")
            return ex

        # 1. Reset
        reset_banner = ""
        if cfg.enable_reset_atz:
            ex_z = _run_step(
                AT_RESET,
                "Reset Adapter",
                optional=True,
                timeout=self._reset_timeout,
                delay=cfg.post_reset_delay,
            )
            reset_banner = ex_z.cleaned_text
            if ex_z.status in (ResponseStatus.TIMEOUT, ResponseStatus.EMPTY):
                warnings.append(
                    "ATZ did not return a prompt; attempting direct identification with ATI."
                )

        # 2. Formatting controls
        if cfg.disable_echo_ate0:
            ex_e0 = _run_step(AT_ECHO_OFF, "Disable Echo", optional=True)
            capabilities.echo_control = ex_e0.status == ResponseStatus.OK

        if cfg.disable_linefeeds_atl0:
            ex_l0 = _run_step(AT_LINEFEEDS_OFF, "Disable Linefeeds", optional=True)
            capabilities.linefeed_control = ex_l0.status == ResponseStatus.OK

        if cfg.disable_spaces_ats0:
            ex_s0 = _run_step(AT_SPACES_OFF, "Disable Spaces", optional=True)
            capabilities.space_control = ex_s0.status == ResponseStatus.OK

        # 3. Header control
        header_cmd = AT_HEADERS_ON if cfg.show_headers_ath1 else AT_HEADERS_OFF
        ex_h = _run_step(
            header_cmd,
            "Show Headers" if cfg.show_headers_ath1 else "Hide Headers",
            optional=True,
        )
        capabilities.header_control = ex_h.status == ResponseStatus.OK

        # 4. Adaptive timing
        at_cmd_map = {
            0: AT_ADAPTIVE_TIMING_0,
            1: AT_ADAPTIVE_TIMING_1,
            2: AT_ADAPTIVE_TIMING_2,
        }
        at_cmd = at_cmd_map.get(cfg.adaptive_timing_mode, AT_ADAPTIVE_TIMING_1)
        ex_at = _run_step(at_cmd, f"Adaptive Timing Mode {cfg.adaptive_timing_mode}", optional=True)
        capabilities.adaptive_timing = ex_at.status == ResponseStatus.OK

        # 5. Adapter identification (ATI + AT@1)
        ex_i = _run_step(AT_IDENTIFY, "Firmware Identification", optional=False)
        raw_ati = ex_i.cleaned_text or reset_banner
        if not raw_ati and ex_i.status in (ResponseStatus.TIMEOUT, ResponseStatus.EMPTY):
            raise AdapterInitializationError(
                f"No ELM327 response to ATI on {self._transport.port} "
                f"at {self._transport.baudrate} baud."
            )

        firmware_version, is_clone, clone_indicators = parse_firmware_id(raw_ati)
        capabilities.firmware_identified = bool(raw_ati)
        warnings.extend(clone_indicators)

        ex_desc = _run_step(AT_DESCRIBE_DEVICE, "Device Description", optional=True)
        device_desc = ex_desc.cleaned_text if ex_desc.status == ResponseStatus.DATA else ""
        capabilities.device_description_at1 = ex_desc.status == ResponseStatus.DATA

        # 6. Protocol identification (ATDP / ATDPN)
        protocol = None
        if cfg.query_protocol:
            ex_dp = _run_step(AT_DESCRIBE_PROTOCOL, "Describe Protocol", optional=True)
            ex_dpn = _run_step(AT_DESCRIBE_PROTOCOL_NUM, "Protocol Number", optional=True)
            capabilities.protocol_selection = (
                ex_dp.status == ResponseStatus.DATA or ex_dpn.status == ResponseStatus.DATA
            )
            protocol = parse_protocol(
                ex_dp.cleaned_text if ex_dp.status == ResponseStatus.DATA else "",
                ex_dpn.cleaned_text if ex_dpn.status == ResponseStatus.DATA else "",
            )

        # 7. Voltage reading (ATRV)
        voltage = None
        if cfg.query_voltage:
            ex_rv = _run_step(AT_READ_VOLTAGE, "Read Adapter Voltage", optional=True)
            if ex_rv.status == ResponseStatus.DATA:
                voltage = parse_voltage(ex_rv.cleaned_text)
                capabilities.voltage_sensing = voltage.status not in (
                    VoltageStatus.UNKNOWN,
                    VoltageStatus.NEEDS_VERIFICATION,
                )
                if voltage.status in (
                    VoltageStatus.NEEDS_VERIFICATION,
                    VoltageStatus.LOW,
                    VoltageStatus.HIGH,
                ):
                    warnings.append(voltage.message)
            else:
                voltage = parse_voltage("")
                capabilities.voltage_sensing = False

        # 8. Safe read-only CAN capability probe
        if cfg.probe_capabilities:
            ex_cs = _run_step(AT_CAN_STATUS, "Probe CAN Status Support", optional=True)
            capabilities.can_configuration = ex_cs.status in (
                ResponseStatus.OK,
                ResponseStatus.DATA,
            )

        info = AdapterInfo(
            port=self._transport.port,
            baudrate=self._transport.baudrate,
            firmware_version=firmware_version,
            raw_ati=raw_ati,
            device_description=device_desc,
            is_likely_clone=is_clone,
            clone_indicators=clone_indicators,
            protocol=protocol,
            voltage=voltage,
            capabilities=capabilities,
            init_steps=steps,
            warnings=warnings,
            initialized_at=datetime.now(timezone.utc),
        )
        self._adapter_info = info
        logger.info(
            "Initialized adapter on %s @ %d: %s (protocol=%s, voltage=%s)",
            info.port,
            info.baudrate,
            info.firmware_version,
            info.protocol.name if info.protocol else "n/a",
            info.voltage.raw_text if info.voltage else "n/a",
        )
        return info

