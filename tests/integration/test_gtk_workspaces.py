"""GTK integration checks for the focused live-monitoring workflow."""
from __future__ import annotations

import os
import time

import pytest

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
    ("az", "system", 360),
])
def test_landing_live_map_and_stop_lifecycle(tmp_path, language, theme, width):
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio, GLib
    from core.config import Config
    from core.database import Database
    from core.i18n import set_language
    from gui.state import ApplicationState
    from gui.tasks import BackgroundTaskRunner
    from gui.theme import ThemeController
    from gui.window import NetFatherWindow

    Adw.init()
    set_language(language)
    app = Adw.Application(
        application_id=f"org.praxis1071.NetFather.FlowTest.{language}",
        flags=Gio.ApplicationFlags.NON_UNIQUE,
    )
    app.register(None)
    calls = []

    def set_presence(enabled, callback):
        calls.append(enabled)
        GLib.idle_add(lambda: (callback(True, None), GLib.SOURCE_REMOVE)[1])

    app.set_live_presence = set_presence
    config = Config(config_path=tmp_path / "config.toml")
    config.general.data_dir = str(tmp_path)
    config.discovery.live_presence_enabled = True
    db = Database(tmp_path / "live-flow.db")
    db.init_db()
    tasks = BackgroundTaskRunner(max_workers=2)
    controller = ThemeController()
    controller.apply(theme)
    window = NetFatherWindow(
        app, config, db, state=ApplicationState(), tasks=tasks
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

        window._stop_monitoring()
        pump(GLib, 0.5)
        assert calls == [True, False]
        assert window.stack.get_visible_child_name() == "home"
        assert not window.map_page._started
    finally:
        window.cleanup()
        window.destroy()
        tasks.shutdown()
        db.close()
        controller.cleanup()
        pump(GLib, 0.2)
