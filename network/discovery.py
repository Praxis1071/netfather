"""Bounded target planning for local IPv4 device discovery.

This module performs no network I/O. Keeping address planning pure makes
subnet boundaries and safety limits straightforward to test.
"""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass


DEFAULT_MAX_TARGETS = 4096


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


def plan_ipv4_discovery(
    local_ip: str,
    prefix_length: int,
    gateway: str | None = None,
    *,
    max_targets: int = DEFAULT_MAX_TARGETS,
) -> IPv4DiscoveryPlan:
    """Plan bounded probes for the directly connected IPv4 subnet.

    Network/broadcast, local and gateway addresses are never probe targets.
    Prefixes larger than the configured safety bound are rejected rather
    than silently sampled, because a partial sweep could mislead users.
    """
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
        str(candidate)
        for candidate in network.hosts()
        if candidate not in excluded
    )
    if len(targets) > max_targets:
        return IPv4DiscoveryPlan(network, skipped_reason="subnet-exceeds-target-limit")
    return IPv4DiscoveryPlan(network, targets=targets)
