# Flatpak Readiness

**Status: not ready.** This document tracks blockers and acceptance evidence. It is not a statement that the current application works inside Flatpak.

## Current blockers

| Area | Current state | Required change |
|---|---|---|
| Interface/gateway | network/interface.py uses ip route get, ip addr and an external UDP route probe | Use local rtnetlink link/address/default-route data |
| Neighbor snapshot | Legacy discovery calls ip neigh / ip -6 neigh | Use in-process rtnetlink dumps |
| Live events | network/presence.py launches ip monitor neigh | Subscribe to NETLINK_ROUTE neighbor multicast |
| Parser | network/rtnetlink.py has pure decoders and tests | Add socket transport, dump/sequence/error handling and kernel integration tests |
| Active discovery | Legacy Scapy/raw-socket path remains | Remove from baseline runtime; passive neighbor observations must work without raw sockets |
| Deep inventory | Nmap/port/service/OS discovery remains in legacy modules | Remove from product and package runtime |
| Hostname | Legacy getent and lease-file paths remain | Keep only optional sandbox-safe local evidence, or omit hostname |
| Network manager | NetworkManager-specific observer remains in active startup | Make the product independent of NetworkManager |
| Persistence | SQLAlchemy/DeviceManager remain in active path | Replace with in-memory IP-capable observation/presence model unless persistence is proven necessary |
| Distribution | No Flatpak manifest, desktop entry, AppStream metainfo or icon exists | Add reproducible Flatpak build/install/run pipeline |

## Target permissions

Start with the minimum:
- display socket(s) required by the selected runtime;
- IPC required by GTK desktop integration;
- --share=network for local network observation.

Do not add host filesystem access, broad system-bus access, device access, root, privileged helpers or raw-device permissions to make legacy code work.

## Target runtime dependencies

- Python from the GNOME runtime.
- GTK4, Libadwaita and PyGObject from the runtime.
- Python standard library for rtnetlink and local data structures.
- No Scapy, Nmap, iproute2 CLI, getent, pkexec, nftables, tc or NetworkManager service dependency.

Do not remove dependencies until all active imports and tests have been migrated.

## Required verification

1. Build from a clean checkout using the pinned GNOME Platform/SDK.
2. Install and launch in a sandbox as an ordinary user.
3. Confirm start/stop, clean shutdown and no GTK blocking.
4. Verify Ethernet and Wi-Fi local interface/address/default-route reads.
5. Verify IPv4 and supported IPv6 neighbor snapshots and multicast events.
6. Verify link/network changes and stale-device handling.
7. Verify behavior when a data source is unavailable or denied.
8. Confirm no host filesystem or broad system-bus permission is required.
9. Confirm all user-visible data remains local.

Flatpak support may be called ready only after these gates pass in CI and on a real desktop session.
