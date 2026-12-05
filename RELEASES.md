# Release Guide

NetFather's target distribution is **Linux Flatpak**. The previous cross-platform PyInstaller/CLI release workflow belongs to the retired product and is no longer part of the release plan.

## Current release status

- GNOME 51 Flatpak manifest: present.
- Desktop entry/AppStream metadata/SVG icon: present.
- Flatpak build and sandbox smoke-test CI job: added; successful result pending.
- Real Ethernet/Wi-Fi sandbox observation: not yet verified.
- Public Flatpak release: not ready.

## Release gates

A release candidate must satisfy all of the following:

1. The root ROADMAP.md release gates are complete.
2. The full unit and integration test suite passes on supported Linux/Python versions.
3. GTK rendering, accessibility, reduced-motion and narrow-window behavior are checked in a real graphical session.
4. Ethernet/Wi-Fi, IPv4/IPv6, DHCP changes, network switches and stop/shutdown behavior are tested.
5. Flatpak builds from a clean checkout, installs and launches with the documented minimal permissions.
6. NETLINK_ROUTE dump and multicast event subscription are verified inside the sandbox.
7. The application does not require root, host commands, raw packet sockets, Nmap or NetworkManager.
8. Version metadata, changelog, AppStream metadata and release notes agree.

Until these gates pass, describe the project as in active development and do not publish Flatpak readiness claims.
