"""Environment-driven application configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import pytz


def _load_dotenv(env_path: Path | None = None) -> None:
    """Load simple KEY=VALUE pairs from a local .env file without overriding existing env vars."""
    target = env_path or Path(__file__).resolve().parent.parent / ".env"
    if not target.is_file():
        return
    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from environment variables."""

    bot_token: str
    sudo_users: tuple[int, ...]
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_pass: str
    timezone_name: str = "Asia/Tehran"
    panel_inactivity_seconds: int = 60
    scheduler_poll_seconds: int = 15
    panel_check_seconds: int = 5
    trap_interval_seconds: int = 1800

    @property
    def tz(self):
        return pytz.timezone(self.timezone_name)


def load_settings() -> Settings:
    """Load and validate configuration from environment variables (and optional .env)."""
    _load_dotenv()
    bot_token = os.environ["BOT_TOKEN"]
    db_pass = os.environ["DB_PASS"]
    raw_sudo = os.environ.get("SUDO_IDS", "")
    sudo_users = tuple(int(x.strip()) for x in raw_sudo.split(",") if x.strip())

    return Settings(
        bot_token=bot_token,
        sudo_users=sudo_users,
        db_host=os.environ.get("DB_HOST", "127.0.0.1"),
        db_port=int(os.environ.get("DB_PORT", "3306")),
        db_name=os.environ.get("DB_NAME", "spector_police_db"),
        db_user=os.environ.get("DB_USER", "spector_police"),
        db_pass=db_pass,
    )
