# NetFather Architecture

NetFather is a Linux desktop application for **read-only live local-network observation**. GTK4 + Libadwaita is the presentation layer; the product is not a router, firewall manager, scanner suite, or traffic analyzer.

## Product invariants

- Observe only the local network selected by the host's active local route/interface.
- Do not modify network configuration or traffic.
- Do not block devices or apply policy.
- Do not perform port/service/OS scans or packet-content capture.
- Never infer device identity or reachability from missing data alone.
- Run as an ordinary desktop user; do not require root or a privileged helper.
- Keep network observations local and minimize retained data.
- A sandbox permission is added only when a tested, essential feature requires it.

## Target architecture

    GTK4 / Libadwaita
           |
           v
    Application State
           |
           v
    Live Monitoring Controller (GTK-independent)
           |
           +---- Initial local snapshot
           +---- rtnetlink link/address/route notifications
           +---- rtnetlink neighbor snapshot/events
           +---- Bounded reconciliation
           |
           v
    In-memory presence + identity model
           |
           +---- Immutable monitoring snapshot
           |
           v
    GTK main-thread presentation

Persistent storage is not a default architectural requirement. Keep only the minimum local state if a concrete user-visible continuity requirement justifies it.

## Package responsibilities

| Package | Target responsibility |
|---|---|
| gui/ | Landing flow, radial map, accessible device list, read-only details |
| network/ | rtnetlink transport/parsing, local route/interface state, neighbor observations |
| monitoring/ (target) | Lifecycle, reconciliation, presence state and immutable snapshots |
| core/ | Configuration, localization, logging and application lifecycle |
| models/ (temporary) | Legacy persistence; remove or replace after runtime migration |

The monitoring/ package is a target boundary, not yet a claim that the package exists. Current migration status is recorded in DEPENDENCY-AUDIT.md.

## Current runtime versus target

The active application still imports SQLAlchemy-backed Database, LivePresenceService, DeviceManager, and the existing discovery/presence path. The existing network/interface.py and network/presence.py still invoke host ip commands. Scapy and legacy management packages remain in the distribution.

The new network/rtnetlink.py currently provides pure message/attribute decoders and data records. It does **not** yet open a netlink socket, issue kernel dump requests, subscribe to multicast groups, or establish Flatpak compatibility.

Do not remove the legacy path until its replacement has equivalent tests and the application is wired to the new controller.

## Presence semantics

- **Online:** recent positive evidence supports reachability.
- **Offline:** the grace period elapsed and a successful reconciliation supports absence.
- **Unknown:** evidence is missing, incomplete, contradictory, or unavailable.
- A missing neighbor entry, cache aging, INCOMPLETE/FAILED state, or a failed data source is not by itself proof that a device is offline.
- A cache-only record must not refresh positive reachability.
- A MAC address is supporting identity evidence, not a guaranteed permanent identifier.
- IP addresses are paths/observations, not permanent device identity.
- A network/interface change starts a distinct observation context; old-network devices must not appear active on the new network.

## Threading and lifecycle

- Netlink I/O and reconciliation run outside the GTK main thread.
- GTK state changes are marshalled to the GTK main context.
- Start/stop operations are idempotent and cancellation-aware.
- Stop must release sockets, subscriptions, timers, workers and callbacks.
- Shutdown must not leave a worker able to publish into a destroyed window or closed store.
- Failed or partial snapshots preserve prior state rather than expiring all missing devices.

## Flatpak constraints

- Use a pinned GNOME runtime/SDK with GTK4 and Libadwaita.
- Start with display/IPC permissions and --share=network; do not request host filesystem access, broad system bus, root, devices or host command execution.
- Do not assume ip, nmap, getent, pkexec, iw or NetworkManager is present/available.
- Prefer Linux rtnetlink and standard-library code.
- Raw packet sockets and active ARP probing are not baseline requirements.
- Verify socket access and multicast notifications inside the actual Flatpak sandbox. Do not infer sandbox support from a host test.
- If a field cannot be read, show unknown/degraded state instead of requesting broad permissions.

## Safe migration order

1. Implement and test rtnetlink wire-format parsing.
2. Implement a bounded netlink socket client with sequence/error handling and clean cancellation.
3. Add link/address/route/neighbor dump requests and event subscriptions.
4. Replace host-command reads in interface and neighbor paths.
5. Introduce a GTK-independent in-memory monitoring controller and immutable snapshots.
6. Connect the GTK map/list to the new snapshot contract.
7. Remove Scapy/deep scan, hostname subprocess/lease assumptions and NetworkManager-only dependency.
8. Remove legacy GUI, management, policy, firewall, scheduler and obsolete ORM paths in dependency order.
9. Narrow dependencies, packaging, CI and docs.
10. Add Flatpak manifest/metadata/icon and verify build/install/run in sandbox on Ethernet and Wi-Fi.

## Validation gates

No phase is complete without evidence:
- parser tests for valid, malformed, truncated and multipart netlink messages;
- kernel integration tests for link/address/route/neighbor dumps and event delivery;
- lifecycle tests for cancellation, repeated start/stop, socket closure and stale callbacks;
- network tests for DHCP changes, Wi-Fi roaming, IPv4/IPv6, cache aging and network switches;
- GTK tests for responsive layout, keyboard/accessibility, reduced motion and live state updates;
- Flatpak build/install/run tests using the declared minimal permissions.
