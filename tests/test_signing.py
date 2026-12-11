from __future__ import annotations

import pytest

from signing.services import generate_keypair, sign_token, verify_token


def test_generate_keypair_roundtrip():
    private, public = generate_keypair()
    assert private and public and private != public


def test_sign_and_verify_token():
    payload = {"lic": "ABCD-EFGH-JKLM-NPQR", "prd": "suyoka-pdf-toolkit", "exp": 9999999999}
    token = sign_token(payload)
    assert token.count(".") == 2
    recovered = verify_token(token)
    assert recovered["lic"] == payload["lic"]
    assert recovered["prd"] == payload["prd"]


def test_tampered_token_is_rejected():
    token = sign_token({"lic": "AAAA-BBBB-CCCC-DDDD"})
    head, body, sig = token.split(".")
    tampered = f"{head}.{body[:-2]}AA.{sig}"
    with pytest.raises(ValueError):
        verify_token(tampered)


def test_malformed_token_is_rejected():
    with pytest.raises(ValueError):
        verify_token("no-es-un-token")
