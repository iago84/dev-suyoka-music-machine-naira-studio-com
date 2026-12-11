"""Firma Ed25519 y emision/verificacion de tokens de licencia.

Principios (ARQUITECTURA.md §5):

- La clave privada NUNCA sale del servidor (env o BD cifrada).
- La clave publica viaja embebida en cada SDK.
- El token firmado permite validacion OFFLINE en la app.

`nacl` se importa de forma perezosa: `manage.py check` no debe fallar por una
dependencia que solo se usa en tiempo de peticion.
"""

from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

from django.conf import settings


# --- utilidades base64url ---------------------------------------------------
def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _dev_seed() -> bytes:
    """Semilla de desarrollo estable (SOLO dev/test). Nunca en produccion."""
    return hashlib.sha256(b"naira-license-dev-seed").digest()


def _load_signing_key():
    """Devuelve el `SigningKey` activo (de env), o uno derivado en dev/test."""
    from nacl.signing import SigningKey  # import perezoso

    raw = getattr(settings, "SIGNING_PRIVATE_KEY_B64", "") or ""
    if raw:
        return SigningKey(_b64d(raw))
    return SigningKey(_dev_seed())


def active_public_key_b64() -> str:
    """Clave publica activa en base64url, lista para embeber en el SDK."""
    raw = getattr(settings, "SIGNING_PUBLIC_KEY_B64", "") or ""
    if raw:
        return raw
    try:
        return _b64e(bytes(_load_signing_key().verify_key))
    except Exception:  # noqa: BLE001 - el servicio no debe caer por esto
        return ""


def active_key_id() -> str:
    return getattr(settings, "SIGNING_ACTIVE_KEY_ID", "k1") or "k1"


# --- tokens firmados --------------------------------------------------------
def sign_token(payload: dict) -> str:
    """Firma `payload` y devuelve un token compacto `header.payload.signature`."""
    key = _load_signing_key()
    header = {"alg": "Ed25519", "typ": "NAIRA-LIC", "kid": active_key_id()}
    head = _b64e(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    body = _b64e(json.dumps(payload, separators=(",", ":"), default=str).encode("utf-8"))
    signing_input = f"{head}.{body}"
    signature = key.sign(signing_input.encode("ascii")).signature
    return f"{signing_input}.{_b64e(signature)}"


def verify_token(token: str, public_key_b64: str | None = None) -> dict:
    """Verifica firma y devuelve el payload. Lanza ValueError si es invalido."""
    from nacl.exceptions import BadSignatureError
    from nacl.signing import VerifyKey

    parts = (token or "").split(".")
    if len(parts) != 3:
        raise ValueError("token_malformed")
    signing_input = f"{parts[0]}.{parts[1]}"
    pk = public_key_b64 or active_public_key_b64()
    if not pk:
        raise ValueError("no_public_key")
    try:
        VerifyKey(_b64d(pk)).verify(signing_input.encode("ascii"), _b64d(parts[2]))
    except BadSignatureError as exc:
        raise ValueError("bad_signature") from exc
    return json.loads(_b64d(parts[1]))


def decode_unverified(token: str) -> dict:
    """Decodifica el payload SIN verificar (diagnostico)."""
    parts = (token or "").split(".")
    if len(parts) != 3:
        raise ValueError("token_malformed")
    return json.loads(_b64d(parts[1]))


def generate_keypair() -> tuple[str, str]:
    """Genera un par Ed25519 nuevo. Devuelve (private_b64, public_b64)."""
    from nacl.signing import SigningKey

    key = SigningKey.generate()
    return _b64e(bytes(key)), _b64e(bytes(key.verify_key))


def sha256_hex(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def as_dict(payload: dict) -> dict[str, Any]:
    return dict(payload)
