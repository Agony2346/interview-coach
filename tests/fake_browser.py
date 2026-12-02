"""Shared fake BrowserRuntimeClient double for connector and Agent API tests."""

from __future__ import annotations

import re
from typing import Any

from src.interview_coach.browser.client import BrowserRuntimeError
from src.interview_coach.connectors.nowcoder import ARTICLE_EXTRACTOR, LOGIN_CHECK, SEARCH_EXTRACTOR


class FakeBrowserRuntimeClient:
    """Scriptable in-memory stand-in for BrowserRuntimeClient."""

    def __init__(
        self,
        *,
        logged_in: bool = True,
        search_items: list[dict[str, Any]] | dict[int, list[dict[str, Any]]] | None = None,
        articles: dict[str, dict[str, str]] | None = None,
        fail_first_navigate: bool = False,
        fail_health: bool = False,
    ) -> None:
        self.logged_in = logged_in
        self.search_items = search_items or []
        self.articles = articles or {}
        self.fail_first_navigate = fail_first_navigate
        self.fail_health = fail_health
        self.calls: list[tuple[Any, ...]] = []
        self._tab_seq = 0
        self._last_url = ""
        self._navigated_once = False

    def health(self) -> dict[str, Any]:
        self.calls.append(("health",))
        if self.fail_health:
            raise BrowserRuntimeError("Browser Runtime request failed: connection refused")
        return {"status": "ok", "runtime": "interview-coach", "connected": True, "chromePort": 9222, "sessions": 1}

    def targets(self) -> list[dict[str, Any]]:
        self.calls.append(("targets",))
        return []

    def new_tab(self, url: str, background: bool = False) -> str:
        self.calls.append(("new_tab", url, background))
        self._tab_seq += 1
        return f"tab-{self._tab_seq}"

    def navigate(self, target_id: str, url: str) -> None:
        self.calls.append(("navigate", target_id, url))
        if self.fail_first_navigate and not self._navigated_once:
            self._navigated_once = True
            raise BrowserRuntimeError("stale target")
        self._last_url = url

    def evaluate(self, target_id: str, expression: str) -> Any:
        self.calls.append(("evaluate", target_id, expression))
        if expression == LOGIN_CHECK:
            return {
                "loggedIn": self.logged_in,
                "hasLoginLink": not self.logged_in,
                "hasProfileMarker": self.logged_in,
                "pageUrl": self._last_url,
                "title": "Nowcoder",
            }
        if expression == SEARCH_EXTRACTOR:
            items = self.search_items
            if isinstance(items, dict):
                match = re.search(r"[?&]page=(\d+)", self._last_url)
                items = items.get(int(match.group(1)) if match else 1, [])
            return {"pageUrl": self._last_url, "title": "search", "items": items}
        if expression == ARTICLE_EXTRACTOR:
            article = self.articles.get(self._last_url, {})
            return {
                "title": article.get("title", "Nowcoder discussion"),
                "url": self._last_url,
                "publishedAt": article.get("publishedAt", ""),
                "rawText": article.get("rawText", ""),
            }
        raise AssertionError(f"Unexpected eval script: {expression[:60]}")

    def close(self, target_id: str) -> None:
        self.calls.append(("close", target_id))

    def info(self, target_id: str) -> dict[str, Any]:
        self.calls.append(("info", target_id))
        return {"url": self._last_url, "title": "", "readyState": "complete"}

    def screenshot(self, target_id: str, file_path: Any) -> Any:
        self.calls.append(("screenshot", target_id))
        return file_path

    def navigated_urls(self) -> list[str]:
        return [call[2] for call in self.calls if call[0] == "navigate"]
