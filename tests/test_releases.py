from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from catalog.models import Product
from releases.models import Release
from releases.services import compare_versions

from .helpers import make_product_and_edition


def test_compare_versions():
    assert compare_versions("1.2.0", "1.3.0") == -1
    assert compare_versions("2.0.0", "1.9.9") == 1
    assert compare_versions("1.0.0", "1.0.0") == 0
    assert compare_versions("1.0.0-beta.1", "1.0.0") == -1


@pytest.mark.django_db
def test_releases_latest_reports_update(client):
    product, _ = make_product_and_edition()
    Release.objects.create(
        product=product,
        version="1.3.0",
        channel="stable",
        platform="win",
        arch="x64",
        download_url="https://license.naira-studio.com/dl/x.exe",
        sha256="a" * 64,
        size_bytes=100,
        kind="nsis",
        changelog_md="### 1.3.0",
        released_at=timezone.now(),
    )
    resp = client.get(
        "/api/v1/releases/latest",
        {"product": product.slug, "channel": "stable", "platform": "win", "current": "1.2.0"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["update_available"] is True
    assert data["latest"]["version"] == "1.3.0"
    assert data["latest"]["artifacts"][0]["sha256"] == "a" * 64


@pytest.mark.django_db
def test_releases_latest_up_to_date(client):
    product, _ = make_product_and_edition()
    Release.objects.create(
        product=product,
        version="1.3.0",
        channel="stable",
        platform="win",
        arch="x64",
        download_url="https://license.naira-studio.com/dl/x.exe",
        sha256="a" * 64,
        released_at=timezone.now(),
    )
    resp = client.get("/api/v1/releases/latest", {"product": product.slug, "current": "1.3.0"})
    assert resp.json()["update_available"] is False


@pytest.mark.django_db
def test_releases_latest_min_supported_required(client):
    product, _ = make_product_and_edition()
    Release.objects.create(
        product=product,
        version="2.0.0",
        channel="stable",
        platform="win",
        arch="x64",
        download_url="https://license.naira-studio.com/dl/x.exe",
        sha256="a" * 64,
        min_supported_version="1.5.0",
        released_at=timezone.now(),
    )
    resp = client.get("/api/v1/releases/latest", {"product": product.slug, "current": "1.0.0"})
    assert resp.json()["update_required"] is True


@pytest.mark.django_db
def test_releases_latest_unknown_product(client):
    resp = client.get("/api/v1/releases/latest", {"product": "no-existe", "current": "1.0.0"})
    assert resp.status_code == 404


@pytest.mark.django_db
def test_release_feed(client):
    product, _ = make_product_and_edition()
    Release.objects.create(
        product=product,
        version="1.3.0",
        channel="stable",
        platform="win",
        arch="x64",
        download_url="https://license.naira-studio.com/dl/x.exe",
        sha256="a" * 64,
        released_at=timezone.now(),
    )
    resp = client.get(f"/api/v1/releases/{product.slug}/stable.json")
    assert resp.status_code == 200
    assert resp.json()["version"] == "1.3.0"
    assert resp.json()["files"][0]["url"].endswith("x.exe")


@pytest.mark.django_db
def test_releases_latest_reports_upd_until_from_token(client):
    """El feed expone `upd_until` de la licencia enviada en X-License-Token."""
    from accounts.models import Customer
    from licensing.services import issue_license, issue_token

    product, edition = make_product_and_edition()
    customer = Customer.objects.create(email="upd@example.com")
    lic = issue_license(customer, product, edition)  # updates_months=12 -> fecha futura
    token = issue_token(lic)
    Release.objects.create(
        product=product,
        version="1.3.0",
        channel="stable",
        platform="win",
        arch="x64",
        download_url="https://license.naira-studio.com/dl/x.exe",
        sha256="a" * 64,
        released_at=timezone.now(),
    )
    resp = client.get(
        "/api/v1/releases/latest",
        {"product": product.slug, "current": "1.2.0"},
        HTTP_X_LICENSE_TOKEN=token,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["entitled"] is True
    assert data["upd_until"] == lic.updates_until.isoformat()


@pytest.mark.django_db
def test_releases_latest_upd_until_null_without_token(client):
    """Sin token, el feed es publico y `upd_until` va a null."""
    product, _ = make_product_and_edition()
    resp = client.get("/api/v1/releases/latest", {"product": product.slug, "current": "1.0.0"})
    assert resp.json()["upd_until"] is None
