"""Unit tests for alert persistence and transition logic."""

from __future__ import annotations

import pytest

import main


def test_load_alerts_corrupt_json_returns_empty() -> None:
    main.DATA_DIR.mkdir(parents=True, exist_ok=True)
    main.ALERTS_FILE.write_text("{not-json", encoding="utf-8")
    assert main._load_alerts() == []


def test_load_alerts_missing_file_returns_empty() -> None:
    if main.ALERTS_FILE.exists():
        main.ALERTS_FILE.unlink()
    assert main._load_alerts() == []


def _silence_webhook(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main, "_post_webhook", lambda payload: True)


def test_up_to_down_writes_alert(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _silence_webhook(monkeypatch)
    prev = {"litellm": True}
    main._note_status(
        prev,
        sid="litellm",
        label="LiteLLM",
        ok=False,
        detail="HTTP 503",
    )
    items = main._load_alerts()
    assert len(items) == 1
    assert items[0]["level"] == "down"
    assert items[0]["service"] == "litellm"
    assert prev["litellm"] is False


def test_down_to_down_does_not_write_alert(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _silence_webhook(monkeypatch)
    prev = {"litellm": False}
    main._note_status(
        prev,
        sid="litellm",
        label="LiteLLM",
        ok=False,
        detail="HTTP 503",
    )
    assert main._load_alerts() == []
    assert prev["litellm"] is False


def test_down_to_up_writes_recovery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _silence_webhook(monkeypatch)
    prev = {"litellm": False}
    main._note_status(
        prev,
        sid="litellm",
        label="LiteLLM",
        ok=True,
        detail=None,
    )
    items = main._load_alerts()
    assert len(items) == 1
    assert items[0]["level"] == "up"
    assert items[0]["detail"] == "recovered"
    assert prev["litellm"] is True


def test_first_sample_does_not_write_alert(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _silence_webhook(monkeypatch)
    prev: dict[str, bool] = {}
    main._note_status(
        prev,
        sid="litellm",
        label="LiteLLM",
        ok=False,
        detail="HTTP 503",
    )
    assert main._load_alerts() == []
    assert prev["litellm"] is False
