"""E2E fixtures: skip the suite when Docker is not usable."""

from __future__ import annotations

import json
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def docker_available() -> bool:
    """Return True when the Docker CLI can talk to a daemon."""
    if shutil.which("docker") is None:
        return False
    proc = subprocess.run(
        ["docker", "info"],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    return proc.returncode == 0


def pytest_collection_modifyitems(
    config: pytest.Config,
    items: list[pytest.Item],
) -> None:
    if docker_available():
        return
    skip = pytest.mark.skip(reason="Docker is not available")
    for item in items:
        if item.get_closest_marker("e2e"):
            item.add_marker(skip)


def load_env() -> dict[str, str]:
    data: dict[str, str] = {}
    path = ROOT / ".env"
    if not path.exists():
        return data
    for line in path.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        key, value = raw.split("=", 1)
        data[key.strip()] = value.strip()
    return data


def http_get(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 20,
) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.read()


def http_post_json(
    url: str,
    payload: dict[str, object],
    headers: dict[str, str],
    timeout: int = 120,
) -> tuple[int, dict[str, object] | None, str | None]:
    data = json.dumps(payload).encode("utf-8")
    hdrs = {"Content-Type": "application/json", **headers}
    req = urllib.request.Request(
        url,
        data=data,
        headers=hdrs,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return resp.status, body, None
    except urllib.error.HTTPError as exc:
        err = exc.read().decode("utf-8", errors="replace")
        return exc.code, None, err


def wait_http(
    url: str,
    headers: dict[str, str] | None = None,
    tries: int = 40,
) -> None:
    last = ""
    for _ in range(tries):
        try:
            status, _body = http_get(url, headers=headers)
            if status < 500:
                return
            last = f"HTTP {status}"
        except Exception as exc:  # noqa: BLE001
            last = str(exc)
        time.sleep(3)
    raise RuntimeError(f"Timeout waiting for {url}: {last}")


@pytest.fixture(scope="session")
def stack_env() -> dict[str, str]:
    return load_env()
