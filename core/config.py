"""Small GTK live-monitor configuration with migration from legacy settings."""
from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.exceptions import ConfigError
from core.platform import apply_private_mode, default_config_dir, default_data_dir

_VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
DEFAULT_CONFIG_DIR = default_config_dir()
DEFAULT_CONFIG_PATH = DEFAULT_CONFIG_DIR / "config.toml"
DEFAULT_DATA_DIR = default_data_dir()


@dataclass
class GeneralConfig:
    app_name: str = "NetFather"
    data_dir: str = str(DEFAULT_DATA_DIR)


@dataclass
class UIConfig:
    theme: str = "system"
    language: str = "system"

    def __post_init__(self) -> None:
        if self.theme not in {"system", "light", "dark"}:
            raise ConfigError("ui.theme must be system, light or dark.")
        if self.language not in {"system", "en", "tr"}:
            raise ConfigError("ui.language must be system, en or tr.")


@dataclass
class LoggingConfig:
    level: str = "INFO"
    filename: str = "netfather.log"
    max_bytes: int = 1_048_576
    backup_count: int = 3

    def __post_init__(self) -> None:
        self.level = self.level.upper()
        if self.level not in _VALID_LOG_LEVELS or self.max_bytes <= 0 or self.backup_count < 0:
            raise ConfigError("Geçersiz logging ayarları.")


@dataclass
class MonitoringConfig:
    interval_seconds: int = 10
    offline_after_seconds: int = 45

    def __post_init__(self) -> None:
        if self.interval_seconds < 3:
            raise ConfigError("monitoring.interval_seconds en az 3 saniye olmalıdır.")
        if self.offline_after_seconds < self.interval_seconds:
            raise ConfigError("offline_after_seconds interval_seconds değerinden küçük olamaz.")


@dataclass
class Config:
    general: GeneralConfig = field(default_factory=GeneralConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    monitoring: MonitoringConfig = field(default_factory=MonitoringConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    config_path: Path = DEFAULT_CONFIG_PATH

    @property
    def data_dir(self) -> Path:
        return Path(self.general.data_dir).expanduser()

    @property
    def log_path(self) -> Path:
        return self.data_dir / "logs" / self.logging.filename


def _ensure_default_config(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    apply_private_mode(path.parent, 0o700)
    if not path.exists():
        path.write_text(
            "[ui]\ntheme = \"system\"\nlanguage = \"system\"\n\n"
            "[general]\napp_name = \"NetFather\"\n"
            f"data_dir = {json.dumps(str(DEFAULT_DATA_DIR))}\n\n"
            "[logging]\nlevel = \"INFO\"\nfilename = \"netfather.log\"\n"
            "max_bytes = 1048576\nbackup_count = 3\n\n"
            "[monitoring]\ninterval_seconds = 10\noffline_after_seconds = 45\n",
            encoding="utf-8",
        )
    apply_private_mode(path, 0o600)


def _build_config(raw: dict[str, Any], path: Path) -> Config:
    try:
        # Migrate the two useful timing values from pre-monitoring config files.
        legacy = raw.get("discovery", {})
        monitoring = raw.get("monitoring", {})
        ui_values = dict(raw.get("ui", {}))
        # Older releases exposed Azerbaijani; migrate that preference to the
        # system locale instead of preventing the application from starting.
        if ui_values.get("language") == "az":
            ui_values["language"] = "system"
        return Config(
            general=GeneralConfig(**raw.get("general", {})),
            logging=LoggingConfig(**raw.get("logging", {})),
            monitoring=MonitoringConfig(
                interval_seconds=monitoring.get(
                    "interval_seconds", legacy.get("live_presence_interval_seconds", 10)
                ),
                offline_after_seconds=monitoring.get(
                    "offline_after_seconds", legacy.get("offline_after_seconds", 45)
                ),
            ),
            ui=UIConfig(**ui_values),
            config_path=path,
        )
    except (TypeError, ValueError) as exc:
        if isinstance(exc, ConfigError):
            raise
        raise ConfigError(f"Config dosyasında geçersiz alan/değer: {exc}") from exc


def load_config(config_path: Path | None = None) -> Config:
    path = config_path or DEFAULT_CONFIG_PATH
    _ensure_default_config(path)
    try:
        with path.open("rb") as fh:
            raw = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"Config dosyası okunamadı/geçersiz: {path}") from exc
    config = _build_config(raw, path)
    config.data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    apply_private_mode(config.data_dir, 0o700)
    (config.data_dir / "logs").mkdir(parents=True, exist_ok=True, mode=0o700)
    apply_private_mode(config.data_dir / "logs", 0o700)
    return config


def save_config(config: Config) -> None:
    quote = lambda value: json.dumps(str(value), ensure_ascii=False)
    content = (
        f"[ui]\ntheme = {quote(config.ui.theme)}\nlanguage = {quote(config.ui.language)}\n\n"
        f"[general]\napp_name = {quote(config.general.app_name)}\n"
        f"data_dir = {quote(config.general.data_dir)}\n\n"
        f"[logging]\nlevel = {quote(config.logging.level)}\n"
        f"filename = {quote(config.logging.filename)}\n"
        f"max_bytes = {config.logging.max_bytes}\nbackup_count = {config.logging.backup_count}\n\n"
        f"[monitoring]\ninterval_seconds = {config.monitoring.interval_seconds}\n"
        f"offline_after_seconds = {config.monitoring.offline_after_seconds}\n"
    )
    tmp = config.config_path.with_suffix(config.config_path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    apply_private_mode(tmp, 0o600)
    tmp.replace(config.config_path)
    apply_private_mode(config.config_path, 0o600)
