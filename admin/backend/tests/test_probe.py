"""Unit tests for outbound health probes (loopback only)."""

from __future__ import annotations

import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import ClassVar

import pytest

import main


class _ProbeHandler(BaseHTTPRequestHandler):
    status_code: ClassVar[int] = 200
    delay_s: ClassVar[float] = 0.0

    def do_GET(self) -> None:  # noqa: N802
        if self.delay_s:
            time.sleep(self.delay_s)
        self.send_response(self.status_code)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, format: str, *args: object) -> None:
        return


@pytest.fixture
def probe_server() -> object:
    _ProbeHandler.status_code = 200
    _ProbeHandler.delay_s = 0.0
    server = HTTPServer(("127.0.0.1", 0), _ProbeHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        thread.join(timeout=2)


def _probe_url(server: HTTPServer) -> str:
    host, port = server.server_address[:2]
    return f"http://{host}:{port}/health"


def test_probe_success(probe_server: HTTPServer) -> None:
    result = main._probe(_probe_url(probe_server), timeout=2.0)
    assert result["ok"] is True
    assert result["status"] == 200


def test_probe_http_500(probe_server: HTTPServer) -> None:
    _ProbeHandler.status_code = 500
    result = main._probe(_probe_url(probe_server), timeout=2.0)
    assert result["ok"] is False
    assert result["status"] == 500


def test_probe_timeout(probe_server: HTTPServer) -> None:
    _ProbeHandler.delay_s = 1.5
    result = main._probe(_probe_url(probe_server), timeout=0.2)
    assert result["ok"] is False
    assert result["status"] is None


def test_probe_unreachable_host() -> None:
    result = main._probe("http://127.0.0.1:1/health", timeout=0.3)
    assert result["ok"] is False
    assert result["status"] is None


def test_probe_rejects_off_allowlist_host() -> None:
    result = main._probe("http://169.254.169.254/latest/meta-data")
    assert result["ok"] is False
    assert "allowlisted" in str(result["detail"])
