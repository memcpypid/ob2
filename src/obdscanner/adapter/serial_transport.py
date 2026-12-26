"""PySerial transport implementation and cross-platform port enumeration."""

from __future__ import annotations

import contextlib
import threading
import time
from collections.abc import Callable

import serial
from serial.tools import list_ports

from obdscanner.adapter.base import SerialPortInfo, SerialTransportProtocol
from obdscanner.adapter.commands import KNOWN_USB_SERIAL_VID_PIDS
from obdscanner.utils.exceptions import (
    SerialConnectionError,
    SerialDisconnectedError,
)
from obdscanner.utils.logger import get_logger
from obdscanner.utils.validators import validate_baudrate, validate_port_name, validate_timeout

logger = get_logger("adapter.serial")

_ELM_KEYWORDS = ("elm", "obd", "usb", "serial", "ch340", "ch341", "ftdi", "cp210", "rfcomm")


def list_serial_ports() -> list[SerialPortInfo]:
    """Enumerate available serial ports across Linux, Windows, and macOS.

    Ports matching known USB-to-serial bridges or OBD adapter keywords are
    ranked first so likely adapters surface at the top of the UI selector.
    """
    ports: list[SerialPortInfo] = []
    for info in list_ports.comports():
        device = info.device or ""
        desc = info.description or "n/a"
        hwid = info.hwid or "n/a"
        vid = info.vid
        pid = info.pid

        is_likely = False
        reason = ""

        if vid is not None and pid is not None and (vid, pid) in KNOWN_USB_SERIAL_VID_PIDS:
            is_likely = True
            reason = KNOWN_USB_SERIAL_VID_PIDS[(vid, pid)]
        else:
            haystack = f"{device} {desc} {hwid}".lower()
            if any(
                prefix in device.lower()
                for prefix in ("ttyusb", "ttyacm", "rfcomm", "cu.usb", "cu.obd", "cu.elm")
            ):
                is_likely = True
                reason = "USB/Bluetooth serial device"
            elif any(kw in haystack for kw in _ELM_KEYWORDS) and not device.lower().startswith(
                "/dev/ttys"
            ):
                is_likely = True
                reason = "Keyword match"

        ports.append(
            SerialPortInfo(
                device=device,
                description=desc,
                hwid=hwid,
                vid=vid,
                pid=pid,
                manufacturer=info.manufacturer,
                product=info.product,
                is_likely_elm327=is_likely,
                match_reason=reason,
            )
        )

    def _sort_key(p: SerialPortInfo) -> tuple[int, int, str]:
        is_legacy_ttys = 1 if p.device.lower().startswith("/dev/ttys") else 0
        return (0 if p.is_likely_elm327 else 1, is_legacy_ttys, p.device.lower())

    ports.sort(key=_sort_key)
    return ports


class SerialTransport(SerialTransportProtocol):
    """Thread-safe PySerial transport for ELM327 USB/serial adapters."""

    def __init__(
        self,
        port: str,
        baudrate: int = 38400,
        read_timeout: float = 2.0,
        write_timeout: float = 2.0,
        post_open_delay: float = 0.25,
        serial_factory: Callable[..., serial.Serial] | None = None,
    ) -> None:
        self._port = validate_port_name(port)
        self._baudrate = validate_baudrate(baudrate)
        self._read_timeout = validate_timeout(read_timeout, "read_timeout")
        self._write_timeout = validate_timeout(write_timeout, "write_timeout")
        if post_open_delay < 0 or post_open_delay > 10.0:
            raise ValueError("post_open_delay must be between 0 and 10 seconds.")
        self._post_open_delay = post_open_delay
        self._serial_factory = serial_factory or serial.Serial
        self._serial: serial.Serial | None = None
        self._lock = threading.RLock()

    @property
    def port(self) -> str:
        return self._port

    @property
    def baudrate(self) -> int:
        return self._baudrate

    @property
    def is_open(self) -> bool:
        with self._lock:
            return self._serial is not None and bool(self._serial.is_open)

    def open(self) -> None:
        """Open the serial port with ELM327-compatible framing (8N1, no flow control)."""
        with self._lock:
            if self._serial is not None and self._serial.is_open:
                return
            try:
                conn = self._serial_factory(
                    port=self._port,
                    baudrate=self._baudrate,
                    bytesize=serial.EIGHTBITS,
                    parity=serial.PARITY_NONE,
                    stopbits=serial.STOPBITS_ONE,
                    timeout=0.1,
                    write_timeout=self._write_timeout,
                    rtscts=False,
                    dsrdtr=False,
                    xonxoff=False,
                )
            except (serial.SerialException, OSError) as exc:
                logger.error(
                    "Failed to open serial port %s @ %d: %s",
                    self._port,
                    self._baudrate,
                    exc,
                )
                raise SerialConnectionError(
                    f"Cannot open serial port '{self._port}' at {self._baudrate} baud: {exc}"
                ) from exc

            self._serial = conn
            if self._post_open_delay > 0:
                time.sleep(self._post_open_delay)
            self.reset_buffers()
            logger.info("Opened serial port %s at %d baud", self._port, self._baudrate)

    def close(self) -> None:
        """Close the serial port safely, swallowing benign close errors."""
        with self._lock:
            if self._serial is None:
                return
            try:
                if self._serial.is_open:
                    self._serial.close()
                    logger.info("Closed serial port %s", self._port)
            except (serial.SerialException, OSError) as exc:
                logger.warning("Error while closing serial port %s: %s", self._port, exc)
            finally:
                self._serial = None

    def reset_buffers(self) -> None:
        """Discard stale bytes from input and output serial buffers."""
        with self._lock:
            conn = self._require_open()
            try:
                conn.reset_input_buffer()
                conn.reset_output_buffer()
            except (serial.SerialException, OSError) as exc:
                self._handle_disconnect(exc)

    def write_bytes(self, data: bytes) -> None:
        """Write raw bytes and flush to the serial device."""
        with self._lock:
            conn = self._require_open()
            try:
                conn.write(data)
                conn.flush()
            except (serial.SerialException, OSError) as exc:
                self._handle_disconnect(exc)

    def read_until_prompt(
        self,
        prompt: bytes = b">",
        timeout: float = 2.0,
    ) -> tuple[bytes, bool]:
        """Read from serial port in small chunks until prompt byte or deadline."""
        deadline = time.monotonic() + validate_timeout(timeout, "read_timeout")
        buffer = bytearray()

        with self._lock:
            conn = self._require_open()
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                try:
                    waiting = int(getattr(conn, "in_waiting", 0) or 0)
                    chunk = conn.read(max(1, min(waiting, 512)))
                except (serial.SerialException, OSError) as exc:
                    self._handle_disconnect(exc)

                if chunk:
                    buffer.extend(chunk)
                    if prompt in buffer:
                        return bytes(buffer), True
                # When no bytes arrived, conn.read(1) already blocked up to conn.timeout (0.1s)

        return bytes(buffer), prompt in buffer

    def _require_open(self) -> serial.Serial:
        if self._serial is None or not self._serial.is_open:
            raise SerialDisconnectedError(f"Serial port '{self._port}' is not open.")
        return self._serial

    def _handle_disconnect(self, exc: Exception) -> None:
        logger.error("Serial port %s disconnected: %s", self._port, exc)
        if self._serial is not None:
            with contextlib.suppress(Exception):
                self._serial.close()
            self._serial = None
        raise SerialDisconnectedError(
            f"Serial connection lost on '{self._port}': {exc}"
        ) from exc

