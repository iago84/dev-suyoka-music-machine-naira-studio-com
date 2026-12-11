from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


def load_dotenv(base_dir: Path) -> None:
    dotenv_path = base_dir / ".env"
    if not dotenv_path.exists():
        return

    try:
        content = dotenv_path.read_text(encoding="utf-8")
    except OSError:
        return

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def env_bool(key: str, default: bool = False) -> bool:
    value = os.environ.get(key)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def env_list(key: str, default: list[str] | None = None) -> list[str]:
    value = os.environ.get(key)
    if value is None:
        return default or []
    return [x.strip() for x in value.split(",") if x.strip()]


def env_str(key: str, default: str | None = None) -> str | None:
    return os.environ.get(key, default)


def env_int(key: str, default: int) -> int:
    value = os.environ.get(key)
    if value is None:
        return default
    try:
        return int(value.strip())
    except (TypeError, ValueError):
        return default


def parse_database_url(url: str) -> dict[str, Any]:
    if not url:
        return {}

    parsed = urlparse(url)
    scheme = parsed.scheme.split("+")[0]

    if scheme == "sqlite":
        return {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": parsed.path[1:] if parsed.path.startswith("/") else parsed.path,
        }

    config = {
        "NAME": parsed.path[1:],
        "USER": parsed.username,
        "PASSWORD": parsed.password,
        "HOST": parsed.hostname,
        "PORT": parsed.port,
    }

    if scheme in ("postgres", "postgresql"):
        config["ENGINE"] = "django.db.backends.postgresql"
    elif scheme == "mysql":
        config["ENGINE"] = "django.db.backends.mysql"
    elif scheme == "oracle":
        config["ENGINE"] = "django.db.backends.oracle"

    return config
