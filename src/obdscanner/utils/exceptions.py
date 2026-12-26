"""Structured exception hierarchy for Universal OBD2 Scanner."""

from __future__ import annotations


class OBDScannerError(Exception):
    """Base exception for all Universal OBD2 Scanner errors."""


class ConfigurationError(OBDScannerError):
    """Raised when configuration loading, saving, or validation fails."""


class ValidationError(OBDScannerError):
    """Raised when user input or command parameters fail validation."""


class TransportError(OBDScannerError):
    """Base exception for low-level transport errors."""


class SerialConnectionError(TransportError):
    """Raised when opening, closing, or accessing a serial port fails."""


class SerialDisconnectedError(TransportError):
    """Raised when communication is attempted on a closed or lost port."""


class SerialTimeoutError(TransportError):
    """Raised when waiting for an adapter prompt exceeds the configured timeout."""


class AdapterError(OBDScannerError):
    """Base exception for ELM327 adapter-level failures."""


class AdapterNotFoundError(AdapterError):
    """Raised when auto-detection cannot find a compatible ELM327 adapter."""


class AdapterInitializationError(AdapterError):
    """Raised when the ELM327 initialization sequence fails critically."""


class CommandExecutionError(AdapterError):
    """Raised when an AT command fails or returns an unrecoverable error."""

