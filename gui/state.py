"""Minimal UI-safe network summary shared by the live-monitoring screens."""
from __future__ import annotations

from dataclasses import dataclass, field
import threading
from typing import Callable


@dataclass(slots=True)
class NetworkState:
    """Current local interface, address and default gateway."""

    interface: str | None = None
    local_ip: str | None = None
    gateway: str | None = None


@dataclass(slots=True)
class ApplicationState:
    """Minimal network state with lightweight change notifications."""

    network: NetworkState = field(default_factory=NetworkState)
    _listeners: list[Callable[[], None]] = field(default_factory=list, repr=False)
    _listeners_lock: threading.RLock = field(default_factory=threading.RLock, repr=False)

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Register a listener and return an unsubscribe callback."""
        with self._listeners_lock:
            self._listeners.append(callback)

        def unsubscribe() -> None:
            with self._listeners_lock:
                try:
                    self._listeners.remove(callback)
                except ValueError:
                    pass

        return unsubscribe

    def notify_changed(self) -> None:
        """Notify listeners after state has been updated."""
        with self._listeners_lock:
            listeners = tuple(self._listeners)
        for callback in listeners:
            callback()
