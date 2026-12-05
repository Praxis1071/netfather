# NetFather — Runtime Dependency Audit

**Audit date:** 2026-12-05  
**Branch:** `main`  
**Audited revision:** `c445ab09992696296cf5a870968cb9e7004f6e49`  
**Purpose:** Establish the smallest safe path from the current legacy runtime to the Flatpak-targeted live local-network monitor.

This document records the current implementation, not the intended final architecture. No runtime code is removed by this audit.

## 1. Current application entry path

The installed entry point is `netfather = gui.app:main`.

The active application startup currently wires these components:

```text
gui.app
 ├─ core.config / core.i18n / gui.theme
 ├─ core.database.Database (SQLAlchemy + SQLite)
 ├─ gui.state.ApplicationState
 ├─ gui.tasks.BackgroundTaskRunner
 ├─ network.interface.get_network_status
 ├─ network.network_manager.NetworkManagerObserver
 └─ network.live_presence.LivePresenceService
     ├─ manager.device_manager.DeviceManager
     ├─ network.discovery_service.DiscoveryService
     │   └─ network.discovery
     └─ network.presence.PresenceMonitor
```

The window is a two-state landing/live flow. The live page is currently `gui.topology_page.TopologyPage`; it consumes the existing database and task runner. The visual entry flow is reusable, but its data/service contracts are still coupled to the legacy device-management model.

## 2. Live path: blockers and replacement targets

| Current module/path | Current behavior | Flatpak/product issue | Required direction |
|---|---|---|---|
| `network/interface.py` | Calls `ip route get 8.8.8.8`, `ip addr`; falls back to a UDP route-selection socket targeting 8.8.8.8 | Host binary dependency and external-target route inference | Read local links, addresses and default routes directly through rtnetlink |
| `network/discovery.py` | Calls `ip neigh` / `ip -6 neigh`; contains Scapy ARP, optional Nmap/deep scan, `getent`, DHCP lease and device/OS enrichment | Host commands, raw-socket assumptions and explicitly excluded inventory features | Keep only local neighbor snapshot parsing and bounded, evidence-based fields; replace command reads in-process |
| `network/presence.py` | Neighbor event monitoring through `ip monitor neigh` subprocess | Host command dependency | In-process NETLINK_ROUTE / RTMGRP_NEIGH listener |
| `network/live_presence.py` | Timer-driven reconciliation backed by database and DeviceManager | Couples monitoring lifecycle to legacy persistence and MAC identity | Preserve lifecycle/single-flight/cancellation behavior while moving to a small in-memory presence model |
| `network/discovery_service.py` | Coordinates discovery and DeviceManager reconciliation | Reconciliation expects the legacy registered-device model | Replace with a GTK-independent monitoring controller and immutable snapshots |
| `network/network_manager.py` | NetworkManager/GObject observer | Adds a NetworkManager-specific system integration and bus assumptions | Prefer route/link/address rtnetlink notifications; NetworkManager must not be required |
| `network/enrichment.py`, `network/device.py` | Name/vendor and other enrichment | Some paths use host data or external lookup assumptions | Keep only locally available, bounded, optional evidence; unknown values remain unknown |
| `manager/device_manager.py`, `models/device.py` | Persistent devices keyed by mandatory MAC, user/device management and event history | MAC-less observations cannot be represented; user management is outside scope | Replace runtime dependency with IP-capable observation/presence records; do not equate IP with permanent identity |

### Important discovery correctness constraints

- A missing neighbor entry is not, by itself, proof that a device is offline.
- Preserve debounce/grace-period behavior and distinguish incomplete data from a successful empty snapshot.
- A positive observation without a MAC must still be displayable.
- Do not merge different MAC claims merely because their IP address matches.
- Network/interface changes must invalidate or separate observations from the previous network.
- Stop/cancel must release sockets, worker threads, timers and callbacks before application/database teardown.
- No root, raw socket, host command, port scan or traffic capture is required for the baseline monitor.

## 3. Legacy product surface still present

The repository still contains installable legacy packages and GUI modules:

- GUI pages: dashboard, devices, discovery, events, monitoring, profiles, rules, settings and topology.
- Management packages: firewall, manager, scheduler and monitor.
- ORM/history models: profiles, rules, policy groups/assignments, events, network evidence and scan records.
- Discovery extras: deep scan, Nmap integration, Scapy ARP, hostname lookup and vendor enrichment.

These are confirmed scope-removal candidates, but they are **not safe to delete yet**. Current application imports, ORM relationships, test imports and CI jobs still reference parts of them. Removal must follow replacement of the active runtime path and a fresh import/test audit.

## 4. Packaging and dependency findings

Current declared runtime dependencies in `pyproject.toml` and `requirements.txt`:

- `PyGObject`: required for GTK4/Libadwaita UI.
- `SQLAlchemy`: currently pulled into application startup and the legacy device manager; remove only after the in-memory monitoring model replaces this path.
- `psutil`: declared, but its necessity for the final live-monitor path has not yet been established.
- `scapy`: used by the active discovery module's optional ARP/ICMP paths; remove after those paths are removed from the product runtime.

The setuptools package list explicitly installs `models`, `manager`, `monitor`, `scheduler` and `firewall`. This keeps legacy functionality in the distribution even if the visible window is simplified.

The current CI still installs GTK/PyGObject and runs the full legacy suite, including firewall/network-namespace and multi-workspace GTK integration jobs. Those jobs must be replaced or narrowed only after the new monitor tests cover the retained behavior.

There is no Flatpak manifest, desktop entry, AppStream metainfo or application icon in the current tracked root tree.

## 5. Preserve versus retire

### Preserve and adapt

- GTK4 + Libadwaita application/window and existing visual theme.
- The two-state landing/live-monitoring interaction.
- The gateway-centered radial map and its accessible device-list equivalent.
- Background task execution and safe GTK-main-thread state delivery.
- Existing presence correctness lessons: single-flight reconciliation, cancellation, grace period, incomplete-scan semantics and orderly shutdown.
- Localized UI strings where they still describe the new product.
- Evidence-aware handling of hostname/vendor fields; do not fabricate identity.

### Retire after replacement

- Firewall/nftables enforcement and privilege elevation.
- Profiles, groups, rules, policy engine/services and schedules.
- Deep scan, Nmap, port/service inventory, OS fingerprinting and ICMP probing.
- Scapy raw-socket ARP discovery.
- Host `ip` and `getent` subprocess dependencies.
- NetworkManager-only monitoring dependency.
- Device registration/edit/delete and MAC-required device inventory.
- Event/audit history, scan history and policy-related ORM tables.
- Legacy GUI pages and their navigation/state/configuration contracts.

## 6. Safe implementation sequence

1. Implement a small pure-Python rtnetlink module for link/address/default-route and neighbor snapshots. Keep parsing separate from socket I/O so it can be unit-tested without privileges.
2. Add focused tests for netlink message parsing, malformed/truncated messages, sequence handling, IPv4/IPv6 addresses, default routes and neighbor states.
3. Replace `network/interface.py` host-command route/address reads with the new local kernel data source.
4. Replace `ip neigh` snapshot reads and `ip monitor neigh` with rtnetlink snapshots/events. Retain the current presence grace-period and incomplete-data semantics.
5. Introduce a minimal IP-capable in-memory device/presence model and a GTK-independent controller. Keep the existing UI contract stable during this transition.
6. Remove Scapy, Nmap/deep-scan, `getent`, DHCP lease and NetworkManager-only runtime paths.
7. Update the live map to consume the new snapshots; then remove obsolete database, managers, models, pages and tests in dependency order.
8. Reduce runtime dependencies/package discovery and revise CI around the new product.
9. Add the Flatpak manifest, desktop/AppStream metadata and icon; verify behavior inside the actual sandbox before claiming Flatpak readiness.

## 7. Non-goals for this audit

- No GUI redesign or QSS rewrite.
- No new network management feature.
- No deletion of runtime modules before replacements and import/test coverage exist.
- No claim that rtnetlink access or Flatpak sandbox behavior is already verified.
- No marking of an implementation phase complete based only on source inspection.
