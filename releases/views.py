from __future__ import annotations

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import Product
from licensing.models import License
from signing.services import verify_token

from .models import Release
from .services import latest_release, update_response


def _license_context_from_request(request, product) -> tuple[bool, object]:
    """`(entitled, upd_until)` calculado en servidor a partir del token (si lo hay)."""
    token = request.headers.get("X-License-Token") or ""
    if not token:
        return True, None  # sin token: se asume cubierto (endpoint publico de aviso)
    try:
        payload = verify_token(token)
    except ValueError:
        return False, None
    lic = License.objects.filter(key=payload.get("lic")).first()
    if lic is None:
        return False, None
    entitled = lic.updates_until is None or lic.updates_until >= timezone.now().date()
    return entitled, lic.updates_until


class ReleaseLatestView(APIView):
    """`GET /releases/latest?product=&channel=&platform=&current=`"""

    def get(self, request):
        slug = request.query_params.get("product", "").strip()
        channel = request.query_params.get("channel", Release.CHANNEL_STABLE).strip() or "stable"
        platform = request.query_params.get("platform") or None
        current = request.query_params.get("current", "").strip()

        if not slug:
            return Response(
                {"error": {"code": "missing_product", "message": "Falta el parametro 'product'."}},
                status=400,
            )
        product = Product.objects.filter(slug=slug, is_active=True).first()
        if product is None:
            return Response(
                {"error": {"code": "unknown_product", "message": f"Producto desconocido: {slug}."}},
                status=404,
            )
        if channel not in dict(Release.CHANNEL_CHOICES):
            return Response(
                {"error": {"code": "unknown_channel", "message": f"Canal desconocido: {channel}."}},
                status=404,
            )
        entitled, upd_until = _license_context_from_request(request, product)
        return Response(update_response(product, current, channel, platform, entitled, upd_until))


class ReleaseFeedView(APIView):
    """`GET /releases/<product>/<channel>.json` — feed estilo electron-updater."""

    def get(self, request, product: str, channel: str):
        obj = get_object_or_404(Product, slug=product, is_active=True)
        release = latest_release(obj, channel)
        if release is None:
            return Response(
                {"error": {"code": "no_release", "message": "Sin releases para ese canal."}},
                status=404,
            )
        return Response(
            {
                "version": release.version,
                "releaseDate": release.released_at.isoformat(),
                "releaseNotes": release.changelog_md,
                "files": [
                    {
                        "url": release.download_url,
                        "sha512": "",
                        "sha256": release.sha256,
                        "size": release.size_bytes,
                    }
                ],
            }
        )
