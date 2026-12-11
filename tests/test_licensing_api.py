from __future__ import annotations

import json

import pytest

from accounts.models import Customer
from catalog.models import Edition, Product
from licensing.models import License
from licensing.services import issue_license
from signing.services import verify_token

from .helpers import make_product_and_edition, post_json


@pytest.mark.django_db
def test_public_key_endpoint(client):
    resp = client.get("/api/v1/public-key")
    assert resp.status_code == 200
    data = resp.json()
    assert data["algorithm"] == "ed25519"
    assert data["public_key"]


@pytest.mark.django_db
def test_activate_validate_deactivate_flow(client):
    product, edition = make_product_and_edition()
    customer = Customer.objects.create(email="buyer@example.com", name="Buyer")
    lic = issue_license(customer, product, edition)

    # Activar
    resp = post_json(
        client,
        "/api/v1/activate",
        {
            "license_key": lic.key,
            "product": product.slug,
            "machine_id": "machine-abc",
            "app_version": "1.0.0",
            "platform": "win",
        },
    )
    assert resp.status_code == 200, resp.content
    data = resp.json()
    assert "token" in data
    payload = verify_token(data["token"])
    assert payload["prd"] == product.slug
    assert payload["mid"] == "machine-abc"

    # Validar (con token)
    resp = post_json(
        client,
        "/api/v1/validate",
        {"token": data["token"], "machine_id": "machine-abc", "app_version": "1.0.0"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is True
    assert body["reason"] == "ok"
    assert body["entitlements"][0]["product"] == product.slug

    # Desactivar
    resp = post_json(client, "/api/v1/deactivate", {"license_key": lic.key, "machine_id": "machine-abc"})
    assert resp.status_code == 200
    assert resp.json()["deactivated"] is True

    # Tras desactivar, la validacion rechaza el dispositivo
    resp = post_json(client, "/api/v1/validate", {"license_key": lic.key, "machine_id": "machine-abc"})
    assert resp.json()["valid"] is False
    assert resp.json()["reason"] == "device_revoked"


@pytest.mark.django_db
def test_activate_unknown_license(client):
    make_product_and_edition()
    resp = post_json(
        client,
        "/api/v1/activate",
        {"license_key": "ZZZZ-ZZZZ-ZZZZ-ZZZZ", "product": "suyoka-pdf-toolkit", "machine_id": "m1"},
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "unknown_license"


@pytest.mark.django_db
def test_activation_limit(client):
    product, edition = make_product_and_edition()
    customer = Customer.objects.create(email="limit@example.com")
    lic = issue_license(customer, product, edition, max_activations=1)

    r1 = post_json(client, "/api/v1/activate", {"license_key": lic.key, "product": product.slug, "machine_id": "m1"})
    assert r1.status_code == 200
    r2 = post_json(client, "/api/v1/activate", {"license_key": lic.key, "product": product.slug, "machine_id": "m2"})
    assert r2.status_code == 409
    assert r2.json()["error"]["code"] == "activation_limit"


@pytest.mark.django_db
def test_revoked_license_is_rejected(client):
    product, edition = make_product_and_edition()
    customer = Customer.objects.create(email="revoked@example.com")
    lic = issue_license(customer, product, edition)
    lic.status = License.STATUS_REVOKED
    lic.save(update_fields=["status"])
    resp = post_json(client, "/api/v1/activate", {"license_key": lic.key, "product": product.slug, "machine_id": "m1"})
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "license_revoked"


@pytest.mark.django_db
def test_refresh_issues_new_token(client):
    product, edition = make_product_and_edition()
    customer = Customer.objects.create(email="refresh@example.com")
    lic = issue_license(customer, product, edition)
    r = post_json(client, "/api/v1/activate", {"license_key": lic.key, "product": product.slug, "machine_id": "m1"})
    token = r.json()["token"]
    r2 = post_json(client, "/api/v1/refresh", {"token": token, "machine_id": "m1"})
    assert r2.status_code == 200
    assert r2.json()["token"] != token


@pytest.mark.django_db
def test_token_min_ver_reflects_latest_release(client):
    """`min_ver` del token = `min_supported_version` de la ultima release stable."""
    from django.utils import timezone

    from licensing.services import issue_token
    from releases.models import Release

    product, edition = make_product_and_edition(slug="minver-app")
    Release.objects.create(
        product=product,
        version="2.0.0",
        channel="stable",
        platform="win",
        arch="x64",
        download_url="https://license.naira-studio.com/dl/y.exe",
        sha256="a" * 64,
        min_supported_version="1.5.0",
        released_at=timezone.now(),
    )
    customer = Customer.objects.create(email="minver@example.com")
    lic = issue_license(customer, product, edition)
    payload = verify_token(issue_token(lic))
    assert payload["min_ver"] == "1.5.0"


@pytest.mark.django_db
def test_token_min_ver_empty_without_release(client):
    product, edition = make_product_and_edition(slug="no-releases-app")
    customer = Customer.objects.create(email="norel@example.com")
    lic = issue_license(customer, product, edition)
    from licensing.services import issue_token

    payload = verify_token(issue_token(lic))
    assert payload["min_ver"] == ""


@pytest.mark.django_db
def test_issue_joker_license_is_lifetime_and_marks_customer(client):
    product, _ = Product.objects.get_or_create(
        slug="joker-app", defaults={"name": "Joker App", "platform": Product.PLATFORM_PYQT6}
    )
    edition = Edition.objects.create(
        product=product,
        code=Edition.CODE_JOKER,
        name="Joker / Administrador",
        features=["*"],
        updates_months=None,
    )
    customer = Customer.objects.create(email="joker@example.com", name="Joker")
    lic = issue_license(customer, product, edition)
    customer.refresh_from_db()
    # Joker: updates de por vida + cliente marcado como administrador
    assert lic.updates_until is None
    assert customer.is_joker is True


@pytest.mark.django_db
def test_joker_token_carries_joker_flag(client):
    product, _ = Product.objects.get_or_create(
        slug="joker-app-2", defaults={"name": "Joker App 2", "platform": Product.PLATFORM_PYQT6}
    )
    edition = Edition.objects.create(
        product=product,
        code=Edition.CODE_JOKER,
        name="Joker / Administrador",
        features=["*"],
        updates_months=None,
    )
    customer = Customer.objects.create(email="joker2@example.com", name="Joker2")
    lic = issue_license(customer, product, edition)
    from licensing.services import issue_token

    payload = verify_token(issue_token(lic))
    assert payload["joker"] is True
    assert payload["edn"] == Edition.CODE_JOKER
    assert payload["upd_until"] is None


@pytest.mark.django_db
def test_regular_license_not_joker(client):
    product, edition = make_product_and_edition(slug="regular-app")
    customer = Customer.objects.create(email="regular@example.com", name="Regular")
    lic = issue_license(customer, product, edition)
    customer.refresh_from_db()
    assert customer.is_joker is False
    from licensing.services import issue_token

    payload = verify_token(issue_token(lic))
    assert payload["joker"] is False
