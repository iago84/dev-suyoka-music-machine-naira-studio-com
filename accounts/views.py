from __future__ import annotations

from rest_framework.response import Response
from rest_framework.views import APIView

from licensing.serializers import EntitlementSerializer


class EntitlementsView(APIView):
    """Derechos del cliente autenticado (`GET /entitlements`)."""

    def get(self, request):
        if not request.user or not request.user.is_authenticated:
            return Response(
                {"error": {"code": "unauthorized", "message": "Inicia sesion para ver tus derechos."}},
                status=401,
            )
        customer = getattr(request.user, "license_customers", None)
        if customer is None:
            return Response({"entitlements": []})
        entitlements = customer.first().entitlements.all() if customer.exists() else []
        return Response({"entitlements": EntitlementSerializer(entitlements, many=True).data})
