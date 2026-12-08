from network.interface import (
    NetworkStatus,
    _network_status_from_snapshot,
    get_local_ipv4_addresses,
    get_local_ipv6_addresses,
)
from network.rtnetlink import (
    AF_INET,
    AF_INET6,
    AddressInfo,
    LinkInfo,
    NetlinkSnapshot,
    RouteInfo,
    IFA_F_DADFAILED,
    IFA_F_DEPRECATED,
    IFA_F_TENTATIVE,
)


def test_network_status_defaults_are_unknown() -> None:
    status = NetworkStatus()
    assert status.interface is None
    assert status.local_ip is None
    assert status.gateway is None


def test_network_status_uses_lowest_metric_default_route_and_preferred_source() -> None:
    snapshot = NetlinkSnapshot(
        links=(
            LinkInfo(2, "enp2s0", 1, 1, True),
            LinkInfo(3, "wlan0", 1, 1, True),
        ),
        addresses=(
            AddressInfo(AF_INET, 2, "enp2s0", "192.168.1.20", 24, 0),
            AddressInfo(AF_INET, 3, "wlan0", "10.0.0.20", 24, 0),
        ),
        routes=(
            RouteInfo(AF_INET, 2, "enp2s0", "0.0.0.0/0", "192.168.1.1", None, 0, 254, 200, True),
            RouteInfo(AF_INET, 3, "wlan0", "0.0.0.0/0", "10.0.0.1", "10.0.0.20", 0, 254, 50, True),
        ),
    )

    status = _network_status_from_snapshot(snapshot)

    assert status.interface == "wlan0"
    assert status.local_ip == "10.0.0.20"
    assert status.gateway == "10.0.0.1"
    assert status.netmask == "255.255.255.0"
    assert status.prefix_length == 24


def test_local_ipv4_addresses_are_derived_from_rtnetlink(monkeypatch) -> None:
    import network.interface as interface

    snapshot = NetlinkSnapshot(
        links=(LinkInfo(2, "eth0", 1, 1, True),),
        addresses=(
            AddressInfo(AF_INET, 2, "eth0", "192.168.1.5", 24, 0),
            AddressInfo(AF_INET, 2, "eth0", "127.0.0.1", 8, 0),
            AddressInfo(AF_INET6, 2, "eth0", "fe80::1", 64, 0),
        ),
    )

    class FakeClient:
        def get_snapshot(self):
            return snapshot

    monkeypatch.setattr(interface, "RtnetlinkClient", FakeClient)
    assert get_local_ipv4_addresses() == {"192.168.1.5"}


def test_network_status_falls_back_to_ipv6_only_default_route():
    snapshot = NetlinkSnapshot(
        links=(LinkInfo(4, "wlan0", 1, 1, True),),
        addresses=(
            AddressInfo(AF_INET6, 4, "wlan0", "2001:db8:1::20", 64, 0),
        ),
        routes=(
            RouteInfo(
                AF_INET6, 4, "wlan0", "::/0", "fe80::1",
                "2001:db8:1::20", 0, 254, 100, True,
            ),
        ),
    )

    status = _network_status_from_snapshot(snapshot)

    assert status.interface == "wlan0"
    assert status.local_ip == "2001:db8:1::20"
    assert status.gateway == "fe80::1"
    assert status.prefix_length == 64


def test_ipv4_default_route_is_preferred_when_dual_stack_is_available():
    snapshot = NetlinkSnapshot(
        links=(LinkInfo(2, "eth0", 1, 1, True),),
        addresses=(
            AddressInfo(AF_INET6, 2, "eth0", "2001:db8::2", 64, 0),
            AddressInfo(AF_INET, 2, "eth0", "192.0.2.2", 24, 0),
        ),
        routes=(
            RouteInfo(AF_INET6, 2, "eth0", "::/0", "fe80::1", None, 0, 254, 10, True),
            RouteInfo(AF_INET, 2, "eth0", "0.0.0.0/0", "192.0.2.1", None, 0, 254, 50, True),
        ),
    )

    status = _network_status_from_snapshot(snapshot)

    assert status.local_ip == "192.0.2.2"
    assert status.gateway == "192.0.2.1"


def test_network_status_skips_tentative_and_dadfailed_addresses():
    snapshot = NetlinkSnapshot(
        links=(LinkInfo(4, "wlan0", 1, 1, True),),
        addresses=(
            AddressInfo(AF_INET6, 4, "wlan0", "2001:db8::10", 64, 0, IFA_F_TENTATIVE),
            AddressInfo(AF_INET6, 4, "wlan0", "2001:db8::11", 64, 0, IFA_F_DADFAILED),
            AddressInfo(AF_INET6, 4, "wlan0", "2001:db8::12", 64, 0),
        ),
        routes=(RouteInfo(
            AF_INET6, 4, "wlan0", "::/0", "fe80::1", "2001:db8::10",
            0, 254, 10, True,
        ),),
    )

    status = _network_status_from_snapshot(snapshot)

    assert status.local_ip == "2001:db8::12"


def test_network_status_prefers_non_deprecated_address_without_route_source():
    snapshot = NetlinkSnapshot(
        links=(LinkInfo(4, "wlan0", 1, 1, True),),
        addresses=(
            AddressInfo(AF_INET6, 4, "wlan0", "2001:db8::10", 64, 0, IFA_F_DEPRECATED),
            AddressInfo(AF_INET6, 4, "wlan0", "2001:db8::11", 64, 0),
        ),
    )

    status = _network_status_from_snapshot(snapshot)

    assert status.local_ip == "2001:db8::11"


def test_local_ipv6_addresses_exclude_tentative_and_dadfailed(monkeypatch):
    import network.interface as interface

    snapshot = NetlinkSnapshot(
        links=(LinkInfo(4, "wlan0", 1, 1, True),),
        addresses=(
            AddressInfo(AF_INET6, 4, "wlan0", "2001:db8::10", 64, 0, IFA_F_TENTATIVE),
            AddressInfo(AF_INET6, 4, "wlan0", "2001:db8::11", 64, 0, IFA_F_DADFAILED),
            AddressInfo(AF_INET6, 4, "wlan0", "2001:db8::12", 64, 0),
        ),
    )

    class FakeClient:
        def get_snapshot(self):
            return snapshot

    monkeypatch.setattr(interface, "RtnetlinkClient", FakeClient)
    assert get_local_ipv6_addresses() == {"2001:db8::12"}


def test_network_status_does_not_force_deprecated_route_preferred_source():
    snapshot = NetlinkSnapshot(
        links=(LinkInfo(4, "wlan0", 1, 1, True),),
        addresses=(
            AddressInfo(AF_INET6, 4, "wlan0", "2001:db8::10", 64, 0, IFA_F_DEPRECATED),
            AddressInfo(AF_INET6, 4, "wlan0", "2001:db8::11", 64, 0),
        ),
        routes=(RouteInfo(
            AF_INET6, 4, "wlan0", "::/0", "fe80::1", "2001:db8::10",
            0, 254, 10, True,
        ),),
    )

    status = _network_status_from_snapshot(snapshot)

    assert status.local_ip == "2001:db8::11"
