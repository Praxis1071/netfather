"""Radial, read-only live network map for NetFather."""
from __future__ import annotations

import math
from datetime import datetime

from gi.repository import Gdk, GLib, Gtk

from core.database import Database
from core.i18n import tr
from gui.tasks import BackgroundTaskRunner
from network.topology import NetworkTopology, TopologyNode, build_topology


class TopologyPage(Gtk.Box):
    """Show the local gateway as a hub and observed devices around it."""

    def __init__(self, database: Database, tasks: BackgroundTaskRunner, on_stop=None) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.set_margin_top(24)
        self.set_margin_bottom(24)
        self.set_margin_start(24)
        self.set_margin_end(24)
        self.database = database
        self.tasks = tasks
        self.on_stop = on_stop
        self._started = False
        self._cleaned = False
        self._busy = False
        self._refresh_source: int | None = None
        self._topology = NetworkTopology()
        self._hit_targets: list[tuple[float, float, TopologyNode]] = []

        heading = Gtk.Label(label=tr("Live network"), xalign=0)
        heading.add_css_class("title-1")
        self.append(heading)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        header.set_hexpand(True)
        self.status = Gtk.Label(label=tr("Waiting for network data…"), xalign=0, wrap=True)
        self.status.add_css_class("dim-label")
        self.status.set_hexpand(True)
        header.append(self.status)
        self.stop_button = Gtk.Button(label=tr("Stop monitoring"))
        self.stop_button.add_css_class("destructive-action")
        self.stop_button.connect("clicked", lambda _button: self.on_stop() if self.on_stop else None)
        header.append(self.stop_button)
        self.refresh_button = Gtk.Button(icon_name="view-refresh-symbolic")
        self.refresh_button.set_tooltip_text(tr("Refresh network map"))
        self.refresh_button.connect("clicked", lambda _button: self.refresh())
        header.append(self.refresh_button)
        self.append(header)

        self.summary = Gtk.Label(xalign=0, wrap=True)
        self.summary.add_css_class("heading")
        self.append(self.summary)

        self.map_area = Gtk.DrawingArea()
        self.map_area.set_content_width(1)
        self.map_area.set_content_height(600)
        self.map_area.set_hexpand(True)
        self.map_area.set_vexpand(True)
        self.map_area.set_draw_func(self._draw_map)
        self.map_area.add_css_class("network-map")
        click = Gtk.GestureClick()
        click.connect("pressed", self._on_map_pressed)
        self.map_area.add_controller(click)

        map_frame = Gtk.Frame()
        map_frame.set_child(self.map_area)
        map_frame.set_vexpand(True)
        self.append(map_frame)

        self.devices_expander = Gtk.Expander(label=tr("Accessible device list"))
        self.device_list = Gtk.ListBox()
        self.device_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.device_list.connect("row-activated", self._on_list_activated)
        self.devices_expander.set_child(self.device_list)
        self.append(self.devices_expander)

        self.popover = Gtk.Popover()
        self.popover.set_position(Gtk.PositionType.RIGHT)
        self.popover.set_autohide(True)
        self.popover.set_parent(self.map_area)
    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self.refresh()
        self._refresh_source = GLib.timeout_add_seconds(5, self._periodic_refresh)

    def _periodic_refresh(self) -> bool:
        if self.get_root() is None:
            self._refresh_source = None
            return GLib.SOURCE_REMOVE
        if not self._busy:
            self.refresh()
        return GLib.SOURCE_CONTINUE

    def stop(self) -> None:
        """Pause periodic refresh while keeping the page reusable."""
        self._started = False
        if self._refresh_source is not None:
            GLib.source_remove(self._refresh_source)
            self._refresh_source = None
        self.popover.popdown()

    def cleanup(self) -> None:
        """Release GTK resources once when the owning window is closing."""
        if self._cleaned:
            return
        self.stop()
        self.popover.unparent()
        self._cleaned = True

    def refresh(self) -> None:
        if self._busy:
            return
        self._busy = True
        self.refresh_button.set_sensitive(False)
        self.status.set_text(tr("Updating local network map…"))
        self.tasks.submit(
            lambda: build_topology(self.database),
            self._refresh_finished,
            self._refresh_failed,
        )

    def _refresh_finished(self, topology: NetworkTopology) -> None:
        self._busy = False
        self.refresh_button.set_sensitive(True)
        self._topology = topology
        devices = [node for node in topology.nodes if node.key.startswith("device:")]
        online = sum(1 for node in devices if node.online)
        offline = len(devices) - online
        gateway = next((node for node in topology.nodes if node.kind == "router"), None)
        gateway_ip = gateway.ip if gateway and gateway.ip else tr("Unknown")
        self.summary.set_text(
            tr("{v0} devices  •  {v1} online  •  {v2} offline", v0=len(devices), v1=online, v2=offline)
        )
        self.status.set_text(
            tr("Gateway: {v0}  •  Updated {v1}", v0=gateway_ip, v1=datetime.now().astimezone().strftime("%H:%M:%S"))
        )
        self._render_device_list(devices)
        self.map_area.queue_draw()

    def _refresh_failed(self, error: BaseException) -> None:
        self._busy = False
        self.refresh_button.set_sensitive(True)
        self.status.set_text(tr("Unable to update network map: {v0}", v0=error))

    def _render_device_list(self, devices: list[TopologyNode]) -> None:
        while (child := self.device_list.get_first_child()) is not None:
            self.device_list.remove(child)
        for node in sorted(devices, key=lambda item: (not item.online, item.label.casefold())):
            row = Gtk.ListBoxRow()
            row.set_name(node.key)
            content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            content.set_margin_top(8)
            content.set_margin_bottom(8)
            content.set_margin_start(10)
            content.set_margin_end(10)
            state = Gtk.Label(label="●", xalign=0)
            state.add_css_class("status-ok" if node.online else "status-error")
            content.append(state)
            name = Gtk.Label(label=node.label, xalign=0)
            name.set_hexpand(True)
            content.append(name)
            address = Gtk.Label(label=node.ip or tr("IP unknown"), xalign=1)
            address.add_css_class("dim-label")
            address.add_css_class("mono-value")
            content.append(address)
            row.set_child(content)
            self.device_list.append(row)

    @staticmethod
    def _device_positions(count: int, width: int, height: int) -> list[tuple[float, float]]:
        """Deterministic radial placement with additional outer rings as needed."""
        if count <= 0:
            return []
        cx, cy = width / 2.0, height / 2.0
        base = min(width, height)
        result: list[tuple[float, float]] = []
        remaining = count
        ring = 0
        while remaining:
            radius = base * (0.31 + ring * 0.17)
            capacity = max(6, int((2 * math.pi * radius) / 104))
            slots = min(remaining, capacity)
            for index in range(slots):
                angle = -math.pi / 2 + (2 * math.pi * index / slots)
                result.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
            remaining -= slots
            ring += 1
        return result

    @staticmethod
    def _set_color(cr, color: tuple[float, float, float]) -> None:
        cr.set_source_rgb(*color)

    @staticmethod
    def _draw_text(cr, value: str, x: float, y: float, size: float, *, centered: bool = False) -> None:
        cr.select_font_face("Sans", 0, 0)
        cr.set_font_size(size)
        text = value if len(value) <= 22 else value[:20] + "…"
        extents = cr.text_extents(text)
        if centered:
            x -= extents.width / 2
        cr.move_to(x, y)
        cr.show_text(text)

    def _draw_map(self, _area, cr, width: int, height: int, _data=None) -> None:
        cr.set_source_rgb(0.055, 0.075, 0.105)
        cr.paint()
        cx, cy = width / 2.0, height / 2.0
        base = min(width, height)

        # Quiet orbital guides keep the map legible without competing with nodes.
        cr.set_line_width(1)
        cr.set_source_rgba(0.38, 0.52, 0.68, 0.13)
        for factor in (0.31, 0.48):
            cr.arc(cx, cy, base * factor, 0, 2 * math.pi)
            cr.stroke()

        router = next((node for node in self._topology.nodes if node.kind == "router"), None)
        devices = sorted(
            (node for node in self._topology.nodes if node.key.startswith("device:")),
            key=lambda item: item.key,
        )
        positions = self._device_positions(len(devices), width, height)
        self._hit_targets = []

        # Lines are a visual gateway relationship, not a claim about physical cabling.
        for node, (x, y) in zip(devices, positions):
            cr.set_line_width(1.5)
            cr.set_source_rgba(0.35, 0.62, 0.82, 0.42 if node.online else 0.20)
            cr.move_to(cx, cy)
            cr.line_to(x, y)
            cr.stroke()
            color = (0.18, 0.78, 0.48) if node.online else (0.88, 0.30, 0.28)
            cr.set_source_rgba(*color, 0.18)
            cr.arc(x, y, 25, 0, 2 * math.pi)
            cr.fill()
            cr.set_source_rgb(*color)
            cr.set_line_width(2)
            cr.arc(x, y, 20, 0, 2 * math.pi)
            cr.stroke()
            cr.set_source_rgb(0.91, 0.94, 0.98)
            cr.arc(x, y, 3.5, 0, 2 * math.pi)
            cr.fill()
            self._draw_text(cr, node.label, x, y + 39, 12, centered=True)
            self._draw_text(cr, node.ip or tr("IP unknown"), x, y + 54, 10, centered=True)
            self._hit_targets.append((x, y, node))

        # Central gateway is intentionally the visual anchor.
        cr.set_source_rgba(0.20, 0.62, 0.95, 0.15)
        cr.arc(cx, cy, 56, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgb(0.27, 0.67, 0.98)
        cr.set_line_width(3)
        cr.arc(cx, cy, 43, 0, 2 * math.pi)
        cr.stroke()
        cr.set_source_rgb(0.15, 0.31, 0.46)
        cr.arc(cx, cy, 35, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgb(0.92, 0.96, 1.0)
        self._draw_text(cr, "ROUTER", cx, cy - 2, 12, centered=True)
        self._draw_text(cr, "GATEWAY", cx, cy + 14, 9, centered=True)
        self._hit_targets.append((cx, cy, router or TopologyNode("router", tr("Router/Gateway"), "router")))

        if not devices:
            cr.set_source_rgba(0.85, 0.89, 0.94, 0.8)
            self._draw_text(cr, tr("No devices discovered yet"), cx, cy + 92, 13, centered=True)

    def _on_map_pressed(self, _gesture, _presses: int, x: float, y: float) -> None:
        nearest = None
        nearest_distance = 30.0
        for node_x, node_y, node in self._hit_targets:
            distance = math.hypot(node_x - x, node_y - y)
            if distance < nearest_distance:
                nearest = node
                nearest_distance = distance
        if nearest is not None:
            self._show_details(nearest, x, y)

    def _on_list_activated(self, _list, row) -> None:
        key = row.get_name()
        node = next((item for item in self._topology.nodes if item.key == key), None)
        if node is not None:
            self._show_details(node, self.map_area.get_width() / 2, self.map_area.get_height() / 2)

    def _show_details(self, node: TopologyNode, x: float, y: float) -> None:
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        panel.set_margin_top(14)
        panel.set_margin_bottom(14)
        panel.set_margin_start(14)
        panel.set_margin_end(14)
        title = Gtk.Label(label=node.label, xalign=0)
        title.add_css_class("title-3")
        panel.append(title)
        state_text = tr("Online") if node.online else tr("Offline")
        state = Gtk.Label(label=state_text, xalign=0)
        state.add_css_class("status-ok" if node.online else "status-error")
        panel.append(state)

        details = [
            (tr("IP address"), node.ip),
            (tr("MAC address"), node.mac),
            (tr("Hostname"), node.hostname),
            (tr("Manufacturer"), node.vendor),
            (tr("Network interface"), node.interface),
            (tr("Last seen"), self._format_time(node.last_seen)),
        ]
        if node.kind == "router":
            details = [
                (tr("Gateway IP"), node.ip),
                (tr("Network interface"), node.detail),
            ]
        for label, value in details:
            line = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            caption = Gtk.Label(label=label, xalign=0)
            caption.add_css_class("dim-label")
            value_label = Gtk.Label(label=value or tr("Unknown"), xalign=0, selectable=True, wrap=True)
            value_label.add_css_class("mono-value" if label in {tr("IP address"), tr("MAC address"), tr("Gateway IP")} else "body")
            line.append(caption)
            line.append(value_label)
            panel.append(line)

        self.popover.set_child(panel)
        rect = Gdk.Rectangle()
        rect.x = max(0, int(x))
        rect.y = max(0, int(y))
        rect.width = 1
        rect.height = 1
        self.popover.set_pointing_to(rect)
        self.popover.popup()

    @staticmethod
    def _format_time(value) -> str | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            if value.tzinfo is None:
                return value.strftime("%Y-%m-%d %H:%M:%S")
            return value.astimezone().strftime("%Y-%m-%d %H:%M:%S")
        return str(value)
