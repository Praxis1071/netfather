# Live network presence

NetFather combines an in-process Linux rtnetlink monitor with a bounded active local-subnet discovery worker. It does not use `ip monitor`, `ip neigh`, NetworkManager, Scapy or a database.

## Data sources

- A NETLINK_ROUTE dump reads links, IPv4/IPv6 addresses, default routes and neighbor entries. Neighbor-cache entries are context/evidence only and are not independently added to the visible device inventory.
- A second NETLINK_ROUTE socket subscribes to link, address, route and neighbor notifications.
- Periodic snapshots reconcile missed multicast events and recover after event queue overrun.
- The IPv4 worker actively sends ICMP datagrams to the directly connected subnet. The kernel resolves each Ethernet neighbor through ARP; NetFather reads matching NUD_REACHABLE entries from rtnetlink.
- Only matching results newly appearing as NUD_REACHABLE between the pre-sweep and post-sweep neighbor snapshots, or verified ICMP Echo replies, create visible devices. Pre-existing reachable cache entries are excluded. Later rtnetlink events only update devices already confirmed by a scan.
- This discovers devices that ignore ICMP Echo but answer ARP. It does not open AF_PACKET, require CAP_NET_RAW/root, scan ports, or modify neighbor tables.
- IPv6 uses only link-local all-nodes multicast and NDP observations; no IPv6 prefix enumeration is attempted.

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
- Device labels use the observed IP suffix; the inventory is limited to IP, MAC, interface, discovery method (ARP/ICMP), neighbor state and last-seen evidence.
- The four initial kernel dumps are sequential rather than an atomic snapshot.
- The CI Flatpak smoke test verifies NETLINK_ROUTE access; real LAN discovery inside Flatpak still needs host validation.

See [ARCHITECTURE.md](../ARCHITECTURE.md), [DEPENDENCY-AUDIT.md](../DEPENDENCY-AUDIT.md) and [FLATPAK-READINESS.md](../FLATPAK-READINESS.md) for implementation boundaries and acceptance tests.
