"""Minimal WSGI test client for the web workbench tests."""

from __future__ import annotations

import io
import json
from typing import Any


def call(
    app: Any,
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    remote: str = "127.0.0.1",
) -> tuple[int, Any]:
    query = ""
    if "?" in path:
        path, query = path.split("?", 1)
    raw = json.dumps(body).encode("utf-8") if body is not None else b""
    environ: dict[str, Any] = {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "QUERY_STRING": query,
        "CONTENT_LENGTH": str(len(raw)),
        "CONTENT_TYPE": "application/json",
        "wsgi.input": io.BytesIO(raw),
        "REMOTE_ADDR": remote,
        "SERVER_NAME": "127.0.0.1",
        "SERVER_PORT": "8800",
    }
    for key, value in (headers or {}).items():
        environ["HTTP_" + key.upper().replace("-", "_")] = value
    captured: dict[str, Any] = {}

    def start_response(status: str, response_headers: list[tuple[str, str]]) -> None:
        captured["status"] = int(status.split()[0])
        captured["headers"] = dict(response_headers)

    payload = b"".join(app(environ, start_response))
    content_type = captured["headers"].get("Content-Type", "")
    if "json" in content_type:
        return captured["status"], json.loads(payload.decode("utf-8"))
    return captured["status"], payload
