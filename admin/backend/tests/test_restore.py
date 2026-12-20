"""Unit tests for restore path guards."""

from __future__ import annotations

import main


def test_restore_rejects_path_traversal() -> None:
    result = main._run_restore("../../etc/passwd")
    assert result["ok"] is False
    assert result["error"] == "invalid backup name"


def test_restore_rejects_invalid_prefix() -> None:
    dump = main.BACKUP_DIR / "notes.sql"
    dump.write_text("-- PostgreSQL database dump\n", encoding="utf-8")
    result = main._run_restore("notes.sql")
    assert result["ok"] is False
    assert result["error"] == "invalid backup name"


def test_restore_rejects_missing_file() -> None:
    result = main._run_restore("aethergate_missing.sql")
    assert result["ok"] is False
    assert result["error"] == "backup not found"


def test_restore_dry_run_accepts_valid_dump() -> None:
    dump = main.BACKUP_DIR / "aethergate_20260101T000000Z.sql"
    dump.write_text(
        "--\n-- PostgreSQL database cluster dump\n--\n",
        encoding="utf-8",
    )
    result = main._run_restore(dump.name, dry_run=True)
    assert result["ok"] is True
    assert result["dry_run"] is True
    assert result["file"] == dump.name
