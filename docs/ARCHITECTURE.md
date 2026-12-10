# NetFather Architecture

NetFather is a Linux desktop application for **read-only live local-network observation**. GTK4 + Libadwaita is the presentation layer. The application observes local kernel network metadata; it is not a router, firewall manager, scanner suite or traffic analyzer.

## Product invariants

- Observe the local network represented by the active local interface/address/default route.
- Do not modify network configuration or traffic.
- Do not block devices or apply policy.
- Do not perform port/service/OS scans or packet-content capture.
- Never infer device identity or reachability from missing data alone.
- Run as an ordinary desktop user; do not require root or a privileged helper.
- Keep observations in memory and on the local device only.
- Request only sandbox permissions proven necessary by integration tests.

## Runtime architecture

```text
GTK4 / Libadwaita
       |
       v
NetFatherApplication
       |
       +---- BackgroundTaskRunner (landing-screen network summary)
       |
       v
MonitoringController (GTK-independent)
       |
       +---- RtnetlinkClient: link/address/route/neighbor dumps
       +---- RtnetlinkEventSocket: kernel multicast notifications
       +---- IPv4DiscoveryWorker: bounded on-link ICMP sweep + ARP result collection
       +---- IPv6 link-local all-nodes probe (no prefix enumeration)
       +---- Presence grace period and network-context reconciliation
       |
       v
Immutable MonitoringSnapshot
       |
       +---- NetworkTopology projection
       |
       v
GTK radial map + accessible device list
```

The controller owns the event socket and worker lifecycle. It publishes immutable snapshots; GTK consumers marshal them to the main context. The device inventory is in-memory and is not backed by a database.

## Package responsibilities

| Package | Responsibility |
|---|---|
| `gui/` | Landing screen, live map, accessible device list and read-only details |
| `network/rtnetlink.py` | Netlink wire-format parsing, kernel dump transport and event socket |
| `network/interface.py` | Local interface, address and default-route projection |
| `network/discovery.py` | Bounded IPv4 active sweep, ARP neighbor collection and IPv6 link-local discovery |
| `network/monitoring.py` | Monitoring lifecycle, reconciliation, presence grace and immutable snapshots |
| `network/topology.py` | Gateway-centered display projection |
| `core/` | Minimal configuration, localization, logging and platform paths |

## Kernel observation and active discovery

- Uses Linux `AF_NETLINK / NETLINK_ROUTE`; no raw packet socket is used.
- IPv4 discovery sends bounded ICMP datagrams to every eligible on-link address. The kernel resolves each Ethernet neighbor through ARP; NetFather collects matching NUD_REACHABLE entries for the scanned targets on the selected interface. This also discovers hosts that do not answer Echo Requests.
- Link, address, route and neighbor dumps are requested sequentially.
- Each dump uses a distinct sequence number and validates sender, sequence, kernel errors, completion and interrupted dumps.
- Event subscription covers link, IPv4/IPv6 address, route and neighbor groups.
- Event queue overrun requests a fresh snapshot.
- Kernel event socket closure is owned by the monitoring controller.
- A periodic snapshot reconciles missed events; event notifications alone are not treated as an authoritative inventory.

The four initial dumps are sequential, not an atomic kernel transaction. The controller reconciles later notifications and periodic snapshots to converge state.

## Presence semantics

- **Online:** a recent NUD REACHABLE observation supports presence.
- **Offline:** explicit NUD FAILED evidence remains after the configured grace period.
- **Unknown:** the record exists only as cache evidence or no positive observation has been seen.
- STALE, DELAY, PROBE, PERMANENT, NOARP, NONE, FAILED, INCOMPLETE and a deleted neighbor do not independently confirm presence.
- A missing neighbor entry or a failed snapshot is not proof that a device is offline.
- Failed snapshots preserve the last in-memory state and do not age devices out.
- A MAC is supporting identity evidence, not a permanent identifier; records are scoped to an interface.
- IP addresses are observations, not permanent device identities.
- A local network-context change clears prior-network records. A DHCP address change inside the same subnet does not.

## Threading and lifecycle

- Netlink I/O and reconciliation run outside the GTK main thread.
- GTK state changes are marshalled to the GTK main context.
- Start/stop are idempotent.
- Stop closes the event socket and joins the worker before returning.
- A failed event subscription degrades to periodic snapshots; it does not silently disable observation.
- Failed or partial snapshots preserve prior state.
- UI listeners are detached when the live page stops or closes.

## Dependencies

The runtime package currently declares only PyGObject. Python standard-library modules provide the netlink transport and state model. SQLAlchemy, Scapy, psutil, Nmap, NetworkManager, iproute2 CLI and privileged helpers are not runtime requirements.

Development/test dependencies are kept separately in `requirements-dev.txt`.

## Flatpak constraints

- Pin a GNOME runtime/SDK containing Python, GTK4 and Libadwaita.
- Begin with display/IPC permissions, exact app D-Bus name ownership and `--share=network`.
- Do not request host filesystem access, broad system bus, root, device access, host command execution or raw-socket capabilities.
- Verify NETLINK_ROUTE dump and multicast access inside the actual sandbox. Host tests do not prove Flatpak compatibility.
- If a source is unavailable, show unknown/degraded state rather than broadening permissions.
- Do not claim Flatpak readiness until build/install/run and network scenarios pass inside the sandbox.

## Validation gates

- Parser tests for valid, malformed, truncated and multipart messages.
- Kernel integration tests for link/address/route/neighbor dumps and event subscription lifecycle.
- Presence tests for REACHABLE, cache-only states, grace expiry, failed snapshots and network changes.
- Lifecycle tests for repeated start/stop, socket closure, event overrun and stale callbacks.
- GTK tests for narrow windows, keyboard/accessibility, high contrast, reduced motion and live snapshot updates.
- Flatpak build/install/run tests using the declared minimal permissions.
