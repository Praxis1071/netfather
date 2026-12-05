# Changelog

## Unreleased — 0.5.x

### Product
- NetFather is scoped to read-only live local-network observation.
- The GTK flow is reduced to a landing screen and a live gateway-centered map.
- Firewall, policy, parental-control, device-management, deep-scan and traffic-analysis features are removed from the product.

### Monitoring engine
- Add rtnetlink parsing and NETLINK_ROUTE dump requests for links, addresses, routes and neighbors.
- Add kernel multicast event subscription and queue-overrun reconciliation.
- Add a GTK-independent MonitoringController with in-memory presence state and immutable snapshots.
- Support IPv6-only default-route selection while preferring IPv4 on dual-stack systems.
- Replace host-command interface/gateway reads with rtnetlink.
- Connect the live map to kernel-backed monitoring snapshots.
- Add an animated gateway halo that respects the GTK reduced-animation preference.
- Preserve unknown state for cache-only observations and apply an offline grace period.
- Preserve last-known state when snapshot collection fails.

### Runtime, packaging and project cleanup
- Remove SQLAlchemy, Scapy, psutil and legacy management packages from runtime dependencies.
- Remove obsolete firewall, policy, manager, ORM, scheduler, deep-scan and multi-page GUI source modules.
- Remove the old PyInstaller release workflow and helpers.
- Add GNOME 51 Flatpak manifest, launcher, desktop entry, AppStream metadata and SVG icon.
- Add CI smoke tests for GTK/Libadwaita and sandbox NETLINK_ROUTE access.
- Update README, roadmap, architecture, dependency audit, security and Flatpak readiness documentation.

### Remaining
- Full CI matrix and Flatpak sandbox job confirmation.
- Real CachyOS/Arch Ethernet/Wi-Fi and IPv4/IPv6 validation.
- GTK new-device/state transition animation, keyboard/accessibility and large-network layout polish.
- Real Flatpak desktop install/update/uninstall verification.

## Historical releases

The former 0.4.x application included broader discovery, management, policy and platform experiments. Those capabilities are not part of the current product.
