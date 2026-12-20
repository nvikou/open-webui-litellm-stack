"""End-to-end checks against a running AetherGate Docker stack."""

from __future__ import annotations

import json
import subprocess

import pytest

from tests.e2e.conftest import (
    ROOT,
    http_get,
    http_post_json,
    wait_http,
)

pytestmark = pytest.mark.e2e


def test_postgres_isolation() -> None:
    cmd = [
        "docker",
        "compose",
        "exec",
        "-T",
        "postgres",
        "psql",
        "-U",
        "aethergate",
        "-d",
        "postgres",
        "-tAc",
        "SELECT datname FROM pg_database "
        "WHERE datname IN ('ai_platform_db','litellm','authentik') "
        "ORDER BY 1;",
    ]
    proc = subprocess.run(
        cmd,
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    names = {
        line.strip()
        for line in proc.stdout.splitlines()
        if line.strip()
    }
    assert names == {"ai_platform_db", "authentik", "litellm"}

    schema = subprocess.run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "postgres",
            "psql",
            "-U",
            "aethergate",
            "-d",
            "ai_platform_db",
            "-tAc",
            "SELECT 1 FROM pg_namespace WHERE nspname = 'webui';",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert schema.returncode == 0
    assert "1" in schema.stdout


def test_litellm_liveliness() -> None:
    wait_http("http://localhost:4000/health/liveliness")


def test_litellm_models(stack_env: dict[str, str]) -> None:
    master = stack_env.get("LITELLM_MASTER_KEY", "")
    if not master:
        pytest.skip("LITELLM_MASTER_KEY missing in .env")
    status, body = http_get(
        "http://localhost:4000/models",
        headers={"Authorization": f"Bearer {master}"},
    )
    assert status == 200
    models = json.loads(body.decode("utf-8"))
    ids = [m.get("id") for m in models.get("data", [])]
    assert ids, "no models registered"


def test_openai_chat_via_litellm(stack_env: dict[str, str]) -> None:
    if not stack_env.get("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set")
    master = stack_env.get("LITELLM_MASTER_KEY", "")
    if not master:
        pytest.skip("LITELLM_MASTER_KEY missing in .env")
    code, data, err_body = http_post_json(
        "http://localhost:4000/v1/chat/completions",
        {
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": "Reply with OK"}],
            "max_tokens": 16,
        },
        headers={"Authorization": f"Bearer {master}"},
    )
    if err_body and "not supported" in err_body.lower():
        pytest.skip("OpenAI geo-blocked from this region")
    assert code == 200
    assert data is not None
    assert data["choices"][0]["message"]["content"]


def test_hf_model_registered(stack_env: dict[str, str]) -> None:
    if not stack_env.get("HF_TOKEN"):
        pytest.skip("HF_TOKEN not set")
    master = stack_env.get("LITELLM_MASTER_KEY", "")
    if not master:
        pytest.skip("LITELLM_MASTER_KEY missing in .env")
    status, body = http_get(
        "http://localhost:4000/models",
        headers={"Authorization": f"Bearer {master}"},
    )
    assert status == 200
    models = json.loads(body.decode("utf-8"))
    ids = [m.get("id") for m in models.get("data", [])]
    assert any(
        "hf" in (i or "") or "qwen" in (i or "").lower() for i in ids
    )


def test_open_webui_frontend() -> None:
    wait_http("http://localhost:3000/")


def test_caddy_portal() -> None:
    wait_http("http://localhost/")


def test_authentik_sso() -> None:
    wait_http("http://localhost:9000/-/health/live/")
