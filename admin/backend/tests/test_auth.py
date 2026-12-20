"""Unit tests for Grand Admin HTTP Basic authentication."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import main


def test_missing_credentials_returns_401(client: TestClient) -> None:
    response = client.get("/api/status")
    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Basic"


def test_wrong_password_returns_401(client: TestClient) -> None:
    response = client.get(
        "/api/status",
        auth=("grandadmin", "wrong-password"),
    )
    assert response.status_code == 401


def test_unset_admin_password_returns_503(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(main, "ADMIN_PASSWORD", "")
    response = client.get(
        "/api/status",
        auth=("grandadmin", "anything"),
    )
    assert response.status_code == 503
    assert "ADMIN_PASSWORD" in response.json()["detail"]


def test_valid_credentials_succeed(client: TestClient) -> None:
    response = client.get(
        "/api/status",
        auth=("grandadmin", "test-secret"),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["product"] == "AetherGate"
    assert "all_ok" in body
