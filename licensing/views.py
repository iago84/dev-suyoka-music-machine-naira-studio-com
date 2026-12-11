from __future__ import annotations

from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Backer, Customer
from accounts.serializers import CustomerSerializer
from catalog.models import Edition, Product
from releases.services import update_response
from signing.services import active_key_id, active_public_key_b64, sha256_hex, verify_token

from . import services
from .models import Activation, License
from .serializers import LicenseSerializer


def _error(code: str, message: str, status: int = 400) -> Response:
    return Response({"error": {"code": code, "message": message}}, status=status)


def _hash_ip(request) -> str:
    ip = request.META.get("REMOTE_ADDR", "")
    return sha256_hex(ip) if ip else ""


def _is_entitled(license_obj: License | None) -> bool:
    if license_obj is None:
        return False
    return license_obj.updates_until is None or license_obj.updates_until >= timezone.now().date()


# Politica por defecto tier -> concesion de licencias (ajustable en admin).
TIER_POLICY = {
    "early_bird": {"all": False, "licenses": 0, "lifetime": False},
    "starter": {"all": False, "licenses": 1, "lifetime": False},
    "creative_bundle": {"all": False, "licenses": 3, "lifetime": False},
    "pro": {"all": False, "licenses": 2, "lifetime": False},
    "full_suite": {"all": True, "licenses": 0, "lifetime": False},
    "studio_pro": {"all": True, "licenses": 0, "lifetime": False},
    "lifetime_studio": {"all": True, "licenses": 0, "lifetime": True},
    "partner": {"all": True, "licenses": 0, "lifetime": True},
}


def grant_for_tier(backer: Backer, customer: Customer) -> list[License]:
    """Concede licencias segun el tier del backer (idempotente)."""
    policy = TIER_POLICY.get(backer.pledge_tier)
    if not policy:
        return []
    products = list(Product.objects.filter(is_active=True).order_by("slug"))
    targets = products if policy.get("all") else products[: policy.get("licenses", 0)]
    created: list[License] = []
    for product in targets:
        if License.objects.filter(customer=customer, product=product).exists():
            continue
        edition = (
            product.editions.filter(code=Edition.CODE_BACKER_BUNDLE).first()
            or product.editions.first()
        )
        lic = services.issue_license(
            customer, product, edition, origin=License.ORIGIN_KICKSTARTER
        )
        if policy.get("lifetime"):
            lic.updates_until = None
            lic.save(update_fields=["updates_until"])
        services.sync_entitlement(lic)
        created.append(lic)
    return created


class PublicKeyView(APIView):
    """`GET /public-key`"""

    def get(self, request):
        return Response(
            {"public_key": active_public_key_b64(), "key_id": active_key_id(), "algorithm": "ed25519"}
        )


class ActivateView(APIView):
    """`POST /activate`"""

    def post(self, request):
        data = request.data
        key = services.normalize_key(data.get("license_key", ""))
        product_slug = (data.get("product") or "").strip()
        machine_id = (data.get("machine_id") or "").strip()
        app_version = (data.get("app_version") or "").strip()
        if not (key and product_slug and machine_id):
            return _error("missing_fields", "license_key, product y machine_id son obligatorios.")

        lic = (
            License.objects.select_related("product", "edition", "customer")
            .filter(key=key)
            .first()
        )
        if lic is None:
            return _error("unknown_license", "Clave no reconocida.", 404)
        if lic.product.slug != product_slug:
            return _error("product_mismatch", "La licencia no corresponde a ese producto.", 409)
        if lic.status != License.STATUS_ACTIVE:
            return _error(f"license_{lic.status}", f"Licencia {lic.status}.", 403)

        act, created = Activation.objects.get_or_create(
            license=lic,
            machine_id=machine_id,
            defaults={
                "platform": (data.get("platform") or "")[:16],
                "os": (data.get("os") or "")[:32],
                "app_version": app_version[:32],
                "last_ip_hash": _hash_ip(request),
            },
        )
        if created and services.active_activations_count(lic) > lic.max_activations:
            act.delete()
            return _error("activation_limit", "Se alcanzo el limite de dispositivos.", 409)
        act.platform = (data.get("platform") or act.platform)[:16]
        act.os = (data.get("os") or act.os)[:32]
        act.app_version = app_version[:32] or act.app_version
        act.last_ip_hash = _hash_ip(request)
        act.revoked = False
        act.save()

        services.sync_entitlement(lic)
        token = services.issue_token(lic, act)
        services.log("activate", lic, act, app_version=app_version)
        return Response(
            {
                "token": token,
                "key_id": active_key_id(),
                "entitlements": services.entitlements_for(lic.customer),
            }
        )


class ValidateView(APIView):
    """`POST /validate`"""

    def post(self, request):
        token = request.data.get("token") or request.headers.get("X-License-Token") or ""
        key = services.normalize_key(request.data.get("license_key", ""))
        machine_id = (request.data.get("machine_id") or "").strip()
        app_version = (request.data.get("app_version") or "").strip()

        lic = None
        if token:
            try:
                payload = verify_token(token)
            except ValueError as exc:
                return Response({"valid": False, "reason": str(exc), "entitlements": []})
            machine_id = machine_id or payload.get("mid", "")
            lic = (
                License.objects.select_related("product", "edition", "customer")
                .filter(key=payload.get("lic"))
                .first()
            )
        elif key:
            lic = (
                License.objects.select_related("product", "edition", "customer")
                .filter(key=key)
                .first()
            )
        else:
            return _error("missing_fields", "Falta token o license_key.")

        if lic is None:
            return Response({"valid": False, "reason": "unknown_license", "entitlements": []})
        if lic.status != License.STATUS_ACTIVE:
            return Response(
                {"valid": False, "reason": f"license_{lic.status}", "entitlements": []}
            )

        act = lic.activations.filter(machine_id=machine_id).first() if machine_id else None
        if act is not None and act.revoked:
            return Response({"valid": False, "reason": "device_revoked", "entitlements": []})

        update = update_response(
            lic.product,
            app_version,
            "stable",
            None,
            entitled=_is_entitled(lic),
            upd_until=lic.updates_until,
        )
        services.log("validate", lic, act, app_version=app_version)
        return Response(
            {
                "valid": True,
                "reason": "ok",
                "entitlements": services.entitlements_for(lic.customer),
                "update": update,
            }
        )


class DeactivateView(APIView):
    """`POST /deactivate` — libera un dispositivo."""

    def post(self, request):
        key = services.normalize_key(request.data.get("license_key", ""))
        machine_id = (request.data.get("machine_id") or "").strip()
        if not (key and machine_id):
            return _error("missing_fields", "license_key y machine_id son obligatorios.")
        lic = License.objects.filter(key=key).first()
        if lic is None:
            return _error("unknown_license", "Clave no reconocida.", 404)
        act = lic.activations.filter(machine_id=machine_id).first()
        if act is not None:
            act.revoked = True
            act.save(update_fields=["revoked"])
            services.log("deactivate", lic, act)
        return Response({"deactivated": True})


class RefreshView(APIView):
    """`POST /refresh` — renueva el token."""

    def post(self, request):
        token = request.data.get("token") or request.headers.get("X-License-Token") or ""
        key = services.normalize_key(request.data.get("license_key", ""))
        machine_id = (request.data.get("machine_id") or "").strip()
        lic = None
        if token:
            try:
                payload = verify_token(token)
            except ValueError as exc:
                return _error("invalid_token", str(exc), 401)
            lic = License.objects.filter(key=payload.get("lic")).select_related("customer").first()
            machine_id = machine_id or payload.get("mid", "")
        elif key:
            lic = License.objects.filter(key=key).select_related("customer").first()
        else:
            return _error("missing_fields", "Falta token o license_key.")
        if lic is None:
            return _error("unknown_license", "Clave no reconocida.", 404)
        if lic.status != License.STATUS_ACTIVE:
            return _error(f"license_{lic.status}", f"Licencia {lic.status}.", 403)
        act = lic.activations.filter(machine_id=machine_id, revoked=False).first()
        new_token = services.issue_token(lic, act)
        return Response(
            {"token": new_token, "key_id": active_key_id(), "entitlements": services.entitlements_for(lic.customer)}
        )


class BackerRedeemView(APIView):
    """`POST /backers/redeem`"""

    def post(self, request):
        code = (request.data.get("code") or "").strip()
        email = (request.data.get("email") or "").strip()
        backer = None
        if code:
            backer = Backer.objects.filter(backer_number=code).first()
        if backer is None and email:
            backer = Backer.objects.filter(email__iexact=email).first()
        if backer is None:
            return _error("backer_not_found", "No encontramos esa recompensa.", 404)
        if backer.redeemed_at is not None:
            return _error("already_redeemed", "Esta recompensa ya fue canjeada.", 409)

        customer, _ = Customer.objects.get_or_create(
            email=backer.email,
            defaults={"name": backer.name, "locale": (request.data.get("locale") or "en")},
        )
        licenses = grant_for_tier(backer, customer)
        backer.customer = customer
        backer.redeemed_at = timezone.now()
        backer.save(update_fields=["customer", "redeemed_at"])
        services.log("redeem", None, None, backer=backer.backer_number, tier=backer.pledge_tier)
        return Response(
            {
                "customer": CustomerSerializer(customer).data,
                "licenses": LicenseSerializer(licenses, many=True).data,
                "entitlements": services.entitlements_for(customer),
            }
        )
