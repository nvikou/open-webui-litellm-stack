"""Shared fixtures for Grand Admin unit tests."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import main


@pytest.fixture(autouse=True)
def _isolate_admin_fs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[None]:
    """Keep alerts, audit, and backups off the real volumes."""
    data_dir = tmp_path / "data"
    backup_dir = tmp_path / "backups"
    data_dir.mkdir()
    backup_dir.mkdir()
    monkeypatch.setattr(main, "DATA_DIR", data_dir)
    monkeypatch.setattr(main, "BACKUP_DIR", backup_dir)
    monkeypatch.setattr(main, "ALERTS_FILE", data_dir / "alerts.json")
    monkeypatch.setattr(main, "AUDIT_FILE", data_dir / "audit.log")
    monkeypatch.setattr(main, "ADMIN_USER", "grandadmin")
    monkeypatch.setattr(main, "ADMIN_PASSWORD", "test-secret")
    main._auth_failures.clear()
    yield
    main._auth_failures.clear()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """HTTP client with probes stubbed so lifespan stays offline."""

    def _fake_probe(url: str, timeout: float = 4.0) -> dict:
        return {"ok": True, "status": 200, "detail": "HTTP 200"}

    def _fake_db() -> dict:
        return {
            "ok": True,
            "host": "postgres:5432",
            "databases": ["ai_platform_db"],
            "ai_platform_schemas": ["webui"],
        }

    monkeypatch.setattr(main, "_probe", _fake_probe)
    monkeypatch.setattr(main, "_db_overview", _fake_db)
    with TestClient(main.app) as test_client:
        yield test_client
