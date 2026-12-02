"""Small standard-library client for the local InterviewCoach Browser Runtime."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


class BrowserRuntimeError(RuntimeError):
    pass


class BrowserRuntimeClient:
    def __init__(self, base_url: str = "http://127.0.0.1:3457", timeout: float = 30):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def health(self) -> dict[str, Any]:
        return self._get("/health", timeout=3)

    def targets(self) -> list[dict[str, Any]]:
        value = self._get("/targets")
        return value if isinstance(value, list) else []

    def new_tab(self, url: str, background: bool = False) -> str:
        params = {"url": url}
        if background:
            params["background"] = "1"
        result = self._get("/new", params)
        target_id = result.get("targetId") if isinstance(result, dict) else None
        if not target_id:
            raise BrowserRuntimeError("Browser Runtime did not return a targetId")
        return str(target_id)

    def navigate(self, target_id: str, url: str) -> None:
        self._get("/navigate", {"target": target_id, "url": url}, timeout=45)

    def evaluate(self, target_id: str, expression: str) -> Any:
        response = self._request(
            "/eval",
            method="POST",
            params={"target": target_id},
            data=expression.encode("utf-8"),
            headers={"Content-Type": "text/plain; charset=utf-8"},
        )
        return response.get("value") if isinstance(response, dict) else response

    def close(self, target_id: str) -> None:
        self._get("/close", {"target": target_id}, timeout=5)

    def info(self, target_id: str) -> dict[str, Any]:
        value = self._get("/info", {"target": target_id}, timeout=5)
        return value if isinstance(value, dict) else {}

    def screenshot(self, target_id: str, file_path: str | Path) -> Path:
        path = Path(file_path).resolve()
        self._get("/screenshot", {"target": target_id, "file": str(path)}, timeout=15)
        return path

    def _get(self, path: str, params: dict[str, Any] | None = None, timeout: float | None = None) -> Any:
        return self._request(path, params=params, timeout=timeout)

    def _request(
        self,
        path: str,
        *,
        method: str = "GET",
        params: dict[str, Any] | None = None,
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> Any:
        query = urllib.parse.urlencode(params or {})
        url = f"{self.base_url}{path}{'?' + query if query else ''}"
        request = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout or self.timeout) as response:
                raw = response.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise BrowserRuntimeError(f"Browser Runtime request failed: {exc}") from exc
        if not raw:
            return None
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BrowserRuntimeError("Browser Runtime returned invalid JSON") from exc

