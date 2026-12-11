from __future__ import annotations

import pytest

from accounts.models import Backer, Customer
from licensing.models import License

from .helpers import make_product_and_edition, post_json


@pytest.mark.django_db
def test_import_backers_dry_run_then_apply(tmp_path, capsys):
    csv_file = tmp_path / "backers.csv"
    csv_file.write_text(
        "email,name,backer_number,pledge_tier,pledge_amount\n"
        "a@example.com,Ana,KS-001,starter,15\n"
        "b@example.com,Bea,KS-002,lifetime_studio,499\n",
        encoding="utf-8",
    )

    from django.core.management import call_command

    # Dry-run: no escribe nada
    call_command("import_backers", str(csv_file))
    assert Backer.objects.count() == 0

    # Apply: escribe
    call_command("import_backers", str(csv_file), "--apply")
    assert Backer.objects.count() == 2

    # Idempotente: re-ejecutar no duplica
    call_command("import_backers", str(csv_file), "--apply")
    assert Backer.objects.count() == 2


@pytest.mark.django_db
def test_backer_redeem_grants_lifetime_licenses(client):
    make_product_and_edition(slug="app-one")
    make_product_and_edition(slug="app-two")
    backer = Backer.objects.create(
        backer_number="KS-100", email="life@example.com", name="Life", pledge_tier="lifetime_studio"
    )
    resp = post_json(client, "/api/v1/backers/redeem", {"code": "KS-100"})
    assert resp.status_code == 200, resp.content
    body = resp.json()
    # lifetime_studio -> todas las apps activas + updates de por vida
    assert len(body["licenses"]) == 2
    assert all(lic["updates_until"] is None for lic in body["licenses"])

    backer.refresh_from_db()
    assert backer.redeemed_at is not None
    assert Customer.objects.filter(email="life@example.com").exists()


@pytest.mark.django_db
def test_backer_redeem_twice_is_rejected(client):
    make_product_and_edition(slug="app-one")
    Backer.objects.create(
        backer_number="KS-200", email="dup@example.com", pledge_tier="starter"
    )
    assert post_json(client, "/api/v1/backers/redeem", {"code": "KS-200"}).status_code == 200
    second = post_json(client, "/api/v1/backers/redeem", {"code": "KS-200"})
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "already_redeemed"


@pytest.mark.django_db
def test_backer_redeem_unknown(client):
    resp = post_json(client, "/api/v1/backers/redeem", {"code": "NOPE"})
    assert resp.status_code == 404
