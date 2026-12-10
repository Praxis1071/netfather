"""Single-purpose landing and live-monitoring window for NetFather."""
from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk

from core.i18n import tr
from gui.state import ApplicationState
from network.monitoring import MonitoringController
from gui.topology_page import TopologyPage


class NetFatherWindow(Adw.ApplicationWindow):
    """A focused two-state flow: landing page and live network map."""

    def __init__(
        self,
        app: Gtk.Application,
        controller: MonitoringController,
        *,
        state: ApplicationState,
    ) -> None:
        super().__init__(application=app, title="NetFather")
        self.set_default_size(1120, 760)
        self.set_size_request(360, 480)
        self.app = app
        self.state = state
        self._monitoring = False
        self._closing = False
        self._fullscreen = False
        self._unsubscribe_state = state.subscribe(self._refresh_network_status)

        self.header = Adw.HeaderBar()
        self.header_title = Gtk.Label(label="NetFather")
        self.header_title.add_css_class("title")
        self.header.set_title_widget(self.header_title)

        self.toolbar = Adw.ToolbarView()
        self.toolbar.add_top_bar(self.header)
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(180)
        self.toolbar.set_content(self.stack)
        self.set_content(self.toolbar)

        self._build_landing()
        self.map_page = TopologyPage(controller, on_stop=self._stop_monitoring, on_fullscreen=self._toggle_fullscreen)
        self.stack.add_named(self.map_page, "live")
        self.stack.set_visible_child_name("home")
        key_controller = Gtk.EventControllerKey()
        key_controller.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_controller)
        self.connect("close-request", self._on_close_request)

    def _build_landing(self) -> None:
        outer = Gtk.CenterBox()
        outer.set_hexpand(True)
        outer.set_vexpand(True)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        content.set_halign(Gtk.Align.CENTER)
        content.set_valign(Gtk.Align.CENTER)
        content.set_margin_start(28)
        content.set_margin_end(28)
        content.set_size_request(280, -1)

        brand = Gtk.Label(label="NetFather")
        brand.add_css_class("title-1")
        content.append(brand)

        description = Gtk.Label(
            label=tr("Discover and watch devices on your local network."),
            wrap=True,
            justify=Gtk.Justification.CENTER,
            max_width_chars=48,
        )
        description.add_css_class("dim-label")
        content.append(description)

        self.network_status = Gtk.Label(xalign=0.5, wrap=True, justify=Gtk.Justification.CENTER)
        self.network_status.add_css_class("caption")
        self.network_status.add_css_class("dim-label")
        content.append(self.network_status)

        self.start_button = Gtk.Button(label=tr("Canlı İzle"))
        self.start_button.add_css_class("suggested-action")
        self.start_button.add_css_class("pill")
        self.start_button.set_size_request(220, 56)
        self.start_button.connect("clicked", self._start_monitoring)
        content.append(self.start_button)

        self.start_status = Gtk.Label(label="", wrap=True, justify=Gtk.Justification.CENTER)
        self.start_status.add_css_class("dim-label")
        content.append(self.start_status)

        clamp = Adw.Clamp(maximum_size=560, tightening_threshold=420)
        clamp.set_child(content)
        outer.set_center_widget(clamp)
        self.stack.add_named(outer, "home")
        self._refresh_network_status()

    def _refresh_network_status(self) -> None:
        if not hasattr(self, "network_status"):
            return
        interface = self.state.network.interface
        gateway = self.state.network.gateway
        local_ip = self.state.network.local_ip
        if interface or local_ip or gateway:
            parts = [tr("Connected")]
            if interface:
                parts.append(interface)
            if local_ip:
                parts.append(local_ip)
            if gateway:
                parts.append(gateway)
            self.network_status.set_text(" · ".join(parts))
        else:
            self.network_status.set_text(tr("Network status will be detected when monitoring starts."))

    def _start_monitoring(self, _button: Gtk.Button) -> None:
        if self._monitoring:
            return
        self.start_button.set_sensitive(False)
        self.start_status.set_text(tr("Starting live monitoring…"))
        self.app.set_live_presence(True, self._monitoring_started)

    def _monitoring_started(self, success: bool, error: BaseException | None) -> None:
        if self._closing:
            return
        if not success:
            self.start_button.set_sensitive(True)
            self.start_status.set_text(tr("Unable to start live monitoring: {error}", error=error))
            return
        self._monitoring = True
        self.start_status.set_text("")
        self.stack.set_visible_child_name("live")
        self.map_page.start()

    def _toggle_fullscreen(self, enabled: bool | None = None) -> None:
        desired = not self._fullscreen if enabled is None else bool(enabled)
        if desired == self._fullscreen:
            return
        self._fullscreen = desired
        self.fullscreen() if desired else self.unfullscreen()
        self.header.set_visible(not desired)
        self.map_page.set_fullscreen(desired)

    def _on_key_pressed(self, _controller, keyval, _keycode, _state) -> bool:
        if keyval == Gdk.KEY_Escape and self._fullscreen:
            self._toggle_fullscreen(False)
            return True
        return False

    def _stop_monitoring(self) -> None:
        if not self._monitoring:
            return
        if self._fullscreen:
            self._toggle_fullscreen(False)
        self.map_page.stop()
        self.start_status.set_text(tr("Stopping live monitoring…"))
        self.app.set_live_presence(False, self._monitoring_stopped)

    def _monitoring_stopped(self, success: bool, error: BaseException | None) -> None:
        if self._closing:
            return
        self._monitoring = False
        self.start_button.set_sensitive(True)
        self.stack.set_visible_child_name("home")
        self.start_status.set_text(tr("Monitoring stopped.") if success else tr("Unable to stop monitoring: {error}", error=error))
        self.header_title.set_label("NetFather")

    def _on_close_request(self, _window: Gtk.Window) -> bool:
        self._closing = True
        if self._unsubscribe_state is not None:
            self._unsubscribe_state()
            self._unsubscribe_state = None
        if self._fullscreen:
            self._toggle_fullscreen(False)
        self.map_page.cleanup()
        return False

    def cleanup(self) -> None:
        self._on_close_request(self)
