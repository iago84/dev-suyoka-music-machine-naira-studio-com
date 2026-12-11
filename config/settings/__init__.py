import os
from importlib import import_module
from pathlib import Path

from .utils import load_dotenv  # type: ignore[import-not-found]


BASE_DIR = Path(__file__).resolve().parent.parent.parent

load_dotenv(BASE_DIR)


def _default_settings_module() -> str:
    env = (os.environ.get("DJANGO_ENV") or "dev").lower().strip()
    if env in {"prod", "production"}:
        return "config.settings.prod"
    return "config.settings.dev"


module_path = _default_settings_module()
module = import_module(module_path)
for key, value in module.__dict__.items():
    if key.isupper():
        globals()[key] = value
