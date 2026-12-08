import socket
import struct

import pytest

from network.rtnetlink import (
    AF_INET,
    AF_INET6,
    IFA_ADDRESS,
    IFA_FLAGS,
    IFA_F_TENTATIVE,
    IFLA_IFNAME,
    NDA_DST,
    NDA_LLADDR,
    NUD_REACHABLE,
    NUD_STALE,
    RTA_GATEWAY,
    RTA_OIF,
    RTA_PRIORITY,
    RTM_NEWADDR,
    RTM_NEWLINK,
    RTM_DELNEIGH,
    RTM_NEWNEIGH,
    RTM_NEWROUTE,
    RT_TABLE_MAIN,
    NetlinkDecodeError,
    NetlinkMessage,
    iter_netlink_messages,
    iter_rtattrs,
    parse_address,
    parse_link,
    parse_neighbor,
    parse_route,
)


def _attr(kind: int, value: bytes) -> bytes:
    length = 4 + len(value)
    return struct.pack("=HH", length, kind) + value + b"\0" * ((-length) % 4)


def _message(kind: int, payload: bytes) -> NetlinkMessage:
    return NetlinkMessage(16 + len(payload), kind, 0, 7, 0, payload)


def test_iter_netlink_messages_decodes_header_and_payload():
    payload = b"test"
    raw = struct.pack("=IHHII", 20, RTM_NEWLINK, 2, 7, 0) + payload
    message, = tuple(iter_netlink_messages(raw))
    assert message.message_type == RTM_NEWLINK
    assert message.flags == 2
    assert message.sequence == 7
    assert message.payload == payload


def test_iter_netlink_messages_rejects_truncated_header():
    with pytest.raises(NetlinkDecodeError):
        tuple(iter_netlink_messages(b"\x10\x00"))


def test_iter_rtattrs_rejects_attribute_outside_payload():
    with pytest.raises(NetlinkDecodeError):
        tuple(iter_rtattrs(struct.pack("=HH", 12, 3) + b"x"))


def test_parse_link_message_extracts_interface_name_and_up_flag():
    fixed = struct.pack("=BBHiII", 0, 0, 1, 4, 0x1, 0xFFFFFFFF)
    link = parse_link(_message(RTM_NEWLINK, fixed + _attr(IFLA_IFNAME, b"wlan0\0")))
    assert link is not None
    assert link.interface_index == 4
    assert link.name == "wlan0"
    assert link.is_up


def test_parse_ipv4_address_message():
    fixed = struct.pack("=BBBBI", AF_INET, 24, 0, 0, 4)
    attrs = _attr(IFA_ADDRESS, socket.inet_pton(AF_INET, "192.168.10.20"))
    address = parse_address(_message(RTM_NEWADDR, fixed + attrs), {4: "wlan0"})
    assert address is not None
    assert address.address == "192.168.10.20"
    assert address.prefix_length == 24
    assert address.interface == "wlan0"


def test_parse_ipv6_address_message():
    fixed = struct.pack("=BBBBI", AF_INET6, 64, 0, 0, 7)
    attrs = _attr(IFA_ADDRESS, socket.inet_pton(AF_INET6, "fe80::1234"))
    address = parse_address(_message(RTM_NEWADDR, fixed + attrs), {7: "enp2s0"})
    assert address is not None
    assert address.address == "fe80::1234"
    assert address.family == AF_INET6


def test_parse_default_ipv4_route():
    fixed = struct.pack("=BBBBBBBBI", AF_INET, 0, 0, 0, RT_TABLE_MAIN, 3, 0, 1, 0)
    attrs = b"".join((
        _attr(RTA_GATEWAY, socket.inet_pton(AF_INET, "192.168.10.1")),
        _attr(RTA_OIF, struct.pack("=I", 4)),
        _attr(RTA_PRIORITY, struct.pack("=I", 100)),
    ))
    route = parse_route(_message(RTM_NEWROUTE, fixed + attrs), {4: "wlan0"})
    assert route is not None
    assert route.is_default
    assert route.destination == "0.0.0.0/0"
    assert route.gateway == "192.168.10.1"
    assert route.interface == "wlan0"
    assert route.metric == 100


def test_non_main_default_route_is_not_marked_primary():
    fixed = struct.pack("=BBBBBBBBI", AF_INET, 0, 0, 0, 100, 3, 0, 1, 0)
    route = parse_route(_message(RTM_NEWROUTE, fixed))
    assert route is not None
    assert not route.is_default


def test_parse_neighbor_without_mac_still_keeps_ip_observation():
    fixed = struct.pack("=BBHiHBB", AF_INET, 0, 0, 4, NUD_STALE, 0, 0)
    attrs = _attr(NDA_DST, socket.inet_pton(AF_INET, "192.168.10.25"))
    neighbor = parse_neighbor(_message(RTM_NEWNEIGH, fixed + attrs), {4: "wlan0"})
    assert neighbor is not None
    assert neighbor.address == "192.168.10.25"
    assert neighbor.mac is None
    assert neighbor.state_name == "STALE"
    assert not neighbor.confirms_presence


def test_reachable_neighbor_confirms_presence():
    fixed = struct.pack("=BBHiHBB", AF_INET6, 0, 0, 7, NUD_REACHABLE, 0, 0)
    attrs = b"".join((
        _attr(NDA_DST, socket.inet_pton(AF_INET6, "fe80::abcd")),
        _attr(NDA_LLADDR, bytes.fromhex("aabbccddeeff")),
    ))
    neighbor = parse_neighbor(_message(RTM_NEWNEIGH, fixed + attrs), {7: "wlan0"})
    assert neighbor is not None
    assert neighbor.mac == "aa:bb:cc:dd:ee:ff"
    assert neighbor.confirms_presence


def test_deleted_neighbor_never_confirms_presence():
    fixed = struct.pack("=BBHiHBB", AF_INET, 0, 0, 4, NUD_REACHABLE, 0, 0)
    attrs = _attr(NDA_DST, socket.inet_pton(AF_INET, "192.168.10.25"))
    neighbor = parse_neighbor(_message(RTM_DELNEIGH, fixed + attrs), {4: "wlan0"})
    assert neighbor is not None
    assert neighbor.deleted
    assert not neighbor.confirms_presence



def test_parse_proxy_neighbor_preserves_flag_for_monitor_filtering():
    from network.rtnetlink import NTF_PROXY

    fixed = struct.pack("=BBHiHBB", AF_INET, 0, 0, 4, NUD_REACHABLE, NTF_PROXY, 0)
    attrs = _attr(NDA_DST, socket.inet_pton(AF_INET, "192.168.10.99"))
    neighbor = parse_neighbor(_message(RTM_NEWNEIGH, fixed + attrs), {4: "wlan0"})

    assert neighbor is not None
    assert neighbor.flags & NTF_PROXY

def test_parse_invalid_family_returns_none():
    fixed = struct.pack("=BBBBI", 99, 24, 0, 0, 4)
    assert parse_address(_message(RTM_NEWADDR, fixed)) is None


def test_parse_address_uses_extended_ifa_flags_over_legacy_byte():
    fixed = struct.pack("=BBBBI", AF_INET6, 64, 0x08, 0, 7)
    attrs = b"".join((
        _attr(IFA_ADDRESS, socket.inet_pton(AF_INET6, "2001:db8::10")),
        _attr(IFA_FLAGS, struct.pack("=I", IFA_F_TENTATIVE | 0x100)),
    ))

    address = parse_address(_message(RTM_NEWADDR, fixed + attrs), {7: "wlan0"})

    assert address is not None
    assert address.flags == IFA_F_TENTATIVE | 0x100
