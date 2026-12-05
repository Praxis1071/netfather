# Flatpak Readiness

**Status: not ready — build and sandbox verification are pending.**

The runtime has been reduced to GTK4/Libadwaita plus the Python standard library for rtnetlink and monitoring state. A GNOME 51 Flatpak manifest and desktop metadata now exist; passing sandbox verification is still required.

## Current runtime

- Python 3.12+
- PyGObject / GTK4 / Libadwaita from GNOME Platform 51
- Python standard library for NETLINK_ROUTE sockets and data structures

No SQLAlchemy, Scapy, psutil, Nmap, NetworkManager, iproute2 CLI, getent, pkexec, nftables, tc or raw packet socket is required by the active runtime.

## Implemented packaging artifacts

- packaging/flatpak/org.praxis1071.NetFather.yml — GNOME Platform/SDK 51 manifest.
- packaging/flatpak/netfather-launcher — runtime launcher.
- Desktop entry, AppStream metainfo and scalable SVG application icon.
- CI job to build/install the app and smoke-test GTK/Libadwaita and NETLINK_ROUTE access.

The build and sandbox smoke-test job has been added but its successful result has not yet been confirmed.

## Current implementation

- Rtnetlink parser for link, IPv4/IPv6 address, route and neighbor messages.
- NETLINK_ROUTE dump client with sequence/error/completion handling.
- Event socket for link/address/route/neighbor multicast groups.
- GTK-independent monitoring controller with immutable snapshots.
- Passive interface/gateway and neighbor observation.
- In-memory presence state and grace period.
- GTK radial map connected to live snapshots.

## Target permissions

The manifest currently requests only:
- display socket: Wayland and fallback X11;
- IPC sharing for desktop integration;
- network namespace sharing for local network observation;
- ownership of the application's exact D-Bus name for GApplication registration, not unrestricted session-bus access.

It does not request host filesystem access, broad system-bus access, device access, root, privileged helpers or raw-device permissions.

## Required verification

1. Build from a clean checkout using the pinned GNOME 51 Platform/SDK.
2. Install and launch in a sandbox as an ordinary user.
3. Confirm the app starts without a database, host command or system service.
4. Verify link/address/default-route and IPv4/IPv6 neighbor dumps.
5. Verify kernel multicast subscription and clean socket shutdown.
6. Verify Ethernet/Wi-Fi changes, DHCP address changes and network-context switches on a real host.
7. Verify event-overrun and unavailable-source fallback behavior.
8. Confirm no host filesystem or broad system-bus permission is needed.
9. Confirm network inventory remains local and no packet payload is captured.

Flatpak support may be called ready only after the CI sandbox job passes and real desktop verification is complete.
