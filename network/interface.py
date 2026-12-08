"""Local Linux interface, address and default-route detection via rtnetlink."""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass

from core.logger import get_logger
from network.rtnetlink import (
    AF_INET,
    AF_INET6,
    IFA_F_DADFAILED,
    IFA_F_DEPRECATED,
    IFA_F_TENTATIVE,
    NetlinkDecodeError,
    NetlinkSnapshot,
    RtnetlinkClient,
)

log = get_logger("netfather.network.interface")


@dataclass(frozen=True, slots=True)
class NetworkStatus:
    interface: str | None = None
    local_ip: str | None = None
    gateway: str | None = None
    netmask: str | None = None
    prefix_length: int | None = None


def _read_snapshot() -> NetlinkSnapshot | None:
    try:
        return RtnetlinkClient().get_snapshot()
    except (OSError, NetlinkDecodeError) as exc:
        log.warning("Unable to read local network state through rtnetlink: %s", exc)
        return None


def _usable_address(value: str, family: int, flags: int = 0) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    if family == AF_INET and not isinstance(address, ipaddress.IPv4Address):
        return False
    if family == AF_INET6 and not isinstance(address, ipaddress.IPv6Address):
        return False
    if flags & (IFA_F_TENTATIVE | IFA_F_DADFAILED):
        return False
    return not (
        address.is_loopback
        or address.is_unspecified
        or address.is_multicast
        or address.is_link_local and family == AF_INET
    )


def _network_status_from_snapshot(snapshot: NetlinkSnapshot) -> NetworkStatus:
    """Prefer the lowest-metric IPv4 route, falling back to IPv6-only networks."""
    links = {link.interface_index: link for link in snapshot.links if link.is_up}
    for family in (AF_INET, AF_INET6):
        routes = sorted(
            (
                route for route in snapshot.default_routes
                if route.family == family
                and route.interface_index in links
            ),
            key=lambda route: (route.metric, route.interface_index or 0),
        )
        for route in routes:
            candidates = [
                address for address in snapshot.addresses
                if address.family == family
                and address.interface_index == route.interface_index
                and _usable_address(address.address, family, address.flags)
            ]
            selected = next(
                (
                    address for address in candidates
                    if address.address == route.preferred_source
                    and not address.flags & IFA_F_DEPRECATED
                ),
                min(candidates, key=lambda item: bool(item.flags & IFA_F_DEPRECATED))
                if candidates else None,
            )
            if selected is None:
                continue
            network = ipaddress.ip_interface(
                f"{selected.address}/{selected.prefix_length}"
            )
            return NetworkStatus(
                interface=route.interface or links[route.interface_index].name,
                local_ip=selected.address,
                gateway=route.gateway,
                netmask=str(network.network.netmask),
                prefix_length=selected.prefix_length,
            )

    # A configured interface can still be useful when no default route exists.
    for family in (AF_INET, AF_INET6):
        for address in sorted(
            snapshot.addresses,
            key=lambda item: bool(item.flags & IFA_F_DEPRECATED),
        ):
            if address.family != family or address.interface_index not in links:
                continue
            if not _usable_address(address.address, family, address.flags):
                continue
            network = ipaddress.ip_interface(
                f"{address.address}/{address.prefix_length}"
            )
            return NetworkStatus(
                interface=address.interface or links[address.interface_index].name,
                local_ip=address.address,
                netmask=str(network.network.netmask),
                prefix_length=address.prefix_length,
            )
    return NetworkStatus()


def get_network_status() -> NetworkStatus:
    """Return the best active local interface/address/default gateway."""
    snapshot = _read_snapshot()
    return _network_status_from_snapshot(snapshot) if snapshot is not None else NetworkStatus()


def get_local_ipv6_addresses() -> set[str]:
    """Return configured usable IPv6 addresses without invoking host commands."""
    snapshot = _read_snapshot()
    if snapshot is None:
        return set()
    active_indices = {
        link.interface_index for link in snapshot.links if link.is_up
    }
    return {
        address.address
        for address in snapshot.addresses
        if address.family == AF_INET6
        and address.interface_index in active_indices
        and _usable_address(address.address, AF_INET6, address.flags)
    }


def get_local_ipv4_addresses() -> set[str]:
    """Return configured usable IPv4 addresses on active interfaces."""
    snapshot = _read_snapshot()
    if snapshot is None:
        return set()
    active_indices = {
        link.interface_index for link in snapshot.links if link.is_up
    }
    return {
        address.address
        for address in snapshot.addresses
        if address.family == AF_INET
        and address.interface_index in active_indices
        and _usable_address(address.address, AF_INET, address.flags)
    }
