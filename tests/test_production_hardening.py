"""
Tests for Phase 1 Production Hardening:
- Dynamic SECRET_KEY (no legacy static fallback)
- Fernet credential encryption & legacy plaintext fallback
- ciscoconfparse IOS config syntax/IP validator (/api/configs/validate)
- Admin user registration (/api/auth/register) & /api/auth/me
"""

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.core.config import settings, _LEGACY_SECRET
from backend.app.core.security import encrypt_secret, decrypt_secret

client = TestClient(app)


def _admin_headers():
    res = client.post("/api/auth/login", data={"username": "admin", "password": "cisco123"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_secret_key_is_not_legacy_placeholder():
    assert settings.SECRET_KEY
    assert settings.SECRET_KEY != _LEGACY_SECRET
    assert len(settings.SECRET_KEY) >= 32


def test_fernet_credential_encryption_roundtrip_and_legacy_fallback():
    plain = "SuperSecretCiscoPass!2026"
    enc = encrypt_secret(plain)
    assert enc.startswith("enc:v1:")
    assert enc != plain
    assert decrypt_secret(enc) == plain
    # Idempotent re-encryption
    assert encrypt_secret(enc) == enc
    # Legacy unencrypted rows still decode transparently
    assert decrypt_secret("cisco123") == "cisco123"


def test_config_validator_catches_duplicate_ip_and_shutdown():
    headers = _admin_headers()

    bad_cfg = """
hostname R-TEST
interface GigabitEthernet0/0
 ip address 10.0.0.1 255.255.255.252
 no shutdown
interface GigabitEthernet0/1
 ip address 10.0.0.1 255.255.255.252
 shutdown
"""
    res = client.post("/api/configs/validate", json={"config_text": bad_cfg}, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["valid"] is False
    assert data["interfaces_checked"] == 2
    assert any("Duplicate IP 10.0.0.1" in e for e in data["errors"])
    assert any("shutdown" in w.lower() for w in data["warnings"])

    good_cfg = """
hostname R-OK
interface GigabitEthernet0/0
 ip address 10.0.0.1 255.255.255.252
 no shutdown
"""
    res_ok = client.post("/api/configs/validate", json={"config_text": good_cfg}, headers=headers)
    assert res_ok.status_code == 200
    assert res_ok.json()["valid"] is True
    assert res_ok.json()["errors"] == []


def test_auth_me_and_register():
    headers = _admin_headers()
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["username"] == "admin"

    import time
    uname = f"eng_{int(time.time())}"
    reg = client.post(
        "/api/auth/register",
        json={"username": uname, "password": "StrongPassword123", "role": "network_engineer", "full_name": "Net Eng"},
        headers=headers,
    )
    assert reg.status_code == 200
    assert reg.json()["username"] == uname

    # Login with new account
    login_res = client.post("/api/auth/login", data={"username": uname, "password": "StrongPassword123"})
    assert login_res.status_code == 200
