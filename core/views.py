from __future__ import annotations

import json

from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.http import require_GET

from signing.services import active_public_key_b64


@require_GET
def health(request: HttpRequest) -> JsonResponse:
    """Sonda para systemd/nginx (sin tocar BD ni red)."""
    return JsonResponse({"status": "ok", "service": "license", "version": _version()})


@require_GET
def robots_txt(request: HttpRequest) -> HttpResponse:
    lines = [
        "User-agent: *",
        "Disallow: /admin/",
        "Disallow: /api/",
        f"Sitemap: https://{settings.SERVICE_DOMAIN}/sitemap.xml",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")


@require_GET
def index(request: HttpRequest) -> JsonResponse:
    """Raiz: describe el servicio y publica la clave publica activa."""
    return JsonResponse(
        {
            "service": settings.SITE_NAME,
            "domain": settings.SERVICE_DOMAIN,
            "api": "/api/v1/",
            "public_key": active_public_key_b64(),
            "key_id": settings.SIGNING_ACTIVE_KEY_ID,
        }
    )


def _version() -> str:
    version_file = settings.BASE_DIR / "version.json"
    try:
        data = json.loads(version_file.read_text(encoding="utf-8"))
        return str(data.get("version", "0.0.0"))
    except (OSError, ValueError):
        return "0.0.0"
