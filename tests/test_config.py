from __future__ import annotations

import stat
from pathlib import Path

import pytest

import core.config as config_module
from core.exceptions import ConfigError


@pytest.fixture
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake = tmp_path / "data"
    monkeypatch.setattr(config_module, "DEFAULT_DATA_DIR", fake)
    return fake


def test_load_config_creates_file_and_directories(tmp_path: Path, isolated_data_dir: Path) -> None:
    path = tmp_path / "config" / "config.toml"
    cfg = config_module.load_config(path)
    assert path.exists() and cfg.data_dir == isolated_data_dir
    assert (cfg.data_dir / "logs").is_dir()
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


def test_existing_config_is_preserved_and_monitoring_settings_are_read(tmp_path, isolated_data_dir):
    path = tmp_path / "config.toml"
    path.write_text(
        f'[general]\ndata_dir = "{isolated_data_dir}"\n\n'
        '[logging]\nlevel = "DEBUG"\n\n'
        '[monitoring]\ninterval_seconds = 12\noffline_after_seconds = 60\n',
        encoding="utf-8",
    )
    cfg = config_module.load_config(path)
    assert cfg.logging.level == "DEBUG"
    assert cfg.monitoring.interval_seconds == 12
    assert cfg.monitoring.offline_after_seconds == 60


def test_legacy_discovery_timing_is_migrated(tmp_path, isolated_data_dir):
    path = tmp_path / "config.toml"
    path.write_text(
        '[discovery]\nlive_presence_interval_seconds = 15\noffline_after_seconds = 75\n',
        encoding="utf-8",
    )
    cfg = config_module.load_config(path)
    assert cfg.monitoring.interval_seconds == 15
    assert cfg.monitoring.offline_after_seconds == 75


def test_invalid_values_raise(tmp_path: Path, isolated_data_dir: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text('[logging]\nlevel = "NOPE"\n', encoding="utf-8")
    with pytest.raises(ConfigError):
        config_module.load_config(path)


def test_legacy_azerbaijani_preference_migrates_to_system_locale(tmp_path, isolated_data_dir):
    path = tmp_path / "config.toml"
    path.write_text('[ui]\nlanguage = "az"\n', encoding="utf-8")
    assert config_module.load_config(path).ui.language == "system"


def test_unsupported_ui_language_is_rejected(tmp_path, isolated_data_dir):
    path = tmp_path / "config.toml"
    path.write_text('[ui]\nlanguage = "de"\n', encoding="utf-8")
    with pytest.raises(ConfigError):
        config_module.load_config(path)


@pytest.mark.parametrize("language", ["system", "en", "tr"])
def test_supported_ui_languages_are_accepted(tmp_path, isolated_data_dir, language):
    path = tmp_path / "config.toml"
    path.write_text(f'[ui]\nlanguage = "{language}"\n', encoding="utf-8")
    assert config_module.load_config(path).ui.language == language


def test_derived_paths(tmp_path: Path, isolated_data_dir: Path) -> None:
    cfg = config_module.load_config(tmp_path / "config.toml")
    assert cfg.log_path == isolated_data_dir / "logs" / "netfather.log"


def test_monitoring_grace_period_must_not_be_shorter_than_poll_interval(tmp_path, isolated_data_dir):
    path = tmp_path / "config.toml"
    path.write_text(
        '[monitoring]\ninterval_seconds = 15\noffline_after_seconds = 10\n',
        encoding="utf-8",
    )
    with pytest.raises(ConfigError):
        config_module.load_config(path)


def test_existing_config_permissions_are_restricted(tmp_path: Path, isolated_data_dir: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(f'[general]\ndata_dir = "{isolated_data_dir}"\n', encoding="utf-8")
    path.chmod(0o644)

    config_module.load_config(path)

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
