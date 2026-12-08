# NetFather

NetFather is a read-only Linux desktop app for live monitoring of devices visible on the local network. It uses GTK4, Libadwaita and Linux rtnetlink.

The gateway is shown at the center of a simple, animated network map, with observed devices around it. NetFather does not scan ports, capture traffic, block devices or change network settings.

> **Discovery note:** Starting Live Monitor combines Linux rtnetlink ARP/NDP neighbor observation with bounded IPv4 ICMP probing, link-local IPv6 ICMPv6 multicast, mDNS/DNS-SD over IPv4 and IPv6, plus SSDP/UPnP and WS-Discovery over both IPv4 and IPv6. It does not use raw sockets, require root, or scan ports. mDNS A/AAAA records can also provide a local hostname for a uniquely matched device. Devices that suppress ICMP/multicast or do not advertise services can still remain undiscovered; a timeout alone never means a device is offline.

## Requirements

- Linux
- Python 3.12 or newer
- GTK4 and Libadwaita
- PyGObject

Install the system dependencies:

**Arch Linux / CachyOS**
```bash
sudo pacman -S --needed python gtk4 libadwaita python-gobject
```

**Debian / Ubuntu**
```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
```

## Run

Clone the repository, enter its directory, then run:

```bash
python3 netfather.py
```

No virtual environment or package installation is required. Python, GTK4, Libadwaita and PyGObject are provided by the system.

## Tests

Install pytest using your distribution's package manager, then run:

```bash
python3 -m pytest -q
```

## Project status

NetFather is under active development. A GNOME 51 Flatpak manifest and CI build/install/sandbox smoke test are in place, but no release package is published yet. Real CachyOS/Arch LAN validation, including Ethernet/Wi-Fi, DHCP changes, sleeping devices and dual-stack behavior, remains open.

See [ROADMAP.md](ROADMAP.md) for development progress and [the real-network validation guide](docs/REAL-NETWORK-VALIDATION.md) for CachyOS/Arch LAN testing.

## License

[GNU General Public License v3 or later](LICENSE).
