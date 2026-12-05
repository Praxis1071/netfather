# Flatpak Readiness

<badge>Not ready — sandbox verification pending</badge>

The runtime has been reduced to GTK4/Libadwaita plus the Python standard library for rtnetlink and monitoring state. The remaining work is packaging and proof inside a real Flatpak sandbox.

## Current runtime

- Python 3.12+
- PyGObject / GTK4 / Libadwaita from the GNOME runtime
- Python standard library for NETLINK_ROUTE sockets and data structures

No SQLAlchemy, Scapy, psutil, Nmap, NetworkManager, iproute2 CLI, getent, pkexec, nftables, tc or raw packet socket is required by the active runtime.

## Current implementation

- Rtnetlink parser for link, IPv4/IPv6 address, route and neighbor messages.
- NETLINK_ROUTE dump client with sequence/error/completion handling.
- Event socket for link/address/route/neighbor multicast groups.
- GTK-independent monitoring controller with immutable snapshots.
- Passive interface/gateway and neighbor observation.
- In-memory presence state and grace period.
- GTK radial map connected to live snapshots.

## Missing packaging artifacts

- Flatpak manifest and pinned GNOME Platform/SDK.
- Desktop entry, AppStream metainfo and application icon.
- Reproducible Flatpak build/install/run CI job.
- Real in-sandbox network tests.

## Target permissions

Start with:
- display socket(s) required by the selected runtime;
- IPC required by GTK desktop integration;
- `--share=network` for local network observation.

Do not request host filesystem access, broad system-bus access, device access, root, privileged helpers or raw-device permissions to compensate for an unverified assumption.

## Required verification

1. Build from a clean checkout using a pinned GNOME Platform/SDK.
2. Install and launch in a sandbox as an ordinary user.
3. Confirm the app starts without a database, host command or system service.
4. Verify link/address/default-route and IPv4/IPv6 neighbor dumps.
5. Verify kernel multicast notifications and clean socket shutdown.
6. Verify Ethernet/Wi-Fi changes, DHCP address changes and network-context switches.
7. Verify event-overrun and unavailable-source fallback behavior.
8. Confirm no host filesystem or broad system-bus permission is needed.
9. Confirm network inventory remains local and no packet payload is captured.

Flatpak support may be called ready only after these gates pass in CI and on a real desktop session.
