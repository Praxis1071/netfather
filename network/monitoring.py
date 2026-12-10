"""GTK-independent live local-network monitoring controller."""
from __future__ import annotations

import ipaddress
import queue
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

from core.i18n import tr
from network.discovery import IPv4DiscoveryWorker, ProbeSummary
from network.interface import NetworkStatus, _network_status_from_snapshot
from network.rtnetlink import (
    AF_INET,
    AF_INET6,
    IFA_F_DADFAILED,
    IFA_F_DEPRECATED,
    IFA_F_TENTATIVE,
    NUD_FAILED,
    NUD_INCOMPLETE,
    NTF_PROXY,
    NLMSG_OVERRUN,
    NeighborInfo,
    NetlinkMessage,
    NetlinkSnapshot,
    RTM_DELNEIGH,
    RTM_NEWNEIGH,
    RTM_NEWLINK,
    RTM_DELLINK,
    RTM_NEWADDR,
    RTM_DELADDR,
    RTM_NEWROUTE,
    RTM_DELROUTE,
    RtnetlinkClient,
    RtnetlinkEventSocket,
    parse_neighbor,
)


@dataclass(frozen=True, slots=True)
class MonitoredDevice:
    """One locally observed device, grouped by interface and link-layer identity."""

    key: str
    addresses: tuple[str, ...]
    mac: str | None
    interface: str | None
    state: str
    status: str
    last_seen: datetime | None
    hostname: str | None = None

    @property
    def ip(self) -> str | None:
        return next(
            (address for address in self.addresses if ":" not in address),
            self.addresses[0] if self.addresses else None,
        )

    @property
    def label(self) -> str:
        if self.hostname:
            return self.hostname.removesuffix(".local")
        if self.ip:
            suffix = self.ip.rsplit(".", 1)[-1] if "." in self.ip else self.ip.split(":")[-1]
            return tr("Device {v0}", v0=suffix)
        return tr("Unknown device")


@dataclass(frozen=True, slots=True)
class MonitoringSnapshot:
    """Immutable, UI-independent view of one monitoring cycle."""

    captured_at: datetime
    network: NetworkStatus
    devices: tuple[MonitoredDevice, ...] = ()
    error: str | None = None
    warnings: tuple[str, ...] = ()
    event_monitoring: bool = False

    @property
    def online_count(self) -> int:
        return sum(device.status == "online" for device in self.devices)

    @property
    def offline_count(self) -> int:
        return sum(device.status == "offline" for device in self.devices)

    @property
    def unknown_count(self) -> int:
        return sum(device.status == "unknown" for device in self.devices)


@dataclass
class _DeviceRecord:
    key: str
    interface_index: int
    interface: str | None
    mac: str | None
    addresses: set[str] = field(default_factory=set)
    state: str = "UNKNOWN"
    status: str = "unknown"
    last_seen_monotonic: float | None = None
    last_seen: datetime | None = None
    hostname: str | None = None


_NETWORK_CHANGE_TYPES = {
    RTM_NEWLINK, RTM_DELLINK, RTM_NEWADDR, RTM_DELADDR,
    RTM_NEWROUTE, RTM_DELROUTE,
}


def _discovery_interface_addresses(snapshot, network: NetworkStatus, interface_index: int | None):
    """Select usable source addresses for IPv4 and link-local IPv6 discovery."""
    if interface_index is None:
        return None, None, None, None

    ipv4_local_ip: str | None = None
    ipv4_prefix: int | None = None
    ipv4_gateway: str | None = None
    ipv6_local_ip: str | None = None
    excluded_flags = IFA_F_TENTATIVE | IFA_F_DADFAILED | IFA_F_DEPRECATED

    if network.local_ip:
        try:
            local = ipaddress.ip_address(network.local_ip.split("%", 1)[0])
            if isinstance(local, ipaddress.IPv4Address):
                ipv4_local_ip = str(local)
                ipv4_prefix = network.prefix_length
            elif local.is_link_local:
                ipv6_local_ip = str(local)
        except ValueError:
            pass

    if network.gateway:
        try:
            gateway = ipaddress.ip_address(network.gateway.split("%", 1)[0])
            if isinstance(gateway, ipaddress.IPv4Address):
                ipv4_gateway = str(gateway)
        except ValueError:
            pass

    for address in snapshot.addresses:
        if address.interface_index != interface_index or address.flags & excluded_flags:
            continue
        try:
            if address.family == AF_INET:
                parsed = ipaddress.IPv4Address(address.address)
                if not parsed.is_unspecified and (
                    ipv4_local_ip is None or ipv4_prefix is None
                ):
                    if ipv4_local_ip is None:
                        ipv4_local_ip = str(parsed)
                    if ipv4_prefix is None and str(parsed) == ipv4_local_ip:
                        ipv4_prefix = address.prefix_length
            elif address.family == AF_INET6 and ipv6_local_ip is None:
                parsed = ipaddress.IPv6Address(address.address)
                if parsed.is_link_local:
                    ipv6_local_ip = str(parsed)
        except ValueError:
            continue

    if ipv4_gateway is None:
        for route in snapshot.default_routes:
            if (
                route.interface_index == interface_index
                and route.family == AF_INET
                and route.gateway
            ):
                try:
                    ipv4_gateway = str(ipaddress.IPv4Address(route.gateway))
                    break
                except ipaddress.AddressValueError:
                    continue

    if ipv4_local_ip is None or ipv4_prefix is None:
        ipv4_local_ip = None
        ipv4_prefix = None
        ipv4_gateway = None
    return ipv4_local_ip, ipv4_prefix, ipv4_gateway, ipv6_local_ip


class MonitoringController:
    """Own the rtnetlink sources, reconciliation and presence state.

    The controller contains no GTK, database, NetworkManager or subprocess
    dependency. It can be started/stopped repeatedly and publishes immutable
    snapshots from its worker thread; GUI consumers must marshal callbacks to
    their toolkit's main context.
    """

    def __init__(
        self,
        *,
        interval_seconds: float = 10.0,
        offline_after_seconds: float = 45.0,
        on_snapshot: Callable[[MonitoringSnapshot], None] | None = None,
        client_factory: Callable[[], RtnetlinkClient] = RtnetlinkClient,
        event_socket_factory: Callable[[], RtnetlinkEventSocket] = RtnetlinkEventSocket,
    ) -> None:
        if interval_seconds <= 0 or offline_after_seconds <= 0:
            raise ValueError("monitoring intervals must be positive")
        self.interval_seconds = interval_seconds
        self.offline_after_seconds = offline_after_seconds
        self.client_factory = client_factory
        self.event_socket_factory = event_socket_factory
        self._listeners: list[Callable[[MonitoringSnapshot], None]] = []
        if on_snapshot is not None:
            self._listeners.append(on_snapshot)
        self._listeners_lock = threading.RLock()
        self._lifecycle_lock = threading.Lock()
        self._records: dict[str, _DeviceRecord] = {}
        self._context: tuple[str | None, int | None, str | None, str | None] | None = None
        self._active_interface: str | None = None
        self._active_interface_index: int | None = None
        self._interface_names: dict[int, str] = {}
        self._snapshot: MonitoringSnapshot | None = None
        self._stop = threading.Event()
        self._refresh = threading.Event()
        self._thread: threading.Thread | None = None
        self._event_socket: RtnetlinkEventSocket | None = None
        self._state_lock = threading.RLock()
        self._warnings: tuple[str, ...] = ()
        self._discovery_warning: str | None = None
        self._discovery_context_token: object | None = None
        self._discovery_results: queue.SimpleQueue = queue.SimpleQueue()
        self._discovery_worker = IPv4DiscoveryWorker(self._queue_discovery_result)

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def snapshot(self) -> MonitoringSnapshot | None:
        with self._state_lock:
            return self._snapshot

    def subscribe(self, callback: Callable[[MonitoringSnapshot], None]) -> Callable[[], None]:
        with self._listeners_lock:
            self._listeners.append(callback)

        def unsubscribe() -> None:
            with self._listeners_lock:
                try:
                    self._listeners.remove(callback)
                except ValueError:
                    pass

        return unsubscribe

    def start(self) -> None:
        # Serialize lifecycle operations so a concurrent restart cannot race
        # with the previous worker's final cleanup.
        with self._lifecycle_lock:
            with self._state_lock:
                if self.running:
                    return
                self._stop.clear()
                self._refresh.clear()
                self._thread = threading.Thread(
                    target=self._run, name="netfather-monitoring", daemon=True
                )
                # Start the auxiliary worker before the monitor can publish
                # its first snapshot; a listener may stop the controller
                # immediately from that first callback.
                self._discovery_worker.start()
                try:
                    self._thread.start()
                except Exception:
                    self._discovery_worker.stop()
                    self._thread = None
                    raise

    def _clear_session_state(self) -> None:
        # This also runs from the worker's finally block when a snapshot
        # listener requests stop from that same worker thread.
        with self._state_lock:
            self._event_socket = None
            self._records.clear()
            self._context = None
            self._active_interface = None
            self._active_interface_index = None
            self._interface_names.clear()
            self._snapshot = None
            self._warnings = ()
            self._discovery_warning = None
            self._discovery_context_token = None
            while True:
                try:
                    self._discovery_results.get_nowait()
                except queue.Empty:
                    break

    @staticmethod
    def _close_event_socket(event_socket: RtnetlinkEventSocket) -> None:
        try:
            event_socket.close()
        except OSError as exc:
            # Cleanup must continue even if the kernel reports a close error.
            import logging
            logging.getLogger("netfather.monitoring").warning(
                "Unable to close rtnetlink event socket: %s", exc
            )

    def stop(self) -> None:
        with self._lifecycle_lock:
            self._stop.set()
            self._refresh.set()
            self._discovery_worker.stop()
            event_socket = self._event_socket
            if event_socket is not None:
                self._close_event_socket(event_socket)
            thread = self._thread
            if thread is threading.current_thread():
                # Joining the current thread would deadlock. _run() performs
                # the same session cleanup from its finally block instead.
                return
            if thread is not None:
                thread.join()
            self._clear_session_state()
            with self._state_lock:
                self._thread = None

    def refresh_now(self) -> None:
        if self.running:
            self._refresh.set()

    def _publish(self, snapshot: MonitoringSnapshot) -> None:
        with self._state_lock:
            self._snapshot = snapshot
        with self._listeners_lock:
            listeners = tuple(self._listeners)
        for callback in listeners:
            try:
                callback(snapshot)
            except Exception:
                # A UI observer must not terminate the kernel event reader.
                import logging
                logging.getLogger("netfather.monitoring").exception(
                    "Monitoring snapshot listener failed"
                )

    def _device_key(self, neighbor: NeighborInfo) -> str:
        identity = neighbor.mac or neighbor.address
        return f"{neighbor.interface_index}:{identity.lower()}"

    def _apply_neighbor(self, neighbor: NeighborInfo, now: float) -> None:
        # Proxy ARP/NDP entries represent addresses answered on behalf of
        # another host, not a device observed on this local network.
        if neighbor.flags & NTF_PROXY:
            return
        key = self._device_key(neighbor)
        address_key = f"{neighbor.interface_index}:{neighbor.address.lower()}"
        record = self._records.get(key)

        if neighbor.deleted:
            # RTM_DELNEIGH removes the address-to-link-layer mapping. Resolve
            # the current owner by interface + protocol address, not lladdr.
            matches = [
                item for item in self._records.values()
                if item.interface_index == neighbor.interface_index
                and neighbor.address in item.addresses
            ]
            if len(matches) != 1:
                return
            record = matches[0]
            record.addresses.discard(neighbor.address)
            record.state = neighbor.state_name
            if record.last_seen_monotonic is not None:
                age = now - record.last_seen_monotonic
                if age <= self.offline_after_seconds:
                    record.status = "online"
                elif record.state == "FAILED":
                    record.status = "offline"
                else:
                    record.status = "unknown"
            else:
                record.status = "unknown"
            return

        if neighbor.mac is None:
            # A neighbor update may omit lladdr. Reuse the known MAC identity
            # only when the address maps to one unambiguous record.
            matches = [
                item for item in self._records.values()
                if item.interface_index == neighbor.interface_index
                and neighbor.address in item.addresses
            ]
            if len(matches) > 1:
                # Conflicting historical identities are not enough evidence
                # to attach this event to any one device.
                return
            if len(matches) == 1:
                record = matches[0]
                key = record.key
        elif (
            address_key != key
            and not neighbor.state & (NUD_FAILED | NUD_INCOMPLETE)
        ):
            # Promote an IP-only record when the kernel later supplies lladdr,
            # or merge it into an already-known record for that MAC.
            address_record = self._records.get(address_key)
            if address_record is not None and address_record.mac is None:
                self._records.pop(address_key)
                if record is None:
                    address_record.key = key
                    address_record.mac = neighbor.mac
                    self._records[key] = address_record
                    record = address_record
                else:
                    record.addresses.update(address_record.addresses)
                    if (
                        address_record.last_seen_monotonic is not None
                        and (
                            record.last_seen_monotonic is None
                            or address_record.last_seen_monotonic > record.last_seen_monotonic
                        )
                    ):
                        record.last_seen_monotonic = address_record.last_seen_monotonic
                        record.last_seen = address_record.last_seen

            # A kernel neighbor entry is keyed by protocol address + interface,
            # not by a physical device identity. If that mapping changes MAC,
            # move this address away from its previous MAC record without
            # merging the two identities.
            for previous_key, previous_record in tuple(self._records.items()):
                if (
                    previous_key != key
                    and previous_record.interface_index == neighbor.interface_index
                    and neighbor.address in previous_record.addresses
                ):
                    previous_record.addresses.discard(neighbor.address)
                    if not previous_record.addresses:
                        self._records.pop(previous_key, None)

        if record is None:
            # A deletion or failed/incomplete cache entry is not evidence that
            # an otherwise unknown device should be added to the live map.
            if neighbor.deleted or neighbor.state & (NUD_FAILED | NUD_INCOMPLETE):
                return
            record = _DeviceRecord(
                key=key,
                interface_index=neighbor.interface_index,
                interface=neighbor.interface,
                mac=neighbor.mac,
            )
            self._records[key] = record
        record.interface = neighbor.interface or record.interface
        record.mac = neighbor.mac or record.mac
        if not neighbor.state & (NUD_FAILED | NUD_INCOMPLETE):
            record.addresses.add(neighbor.address)
        record.state = neighbor.state_name
        if neighbor.confirms_presence and not neighbor.deleted:
            record.last_seen_monotonic = now
            record.last_seen = datetime.now(timezone.utc)
            record.status = "online"
        elif record.last_seen_monotonic is not None:
            age = now - record.last_seen_monotonic
            if age <= self.offline_after_seconds:
                record.status = "online"
            elif record.state == "FAILED":
                record.status = "offline"
            else:
                # A stale or deleted cache entry is not proof of disconnection.
                record.status = "unknown"
        else:
            record.status = "unknown"

    def _age_records(self, now: float) -> None:
        for record in self._records.values():
            if record.last_seen_monotonic is None:
                record.status = "unknown"
            elif now - record.last_seen_monotonic <= self.offline_after_seconds:
                record.status = "online"
            elif record.state == "FAILED":
                record.status = "offline"
            else:
                record.status = "unknown"

    def _context_for(
        self, network: NetworkStatus, interface_index: int | None = None
    ) -> tuple[str | None, int | None, str | None, str | None]:
        subnet = None
        if network.local_ip and network.prefix_length is not None:
            try:
                subnet = str(ipaddress.ip_interface(
                    f"{network.local_ip}/{network.prefix_length}"
                ).network)
            except ValueError:
                subnet = network.local_ip
        return (network.interface, interface_index, subnet, network.gateway)

    def _reconcile(self) -> None:
        previous = self.snapshot
        try:
            kernel_snapshot = self.client_factory().get_snapshot()
            network = _network_status_from_snapshot(kernel_snapshot)
        except (OSError, ValueError) as exc:
            network = previous.network if previous else NetworkStatus()
            devices = self._make_snapshot(network).devices
            self._publish(MonitoringSnapshot(
                captured_at=datetime.now(timezone.utc),
                network=network,
                devices=devices,
                error=str(exc),
                warnings=self._snapshot_warnings(),
                event_monitoring=self._event_socket is not None,
            ))
            return
        active_interface_index = next((
            address.interface_index
            for address in kernel_snapshot.addresses
            if address.address == network.local_ip
            and (network.interface is None or address.interface == network.interface)
        ), None)
        context = self._context_for(network, active_interface_index)
        if self._context is not None and context != self._context:
            # Do not carry device presence from a previous local network into
            # the new one. The first snapshot establishes the initial context.
            self._records.clear()
        self._context = context
        (
            ipv4_local_ip,
            ipv4_prefix,
            ipv4_gateway,
            ipv6_local_ip,
        ) = _discovery_interface_addresses(
            kernel_snapshot, network, active_interface_index
        )
        discovery_token = (
            context,
            ipv4_local_ip,
            ipv4_prefix,
            ipv4_gateway,
            ipv6_local_ip,
            active_interface_index,
        )
        self._discovery_context_token = discovery_token
        self._discovery_worker.set_context(
            ipv4_local_ip,
            ipv4_prefix,
            ipv4_gateway,
            discovery_token,
            ipv6_local_ip=ipv6_local_ip,
            interface_index=active_interface_index,
        )
        self._active_interface = network.interface
        self._active_interface_index = active_interface_index
        self._interface_names = {
            link.interface_index: link.name
            for link in kernel_snapshot.links
            if link.name
        }
        now = time.monotonic()
        for neighbor in kernel_snapshot.neighbors:
            if (
                not neighbor.deleted
                and self._active_interface_index is not None
                and neighbor.interface_index == self._active_interface_index
            ):
                self._apply_neighbor(neighbor, now)
        self._age_records(now)
        self._publish(self._make_snapshot(network))

    def _queue_discovery_result(
        self, context: object, summary: ProbeSummary | None, error: str | None
    ) -> None:
        self._discovery_results.put((context, summary, error))

    def _apply_probe_result(self, address: str, now: float) -> None:
        if self._active_interface_index is None:
            return
        matches = [
            record for record in self._records.values()
            if record.interface_index == self._active_interface_index
            and address in record.addresses
        ]
        if len(matches) > 1:
            return
        if matches:
            record = matches[0]
        else:
            key = f"{self._active_interface_index}:{address.lower()}"
            record = self._records.get(key)
            if record is None:
                record = _DeviceRecord(
                    key=key,
                    interface_index=self._active_interface_index,
                    interface=self._active_interface,
                    mac=None,
                )
                self._records[key] = record
        record.addresses.add(address)
        if record.state in {"UNKNOWN", "FAILED"}:
            record.state = "ICMP_ECHO_REPLY"
        record.last_seen_monotonic = now
        record.last_seen = datetime.now(timezone.utc)
        record.status = "online"

    def _apply_hostname_result(self, address: str, hostname: str) -> None:
        if self._active_interface_index is None:
            return
        try:
            normalized_address = str(ipaddress.ip_address(address))
        except ValueError:
            return
        normalized_hostname = hostname.strip().rstrip(".").lower()
        if (
            not normalized_hostname
            or len(normalized_hostname) > 253
            or any(ord(char) < 32 or ord(char) == 127 for char in normalized_hostname)
        ):
            return
        matches = [
            record for record in self._records.values()
            if record.interface_index == self._active_interface_index
            and normalized_address in record.addresses
        ]
        if len(matches) != 1:
            return
        record = matches[0]
        if record.hostname is None or record.hostname == normalized_hostname:
            record.hostname = normalized_hostname

    def _drain_discovery_results(self) -> None:
        changed = False
        while True:
            try:
                token, summary, error = self._discovery_results.get_nowait()
            except queue.Empty:
                break
            if token != self._discovery_context_token:
                continue
            if error:
                self._discovery_warning = tr("Active IPv4 discovery unavailable: {v0}", v0=error)
                changed = True
            elif summary is None:
                self._discovery_warning = tr("IPv4 discovery skipped: subnet exceeds the safe target limit.")
                changed = True
            else:
                self._discovery_warning = "; ".join(summary.warnings) if summary.warnings else None
                now = time.monotonic()
                for neighbor in summary.neighbors:
                    if neighbor.interface_index == self._active_interface_index:
                        self._apply_neighbor(neighbor, now)
                for address in summary.responsive:
                    self._apply_probe_result(address, now)
                for address, hostname in summary.hostnames:
                    self._apply_hostname_result(address, hostname)
                self._age_records(now)
                changed = True
        if changed:
            previous = self.snapshot
            network = previous.network if previous else NetworkStatus()
            self._publish(self._make_snapshot(network))

    def _snapshot_warnings(self) -> tuple[str, ...]:
        if self._discovery_warning:
            return self._warnings + (self._discovery_warning,)
        return self._warnings

    def _make_snapshot(self, network: NetworkStatus, error: str | None = None) -> MonitoringSnapshot:
        devices = tuple(sorted(
            (
                MonitoredDevice(
                    key=record.key,
                    addresses=tuple(sorted(record.addresses)),
                    mac=record.mac,
                    interface=record.interface,
                    state=record.state,
                    status=record.status,
                    last_seen=record.last_seen,
                    hostname=record.hostname,
                )
                for record in self._records.values()
            ),
            key=lambda item: (item.status != "online", item.ip or "", item.key),
        ))
        return MonitoringSnapshot(
            captured_at=datetime.now(timezone.utc),
            network=network,
            devices=devices,
            error=error,
            warnings=self._snapshot_warnings(),
            event_monitoring=self._event_socket is not None,
        )

    def _handle_event(self, message: NetlinkMessage) -> None:
        if message.message_type == NLMSG_OVERRUN:
            self._refresh.set()
        elif message.message_type in {RTM_NEWNEIGH, RTM_DELNEIGH}:
            neighbor = parse_neighbor(message, self._interface_names)
            if neighbor is not None:
                if (
                    self._active_interface_index is None
                    or neighbor.interface_index != self._active_interface_index
                ):
                    return
                self._apply_neighbor(neighbor, time.monotonic())
                previous = self.snapshot
                network = previous.network if previous else NetworkStatus()
                self._age_records(time.monotonic())
                self._publish(self._make_snapshot(network))
        elif message.message_type in _NETWORK_CHANGE_TYPES:
            self._refresh.set()

    def _run(self) -> None:
        event_socket = None
        try:
            try:
                # Socket construction itself may fail (for example, when the
                # kernel cannot allocate another descriptor). Keep it inside
                # the fallback boundary so periodic snapshots still work.
                event_socket = self.event_socket_factory()
                event_socket.open()
                self._event_socket = event_socket
                self._warnings = ()
            except OSError as exc:
                if event_socket is not None:
                    self._close_event_socket(event_socket)
                event_socket = None
                self._event_socket = None
                self._warnings = (
                    f"Kernel event subscription unavailable; periodic snapshots remain active: {exc}",
                )

            self._reconcile()
            next_reconcile = time.monotonic() + self.interval_seconds
            while not self._stop.is_set():
                if event_socket is not None:
                    try:
                        for message in event_socket.receive(timeout=0.5):
                            if self._stop.is_set():
                                break
                            self._handle_event(message)
                    except (OSError, ValueError) as exc:
                        if not self._stop.is_set():
                            self._warnings = (
                                f"Kernel event stream interrupted; periodic snapshots remain active: {exc}",
                            )
                        self._close_event_socket(event_socket)
                        event_socket = None
                        self._event_socket = None
                        self._refresh.set()
                else:
                    self._stop.wait(0.5)

                now = time.monotonic()
                if self._refresh.is_set() or now >= next_reconcile:
                    self._refresh.clear()
                    if self._stop.is_set():
                        break
                    self._reconcile()
                    next_reconcile = time.monotonic() + self.interval_seconds
                # Reconcile network/interface changes before applying queued
                # discovery results, especially DHCP address changes within
                # the same subnet where the record context itself is stable.
                if not self._stop.is_set():
                    self._drain_discovery_results()
        finally:
            self._discovery_worker.stop()
            try:
                if event_socket is not None:
                    self._close_event_socket(event_socket)
            finally:
                self._event_socket = None
                if self._stop.is_set():
                    self._clear_session_state()
