"""Bounded local-network discovery using unprivileged Linux ping sockets.

IPv4 address sweeps, IPv6 link-local multicast probes, and standard mDNS/SSDP/
WS-Discovery requests complement the passive rtnetlink neighbor monitor.
No raw sockets, privileged operations, or IPv6 prefix enumeration are used.
"""
from __future__ import annotations

import ipaddress
import select
import socket
import struct
import threading
import time
from dataclasses import dataclass
from typing import Callable, Iterable

from network.protocol_discovery import (
    ServiceDiscoverySummary,
    discover_ipv4_services,
    discover_ipv6_services,
)
from network.rtnetlink import AF_INET, NTF_PROXY, NUD_REACHABLE, NeighborInfo, RtnetlinkClient


DEFAULT_MAX_TARGETS = 4096
DEFAULT_PROBE_TIMEOUT = 0.8
DEFAULT_MAX_IN_FLIGHT = 64
DEFAULT_PROBES_PER_SECOND = 64


@dataclass(frozen=True, slots=True)
class IPv4DiscoveryPlan:
    network: ipaddress.IPv4Network | None
    targets: tuple[str, ...] = ()
    skipped_reason: str | None = None

    @property
    def target_count(self) -> int:
        return len(self.targets)

    @property
    def enabled(self) -> bool:
        return self.network is not None and self.skipped_reason is None


@dataclass(frozen=True, slots=True)
class ProbeSummary:
    """Positive evidence from bounded ICMP and local service discovery."""

    responsive: tuple[str, ...]
    attempted: int
    cancelled: bool = False
    warnings: tuple[str, ...] = ()
    hostnames: tuple[tuple[str, str], ...] = ()
    neighbors: tuple[NeighborInfo, ...] = ()


class ProbeUnavailable(OSError):
    """The current runtime cannot create an unprivileged ICMP ping socket."""


def plan_ipv4_discovery(
    local_ip: str,
    prefix_length: int,
    gateway: str | None = None,
    *,
    max_targets: int = DEFAULT_MAX_TARGETS,
) -> IPv4DiscoveryPlan:
    """Plan probes for only the directly connected IPv4 subnet."""
    if max_targets < 1:
        raise ValueError("max_targets must be positive")
    try:
        interface = ipaddress.ip_interface(f"{local_ip}/{prefix_length}")
    except ValueError as exc:
        raise ValueError("invalid local IPv4 interface") from exc
    if not isinstance(interface, ipaddress.IPv4Interface):
        raise ValueError("IPv4 discovery requires an IPv4 address")
    address = interface.ip
    network = interface.network
    if address.is_unspecified or address.is_multicast or address.is_loopback:
        return IPv4DiscoveryPlan(network, skipped_reason="unsupported-local-address")
    if network.num_addresses > max_targets + 2:
        return IPv4DiscoveryPlan(network, skipped_reason="subnet-exceeds-target-limit")

    excluded = {address}
    if gateway:
        try:
            gateway_address = ipaddress.ip_address(gateway)
        except ValueError as exc:
            raise ValueError("invalid gateway address") from exc
        if not isinstance(gateway_address, ipaddress.IPv4Address):
            raise ValueError("gateway address family does not match IPv4 subnet")
        if gateway_address in network:
            excluded.add(gateway_address)

    targets = tuple(
        str(candidate) for candidate in network.hosts() if candidate not in excluded
    )
    if len(targets) > max_targets:
        return IPv4DiscoveryPlan(network, skipped_reason="subnet-exceeds-target-limit")
    return IPv4DiscoveryPlan(network, targets=targets)


def build_echo_request(sequence: int) -> bytes:
    """Build the ICMP header consumed by Linux ping sockets.

    The kernel supplies the socket identifier and checksum. The caller owns
    the sequence field, which is used to correlate replies with targets.
    """
    if not 0 <= sequence <= 0xFFFF:
        raise ValueError("ICMP sequence must fit in 16 bits")
    return struct.pack("!BBHHH", 8, 0, 0, 0, sequence)


def parse_echo_reply(
    packet: bytes, source_ip: str, outstanding: dict[int, str]
) -> str | None:
    """Return a target only for a matching IPv4 Echo Reply and sequence."""
    if len(packet) < 8:
        return None
    try:
        ipaddress.IPv4Address(source_ip)
    except ipaddress.AddressValueError:
        return None
    message_type, code, _checksum, _identifier, sequence = struct.unpack(
        "!BBHHH", packet[:8]
    )
    if message_type != 0 or code != 0:
        return None
    target = outstanding.get(sequence)
    if target != source_ip:
        return None
    return target


def create_ping_socket(local_ip: str) -> socket.socket:
    """Create and bind a nonblocking unprivileged Linux IPv4 ping socket."""
    try:
        probe_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)
        probe_socket.setblocking(False)
        probe_socket.bind((local_ip, 0))
        return probe_socket
    except OSError as exc:
        try:
            probe_socket.close()
        except (UnboundLocalError, OSError):
            pass
        raise ProbeUnavailable(
            "Unprivileged ICMP ping sockets are unavailable in this environment"
        ) from exc


def probe_ipv4_targets(
    local_ip: str,
    targets: Iterable[str],
    *,
    timeout: float = DEFAULT_PROBE_TIMEOUT,
    max_in_flight: int = DEFAULT_MAX_IN_FLIGHT,
    probes_per_second: float = DEFAULT_PROBES_PER_SECOND,
    stop_event: threading.Event | None = None,
    socket_factory: Callable[[str], socket.socket] = create_ping_socket,
    select_fn: Callable = select.select,
    monotonic: Callable[[], float] = time.monotonic,
) -> ProbeSummary:
    """Probe bounded IPv4 targets with rate/concurrency limits and cancellation.

    A timeout is deliberately not returned as negative host-presence evidence.
    """
    if timeout <= 0 or max_in_flight < 1 or probes_per_second <= 0:
        raise ValueError("probe limits must be positive")
    target_list = tuple(dict.fromkeys(str(ipaddress.IPv4Address(item)) for item in targets))
    if not target_list:
        return ProbeSummary((), 0)
    cancelled = stop_event or threading.Event()
    responsive: set[str] = set()
    outstanding: dict[int, tuple[str, float]] = {}
    sequence_targets: dict[int, str] = {}
    next_target = 0
    next_send = monotonic()
    send_interval = 1.0 / probes_per_second
    sequence = 0
    attempted = 0

    probe_socket = socket_factory(local_ip)
    try:
        while (next_target < len(target_list) or outstanding) and not cancelled.is_set():
            now = monotonic()
            while (
                next_target < len(target_list)
                and len(outstanding) < max_in_flight
                and now >= next_send
                and not cancelled.is_set()
            ):
                target = target_list[next_target]
                next_target += 1
                current_sequence = sequence
                sequence = (sequence + 1) & 0xFFFF
                while current_sequence in sequence_targets:
                    current_sequence = sequence
                    sequence = (sequence + 1) & 0xFFFF
                try:
                    probe_socket.sendto(build_echo_request(current_sequence), (target, 0))
                except OSError:
                    # Local route/neighbor errors are not proof that the host is offline.
                    next_send = monotonic() + send_interval
                    continue
                sent_at = monotonic()
                outstanding[current_sequence] = (target, sent_at + timeout)
                sequence_targets[current_sequence] = target
                attempted += 1
                next_send = sent_at + send_interval
                now = sent_at

            now = monotonic()
            expired = [
                seq for seq, (_target, deadline) in outstanding.items()
                if deadline <= now
            ]
            for seq in expired:
                outstanding.pop(seq, None)
                sequence_targets.pop(seq, None)

            if not outstanding:
                if next_target < len(target_list):
                    cancelled.wait(max(0.0, min(next_send - monotonic(), 0.05)))
                continue

            deadline = min(item[1] for item in outstanding.values())
            wait_for = max(0.0, min(deadline - now, 0.05))
            readable, _writable, _errors = select_fn([probe_socket], [], [], wait_for)
            if not readable:
                continue
            while True:
                try:
                    packet, address = probe_socket.recvfrom(2048)
                except BlockingIOError:
                    break
                except OSError:
                    break
                source = address[0]
                sequence_targets_now = {
                    seq: target for seq, (target, _deadline) in outstanding.items()
                }
                matched = parse_echo_reply(packet, source, sequence_targets_now)
                if matched is None:
                    continue
                _seq = struct.unpack("!H", packet[6:8])[0]
                outstanding.pop(_seq, None)
                sequence_targets.pop(_seq, None)
                responsive.add(matched)
    finally:
        probe_socket.close()

    return ProbeSummary(
        responsive=tuple(sorted(responsive, key=lambda value: int(ipaddress.IPv4Address(value)))),
        attempted=attempted,
        cancelled=cancelled.is_set(),
    )


def collect_ipv4_neighbors(
    interface_index: int,
    targets: Iterable[str],
    *,
    client_factory: Callable[[], RtnetlinkClient] = RtnetlinkClient,
) -> tuple[NeighborInfo, ...]:
    """Collect ARP resolutions triggered by the active IPv4 sweep.

    Linux resolves the Ethernet neighbor before delivering an ICMP Echo
    Request. A host may ignore ICMP while still answering ARP, so a fresh
    NUD_REACHABLE neighbor is positive LAN-presence evidence without an Echo
    Reply. This reads rtnetlink; it does not require AF_PACKET, CAP_NET_RAW,
    root, or system capability changes.
    """
    if interface_index < 1:
        return ()
    target_set = {str(ipaddress.IPv4Address(item)) for item in targets}
    if not target_set:
        return ()
    snapshot = client_factory().get_snapshot()
    found = {
        (neighbor.address, neighbor.mac): neighbor
        for neighbor in snapshot.neighbors
        if neighbor.family == AF_INET
        and neighbor.interface_index == interface_index
        and neighbor.address in target_set
        and neighbor.state == NUD_REACHABLE
        and not neighbor.deleted
        and not neighbor.flags & NTF_PROXY
    }
    return tuple(sorted(found.values(), key=lambda item: int(ipaddress.IPv4Address(item.address))))


def build_ipv6_echo_request(sequence: int) -> bytes:
    """Build an ICMPv6 Echo Request header for a Linux ping datagram socket."""
    if not 0 <= sequence <= 0xFFFF:
        raise ValueError("ICMPv6 sequence must fit in 16 bits")
    return struct.pack("!BBHHH", 128, 0, 0, 0, sequence)


def parse_ipv6_echo_reply(
    packet: bytes,
    source_ip: str,
    ancillary: Iterable[tuple[int, int, bytes]],
    sequence: int,
    interface_index: int,
    *,
    local_ip: str | None = None,
) -> str | None:
    """Accept only a matching Echo Reply received on the selected interface."""
    if len(packet) < 8:
        return None
    message_type, code, _checksum, _identifier, received_sequence = struct.unpack(
        "!BBHHH", packet[:8]
    )
    if message_type != 129 or code != 0 or received_sequence != sequence:
        return None
    try:
        source = ipaddress.IPv6Address(source_ip.split("%", 1)[0])
        local = ipaddress.IPv6Address(local_ip) if local_ip else None
    except ipaddress.AddressValueError:
        return None
    if source.is_unspecified or source.is_multicast or source.is_loopback:
        return None
    if local is not None and source == local:
        return None

    packet_info_type = getattr(socket, "IPV6_PKTINFO", None)
    received_interface = None
    for level, kind, data in ancillary:
        if (
            level == socket.IPPROTO_IPV6
            and packet_info_type is not None
            and kind == packet_info_type
            and len(data) >= 20
        ):
            _destination, received_interface = struct.unpack("=16sI", data[:20])
            break
    if received_interface != interface_index:
        return None
    return str(source)


def probe_ipv6_all_nodes(
    local_ipv6: str,
    interface_index: int,
    *,
    timeout: float = 1.0,
    stop_event: threading.Event | None = None,
    socket_factory: Callable = socket.socket,
    select_fn: Callable = select.select,
    monotonic: Callable[[], float] = time.monotonic,
) -> tuple[str, ...]:
    """Best-effort ICMPv6 Echo to ff02::1; never enumerate an IPv6 prefix."""
    if timeout <= 0 or interface_index < 1:
        raise ValueError("IPv6 probe limits and interface index must be positive")
    local = ipaddress.IPv6Address(local_ipv6.split("%", 1)[0])
    if not local.is_link_local:
        raise ValueError("IPv6 all-nodes discovery requires a link-local source address")
    if not hasattr(socket, "IPV6_RECVPKTINFO") or not hasattr(socket, "IPV6_PKTINFO"):
        raise ProbeUnavailable("IPv6 packet interface metadata is unavailable")

    cancelled = stop_event or threading.Event()
    probe_socket = None
    found: set[str] = set()
    try:
        probe_socket = socket_factory(
            socket.AF_INET6, socket.SOCK_DGRAM, socket.IPPROTO_ICMPV6
        )
        probe_socket.setblocking(False)
        probe_socket.setsockopt(
            socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_IF, interface_index
        )
        probe_socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_HOPS, 1)
        probe_socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_RECVPKTINFO, 1)
        probe_socket.bind((str(local), 0, 0, interface_index))

        sequence = int(monotonic() * 1000) & 0xFFFF
        probe_socket.sendto(
            build_ipv6_echo_request(sequence),
            ("ff02::1", 0, 0, interface_index),
        )
        deadline = monotonic() + timeout
        packets = 0
        while not cancelled.is_set() and monotonic() < deadline and packets < 128:
            remaining = deadline - monotonic()
            readable, _writable, _errors = select_fn(
                [probe_socket], [], [], min(0.05, max(0.0, remaining))
            )
            if not readable:
                continue
            try:
                packet, ancillary, flags, sender = probe_socket.recvmsg(
                    2048, socket.CMSG_SPACE(20)
                )
            except BlockingIOError:
                continue
            packets += 1
            if flags & getattr(socket, "MSG_TRUNC", 0):
                continue
            address = parse_ipv6_echo_reply(
                packet,
                sender[0],
                ancillary,
                sequence,
                interface_index,
                local_ip=str(local),
            )
            if address:
                found.add(address)

        return tuple(sorted(
            found, key=lambda value: int(ipaddress.IPv6Address(value))
        ))
    except OSError as exc:
        raise ProbeUnavailable(
            "Unprivileged ICMPv6 ping socket is unavailable on this interface"
        ) from exc
    finally:
        if probe_socket is not None:
            probe_socket.close()


class IPv4DiscoveryWorker:
    """Own a cancellable periodic scan thread, isolated from the GTK/event loop.

    Context tokens are opaque to this class. A changed token cancels the
    in-flight sweep so results from an old interface or DHCP network cannot
    be published into the new monitoring session.
    """

    def __init__(
        self,
        on_result: Callable[[object, ProbeSummary | None, str | None], None],
        *,
        interval_seconds: float = 30.0,
        probe_runner: Callable = probe_ipv4_targets,
        service_runner: Callable = discover_ipv4_services,
        ipv6_probe_runner: Callable = probe_ipv6_all_nodes,
        ipv6_service_runner: Callable = discover_ipv6_services,
        neighbor_runner: Callable = collect_ipv4_neighbors,
    ) -> None:
        if interval_seconds <= 0:
            raise ValueError("discovery interval must be positive")
        self.on_result = on_result
        self.interval_seconds = interval_seconds
        self.probe_runner = probe_runner
        self.service_runner = service_runner
        self.ipv6_probe_runner = ipv6_probe_runner
        self.ipv6_service_runner = ipv6_service_runner
        self.neighbor_runner = neighbor_runner
        self._lock = threading.RLock()
        self._context: tuple[
            str | None, int | None, str | None, object, str | None, int | None
        ] | None = None
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._active_cancel = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def set_context(
        self,
        local_ip: str | None,
        prefix_length: int | None,
        gateway: str | None,
        token: object,
        *,
        ipv6_local_ip: str | None = None,
        interface_index: int | None = None,
    ) -> None:
        has_ipv4 = local_ip is not None and prefix_length is not None
        has_ipv6 = ipv6_local_ip is not None and interface_index is not None
        context = None
        if has_ipv4 or has_ipv6:
            context = (
                local_ip if has_ipv4 else None,
                prefix_length if has_ipv4 else None,
                gateway if has_ipv4 else None,
                token,
                ipv6_local_ip if has_ipv6 else None,
                interface_index if has_ipv6 else None,
            )
        with self._lock:
            if context == self._context:
                return
            self._context = context
            self._active_cancel.set()
            self._wake.set()

    def start(self) -> None:
        with self._lock:
            if self.running:
                return
            self._stop.clear()
            self._wake.set()
            self._thread = threading.Thread(
                target=self._run, name="netfather-local-discovery", daemon=True
            )
            self._thread.start()

    def stop(self) -> None:
        with self._lock:
            self._stop.set()
            self._context = None
            self._active_cancel.set()
            self._wake.set()
            thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join()
        with self._lock:
            if thread is not threading.current_thread():
                self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            with self._lock:
                # Check stop before clearing the wake event. Otherwise a stop
                # arriving after the loop condition but before this lock could
                # be cleared and leave join() waiting forever.
                if self._stop.is_set():
                    break
                # Clearing under the same lock used by set_context avoids
                # losing a context-change wakeup between read and wait.
                self._wake.clear()
                context = self._context
                cancel = threading.Event()
                self._active_cancel = cancel
            if context is None:
                self._wake.wait()
                continue

            (
                local_ip,
                prefix_length,
                gateway,
                token,
                ipv6_local_ip,
                interface_index,
            ) = context
            try:
                plan = None
                if local_ip is not None and prefix_length is not None:
                    plan = plan_ipv4_discovery(local_ip, prefix_length, gateway)

                warnings: list[str] = []
                addresses: set[str] = set()
                hostnames: dict[str, str] = {}
                attempted = 0

                if plan is not None and not plan.enabled:
                    warnings.append(
                        "IPv4 address sweep skipped: "
                        + (plan.skipped_reason or "unsupported network")
                    )

                # Standard IPv4 multicast discovery runs even when an
                # address-by-address sweep is too large or ICMP is unavailable.
                if plan is not None:
                    try:
                        services: ServiceDiscoverySummary = self.service_runner(
                            local_ip, prefix_length, stop_event=cancel
                        )
                        addresses.update(services.addresses)
                        hostnames.update(services.hostnames)
                        warnings.extend(services.warnings)
                    except (OSError, ValueError) as exc:
                        warnings.append(f"Local service discovery unavailable: {exc}")

                # IPv6 is discovered on-link only. Never enumerate an IPv6 prefix.
                if ipv6_local_ip is not None and interface_index is not None:
                    try:
                        ipv6_services: ServiceDiscoverySummary = self.ipv6_service_runner(
                            ipv6_local_ip, interface_index, stop_event=cancel
                        )
                        addresses.update(ipv6_services.addresses)
                        hostnames.update(ipv6_services.hostnames)
                        warnings.extend(ipv6_services.warnings)
                    except (OSError, ValueError) as exc:
                        warnings.append(f"IPv6 service discovery unavailable: {exc}")
                    try:
                        addresses.update(
                            self.ipv6_probe_runner(
                                ipv6_local_ip, interface_index, stop_event=cancel
                            )
                        )
                    except (OSError, ValueError) as exc:
                        warnings.append(f"ICMPv6 discovery unavailable: {exc}")

                if addresses or warnings or hostnames:
                    with self._lock:
                        current = self._context
                    if current == context and not cancel.is_set() and not self._stop.is_set():
                        self.on_result(
                            token,
                            ProbeSummary(
                                responsive=tuple(sorted(
                                    addresses,
                                    key=lambda value: (
                                        ipaddress.ip_address(value).version,
                                        int(ipaddress.ip_address(value)),
                                    ),
                                )),
                                attempted=0,
                                warnings=tuple(dict.fromkeys(warnings)),
                                hostnames=tuple(sorted(hostnames.items())),
                            ),
                            None,
                        )

                if plan is not None and plan.enabled and not cancel.is_set() and not self._stop.is_set():
                    try:
                        probe_summary = self.probe_runner(
                            local_ip, plan.targets, stop_event=cancel
                        )
                        attempted = probe_summary.attempted
                        addresses.update(probe_summary.responsive)
                        warnings.extend(probe_summary.warnings)
                        if not cancel.is_set() and interface_index is not None:
                            try:
                                neighbors = self.neighbor_runner(interface_index, plan.targets)
                            except (OSError, ValueError) as exc:
                                warnings.append(f"ARP neighbor discovery unavailable: {exc}")
                            else:
                                probe_summary = ProbeSummary(
                                    responsive=probe_summary.responsive,
                                    attempted=probe_summary.attempted,
                                    cancelled=probe_summary.cancelled,
                                    warnings=probe_summary.warnings,
                                    hostnames=probe_summary.hostnames,
                                    neighbors=tuple(neighbors),
                                )
                    except (OSError, ValueError) as exc:
                        warnings.append(f"ICMP/ARP discovery unavailable: {exc}")

                    if not cancel.is_set() and not self._stop.is_set():
                        with self._lock:
                            current = self._context
                        if current == context:
                            self.on_result(
                                token,
                                ProbeSummary(
                                    responsive=tuple(sorted(
                                        addresses,
                                        key=lambda value: (
                                            ipaddress.ip_address(value).version,
                                            int(ipaddress.ip_address(value)),
                                        ),
                                    )),
                                    attempted=attempted,
                                    warnings=tuple(dict.fromkeys(warnings)),
                                    hostnames=tuple(sorted(hostnames.items())),
                                    neighbors=probe_summary.neighbors,
                                ),
                                None,
                            )
            except (OSError, ValueError) as exc:
                if not cancel.is_set() and not self._stop.is_set():
                    with self._lock:
                        current = self._context
                    if current == context:
                        self.on_result(token, None, str(exc))

            if not self._stop.is_set():
                self._wake.wait(self.interval_seconds)
