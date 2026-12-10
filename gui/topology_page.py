"""Radial, read-only live network map for NetFather."""
from __future__ import annotations

import math
from datetime import datetime

from gi.repository import Adw, Gdk, GLib, Gtk

from core.i18n import tr
from network.monitoring import MonitoringController, MonitoringSnapshot
from network.topology import NetworkTopology, TopologyNode, build_topology


class TopologyPage(Gtk.Box):
    """Show the local gateway as a hub and observed devices around it."""

    def __init__(self, controller: MonitoringController, on_stop=None, on_fullscreen=None) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.set_margin_top(24)
        self.set_margin_bottom(24)
        self.set_margin_start(24)
        self.set_margin_end(24)
        self.controller = controller
        self._unsubscribe_controller = None
        self.on_stop = on_stop
        self.on_fullscreen = on_fullscreen
        self._fullscreen = False
        self._started = False
        self._cleaned = False
        self._animation_source: int | None = None
        self._phase = 0.0
        self._style_manager = Adw.StyleManager.get_default()
        self._style_signals = (
            self._style_manager.connect("notify::dark", self._on_style_changed),
            self._style_manager.connect("notify::high-contrast", self._on_style_changed),
        )
        self._settings = Gtk.Settings.get_default()
        self._settings_signal = None
        if self._settings is not None:
            self._settings_signal = self._settings.connect("notify::gtk-enable-animations", self._on_animation_preference_changed)
        self._topology = NetworkTopology()
        self._hit_targets: list[tuple[float, float, TopologyNode]] = []

        self.heading = Gtk.Label(label=tr("Live network"), xalign=0)
        self.heading.add_css_class("title-1")
        self.append(self.heading)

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
        self.fullscreen_button = Gtk.Button(label=tr("Full screen"))
        self.fullscreen_button.set_tooltip_text(tr("Show only the live network map"))
        self.fullscreen_button.connect("clicked", lambda _button: self.on_fullscreen() if self.on_fullscreen else None)
        header.append(self.fullscreen_button)
        self.append(header)

        self.summary = Gtk.Label(xalign=0, wrap=True)
        self.summary.add_css_class("heading")
        self.append(self.summary)

        self.map_area = Gtk.DrawingArea()
        self.map_area.set_content_width(600)
        self.map_area.set_content_height(600)
        self.map_area.set_tooltip_text(tr("Gateway-centered map of devices observed on the local network. Use the accessible device list to inspect devices."))
        self.map_area.set_hexpand(True)
        self.map_area.set_vexpand(True)
        self.map_area.set_draw_func(self._draw_map)
        self.map_area.add_css_class("network-map")
        click = Gtk.GestureClick()
        click.connect("pressed", self._on_map_pressed)
        self.map_area.add_controller(click)

        self.map_scroll = Gtk.ScrolledWindow()
        self.map_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.map_scroll.set_child(self.map_area)
        self.map_scroll.set_vexpand(True)

        map_frame = Gtk.Frame()
        map_frame.set_child(self.map_scroll)
        map_frame.set_vexpand(True)
        self.append(map_frame)

        self.devices_expander = Gtk.Expander(label=tr("Accessible device list"))
        self.device_list = Gtk.ListBox()
        self.device_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.device_list.connect("row-activated", self._on_list_activated)
        self.devices_expander.set_child(self.device_list)
        self.append(self.devices_expander)

        self.popover = Gtk.Popover()
        self.popover.set_position(Gtk.PositionType.RIGHT)
        self.popover.set_autohide(True)
        self.popover.set_parent(self.map_area)

    def set_fullscreen(self, enabled: bool) -> None:
        """Switch to a map-only layout while the application window is fullscreen."""
        self._fullscreen = bool(enabled)
        self.heading.set_visible(not enabled)
        self.status.set_visible(not enabled)
        self.summary.set_visible(not enabled)
        self.devices_expander.set_visible(not enabled)
        self.fullscreen_button.set_label(tr("Exit full screen") if enabled else tr("Full screen"))
        self.fullscreen_button.set_tooltip_text(tr("Return to the normal window") if enabled else tr("Show only the live network map"))
        margin = 8 if enabled else 24
        self.set_margin_top(margin)
        self.set_margin_bottom(margin)
        self.set_margin_start(margin)
        self.set_margin_end(margin)
        self.map_area.queue_draw()

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._unsubscribe_controller = self.controller.subscribe(self._on_snapshot)
        self.controller.start()
        self._start_animation_if_allowed()
        if self.controller.snapshot is not None:
            self._on_snapshot(self.controller.snapshot)
        else:
            self.status.set_text(tr("Waiting for the first kernel network snapshot…"))

    def stop(self) -> None:
        """Detach this page from the controller without owning its lifecycle."""
        self._started = False
        if self._animation_source is not None:
            GLib.source_remove(self._animation_source)
            self._animation_source = None
        if self._unsubscribe_controller is not None:
            self._unsubscribe_controller()
            self._unsubscribe_controller = None
        self.popover.popdown()

    def cleanup(self) -> None:
        """Release GTK resources once when the owning window is closing."""
        if self._cleaned:
            return
        self.stop()
        self.popover.unparent()
        for signal_id in self._style_signals:
            self._style_manager.disconnect(signal_id)
        if self._settings is not None and self._settings_signal is not None:
            self._settings.disconnect(self._settings_signal)
        self._cleaned = True

    def _animations_enabled(self) -> bool:
        return bool(
            self._settings is not None
            and self._settings.get_property("gtk-enable-animations")
        )

    def _start_animation_if_allowed(self) -> None:
        if (
            self._started
            and not self._cleaned
            and self._animations_enabled()
            and self._animation_source is None
        ):
            self._animation_source = GLib.timeout_add(80, self._animate_gateway)

    def _on_animation_preference_changed(self, *_args) -> None:
        if not self._animations_enabled() and self._animation_source is not None:
            GLib.source_remove(self._animation_source)
            self._animation_source = None
            self.map_area.queue_draw()
        else:
            self._start_animation_if_allowed()

    def _animate_gateway(self) -> bool:
        if not self._started or self._cleaned or not self._animations_enabled():
            self._animation_source = None
            return GLib.SOURCE_REMOVE
        self._phase = (self._phase + 0.075) % (2 * math.pi)
        self.map_area.queue_draw()
        return GLib.SOURCE_CONTINUE

    def _on_style_changed(self, *_args) -> None:
        if not self._cleaned:
            self.map_area.queue_draw()

    def _palette(self) -> dict[str, tuple[float, ...]]:
        dark = self._style_manager.get_dark()
        if self._style_manager.get_high_contrast():
            if dark:
                return {
                    "background": (0.0, 0.0, 0.0),
                    "foreground": (1.0, 1.0, 1.0),
                    "muted": (0.82, 0.88, 0.94, 0.55),
                    "line": (0.35, 0.78, 1.0),
                    "router": (0.38, 0.82, 1.0),
                    "router_fill": (0.08, 0.08, 0.08),
                }
            return {
                "background": (1.0, 1.0, 1.0),
                "foreground": (0.0, 0.0, 0.0),
                "muted": (0.18, 0.22, 0.28, 0.48),
                "line": (0.0, 0.24, 0.62),
                "router": (0.0, 0.25, 0.72),
                "router_fill": (0.91, 0.95, 1.0),
            }
        if dark:
            return {
                "background": (0.055, 0.075, 0.105),
                "foreground": (0.91, 0.94, 0.98),
                "muted": (0.38, 0.52, 0.68, 0.13),
                "line": (0.35, 0.62, 0.82),
                "router": (0.27, 0.67, 0.98),
                "router_fill": (0.15, 0.31, 0.46),
            }
        return {
            "background": (0.965, 0.975, 0.99),
            "foreground": (0.10, 0.15, 0.21),
            "muted": (0.25, 0.36, 0.48, 0.18),
            "line": (0.13, 0.42, 0.66),
            "router": (0.08, 0.39, 0.72),
            "router_fill": (0.78, 0.86, 0.94),
        }

    def refresh(self) -> None:
        self.status.set_text(tr("Requesting a fresh kernel network snapshot…"))
        self.controller.refresh_now()

    def _on_snapshot(self, snapshot: MonitoringSnapshot) -> None:
        if self._cleaned:
            return
        GLib.idle_add(self._refresh_finished, snapshot)

    def _refresh_finished(self, snapshot: MonitoringSnapshot) -> bool:
        if self._cleaned or not self._started:
            return GLib.SOURCE_REMOVE
        self._topology = build_topology(snapshot)
        devices = [node for node in self._topology.nodes if node.kind == "device"]
        online = sum(node.status == "online" for node in devices)
        offline = sum(node.status == "offline" for node in devices)
        unknown = len(devices) - online - offline
        gateway = snapshot.network.gateway or tr("Unknown")
        self.summary.set_text(
            tr("{v0} devices  •  {v1} online  •  {v2} offline  •  {v3} unknown",
               v0=len(devices), v1=online, v2=offline, v3=unknown)
        )
        if snapshot.error:
            status = tr("Network data temporarily unavailable: {v0}", v0=snapshot.error)
        else:
            status = tr("Gateway: {v0}  •  Updated {v1}",
                        v0=gateway,
                        v1=snapshot.captured_at.astimezone().strftime("%H:%M:%S"))
        if not snapshot.event_monitoring and snapshot.warnings:
            status += "  •  " + tr("Polling fallback")
        if snapshot.warnings:
            status += "  •  " + "  •  ".join(snapshot.warnings)
        self.status.set_text(status)
        self._update_map_extent(len(devices))
        self._render_device_list(devices)
        self.map_area.queue_draw()
        return GLib.SOURCE_REMOVE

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
            glyph = {"online": "●", "offline": "○", "unknown": "?"}.get(node.status, "?")
            state_text = {
                "online": tr("Online"),
                "offline": tr("Offline"),
                "unknown": tr("Unknown"),
            }.get(node.status, tr("Unknown"))
            state = Gtk.Label(label=f"{glyph} {state_text}", xalign=0)
            state.set_width_chars(13)
            state.add_css_class(
                "status-ok" if node.status == "online"
                else "status-error" if node.status == "offline"
                else "dim-label"
            )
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

    def _update_map_extent(self, count: int) -> None:
        """Grow the scrollable drawing surface instead of clipping outer rings."""
        base = 600
        remaining = count
        ring = 0
        outer_radius = 0.0
        while remaining:
            radius = base * (0.31 + ring * 0.17)
            capacity = max(6, int((2 * math.pi * radius) / 150))
            remaining -= min(remaining, capacity)
            outer_radius = radius
            ring += 1
        extent = max(base, math.ceil(2 * (outer_radius + 80)))
        self.map_area.set_content_width(extent)
        self.map_area.set_content_height(extent)

    @staticmethod
    def _device_positions(count: int, width: int, height: int) -> list[tuple[float, float]]:
        """Deterministic radial placement with additional outer rings as needed."""
        if count <= 0:
            return []
        cx, cy = width / 2.0, height / 2.0
        base = min(600, width, height)
        result: list[tuple[float, float]] = []
        remaining = count
        ring = 0
        while remaining:
            radius = base * (0.31 + ring * 0.17)
            capacity = max(6, int((2 * math.pi * radius) / 150))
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
        palette = self._palette()
        cr.set_source_rgb(*palette["background"])
        cr.paint()
        cx, cy = width / 2.0, height / 2.0
        base = min(width, height)

        cr.set_line_width(1)
        cr.set_source_rgba(*palette["muted"])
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

        animated = self._animation_source is not None
        phase = self._phase if animated else 0.0
        for index, (node, (x, y)) in enumerate(zip(devices, positions)):
            cr.set_line_width(1.5)
            cr.set_source_rgba(*palette["line"], 0.58 if node.status == "online" else 0.22)
            cr.move_to(cx, cy)
            cr.line_to(x, y)
            cr.stroke()
            color = ((0.12, 0.62, 0.36) if node.status == "online" else (0.78, 0.20, 0.18) if node.status == "offline" else (0.62, 0.48, 0.12))
            if animated and node.status == "online":
                progress = (phase / (2 * math.pi) + index * 0.23) % 1.0
                px, py = cx + (x - cx) * progress, cy + (y - cy) * progress
                cr.set_source_rgba(*palette["router"], 0.16)
                cr.arc(px, py, 7, 0, 2 * math.pi)
                cr.fill()
                cr.set_source_rgba(*palette["router"], 0.95)
                cr.arc(px, py, 3, 0, 2 * math.pi)
                cr.fill()
                pulse = (math.sin(phase + index * 0.7) + 1.0) / 2.0
                cr.set_source_rgba(*color, 0.07 + pulse * 0.10)
                cr.arc(x, y, 25 + pulse * 5, 0, 2 * math.pi)
                cr.fill()
            cr.set_source_rgba(*color, 0.16)
            cr.arc(x, y, 25, 0, 2 * math.pi)
            cr.fill()
            cr.set_source_rgb(*color)
            cr.set_line_width(2)
            cr.arc(x, y, 20, 0, 2 * math.pi)
            cr.stroke()
            cr.set_source_rgb(*palette["foreground"])
            cr.arc(x, y, 3.5, 0, 2 * math.pi)
            cr.fill()
            self._draw_text(cr, node.label, x, y + 39, 12, centered=True)
            self._draw_text(cr, node.ip or tr("IP unknown"), x, y + 54, 10, centered=True)
            self._hit_targets.append((x, y, node))

        pulse = math.sin(self._phase) if self._animation_source is not None else 0.0
        halo_radius = 56 + pulse * 3
        halo_alpha = 0.12 + max(0.0, pulse) * 0.035
        cr.set_source_rgba(*palette["router"], halo_alpha)
        cr.arc(cx, cy, halo_radius, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgb(*palette["router"])
        cr.set_line_width(3)
        cr.arc(cx, cy, 43, 0, 2 * math.pi)
        cr.stroke()
        cr.set_source_rgb(*palette["router_fill"])
        cr.arc(cx, cy, 35, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgb(*palette["foreground"])
        self._draw_text(cr, tr("ROUTER"), cx, cy - 2, 12, centered=True)
        self._draw_text(cr, tr("GATEWAY"), cx, cy + 14, 9, centered=True)
        self._hit_targets.append((cx, cy, router or TopologyNode("router", tr("Router/Gateway"), "router")))

        if not devices:
            cr.set_source_rgba(*palette["foreground"], 0.8)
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
        state_text = {
            "online": tr("Online"),
            "offline": tr("Offline"),
            "unknown": tr("Unknown"),
        }.get(node.status, tr("Unknown"))
        state = Gtk.Label(label=state_text, xalign=0)
        state.add_css_class(
            "status-ok" if node.status == "online"
            else "status-error" if node.status == "offline"
            else "dim-label"
        )
        panel.append(state)

        discovery_method = (tr("ARP scan") if node.discovery_method == "ARP" else tr("ICMP Echo reply") if node.discovery_method == "ICMP" else None)
        details = [
            (tr("IP address"), node.ip),
            (tr("MAC address"), node.mac),
            (tr("Network interface"), node.interface),
            (tr("Discovery method"), discovery_method),
            (tr("Last seen"), self._format_time(node.last_seen)),
            (tr("Neighbor state"), node.detail),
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
