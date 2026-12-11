from .base import *  # noqa: F401,F403

DEBUG = False

# `TESTING` viene de `base` via el `import *`. Sin esta guarda, correr la suite
# con `DJANGO_ENV=prod` devuelve 301 en cada peticion (cliente de test habla
# http://testserver/). Ver AGENTS.md regla 7.
SECURE_SSL_REDIRECT = False if TESTING else True
SESSION_COOKIE_SECURE = not TESTING
CSRF_COOKIE_SECURE = not TESTING
SECURE_HSTS_SECONDS = 0 if TESTING else env_int("SECURE_HSTS_SECONDS", 31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = not TESTING
SECURE_HSTS_PRELOAD = not TESTING




