from datetime import datetime, timezone

from network.interface import NetworkStatus
from network.monitoring import MonitoredDevice, MonitoringSnapshot
from network.topology import build_topology


def test_topology_uses_only_gateway_and_observed_neighbor_snapshot():
    snapshot = MonitoringSnapshot(
        captured_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
        network=NetworkStatus(interface="wlan0", local_ip="192.168.1.10",
                              gateway="192.168.1.1", prefix_length=24),
        devices=(
            MonitoredDevice(
                key="3:02:00:00:00:20",
                addresses=("192.168.1.20", "fe80::20"),
                mac="02:00:00:00:00:20",
                interface="wlan0",
                state="REACHABLE",
                status="online",
                last_seen=None,
                discovery_method="ARP",
            ),
            MonitoredDevice(
                key="3:192.168.1.21",
                addresses=("192.168.1.21",),
                mac=None,
                interface="wlan0",
                state="STALE",
                status="unknown",
                last_seen=None,
            ),
        ),
    )

    topology = build_topology(snapshot)

    assert len(topology.nodes) == 3
    assert topology.nodes[0].kind == "router"
    assert topology.nodes[0].ip == "192.168.1.1"
    online = next(node for node in topology.nodes if node.mac)
    unknown = next(node for node in topology.nodes if node.mac is None and node.kind == "device")
    assert online.status == "online"
    assert online.ip == "192.168.1.20"
    assert online.discovery_method == "ARP"
    assert unknown.status == "unknown"
    assert len(topology.edges) == 2
    assert all(edge.evidence == "kernel-neighbor-table" for edge in topology.edges)
