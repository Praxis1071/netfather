"""Logical gateway-centered view built only from current monitor snapshots."""
from __future__ import annotations

from dataclasses import dataclass, field

from core.i18n import tr
from network.monitoring import MonitoringSnapshot


@dataclass(frozen=True, slots=True)
class TopologyNode:
    key: str
    label: str
    kind: str
    ip: str | None = None
    online: bool = True
    detail: str = ""
    evidence: str = "unknown"
    mac: str | None = None
    hostname: str | None = None
    vendor: str | None = None
    interface: str | None = None
    last_seen: object | None = None
    status: str = "unknown"


@dataclass(frozen=True, slots=True)
class TopologyEdge:
    source: str
    target: str
    status: str = "up"
    evidence: str = "unknown"
    detail: str = ""


@dataclass
class NetworkTopology:
    nodes: list[TopologyNode] = field(default_factory=list)
    edges: list[TopologyEdge] = field(default_factory=list)
    warnings: tuple[str, ...] = ()


def build_topology(snapshot: MonitoringSnapshot) -> NetworkTopology:
    """Build a display model without querying databases or host commands."""
    topology = NetworkTopology(warnings=snapshot.warnings)
    network = snapshot.network
    topology.nodes.append(TopologyNode(
        key="router",
        label=tr("Router/Gateway"),
        kind="router",
        ip=network.gateway,
        online=bool(network.gateway),
        detail=network.interface or "",
        evidence="default-route" if network.gateway else "unknown",
        status="online" if network.gateway else "unknown",
    ))
    for device in snapshot.devices:
        node = TopologyNode(
            key=f"device:{device.key}",
            label=device.label,
            kind="device",
            hostname=device.hostname,
            ip=device.ip,
            online=device.status == "online",
            detail=device.state,
            evidence="kernel-neighbor-table",
            mac=device.mac,
            interface=device.interface,
            last_seen=device.last_seen,
            status=device.status,
        )
        topology.nodes.append(node)
        topology.edges.append(TopologyEdge(
            source="router",
            target=node.key,
            status=device.status,
            evidence="kernel-neighbor-table",
            detail="Observed on the local gateway-facing network; physical attachment is unknown",
        ))
    if snapshot.error:
        topology.warnings = (*topology.warnings, snapshot.error)
    return topology
