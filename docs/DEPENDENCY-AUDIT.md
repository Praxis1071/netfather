# NetFather — Runtime Dependency and Migration Audit

**Updated:** 2026-12-05  
**Target:** Linux GTK4/Libadwaita live local-network monitor packaged as Flatpak.

This audit describes the current source tree and distinguishes implemented work from remaining verification.

## 1. Current application path

    gui.app
     ├─ core.config / core.i18n / core.logger
     ├─ gui.state / gui.tasks / gui.theme / gui.window
     └─ network.monitoring.MonitoringController
          ├─ network.rtnetlink.RtnetlinkClient
          ├─ network.rtnetlink.RtnetlinkEventSocket
          ├─ network.interface
          └─ network.topology

The application no longer starts a database, DeviceManager, discovery service or NetworkManager observer. The live map consumes immutable in-memory monitoring snapshots.

## 2. Implemented replacement path

| Previous dependency/path | Current implementation |
|---|---|
| ip route get / ip addr | network.interface derives active local interface/address/gateway from rtnetlink |
| ip neigh / ip -6 neigh | RtnetlinkClient requests kernel neighbor dumps |
| ip monitor neigh | RtnetlinkEventSocket subscribes to kernel multicast groups |
| SQLAlchemy / SQLite / DeviceManager | In-memory interface-scoped records in MonitoringController |
| Hybrid discovery / Scapy / Nmap | Passive kernel neighbor observations only |
| NetworkManager-specific observer | Link/address/route rtnetlink notifications |
| Database-backed topology builder | Pure projection from MonitoringSnapshot |
| Multi-page management UI | Landing screen + live radial map + accessible list |

## 3. Presence and correctness constraints

- Only NUD REACHABLE is positive presence evidence.
- Cache-only states remain unknown unless a previous positive observation is still within grace.
- Deleted/FAILED entries are reconciliation hints, not immediate proof of departure.
- Snapshot failure preserves prior state.
- A network-context change clears records from the previous context.
- DHCP address changes within the same interface/subnet/gateway context preserve device records.
- A missing MAC does not discard an IP neighbor observation.
- Kernel event queue overrun triggers a full snapshot reconciliation.

## 4. Runtime and Flatpak packaging

Current pyproject.toml runtime dependency list contains only PyGObject. The installable package list is limited to core, gui and network. Test/build tools are isolated in requirements-dev.txt.

Legacy firewall, policy, scheduler, manager, ORM, deep-scan, NetworkManager and old GUI modules have been removed from the active source tree. Historical source snapshots remain under backups/ for traceability and are not part of the installable package.

A GNOME 51 Flatpak manifest, launcher, desktop entry, AppStream metainfo and SVG icon are present. CI now includes a Flatpak build/install/sandbox smoke-test job.

## 5. Remaining work

1. Confirm the complete Python/GTK/Flatpak CI matrix passes after the source-tree migration.
2. Verify real kernel events on Ethernet and Wi-Fi, including IPv4 and IPv6.
3. Improve presence identity/address grouping and test MAC randomization/interface changes.
4. Finish UI motion, reduced-motion, keyboard/accessibility and large-device-count layout QA.
5. Verify NETLINK_ROUTE dump and multicast event access inside Flatpak.
6. Run real desktop Flatpak install/update/uninstall checks.
7. Remove obsolete translation strings and historical documents that still describe retired workflows.

No Flatpak readiness claim is made until the sandbox verification gate passes.
