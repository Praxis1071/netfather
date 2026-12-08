# NetFather

NetFather is a read-only Linux desktop app for live monitoring of devices visible on the local network. It uses GTK4, Libadwaita and Linux rtnetlink.

The gateway is shown at the center of a simple, animated network map, with observed devices around it. NetFather does not scan ports, capture traffic, block devices or change network settings.

> **Discovery note:** NetFather currently observes the Linux kernel neighbor table. Devices that have not appeared in that table may not be detected.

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

NetFather is under active development. Flatpak packaging and sandbox validation are planned; a distributable Flatpak is not yet available.

See [ROADMAP.md](ROADMAP.md) for development progress.

## License

[GNU General Public License v3 or later](LICENSE).
