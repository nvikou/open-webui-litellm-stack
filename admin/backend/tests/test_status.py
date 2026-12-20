"""Unit tests for aggregated service status."""

from __future__ import annotations

import pytest

import main


def _stub_probes(
    monkeypatch: pytest.MonkeyPatch,
    outcomes: dict[str, bool],
) -> None:
    def fake_probe(url: str, timeout: float = 4.0) -> dict:
        ok = True
        for key, value in outcomes.items():
            if key in url:
                ok = value
                break
        return {
            "ok": ok,
            "status": 200 if ok else 503,
            "detail": "HTTP 200" if ok else "HTTP 503",
        }

    monkeypatch.setattr(main, "_probe", fake_probe)


def test_collect_status_all_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_probes(monkeypatch, {})
    monkeypatch.setattr(
        main,
        "_db_overview",
        lambda: {"ok": True, "databases": [], "ai_platform_schemas": []},
    )
    payload = main._collect_status()
    assert payload["all_ok"] is True
    assert all(svc["ok"] for svc in payload["services"])


def test_collect_status_not_ok_when_service_down(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub_probes(monkeypatch, {"open-webui": False})
    monkeypatch.setattr(
        main,
        "_db_overview",
        lambda: {"ok": True, "databases": [], "ai_platform_schemas": []},
    )
    payload = main._collect_status()
    assert payload["all_ok"] is False
    by_id = {svc["id"]: svc for svc in payload["services"]}
    assert by_id["openwebui"]["ok"] is False
    assert by_id["litellm"]["ok"] is True


def test_collect_status_not_ok_when_database_down(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub_probes(monkeypatch, {})
    monkeypatch.setattr(
        main,
        "_db_overview",
        lambda: {"ok": False, "error": "connection refused"},
    )
    payload = main._collect_status()
    assert payload["all_ok"] is False
    by_id = {svc["id"]: svc for svc in payload["services"]}
    assert by_id["database"]["ok"] is False
