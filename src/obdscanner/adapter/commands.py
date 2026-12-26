"""ELM327 AT command registry, protocol codes, and hardware identifiers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ATCommandSpec:
    """Metadata describing an ELM327 AT command."""

    command: str
    category: str
    description: str
    default_timeout: float = 2.0
    read_only: bool = True


# Standard ELM327 initialization and diagnostic commands (Phase 1 scope)
AT_RESET = "ATZ"
AT_WARM_START = "ATWS"
AT_DEFAULTS = "ATD"
AT_ECHO_OFF = "ATE0"
AT_LINEFEEDS_OFF = "ATL0"
AT_SPACES_OFF = "ATS0"
AT_HEADERS_OFF = "ATH0"
AT_HEADERS_ON = "ATH1"
AT_ADAPTIVE_TIMING_0 = "ATAT0"
AT_ADAPTIVE_TIMING_1 = "ATAT1"
AT_ADAPTIVE_TIMING_2 = "ATAT2"
AT_IDENTIFY = "ATI"
AT_DESCRIBE_DEVICE = "AT@1"
AT_DESCRIBE_PROTOCOL = "ATDP"
AT_DESCRIBE_PROTOCOL_NUM = "ATDPN"
AT_READ_VOLTAGE = "ATRV"
AT_CAN_STATUS = "ATCS"
AT_ALLOW_LONG = "ATAL"
AT_MEMORY_OFF = "ATM0"
AT_SET_PROTOCOL_AUTO = "ATSP0"
AT_CAN_AUTO_FORMAT_ON = "ATCAF1"
AT_READ_IGNITION = "ATIGN"

COMMON_AT_COMMANDS: dict[str, ATCommandSpec] = {
    "ATZ": ATCommandSpec("ATZ", "General", "Reset ELM327 adapter", 3.5, True),
    "ATWS": ATCommandSpec("ATWS", "General", "Warm start adapter", 2.5, True),
    "ATD": ATCommandSpec("ATD", "General", "Set all settings to defaults", 2.0, True),
    "ATI": ATCommandSpec("ATI", "Identification", "Print adapter version ID", 2.0, True),
    "AT@1": ATCommandSpec("AT@1", "Identification", "Display device description", 2.0, True),
    "AT@2": ATCommandSpec("AT@2", "Identification", "Display device identifier", 2.0, True),
    "ATE0": ATCommandSpec("ATE0", "Formatting", "Echo off", 1.5, True),
    "ATE1": ATCommandSpec("ATE1", "Formatting", "Echo on", 1.5, True),
    "ATL0": ATCommandSpec("ATL0", "Formatting", "Linefeeds off", 1.5, True),
    "ATL1": ATCommandSpec("ATL1", "Formatting", "Linefeeds on", 1.5, True),
    "ATS0": ATCommandSpec("ATS0", "Formatting", "Printing of spaces off", 1.5, True),
    "ATS1": ATCommandSpec("ATS1", "Formatting", "Printing of spaces on", 1.5, True),
    "ATH0": ATCommandSpec("ATH0", "Formatting", "Headers off", 1.5, True),
    "ATH1": ATCommandSpec("ATH1", "Formatting", "Headers on", 1.5, True),
    "ATAT0": ATCommandSpec("ATAT0", "Timing", "Adaptive timing off", 1.5, True),
    "ATAT1": ATCommandSpec("ATAT1", "Timing", "Adaptive timing auto1", 1.5, True),
    "ATAT2": ATCommandSpec("ATAT2", "Timing", "Adaptive timing auto2", 1.5, True),
    "ATDP": ATCommandSpec("ATDP", "Protocol", "Describe current protocol", 2.0, True),
    "ATDPN": ATCommandSpec("ATDPN", "Protocol", "Describe current protocol by number", 2.0, True),
    "ATSP0": ATCommandSpec("ATSP0", "Protocol", "Set protocol to auto", 2.0, True),
    "ATRV": ATCommandSpec("ATRV", "Voltage", "Read input voltage at OBD-II pin 16", 2.0, True),
    "ATIGN": ATCommandSpec("ATIGN", "Voltage", "Read ignition input level", 1.5, True),
    "ATCS": ATCommandSpec("ATCS", "CAN", "Show CAN status counts", 2.0, True),
    "ATCAF1": ATCommandSpec("ATCAF1", "CAN", "CAN automatic formatting on", 1.5, True),
    "ATAL": ATCommandSpec("ATAL", "OBD", "Allow long (>7 byte) messages", 1.5, True),
    "ATM0": ATCommandSpec("ATM0", "General", "Disable protocol memory", 1.5, True),
}

# Standard ELM327 ATDPN protocol numbers
PROTOCOL_MAP: dict[str, str] = {
    "0": "Automatic",
    "1": "SAE J1850 PWM (41.6 kbaud)",
    "2": "SAE J1850 VPW (10.4 kbaud)",
    "3": "ISO 9141-2 (5 baud init, 10.4 kbaud)",
    "4": "ISO 14230-4 KWP (5 baud init, 10.4 kbaud)",
    "5": "ISO 14230-4 KWP (fast init, 10.4 kbaud)",
    "6": "ISO 15765-4 CAN (11-bit ID, 500 kbaud)",
    "7": "ISO 15765-4 CAN (29-bit ID, 500 kbaud)",
    "8": "ISO 15765-4 CAN (11-bit ID, 250 kbaud)",
    "9": "ISO 15765-4 CAN (29-bit ID, 250 kbaud)",
    "A": "SAE J1939 CAN (29-bit ID, 250 kbaud)",
    "B": "USER1 CAN (11-bit ID, 125 kbaud)",
    "C": "USER2 CAN (11-bit ID, 50 kbaud)",
}

# Common USB-to-serial bridge chips used by ELM327 USB adapters
KNOWN_USB_SERIAL_VID_PIDS: dict[tuple[int, int], str] = {
    (0x1A86, 0x7523): "WCH CH340 USB-Serial",
    (0x1A86, 0x5523): "WCH CH341 USB-Serial",
    (0x0403, 0x6001): "FTDI FT232R USB-Serial",
    (0x0403, 0x6015): "FTDI FT-X USB-Serial",
    (0x10C4, 0xEA60): "Silicon Labs CP210x USB-Serial",
    (0x067B, 0x2303): "Prolific PL2303 USB-Serial",
    (0x2341, 0x0043): "Arduino/USB-Serial",
}

# Standard baudrates prioritized for auto-detection
DEFAULT_AUTO_BAUDRATES: tuple[int, ...] = (38400, 115200, 9600, 57600, 19200)

