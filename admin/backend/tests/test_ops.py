"""Additional Grand Admin behaviour tests for coverage and lockout."""

from __future__ import annotations

import io
import urllib.error
from http.client import HTTPMessage

import pytest
from fastapi.testclient import TestClient

import main


def test_lockout_after_repeated_failures(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(main, "AUTH_MAX_FAILURES", 2)
    monkeypatch.setattr(main, "AUTH_LOCK_BASE_SECONDS", 30.0)
    for _ in range(2):
        denied = client.get(
            "/api/status",
            auth=("grandadmin", "wrong-password"),
        )
        assert denied.status_code == 401
    locked = client.get(
        "/api/status",
        auth=("grandadmin", "test-secret"),
    )
    assert locked.status_code == 429
    assert locked.headers.get("retry-after")


def test_validate_dump_rejects_empty_file() -> None:
    dump = main.BACKUP_DIR / "aethergate_empty.sql"
    dump.write_bytes(b"")
    result = main._run_restore(dump.name, dry_run=True)
    assert result["ok"] is False
    assert result["error"] == "empty dump"


def test_validate_dump_rejects_missing_header() -> None:
    dump = main.BACKUP_DIR / "aethergate_bad.sql"
    dump.write_text("SELECT 1;\n", encoding="utf-8")
    result = main._run_restore(dump.name, dry_run=True)
    assert result["ok"] is False
    assert "header" in str(result["error"])


def test_webhook_noop_when_unset() -> None:
    assert main._post_webhook({"level": "down"}) is False


def test_webhook_success_increments_metric(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _Resp:
        def read(self, _n: int) -> bytes:
            return b"ok"

        def __enter__(self) -> _Resp:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    monkeypatch.setattr(main, "ALERT_WEBHOOK", "http://127.0.0.1:9/hook")
    monkeypatch.setattr(main, "WEBHOOK_RETRIES", 1)
    monkeypatch.setattr(
        main.urllib.request,
        "urlopen",
        lambda *_a, **_k: _Resp(),
    )
    before = main._webhook_metrics()["webhook_successes"]
    assert main._post_webhook({"level": "down"}) is True
    after = main._webhook_metrics()["webhook_successes"]
    assert after == before + 1


def test_webhook_http_error_counts_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _boom(*_a: object, **_k: object) -> None:
        raise urllib.error.HTTPError(
            "http://127.0.0.1:9/hook",
            503,
            "unavailable",
            hdrs=HTTPMessage(),
            fp=io.BytesIO(b"nope"),
        )

    monkeypatch.setattr(main, "ALERT_WEBHOOK", "http://127.0.0.1:9/hook")
    monkeypatch.setattr(main, "WEBHOOK_RETRIES", 1)
    monkeypatch.setattr(main.urllib.request, "urlopen", _boom)
    before = main._webhook_metrics()["webhook_failures"]
    assert main._post_webhook({"level": "down"}) is False
    after = main._webhook_metrics()["webhook_failures"]
    assert after == before + 1


def test_probe_rejects_file_scheme() -> None:
    result = main._probe("file:///etc/passwd")
    assert result["ok"] is False
    assert "scheme" in str(result["detail"])
