"""Helpers comunes para los tests."""

from __future__ import annotations

import json

from catalog.models import Edition, Product


def post_json(client, path: str, payload: dict):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def make_product_and_edition(slug: str = "suyoka-pdf-toolkit", months=12):
    product, _ = Product.objects.get_or_create(
        slug=slug, defaults={"name": slug.title(), "platform": Product.PLATFORM_ELECTRON}
    )
    edition, _ = Edition.objects.get_or_create(
        product=product,
        code=Edition.CODE_PERPETUAL,
        defaults={"name": "Perpetual", "features": ["export", "batch"], "updates_months": months},
    )
    return product, edition
