# Live network presence

NetFather's live presence implementation is now an in-process Linux rtnetlink monitor. The active runtime does not use `ip monitor`, `ip neigh`, NetworkManager, Scapy or a database.

## Data sources

- A NETLINK_ROUTE dump reads links, IPv4/IPv6 addresses, default routes and neighbor entries.
- A second NETLINK_ROUTE socket subscribes to link, address, route and neighbor notifications.
- Periodic snapshots reconcile missed multicast events and recover after event queue overrun.
- No raw packet capture, active ARP probe or root privilege is required.

## Presence rules

- NUD REACHABLE refreshes positive presence.
- STALE, DELAY, PROBE, PERMANENT, NOARP and NONE are cache evidence, not fresh reachability.
- FAILED, INCOMPLETE and deletion events trigger reconciliation but do not immediately prove a device is offline.
- A previously confirmed device remains online during the grace period; after that it becomes unknown unless an explicit NUD FAILED state supports offline.
- A device with cache-only evidence and no positive observation remains unknown.
- Failed snapshots preserve the last state.
- A local network-context change clears observations from the previous network; DHCP changes inside the same subnet retain them.

## Lifecycle

The GTK-independent MonitoringController owns the event socket, worker thread, periodic reconciliation and immutable snapshots. The live map subscribes while visible and detaches on stop/close. GTK updates are delivered through the GLib main context.

## Current limitations

- Device identity is interface-scoped and uses MAC when available, otherwise IP.
- Hostname and vendor enrichment are intentionally omitted; unknown fields remain unknown.
- The four initial kernel dumps are sequential rather than an atomic snapshot.
- Flatpak sandbox access to NETLINK_ROUTE and multicast groups has not yet been verified.

See [ARCHITECTURE.md](../ARCHITECTURE.md), [DEPENDENCY-AUDIT.md](../DEPENDENCY-AUDIT.md) and [FLATPAK-READINESS.md](../FLATPAK-READINESS.md) for implementation boundaries and acceptance tests.
