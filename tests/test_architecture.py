"""Architecture guardrails for the single-purpose live monitor."""
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_runtime_package_is_limited_to_live_monitoring_layers():
    import tomllib

    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert metadata["tool"]["setuptools"]["packages"] == ["core", "gui", "network"]
    assert metadata["project"]["dependencies"] == ["PyGObject>=3.46,<4"]


def test_live_monitor_runtime_does_not_import_legacy_management_services():
    app = (ROOT / "gui" / "app.py").read_text(encoding="utf-8")
    controller = (ROOT / "network" / "monitoring.py").read_text(encoding="utf-8")
    interface = (ROOT / "network" / "interface.py").read_text(encoding="utf-8")
    presence = (ROOT / "network" / "presence.py").read_text(encoding="utf-8")

    for forbidden in (
        "core.database",
        "network.live_presence",
        "network.discovery_service",
        "network.network_manager",
        "manager.device_manager",
        "sqlalchemy",
        "scapy",
    ):
        assert forbidden not in app.lower()
        assert forbidden not in controller.lower()

    assert "subprocess" not in interface
    assert "shutil.which" not in interface
    assert "subprocess.Popen" not in presence
    assert "ip monitor" not in presence


def test_live_map_has_no_persistent_inventory_dependency():
    topology = (ROOT / "network" / "topology.py").read_text(encoding="utf-8")
    page = (ROOT / "gui" / "topology_page.py").read_text(encoding="utf-8")
    assert "sqlalchemy" not in topology.lower()
    assert "Database" not in topology
    assert "build_topology(self.database)" not in page
    assert "MonitoringController" in page
