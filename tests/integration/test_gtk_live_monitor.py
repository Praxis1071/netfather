""""GTK integration checks for the two-screen live-monitoring workflow."""
from __future__ import annotations

import os
import time

import pytest

from core.i18n import get_language, set_language


@pytest.fixture(autouse=True)
def restore_language():
    previous = get_language()
    try:
        yield
    finally:
        set_language(previous)


pytestmark = pytest.mark.skipif(
    os.environ.get("NETFATHER_GTK_TESTS") != "1",
    reason="GTK graphical session required",
)


def pump(GLib, seconds=0.2):
    deadline = time.monotonic() + seconds
    context = GLib.MainContext.default()
    while time.monotonic() < deadline:
        while context.pending():
            context.iteration(False)
        time.sleep(0.01)


@pytest.mark.parametrize("language,theme,width", [
    ("en", "light", 1120),
    ("tr", "dark", 620),
    ("en", "system", 360),
])
def test_landing_live_map_and_stop_lifecycle(tmp_path, language, theme, width):
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio, GLib, Gtk
    from gui.state import ApplicationState
    from gui.theme import ThemeController
    from gui.window import NetFatherWindow

    class FakeController:
        def __init__(self):
            self._listeners = []
            self.snapshot = None
            self.started = False

        def subscribe(self, callback):
            self._listeners.append(callback)
            return lambda: self._listeners.remove(callback) if callback in self._listeners else None

        def start(self):
            self.started = True

        def stop(self):
            self.started = False

        def refresh_now(self):
            pass

    Adw.init()
    settings = Gtk.Settings.get_default()
    animations_before = settings.get_property("gtk-enable-animations")
    style_manager = Adw.StyleManager.get_default()
    color_scheme_before = style_manager.get_color_scheme()
    set_language(language)
    # Every case needs a unique, valid D-Bus application ID. Components must
    # not start with digits, so prefix the width with "w".
    app = Adw.Application(
        application_id=(
            f"org.praxis1071.netfather.flowtest.{language}.{theme}.w{width}"
        ),
        flags=Gio.ApplicationFlags.NON_UNIQUE,
    )
    app.register(None)
    calls = []

    def set_presence(enabled, callback):
        calls.append(enabled)
        if enabled:
            controller.start()
        else:
            controller.stop()
        GLib.idle_add(lambda: (callback(True, None), GLib.SOURCE_REMOVE)[1])

    app.set_live_presence = set_presence
    controller = FakeController()
    theme_controller = ThemeController()
    theme_controller.apply(theme)
    window = NetFatherWindow(
        app, controller, state=ApplicationState()
    )
    window.set_default_size(width, 760)
    window.present()
    try:
        pump(GLib, 0.5)
        assert window.stack.get_visible_child_name() == "home"
        assert calls == []  # Never start monitoring on application launch.
        assert window.start_button.get_visible()
        assert window.get_width() <= width + 30

        window.start_button.emit("clicked")
        pump(GLib, 0.5)
        assert calls == [True]
        assert window.stack.get_visible_child_name() == "live"
        assert window.map_page._started
        assert controller.started

        window._toggle_fullscreen(True)
        assert window._fullscreen
        assert not window.header.get_visible()
        assert not window.map_page.heading.get_visible()
        assert not window.map_page.devices_expander.get_visible()
        window._toggle_fullscreen(False)
        assert not window._fullscreen
        assert window.header.get_visible()
        assert window.map_page.heading.get_visible()
        assert window.map_page.devices_expander.get_visible()

        window.map_page._update_map_extent(7)
        compact_extent = window.map_page.map_area.get_content_width()
        window.map_page._update_map_extent(20)
        expanded_extent = window.map_page.map_area.get_content_width()
        assert expanded_extent > compact_extent
        settings.set_property("gtk-enable-animations", False)
        pump(GLib, 0.15)
        assert window.map_page._animation_source is None
        settings.set_property("gtk-enable-animations", True)
        pump(GLib, 0.15)
        assert window.map_page._animation_source is not None

        window._stop_monitoring()
        assert window.map_page._animation_source is None
        pump(GLib, 0.5)
        assert calls == [True, False]
        assert window.stack.get_visible_child_name() == "home"
        assert not window.map_page._started
        assert not controller.started
    finally:
        # Exercise window-close cleanup while the page owns an active GLib
        # animation source and a controller subscription.
        settings.set_property("gtk-enable-animations", True)
        window.map_page.start()
        assert window.map_page._animation_source is not None
        window.cleanup()
        assert window._closing
        assert window.map_page._cleaned
        assert window.map_page._animation_source is None
        assert window.map_page._unsubscribe_controller is None
        controller.stop()
        assert not controller.started
        window.destroy()
        theme_controller.cleanup()
        style_manager.set_color_scheme(color_scheme_before)
        settings.set_property("gtk-enable-animations", animations_before)
        pump(GLib, 0.2)



def test_application_shutdown_stops_monitor_and_releases_owned_resources():
    import gi
    gi.require_version("Adw", "1")
    from gi.repository import Adw
    from gui.app import NetFatherApplication

    Adw.init()
    app = NetFatherApplication()
    original_tasks = app.tasks
    calls = []

    class FakeMonitoring:
        def stop(self):
            calls.append("monitoring.stop")

    class FakeTasks:
        def shutdown(self):
            calls.append("tasks.shutdown")

    class FakeTheme:
        def cleanup(self):
            calls.append("theme.cleanup")

    app.monitoring = FakeMonitoring()
    app.tasks = FakeTasks()
    app.theme = FakeTheme()

    try:
        app._on_shutdown(app)
        app._on_shutdown(app)

        assert app._shutdown_complete
        assert calls == [
            "monitoring.stop",
            "tasks.shutdown",
            "theme.cleanup",
        ]
    finally:
        original_tasks.shutdown()
