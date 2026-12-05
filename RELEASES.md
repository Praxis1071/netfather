# Release Guide

NetFather's target distribution is **Linux Flatpak**. The previous cross-platform PyInstaller/CLI release workflow belongs to the retired product and must not be treated as the current release plan.

## Current release status

- Flatpak manifest: not yet present.
- Desktop entry/AppStream metadata/icon: not yet present.
- In-sandbox network observation: not yet verified.
- Public Flatpak release: not ready.

## Release gates

A release candidate must satisfy all of the following:

1. The root ROADMAP.md release gates are complete.
2. The full unit and integration test suite passes on supported Linux/Python versions.
3. GTK rendering, accessibility, reduced-motion and narrow-window behavior are checked in a real graphical session.
4. Ethernet/Wi-Fi, IPv4/IPv6, DHCP changes, network switches and stop/shutdown behavior are tested.
5. Flatpak builds from a clean checkout, installs and launches with the documented minimal permissions.
6. The application does not require root, host commands, raw sockets, Nmap or NetworkManager.
7. Version metadata, changelog, AppStream metadata and release notes agree.

Until these gates pass, describe the project as in active development and do not publish Flatpak readiness claims.
