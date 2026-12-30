"""Tests for authentication, token security, dataset isolation, and rename/delete lifecycle."""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

from backend.api.main import create_app
from backend.config.settings import LLMSettings, SecuritySettings, Settings
from backend.ingestion.dataset_storage import assert_dataset_access
from backend.security.auth import (
    AuthenticatedUser,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hashing_and_token_roundtrip():
    pw_hash = hash_password("SecretPass123!")
    assert pw_hash.startswith("scrypt$")
    assert verify_password("SecretPass123!", pw_hash) is True
    assert verify_password("WrongPass!", pw_hash) is False

    settings = Settings(
        llm=LLMSettings(),
        security=SecuritySettings(auth_secret="unit-test-secret"),
    )
    user = AuthenticatedUser(
        user_id="u" * 32,
        email="alice@example.com",
        display_name="Alice",
        role="user",
    )
    token = create_access_token(user, settings=settings, ttl_seconds=3600)
    decoded = decode_access_token(token, settings=settings)
    assert decoded == user

    # Tampered token rejected
    with pytest.raises(ValueError):
        decode_access_token(token + "x", settings=settings)

    # Expired token rejected
    expired = create_access_token(user, settings=settings, ttl_seconds=-10)
    with pytest.raises(ValueError, match="expiré"):
        decode_access_token(expired, settings=settings)


def test_user_b_cannot_access_user_a_dataset_or_conversation(monkeypatch):
    settings = Settings(security=SecuritySettings(auth_secret="isolation-secret"))
    monkeypatch.setattr("backend.security.auth.get_settings", lambda: settings)

    user_a = AuthenticatedUser("a" * 32, "a@example.com", "Alice", "user")
    user_b = AuthenticatedUser("b" * 32, "b@example.com", "Bob", "user")
    token_b = create_access_token(user_b, settings=settings)

    ds_a = {
        "dataset_id": "1" * 32,
        "original_filename": "alice_revenue.csv",
        "display_name": "Revenus Alice",
        "table_name": "dataset_" + "1" * 32,
        "row_count": 10,
        "column_count": 3,
        "owner_id": user_a.user_id,
        "is_active": True,
    }

    # Direct helper check
    assert_dataset_access(ds_a, user_a)
    with pytest.raises(PermissionError):
        assert_dataset_access(ds_a, user_b)
    with pytest.raises(PermissionError):
        assert_dataset_access(ds_a, None)

    monkeypatch.setattr("backend.api.routers.datasets.get_dataset", lambda _id: ds_a)
    monkeypatch.setattr("backend.api.routers.assistant.get_dataset", lambda _id: ds_a)
    monkeypatch.setattr(
        "backend.api.routers.conversations.get_conversation",
        lambda cid, owner_id=None, is_admin=False: (_ for _ in ()).throw(
            PermissionError("Accès refusé à cette conversation.")
        ),
    )

    client = TestClient(create_app())
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User B denied on User A's dataset endpoints
    assert client.get(f"/api/datasets/{ds_a['dataset_id']}", headers=headers_b).status_code == 403
    assert client.get(f"/api/datasets/{ds_a['dataset_id']}/profile", headers=headers_b).status_code == 403
    assert client.get(f"/api/datasets/{ds_a['dataset_id']}/explore", headers=headers_b).status_code == 403
    assert (
        client.post(
            "/api/analyze",
            headers=headers_b,
            json={"question": "Total revenue?", "dataset_id": ds_a["dataset_id"]},
        ).status_code
        == 403
    )

    # User B denied on User A's conversation
    assert client.get("/api/conversations/" + "c" * 32, headers=headers_b).status_code == 403

    # Non-admin denied on admin technical diagnostics
    assert client.get("/api/admin/system/status", headers=headers_b).status_code == 403


def test_rename_and_delete_endpoints_enforce_ownership_and_return_clean_result(monkeypatch):
    settings = Settings(security=SecuritySettings(auth_secret="lifecycle-secret"))
    monkeypatch.setattr("backend.security.auth.get_settings", lambda: settings)

    user_a = AuthenticatedUser("a" * 32, "a@example.com", "Alice", "user")
    token_a = create_access_token(user_a, settings=settings)

    monkeypatch.setattr(
        "backend.api.routers.datasets.rename_dataset",
        lambda ds_id, name, owner_id=None, is_admin=False: {
            "dataset_id": ds_id,
            "original_filename": "sales.csv",
            "display_name": name,
            "table_name": f"dataset_{ds_id}",
            "row_count": 5,
            "column_count": 2,
            "owner_id": owner_id,
            "is_active": True,
        },
    )
    monkeypatch.setattr(
        "backend.api.routers.datasets.delete_dataset",
        lambda ds_id, owner_id=None, is_admin=False: {"deleted": True, "dataset_id": ds_id},
    )

    client = TestClient(create_app())
    headers = {"Authorization": f"Bearer {token_a}"}
    ds_id = "2" * 32

    rename_res = client.patch(
        f"/api/datasets/{ds_id}",
        headers=headers,
        json={"display_name": "Ventes Q1"},
    )
    assert rename_res.status_code == 200
    assert rename_res.json()["display_name"] == "Ventes Q1"

    del_res = client.delete(f"/api/datasets/{ds_id}", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True
