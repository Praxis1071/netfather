"""Application errors retained by the live-monitor configuration layer."""


class NetFatherError(Exception):
    """Base exception for NetFather."""


class ConfigError(NetFatherError):
    """Raised when application configuration is invalid or unreadable."""
