"""Auto-detection of ELM327 adapters across serial ports and baudrates."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from obdscanner.adapter.base import ResponseStatus, SerialPortInfo, SerialTransportProtocol
from obdscanner.adapter.commands import AT_IDENTIFY, DEFAULT_AUTO_BAUDRATES
from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.adapter.response_parser import parse_firmware_id
from obdscanner.adapter.serial_transport import SerialTransport, list_serial_ports
from obdscanner.utils.exceptions import SerialConnectionError, SerialDisconnectedError
from obdscanner.utils.logger import get_logger

logger = get_logger("adapter.detector")

TransportFactory = Callable[[str, int, float], SerialTransportProtocol]
ProgressCallback = Callable[[str], None]


@dataclass(frozen=True)
class DetectionResult:
    """Result of probing a single port/baudrate pair."""

    port: str
    baudrate: int
    firmware_version: str
    is_likely_clone: bool
    raw_response: str
    port_info: SerialPortInfo | None = None


def _default_transport_factory(port: str, baudrate: int, timeout: float) -> SerialTransportProtocol:
    return SerialTransport(
        port=port,
        baudrate=baudrate,
        read_timeout=timeout,
        write_timeout=timeout,
        post_open_delay=0.2,
    )


class AdapterDetector:
    """Probe serial ports and baudrates to locate a responding ELM327 adapter."""

    def __init__(
        self,
        transport_factory: TransportFactory | None = None,
        port_lister: Callable[[], list[SerialPortInfo]] | None = None,
        probe_timeout: float = 1.2,
    ) -> None:
        self._transport_factory = transport_factory or _default_transport_factory
        self._port_lister = port_lister or list_serial_ports
        self._probe_timeout = probe_timeout

    def probe(
        self,
        port: str,
        baudrate: int,
        port_info: SerialPortInfo | None = None,
    ) -> DetectionResult | None:
        """Send a non-destructive ATI probe to a single port and baudrate."""
        transport = self._transport_factory(port, baudrate, self._probe_timeout)
        client = ELM327Client(transport, default_timeout=self._probe_timeout)
        try:
            transport.open()
            # Give newly opened USB-UART chips a short moment before ATI
            time.sleep(0.05)
            exchange = client.send_command(AT_IDENTIFY, timeout=self._probe_timeout)
            if exchange.status != ResponseStatus.DATA:
                return None

            upper = exchange.cleaned_text.upper()
            if not any(token in upper for token in ("ELM", "OBD", "STN", "V1.", "V2.")):
                return None

            firmware, is_clone, _ = parse_firmware_id(exchange.cleaned_text)
            return DetectionResult(
                port=port,
                baudrate=baudrate,
                firmware_version=firmware,
                is_likely_clone=is_clone,
                raw_response=exchange.cleaned_text,
                port_info=port_info,
            )
        except (SerialConnectionError, SerialDisconnectedError, OSError) as exc:
            logger.debug("Probe skipped %s @ %d: %s", port, baudrate, exc)
            return None
        finally:
            transport.close()

    def detect(
        self,
        baudrates: list[int] | tuple[int, ...] = DEFAULT_AUTO_BAUDRATES,
        ports: list[str] | None = None,
        only_likely_ports: bool = True,
        stop_on_first: bool = True,
        progress_callback: ProgressCallback | None = None,
    ) -> list[DetectionResult]:
        """Scan candidate serial ports and baudrates for ELM327 adapters."""
        found: list[DetectionResult] = []
        enumerated = self._port_lister()
        info_map = {p.device: p for p in enumerated}

        if ports is not None:
            candidate_ports = ports
        elif only_likely_ports:
            likely = [p.device for p in enumerated if p.is_likely_elm327]
            candidate_ports = likely if likely else [p.device for p in enumerated]
        else:
            candidate_ports = [p.device for p in enumerated]

        for port in candidate_ports:
            pinfo = info_map.get(port)
            for baud in baudrates:
                if progress_callback is not None:
                    progress_callback(f"Probing {port} at {baud} baud...")
                result = self.probe(port, baud, port_info=pinfo)
                if result is not None:
                    logger.info(
                        "Detected ELM327 on %s @ %d: %s",
                        result.port,
                        result.baudrate,
                        result.firmware_version,
                    )
                    found.append(result)
                    if stop_on_first:
                        return found
                    break  # Move on to next port after valid baudrate found

        return found

