"""Session manager tracking adapter connection state and active client."""

from __future__ import annotations

import threading

from obdscanner.adapter.base import AdapterInfo, ConnectionState, RawExchange
from obdscanner.adapter.elm327 import ELM327Client
from obdscanner.core.event_manager import EventManager
from obdscanner.services.logging_service import CommunicationLogService


class SessionManager:
    """Coordinates the active ELM327 session, events, and raw TX/RX log."""

    EVENT_STATE_CHANGED = "session.state_changed"
    EVENT_ADAPTER_INFO = "session.adapter_info"
    EVENT_EXCHANGE = "session.exchange"
    EVENT_ERROR = "session.error"

    def __init__(
        self,
        events: EventManager | None = None,
        comm_log: CommunicationLogService | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self.events = events or EventManager()
        self.comm_log = comm_log or CommunicationLogService()
        self._state = ConnectionState.DISCONNECTED
        self._client: ELM327Client | None = None
        self._adapter_info: AdapterInfo | None = None
        self._last_error: str = ""

    @property
    def state(self) -> ConnectionState:
        with self._lock:
            return self._state

    @property
    def client(self) -> ELM327Client | None:
        with self._lock:
            return self._client

    @property
    def adapter_info(self) -> AdapterInfo | None:
        with self._lock:
            return self._adapter_info

    @property
    def last_error(self) -> str:
        with self._lock:
            return self._last_error

    def set_state(self, state: ConnectionState, error_message: str = "") -> None:
        with self._lock:
            self._state = state
            self._last_error = error_message
        self.events.publish(self.EVENT_STATE_CHANGED, state)
        if error_message:
            self.events.publish(self.EVENT_ERROR, error_message)

    def set_client(self, client: ELM327Client | None) -> None:
        with self._lock:
            self._client = client
            if client is not None:
                client.set_exchange_callback(self.record_exchange)
            else:
                self._adapter_info = None

    def set_adapter_info(self, info: AdapterInfo | None) -> None:
        with self._lock:
            self._adapter_info = info
        self.events.publish(self.EVENT_ADAPTER_INFO, info)

    def record_exchange(self, exchange: RawExchange) -> None:
        self.comm_log.record(exchange)
        self.events.publish(self.EVENT_EXCHANGE, exchange)

