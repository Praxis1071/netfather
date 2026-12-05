"""Pure-Python decoders for Linux rtnetlink messages.

The parsing layer deliberately performs no socket I/O. It can be exercised
with captured netlink payloads in unprivileged unit tests and is the foundation
for the in-process link/address/route/neighbor monitor.
"""
from __future__ import annotations

import ipaddress
import socket
import struct
from dataclasses import dataclass
from typing import Iterable, Mapping

_NLMSG_HEADER = struct.Struct("=IHHII")
_RTATTR_HEADER = struct.Struct("=HH")
_IFINFOMSG = struct.Struct("=BBHiII")
_IFADDRMSG = struct.Struct("=BBBBI")
_RTMSG = struct.Struct("=BBBBBBBBI")
_NDMSG = struct.Struct("=BBHiHBB")

NLMSG_NOOP = 1
NLMSG_ERROR = 2
NLMSG_DONE = 3
NLMSG_OVERRUN = 4

RTM_NEWLINK, RTM_DELLINK, RTM_GETLINK = 16, 17, 18
RTM_NEWADDR, RTM_DELADDR, RTM_GETADDR = 20, 21, 22
RTM_NEWROUTE, RTM_DELROUTE, RTM_GETROUTE = 24, 25, 26
RTM_NEWNEIGH, RTM_DELNEIGH, RTM_GETNEIGH = 28, 29, 30

AF_UNSPEC = socket.AF_UNSPEC
AF_INET = socket.AF_INET
AF_INET6 = socket.AF_INET6
RTN_UNICAST = 1
RT_TABLE_MAIN = 254
NUD_INCOMPLETE = 0x01
NUD_REACHABLE = 0x02
NUD_STALE = 0x04
NUD_DELAY = 0x08
NUD_PROBE = 0x10
NUD_FAILED = 0x20
NUD_NOARP = 0x40
NUD_PERMANENT = 0x80

# Linux UAPI attribute identifiers.
IFLA_IFNAME = 3
IFA_ADDRESS, IFA_LOCAL, IFA_FLAGS = 1, 2, 8
RTA_DST, RTA_OIF, RTA_GATEWAY, RTA_PRIORITY = 1, 4, 5, 6
RTA_PREFSRC, RTA_TABLE = 7, 15
NDA_DST, NDA_LLADDR = 1, 2

_NUD_NAMES = (
    (NUD_REACHABLE, "REACHABLE"),
    (NUD_STALE, "STALE"),
    (NUD_DELAY, "DELAY"),
    (NUD_PROBE, "PROBE"),
    (NUD_PERMANENT, "PERMANENT"),
    (NUD_NOARP, "NOARP"),
    (NUD_INCOMPLETE, "INCOMPLETE"),
    (NUD_FAILED, "FAILED"),
)


class NetlinkDecodeError(ValueError):
    """A malformed or truncated netlink message/attribute was encountered."""


@dataclass(frozen=True, slots=True)
class NetlinkMessage:
    length: int
    message_type: int
    flags: int
    sequence: int
    pid: int
    payload: bytes


@dataclass(frozen=True, slots=True)
class LinkInfo:
    interface_index: int
    name: str | None
    flags: int
    hardware_type: int
    is_up: bool


@dataclass(frozen=True, slots=True)
class AddressInfo:
    family: int
    interface_index: int
    interface: str | None
    address: str
    prefix_length: int
    scope: int


@dataclass(frozen=True, slots=True)
class RouteInfo:
    family: int
    interface_index: int | None
    interface: str | None
    destination: str
    gateway: str | None
    preferred_source: str | None
    prefix_length: int
    table: int
    metric: int
    is_default: bool


@dataclass(frozen=True, slots=True)
class NeighborInfo:
    family: int
    interface_index: int
    interface: str | None
    address: str
    mac: str | None
    state: int
    state_name: str
    deleted: bool

    @property
    def confirms_presence(self) -> bool:
        """Only a current REACHABLE state is positive reachability evidence."""
        return not self.deleted and self.state == NUD_REACHABLE


@dataclass(frozen=True, slots=True)
class NetlinkSnapshot:
    links: tuple[LinkInfo, ...] = ()
    addresses: tuple[AddressInfo, ...] = ()
    routes: tuple[RouteInfo, ...] = ()
    neighbors: tuple[NeighborInfo, ...] = ()

    @property
    def default_routes(self) -> tuple[RouteInfo, ...]:
        return tuple(route for route in self.routes if route.is_default)


def _align4(length: int) -> int:
    return (length + 3) & ~3


def iter_netlink_messages(data: bytes) -> Iterable[NetlinkMessage]:
    """Yield validated nlmsghdr records from a datagram."""
    offset = 0
    total = len(data)
    while offset < total:
        if total - offset < _NLMSG_HEADER.size:
            if not any(data[offset:]):
                return
            raise NetlinkDecodeError("Truncated netlink message header")
        length, message_type, flags, sequence, pid = _NLMSG_HEADER.unpack_from(data, offset)
        if length < _NLMSG_HEADER.size:
            raise NetlinkDecodeError(f"Invalid netlink message length: {length}")
        end = offset + length
        if end > total:
            raise NetlinkDecodeError("Netlink message extends beyond datagram")
        yield NetlinkMessage(
            length=length,
            message_type=message_type,
            flags=flags,
            sequence=sequence,
            pid=pid,
            payload=data[offset + _NLMSG_HEADER.size:end],
        )
        next_offset = offset + _align4(length)
        if next_offset > total:
            if end == total:
                return
            raise NetlinkDecodeError("Invalid netlink message alignment")
        offset = next_offset


def iter_rtattrs(data: bytes) -> Iterable[tuple[int, bytes]]:
    """Yield validated (attribute type, value) pairs from an rtattr stream."""
    offset = 0
    while offset < len(data):
        if len(data) - offset < _RTATTR_HEADER.size:
            if not any(data[offset:]):
                return
            raise NetlinkDecodeError("Truncated route attribute header")
        length, attribute_type = _RTATTR_HEADER.unpack_from(data, offset)
        if length < _RTATTR_HEADER.size:
            raise NetlinkDecodeError(f"Invalid route attribute length: {length}")
        end = offset + length
        if end > len(data):
            raise NetlinkDecodeError("Route attribute extends beyond payload")
        yield attribute_type & 0x3FFF, data[offset + _RTATTR_HEADER.size:end]
        next_offset = offset + _align4(length)
        if next_offset > len(data):
            if end == len(data):
                return
            raise NetlinkDecodeError("Invalid route attribute alignment")
        offset = next_offset


def _attributes(data: bytes) -> dict[int, bytes]:
    # Preserve the first occurrence; callers can explicitly choose fallback IDs.
    result: dict[int, bytes] = {}
    for attribute_type, value in iter_rtattrs(data):
        result.setdefault(attribute_type, value)
    return result


def _decode_ip(family: int, raw: bytes | None) -> str | None:
    if raw is None:
        return None
    expected = 4 if family == AF_INET else 16 if family == AF_INET6 else 0
    if expected == 0 or len(raw) != expected:
        return None
    try:
        return socket.inet_ntop(family, raw)
    except OSError:
        return None


def _decode_u32(raw: bytes | None, default: int = 0) -> int:
    if raw is None or len(raw) < 4:
        return default
    return struct.unpack_from("=I", raw)[0]


def _interface_name(index: int, names: Mapping[int, str]) -> str | None:
    if index in names:
        return names[index]
    try:
        return socket.if_indextoname(index)
    except (OSError, ValueError):
        return None


def parse_link(message: NetlinkMessage) -> LinkInfo | None:
    if message.message_type not in {RTM_NEWLINK, RTM_DELLINK}:
        return None
    if len(message.payload) < _IFINFOMSG.size:
        raise NetlinkDecodeError("Truncated ifinfomsg")
    _family, _pad, hardware_type, index, flags, _change = _IFINFOMSG.unpack_from(message.payload)
    attrs = _attributes(message.payload[_IFINFOMSG.size:])
    raw_name = attrs.get(IFLA_IFNAME, b"")
    name = raw_name.split(b"\0", 1)[0].decode("utf-8", "replace") or None
    return LinkInfo(index, name, flags, hardware_type, bool(flags & 0x1))


def parse_address(
    message: NetlinkMessage, names: Mapping[int, str] | None = None
) -> AddressInfo | None:
    if message.message_type not in {RTM_NEWADDR, RTM_DELADDR}:
        return None
    if len(message.payload) < _IFADDRMSG.size:
        raise NetlinkDecodeError("Truncated ifaddrmsg")
    family, prefix, _flags, scope, index = _IFADDRMSG.unpack_from(message.payload)
    if family not in {AF_INET, AF_INET6}:
        return None
    attrs = _attributes(message.payload[_IFADDRMSG.size:])
    raw = attrs.get(IFA_LOCAL) or attrs.get(IFA_ADDRESS)
    address = _decode_ip(family, raw)
    if address is None:
        return None
    return AddressInfo(family, index, _interface_name(index, names or {}), address, prefix, scope)


def parse_route(
    message: NetlinkMessage, names: Mapping[int, str] | None = None
) -> RouteInfo | None:
    if message.message_type not in {RTM_NEWROUTE, RTM_DELROUTE}:
        return None
    if len(message.payload) < _RTMSG.size:
        raise NetlinkDecodeError("Truncated rtmsg")
    family, dst_len, _src_len, _tos, table, _protocol, _scope, route_type, _flags = _RTMSG.unpack_from(message.payload)
    if family not in {AF_INET, AF_INET6} or route_type != RTN_UNICAST:
        return None
    attrs = _attributes(message.payload[_RTMSG.size:])
    table = _decode_u32(attrs.get(RTA_TABLE), table)
    ifindex = _decode_u32(attrs.get(RTA_OIF), 0) or None
    width = 32 if family == AF_INET else 128
    raw_dst = attrs.get(RTA_DST)
    destination_ip = _decode_ip(family, raw_dst) if raw_dst is not None else ("0.0.0.0" if family == AF_INET else "::")
    if destination_ip is None:
        return None
    destination = str(ipaddress.ip_network(f"{destination_ip}/{dst_len}", strict=False))
    return RouteInfo(
        family=family,
        interface_index=ifindex,
        interface=_interface_name(ifindex, names or {}) if ifindex else None,
        destination=destination,
        gateway=_decode_ip(family, attrs.get(RTA_GATEWAY)),
        preferred_source=_decode_ip(family, attrs.get(RTA_PREFSRC)),
        prefix_length=dst_len,
        table=table,
        metric=_decode_u32(attrs.get(RTA_PRIORITY), 0),
        is_default=dst_len == 0 and table == RT_TABLE_MAIN,
    )


def _neighbor_state_name(state: int) -> str:
    if state == 0:
        return "NONE"
    return next((name for bit, name in _NUD_NAMES if state & bit), "UNKNOWN")


def parse_neighbor(
    message: NetlinkMessage, names: Mapping[int, str] | None = None
) -> NeighborInfo | None:
    if message.message_type not in {RTM_NEWNEIGH, RTM_DELNEIGH}:
        return None
    if len(message.payload) < _NDMSG.size:
        raise NetlinkDecodeError("Truncated ndmsg")
    family, _pad1, _pad2, index, state, _flags, _kind = _NDMSG.unpack_from(message.payload)
    if family not in {AF_INET, AF_INET6}:
        return None
    attrs = _attributes(message.payload[_NDMSG.size:])
    address = _decode_ip(family, attrs.get(NDA_DST))
    if address is None:
        return None
    raw_mac = attrs.get(NDA_LLADDR)
    mac = ":".join(f"{byte:02x}" for byte in raw_mac) if raw_mac else None
    return NeighborInfo(
        family=family,
        interface_index=index,
        interface=_interface_name(index, names or {}),
        address=address,
        mac=mac,
        state=state,
        state_name=_neighbor_state_name(state),
        deleted=message.message_type == RTM_DELNEIGH,
    )


def parse_snapshot(data: bytes) -> NetlinkSnapshot:
    """Decode a multipart rtnetlink dump into a coherent local snapshot."""
    messages = tuple(iter_netlink_messages(data))
    links = tuple(item for msg in messages if (item := parse_link(msg)) is not None)
    names = {link.interface_index: link.name for link in links if link.name}
    addresses = tuple(item for msg in messages if (item := parse_address(msg, names)) is not None)
    routes = tuple(item for msg in messages if (item := parse_route(msg, names)) is not None)
    neighbors = tuple(item for msg in messages if (item := parse_neighbor(msg, names)) is not None)
    return NetlinkSnapshot(links, addresses, routes, neighbors)
