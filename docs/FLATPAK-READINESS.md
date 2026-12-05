# Flatpak Readiness Audit

**Audit date:** 2026-12-05  
**Target:** GNOME Platform + GTK4/Libadwaita Flatpak, normal user privileges.

This is a technical blocker list, not a claim that Flatpak packaging is complete.

## Current blockers found in the main-branch runtime path

| Area | Current implementation | Why it must change |
|---|---|---|
| Initial network status | `network/interface.py` calls `ip route get 8.8.8.8`, reads `ip addr`, and falls back to a UDP route-selection socket | Depends on a host command and uses an external destination to infer the local route; replace with local route/interface data |
| Neighbor snapshot | `network/discovery.py` invokes `ip neigh` and `ip -6 neigh` | The Flatpak runtime is not guaranteed to contain the host's iproute2 binary |
| Live neighbor events | `network/presence.py` launches `ip monitor neigh` | Same host-command dependency; replace with an in-process rtnetlink listener |
| Active discovery | Scapy Ethernet/ARP raw-socket probe | Not a safe baseline for a sandboxed, unprivileged desktop application; remove from the product path |
| Deep inventory | Optional Nmap, port/service/OS hints, and privilege elevation | Explicitly outside the product scope; remove implementation and dependency |
| Hostname enrichment | `getent` subprocess and optional DHCP lease paths | Host command and host filesystem assumptions; keep only sandbox-safe, bounded name evidence if needed |
| NetworkManager signals | GObject NetworkManager client | Requires NetworkManager availability and a system-bus permission; the app must also work on systems using other network managers |
| Persistence | SQLAlchemy models and device manager require a MAC address for stable device rows | IP-only observations must be retained; old profile/rule/event/service history is unnecessary for a live monitor |
| Packaging | No Flatpak manifest, desktop entry, AppStream metainfo or application icon currently exists | A real Flatpak build/install/run pipeline must be added |
| Dependencies | SQLAlchemy, psutil and Scapy are declared; firewall/monitor/scheduler packages are included in the wheel | Reduce the runtime to the smallest dependency set after replacing the old database/discovery path |

## Target runtime

The desired runtime should use only:
- Python supplied by the GNOME runtime;
- GTK4, Libadwaita and PyGObject supplied by the runtime;
- Python standard-library networking primitives for rtnetlink and local interface state;
- a small in-memory presence/identity model, unless a concrete user-visible requirement justifies minimal local persistence.

No runtime dependency on Nmap, Scapy, iproute2 command-line tools, getent, pkexec, nftables, tc, or a system-wide NetworkManager service.

## Flatpak permissions

Start with the smallest permission set:
- Wayland socket and X11 fallback for display;
- IPC for GTK desktop integration;
- network sharing for observing the local network.

Do not request host filesystem access, host command execution, root, raw-device access, broad system-bus access, or privileged helper services. Add a permission only if a tested feature demonstrably needs it and the user-facing behavior cannot be delivered without it.

## Implementation order

1. Replace shell-based interface/neighbor reads with in-process rtnetlink.
2. Replace `ip monitor neigh` with an in-process neighbor event listener.
3. Remove Scapy/ARP, Nmap/deep-scan, getent/DHCP lease and NetworkManager-only code paths.
4. Replace SQLAlchemy/device-management history with a minimal in-memory device presence model; support observations without MAC.
5. Remove legacy GUI pages, policy/firewall/scheduler/monitor modules, obsolete ORM models and configuration.
6. Remove unused dependencies and reduce the installable Python packages.
7. Add Flatpak manifest, desktop entry, AppStream metadata and icon.
8. Build and run inside Flatpak CI; verify Ethernet, Wi-Fi, IPv4, IPv6, network changes, and permission-denied fallback.

## Acceptance

Flatpak is not considered ready until a clean build installs and launches in a sandbox, the user can start/stop monitoring, devices are discovered using only sandbox-available local evidence, and the UI remains responsive without extra privileges.
