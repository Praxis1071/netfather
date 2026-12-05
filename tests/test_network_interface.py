from network.interface import (
    NetworkStatus,
    _network_status_from_snapshot,
    get_local_ipv4_addresses,
)
from network.rtnetlink import (
    AF_INET,
    AF_INET6,
    AddressInfo,
    LinkInfo,
    NetlinkSnapshot,
    RouteInfo,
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
