"""Lifecycle contract checks for the live-monitoring GTK page."""
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_live_map_subscribes_and_unsubscribes_from_controller():
    source = (ROOT / "gui" / "topology_page.py").read_text(encoding="utf-8")
    assert "self.controller.subscribe(self._on_snapshot)" in source
    assert "self._unsubscribe_controller()" in source
    assert "def cleanup(self)" in source
    assert "self.controller.refresh_now()" in source
    assert "self._cleaned or not self._started" in source


def test_window_close_releases_the_live_map_page():
    source = (ROOT / "gui" / "window.py").read_text(encoding="utf-8")
    assert 'connect("close-request", self._on_close_request)' in source
    assert "self.map_page.cleanup()" in source


def test_live_map_respects_system_theme_and_reduced_motion():
    source = (ROOT / "gui" / "topology_page.py").read_text(encoding="utf-8")
    assert "Adw.StyleManager.get_default()" in source
    assert "notify::dark" in source
    assert "notify::high-contrast" in source
    assert "get_high_contrast()" in source
    assert "gtk-enable-animations" in source
    assert "GLib.timeout_add(80, self._animate_gateway)" in source
    assert "self._animation_source = None" in source
    assert 'set_tooltip_text' in source
    assert 'Accessible device list' in source
