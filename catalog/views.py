from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Product
from .serializers import ProductSerializer


class ProductListView(APIView):
    """Catalogo publico de apps activas."""

    def get(self, request):
        qs = Product.objects.filter(is_active=True).prefetch_related("editions")
        return Response({"products": ProductSerializer(qs, many=True).data})


class ProductDetailView(APIView):
    """Detalle de un producto por slug."""

    def get(self, request, slug: str):
        product = get_object_or_404(
            Product.objects.prefetch_related("editions"), slug=slug, is_active=True
        )
        return Response(ProductSerializer(product).data)
