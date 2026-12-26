"""Thread-safe lightweight publish/subscribe event manager."""

from __future__ import annotations

import threading
from collections import defaultdict
from collections.abc import Callable
from typing import Any

EventHandler = Callable[[str, Any], None]


class EventManager:
    """Simple in-process event bus decoupling hardware events from consumers."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._subscribers: dict[str, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_name: str, handler: EventHandler) -> None:
        """Subscribe a handler to an event name (idempotent)."""
        with self._lock:
            handlers = self._subscribers[event_name]
            if handler not in handlers:
                handlers.append(handler)

    def unsubscribe(self, event_name: str, handler: EventHandler) -> None:
        """Remove a handler subscription if present."""
        with self._lock:
            handlers = self._subscribers.get(event_name)
            if handlers and handler in handlers:
                handlers.remove(handler)

    def publish(self, event_name: str, payload: Any = None) -> None:
        """Invoke all subscribers registered for ``event_name``."""
        with self._lock:
            handlers = list(self._subscribers.get(event_name, ()))
        for handler in handlers:
            handler(event_name, payload)

