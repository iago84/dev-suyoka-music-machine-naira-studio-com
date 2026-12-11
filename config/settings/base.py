from __future__ import annotations

import os
import sys
from pathlib import Path

from .utils import (  # type: ignore[import-not-found]
    env_bool,
    env_int,
    env_list,
    env_str,
    load_dotenv,
    parse_database_url,
)

BASE_DIR = Path(__file__).resolve().parent.parent.parent

load_dotenv(BASE_DIR)

SECRET_KEY = env_str("SECRET_KEY") or "django-insecure-change-me"
DEBUG = env_bool("DEBUG", default=False)

# Rama de test: el cliente de test habla http://testserver/ y corre con
# DEBUG=False. Sin este flag, SECURE_SSL_REDIRECT devuelve 301 en cada peticion.
TESTING = "test" in sys.argv
# El guard de SECRET_KEY solo aplica a produccion: en dev/test el lanzador genera
# una clave temporal y se usa un valor por defecto reconocible.
_ENV_NAME = (os.environ.get("DJANGO_ENV") or "dev").lower().strip()
IS_PRODUCTION = _ENV_NAME in {"prod", "production"}

if IS_PRODUCTION and not TESTING:
    _clave = os.environ.get("SECRET_KEY", "")
    if _clave in (
        "",
        "django-insecure-change-me",
        "dev-secret-change-me",
        "replace-with-a-long-random-secret",
    ):
        raise RuntimeError(
            "SECRET_KEY no definida o con valor por defecto. En produccion tiene "
            "que ser unica y secreta: python -c \"from django.core.management.utils "
            "import get_random_secret_key as g; print(g())\""
        )


ALLOWED_HOSTS = env_list(
    "ALLOWED_HOSTS", default=["localhost", ".localhost", "127.0.0.1"]
)

# --- Identidad corporativa / dominio -------------------------------------
NAIRA_ROOT_DOMAIN = env_str("NAIRA_ROOT_DOMAIN", "naira-studio.com") or "naira-studio.com"
SERVICE_DOMAIN = env_str("SERVICE_DOMAIN", "suyoka-music-machine.naira-studio.com") or "suyoka-music-machine.naira-studio.com"
SITE_NAME = env_str("SITE_NAME", "Suyoka Music Machine") or "Suyoka Music Machine"
COMPANY_LEGAL_NAME = env_str("COMPANY_LEGAL_NAME", "NAIRA STUDIO") or "NAIRA STUDIO"
COMPANY_NUMBER = env_str("COMPANY_NUMBER", "") or ""
COMPANY_REGISTERED_OFFICE = env_str("COMPANY_REGISTERED_OFFICE", "") or ""
COMPANY_CONTACT_EMAIL = env_str("COMPANY_CONTACT_EMAIL", "") or ""

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "core",
    "signing",
    "catalog",
    "accounts",
    "licensing",
    "orders",
    "releases",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.brand",
            ],
        },
    }
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

django_env = (os.environ.get("DJANGO_ENV") or "dev").lower().strip()
database_url = None
if django_env in {"dev", "local"}:
    database_url = env_str("DEV_DATABASE_URL")
if not database_url:
    database_url = env_str("DB_URL") or env_str("DATABASE_URL")

if database_url:
    DATABASES = {"default": parse_database_url(database_url)}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en"
LANGUAGES = [
    ("de", "Deutsch"),
    ("en", "English"),
    ("es", "EspaÃ±ol"),
    ("fr", "FranÃ§ais"),
    ("hi", "à¤¹à¤¿à¤¨à¥à¤¦à¥€"),
    ("it", "Italiano"),
    ("ja", "æ—¥æœ¬èªž"),
    ("pt", "PortuguÃªs"),
]
LOCALE_PATHS = [BASE_DIR / "locale"]

TIME_ZONE = env_str("TIME_ZONE", "UTC") or "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"] if (BASE_DIR / "static").exists() else []
if DEBUG or TESTING:
    STATICFILES_STORAGE = "django.contrib.staticfiles.storage.StaticFilesStorage"
else:
    STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Email ---------------------------------------------------------------
EMAIL_HOST = env_str("EMAIL_HOST")
EMAIL_PORT = env_int("EMAIL_PORT", 587)
EMAIL_HOST_USER = env_str("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = env_str("EMAIL_HOST_PASSWORD")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", default=True)
DEFAULT_FROM_EMAIL = env_str(
    "DEFAULT_FROM_EMAIL", "NAIRA License <no-reply@naira-studio.com>"
)
SERVER_EMAIL = DEFAULT_FROM_EMAIL

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "naira-license-cache",
    }
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}

CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", default=[])

SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework.authentication.SessionAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.AllowAny",
    ),
    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
    ),
    "DEFAULT_THROTTLE_CLASSES": (),
    "UNAUTHENTICATED_USER": None,
}

# --- Servicio de licencias ----------------------------------------------
# Ventana de gracia sin red (dias) que un token firmado sigue siendo valido.
LICENSE_GRACE_DAYS = env_int("LICENSE_GRACE_DAYS", 30)
# Vida del token emitido en /activate y /refresh (dias).
LICENSE_TOKEN_TTL_DAYS = env_int("LICENSE_TOKEN_TTL_DAYS", 30)
# Desfase maximo admitido (segundos) entre timestamp del cliente y servidor.
LICENSE_REQUEST_SKEW_SECONDS = env_int("LICENSE_REQUEST_SKEW_SECONDS", 300)
# Limite de peticiones por IP/minuto en endpoints sensibles (0 = sin limite).
LICENSE_RATE_LIMIT_PER_MIN = env_int("LICENSE_RATE_LIMIT_PER_MIN", 120)
# Identificador de la clave de firma activa (rotacion via key_id).
SIGNING_ACTIVE_KEY_ID = env_str("SIGNING_ACTIVE_KEY_ID", "k1") or "k1"
# Clave privada Ed25519 (base64) del entorno; SOLO en servidor.
SIGNING_PRIVATE_KEY_B64 = env_str("SIGNING_PRIVATE_KEY_B64", "") or ""
SIGNING_PUBLIC_KEY_B64 = env_str("SIGNING_PUBLIC_KEY_B64", "") or ""
# URL base publica desde la que se sirven los artefactos de release.
RELEASES_BASE_URL = env_str("RELEASES_BASE_URL", "") or ""




