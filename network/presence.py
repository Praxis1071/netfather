"""Live Linux neighbor-presence monitoring through NETLINK_ROUTE."""
from __future__ import annotations

import ipaddress
import threading
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Callable

from core.logger import get_logger
from network.rtnetlink import (
    RTM_DELADDR,
    RTM_DELLINK,
    RTM_DELNEIGH,
    RTM_DELROUTE,
    RTM_NEWADDR,
    RTM_NEWLINK,
    RTM_NEWNEIGH,
    RTM_NEWROUTE,
    NUD_FAILED,
    RtnetlinkEventSocket,
    parse_neighbor,
)

log = get_logger("presence")
_NUD_STATES = {
    "REACHABLE", "STALE", "DELAY", "PROBE", "PERMANENT", "NOARP",
    "NONE", "INCOMPLETE", "FAILED",
}
_NETWORK_CHANGE_TYPES = {
    RTM_NEWLINK, RTM_DELLINK, RTM_NEWADDR, RTM_DELADDR,
    RTM_NEWROUTE, RTM_DELROUTE,
}


@dataclass(frozen=True, slots=True)
class PresenceEvent:
    """A normalized kernel observation used to request reconciliation."""

    raw: str
    kind: str
    address: str | None = None
    mac: str | None = None


def neighbor_state(tokens: Iterable[str]) -> str | None:
    """Extract NUD state without confusing flags such as router with it."""
    return next((token.upper() for token in tokens if token.upper() in _NUD_STATES), None)


def parse_neighbor_event(line: str) -> PresenceEvent | None:
    """Parse a legacy iproute2 neighbor line for backward-compatible tests."""
    text = line.strip()
    if not text:
        return None
    tokens = text.split()
    lower = text.lower()
    attributes = tokens[tokens.index("dev") + 2:] if "dev" in tokens else ()
    state = neighbor_state(attributes)
    kind = "changed"
    if lower.startswith("deleted") or state == "FAILED":
        kind = "removed"
    elif state == "REACHABLE":
        kind = "added"
    address = next((token for token in tokens if _looks_like_ip(token)), None)
    mac = None
    for index, token in enumerate(tokens[:-1]):
        if token.lower() in {"lladdr", "lladdress"} and _looks_like_mac(tokens[index + 1]):
            mac = tokens[index + 1].lower()
            break
    return PresenceEvent(raw=text, kind=kind, address=address, mac=mac)


def _looks_like_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


def _looks_like_mac(value: str) -> bool:
    parts = value.split(":")
    return len(parts) == 6 and all(
        len(part) == 2 and all(c in "0123456789abcdefABCDEF" for c in part)
        for part in parts
    )


class PresenceMonitor:
    """Watch kernel neighbor and network-state notifications without root."""

    def __init__(self, callback: Callable[[PresenceEvent], None]) -> None:
        self.callback = callback
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._socket: RtnetlinkEventSocket | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> bool:
        if self.running:
            return True
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="netfather-rtnetlink-events", daemon=True
        )
        self._thread.start()
        return True

    def stop(self) -> None:
        """Stop the event reader and wait for its socket/thread to be released."""
        self._stop.set()
        monitor = self._socket
        if monitor is not None:
            monitor.close()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join()
            self._thread = None
            self._socket = None

    def _dispatch(self, message) -> None:
        if message.message_type in {RTM_NEWNEIGH, RTM_DELNEIGH}:
            neighbor = parse_neighbor(message)
            if neighbor is None:
                return
            if neighbor.deleted or neighbor.state & NUD_FAILED:
                kind = "removed"
            elif neighbor.confirms_presence:
                kind = "added"
            else:
                kind = "changed"
            event = PresenceEvent(
                raw=f"{neighbor.interface or neighbor.interface_index} {neighbor.address} {neighbor.state_name}",
                kind=kind,
                address=neighbor.address,
                mac=neighbor.mac,
            )
        elif message.message_type in _NETWORK_CHANGE_TYPES:
            event = PresenceEvent(
                raw=f"rtnetlink network change {message.message_type}",
                kind="changed",
            )
        else:
            return
        try:
            self.callback(event)
        except Exception:
            log.exception("Presence callback failed")

    def _run(self) -> None:
        monitor = RtnetlinkEventSocket()
        try:
            monitor.open()
            self._socket = monitor
            while not self._stop.is_set():
                for message in monitor.receive(timeout=0.5):
                    if self._stop.is_set():
                        break
                    self._dispatch(message)
        except OSError:
            if not self._stop.is_set():
                log.exception("Unable to monitor rtnetlink notifications")
        finally:
            monitor.close()
            self._socket = None
