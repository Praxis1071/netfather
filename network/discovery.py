"""Bounded IPv4 discovery planning and unprivileged ICMP probing.

The probe transport uses Linux ping datagram sockets (SOCK_DGRAM/IPPROTO_ICMP),
never raw sockets. Socket availability is runtime-dependent; callers must
handle ProbeUnavailable and retain passive neighbor monitoring as fallback.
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
    """Positive IPv4 ICMP evidence from one bounded discovery cycle."""

    responsive: tuple[str, ...]
    attempted: int
    cancelled: bool = False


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
