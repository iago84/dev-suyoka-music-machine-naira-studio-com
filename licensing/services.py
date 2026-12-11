from __future__ import annotations

import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from signing.services import sha256_hex, sign_token

from .models import Activation, Entitlement, License

from catalog.models import Edition

# Sin caracteres ambiguos (0/O, 1/I/L).
KEY_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def generate_license_key() -> str:
    """Clave legible `XXXX-XXXX-XXXX-XXXX`."""
    raw = "".join(secrets.choice(KEY_ALPHABET) for _ in range(16))
    return "-".join(raw[i : i + 4] for i in range(0, 16, 4))


def normalize_key(key: str) -> str:
    return (key or "").strip().upper()


def compute_updates_until(edition, now=None):
    """Fecha de fin de cobertura de updates: None = de por vida."""
    if edition is None or edition.updates_months is None:
        return None
    now = now or timezone.now()
    if edition.updates_months == 0:
        return now.date()  # solo bugfixes: sin updates nuevos
    return (now + timedelta(days=30 * edition.updates_months)).date()


def issue_license(customer, product, edition=None, origin=License.ORIGIN_MANUAL, max_activations=3):
    """Crea una licencia nueva con clave unica.

    Una edicion joker es de por vida y marca al cliente como administrador
    (is_joker): acceso total a todos los productos y funciones.
    """
    for _ in range(10):
        key = generate_license_key()
        if not License.objects.filter(key=key).exists():
            break
    is_joker = edition is not None and edition.code == Edition.CODE_JOKER
    if is_joker:
        edition_updates = None
        customer.is_joker = True
        customer.save(update_fields=["is_joker"])
    else:
        edition_updates = compute_updates_until(edition)
    return License.objects.create(
        key=key,
        product=product,
        edition=edition,
        customer=customer,
        origin=origin,
        max_activations=max_activations,
        updates_until=edition_updates,
    )


def sync_entitlement(license_obj: License) -> Entitlement:
    """Crea/actualiza el entitlement del cliente para el producto de la licencia."""
    features = list(license_obj.edition.features or []) if license_obj.edition else []
    ent, _ = Entitlement.objects.update_or_create(
        customer=license_obj.customer,
        product=license_obj.product,
        defaults={
            "features": features,
            "updates_until": license_obj.updates_until,
            "source_license": license_obj,
        },
    )
    return ent


def _min_supported_version(product) -> str:
    """Version minima soportada vigente = `min_supported_version` de la ultima release stable.

    Se importa `releases` de forma perezosa para no acoplar el arranque de la app.
    """
    from releases.services import latest_release

    release = latest_release(product, "stable")
    return (release.min_supported_version or "") if release else ""


def build_token_payload(license_obj: License, activation: Activation | None = None) -> dict:
    """Payload del token firmado (ARQUITECTURA.md §5.2)."""
    now = timezone.now()
    ttl_days = getattr(settings, "LICENSE_TOKEN_TTL_DAYS", 30)
    customer = license_obj.customer
    upd = license_obj.updates_until
    return {
        "lic": license_obj.key,
        "prd": license_obj.product.slug,
        "edn": license_obj.edition.code if license_obj.edition else "free",
        "sub": sha256_hex(customer.email) if customer else "",
        "feat": list(license_obj.edition.features or []) if license_obj.edition else [],
        "upd_until": upd.isoformat() if upd else None,
        "min_ver": _min_supported_version(license_obj.product),
        "max_act": license_obj.max_activations,
        "mid": activation.machine_id if activation else "",
        "joker": bool(customer.is_joker) if customer else False,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=ttl_days)).timestamp()),
        "nonce": secrets.token_hex(8),
    }


def issue_token(license_obj: License, activation: Activation | None = None) -> str:
    return sign_token(build_token_payload(license_obj, activation))


def entitlements_for(customer) -> list[dict]:
    if customer is None:
        return []
    return [
        {
            "product": e.product.slug,
            "features": list(e.features or []),
            "updates_until": e.updates_until.isoformat() if e.updates_until else None,
        }
        for e in customer.entitlements.select_related("product").all()
    ]


def active_activations_count(license_obj: License) -> int:
    return license_obj.activations.filter(revoked=False).count()


def log(kind: str, license_obj=None, activation=None, **meta) -> None:
    from .models import AuditEvent

    AuditEvent.objects.create(
        kind=kind, license=license_obj, activation=activation, meta=meta or {}
    )
