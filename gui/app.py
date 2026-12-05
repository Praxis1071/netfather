"""GTK4 application entry point for Linux."""
from __future__ import annotations

import sys
import threading

import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

from core.config import load_config
from core.i18n import set_language, tr
from core.logger import setup_logging
from gui.theme import ThemeController
from gui.state import ApplicationState
from gui.tasks import BackgroundTaskRunner
from gui.window import NetFatherWindow
from network.interface import get_network_status
from network.monitoring import MonitoringController, MonitoringSnapshot


class NetFatherApplication(Adw.Application):
    """Own the GTK-independent live monitor and its desktop presentation."""

    def __init__(self) -> None:
        super().__init__(application_id="org.praxis1071.NetFather")
        self.config = None
        self.state = ApplicationState()
        self.tasks = BackgroundTaskRunner()
        self.monitoring: MonitoringController | None = None
        self.theme: ThemeController | None = None
        self._shutdown_complete = False
        self._presence_control_lock = threading.Lock()
        self._presence_request = 0
        self.connect("shutdown", self._on_shutdown)

    def _load_css(self) -> None:
        if self.theme is None:
            self.theme = ThemeController()
        self.theme.apply(self.config.ui.theme)

    def set_live_presence(self, enabled: bool, on_complete=None) -> None:
        """Start or stop kernel observation outside the GTK main thread."""
        self._presence_request += 1
        request = self._presence_request

        def work():
            with self._presence_control_lock:
                if self._shutdown_complete or request != self._presence_request:
                    return False
                if self.monitoring is None:
                    raise RuntimeError("Monitoring controller is not initialized")
                if enabled:
                    self.monitoring.start()
                    return True
                self.monitoring.stop()
                return False

        def succeeded(active):
            if self._shutdown_complete or request != self._presence_request:
                return
            self.state.discovery.running = bool(active)
            self.state.network.scanning = bool(active)
            self.state.network.status_message = (
                tr("Live monitoring is active.") if active else tr("Monitoring stopped.")
            )
            self.state.notify_changed()
            if on_complete is not None:
                on_complete(True, None)

        def failed(error):
            if not self._shutdown_complete and request == self._presence_request:
                self.state.discovery.running = False
                self.state.network.scanning = False
                self.state.network.status_message = tr(
                    "Unable to start live monitoring: {error}", error=error
                )
                self.state.notify_changed()
                if on_complete is not None:
                    on_complete(False, error)

        self.tasks.submit(work, succeeded, failed)

    def _on_network_status(self, status: object) -> None:
        if self._shutdown_complete:
            return
        self.state.network.interface = getattr(status, "interface", None)
        self.state.network.local_ip = getattr(status, "local_ip", None)
        self.state.network.gateway = getattr(status, "gateway", None)
        self.state.network.status_message = (
            tr("Connected")
            if self.state.network.interface or self.state.network.local_ip
            else tr("No interface")
        )
        self.state.notify_changed()

    def _on_monitoring_snapshot(self, snapshot: MonitoringSnapshot) -> None:
        def apply_state() -> bool:
            if self._shutdown_complete:
                return GLib.SOURCE_REMOVE
            self.state.network.interface = snapshot.network.interface
            self.state.network.local_ip = snapshot.network.local_ip
            self.state.network.gateway = snapshot.network.gateway
            self.state.network.online_devices = snapshot.online_count
            self.state.network.known_devices = len(snapshot.devices)
            self.state.discovery.scanned = len(snapshot.devices)
            self.state.discovery.error = snapshot.error
            if snapshot.error:
                self.state.network.status_message = tr(
                    "Network observation temporarily unavailable."
                )
            else:
                self.state.network.status_message = tr(
                    "{v0} devices observed", v0=len(snapshot.devices)
                )
            self.state.notify_changed()
            return GLib.SOURCE_REMOVE

        GLib.idle_add(apply_state)

    def do_activate(self) -> None:
        if self.config is None:
            self.config = load_config()
            setup_logging(self.config)
            set_language(self.config.ui.language)
            self.state.discovery.status_message = tr("Ready")
            self.state.network.status_message = tr("Ready")
            self.monitoring = MonitoringController(
                interval_seconds=self.config.monitoring.interval_seconds,
                offline_after_seconds=self.config.monitoring.offline_after_seconds,
                on_snapshot=self._on_monitoring_snapshot,
            )
            # Read the active local connection for the landing screen without
            # starting monitoring or probing an external address.
            self.tasks.submit(get_network_status, self._on_network_status, lambda _error: None)

        self._load_css()
        window = self.props.active_window
        if window is None:
            window = NetFatherWindow(
                self,
                self.monitoring,
                state=self.state,
            )
        window.present()

    def _on_shutdown(self, _application: Gtk.Application) -> None:
        """Release application-owned resources during GApplication shutdown."""
        if self._shutdown_complete:
            return
        self._shutdown_complete = True
        if self.monitoring is not None:
            with self._presence_control_lock:
                self.monitoring.stop()
        self.tasks.shutdown()
        if self.theme is not None:
            self.theme.cleanup()


def main() -> int:
    return NetFatherApplication().run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
