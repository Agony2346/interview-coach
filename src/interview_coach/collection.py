"""Nowcoder collection glue: status, login, search and collect over the browser stack."""

from __future__ import annotations

import random
import re
import time
from typing import Any, Sequence

from .browser.client import BrowserRuntimeError
from .browser.ownership import BrowserBusyError, browser_execution
from .connectors.nowcoder import LoginRequired, NowcoderConnector, NowcoderError, validate_nowcoder_url
from .state import InvalidTransition
from .workflow import InterviewWorkflow


RUNTIME_HINT = "Run scripts/windows/start_nowcoder_browser.ps1 (starts dedicated Chrome and the runtime)."
IMPORTABLE_STATUSES = {"draft", "sourcing", "sources_ready"}
MAX_COLLECT_URLS = 10
MAX_SUGGEST_CANDIDATES = 10


def _title_score(title: str, task: dict[str, Any]) -> int:
    """Best-effort relevance ranking; the user still picks candidates."""

    title_l = str(title or "").lower()
    company = str(task.get("company") or "").strip().lower()
    role = str(task.get("target_role") or "").strip().lower()
    score = 0
    if company and company in title_l:
        score += 2
    if role and role in title_l:
        score += 2
    tokens: set[str] = set()
    for part in re.split(r"\s+", role):
        if len(part) >= 2:
            tokens.add(part)
            tokens.update(part[index : index + 2] for index in range(len(part) - 1))
    hits = sum(1 for token in tokens if token in title_l)
    score += min(hits, 2)
    if re.search(r"面经|面试", title_l):
        score += 1
    return score


def browser_error_payload(exc: Exception) -> dict[str, Any]:
    """Map collection exceptions to a stable agent-facing JSON error."""

    payload: dict[str, Any] = {"ok": False, "error": str(exc)}
    if isinstance(exc, BrowserBusyError):
        payload["error_type"] = "browser_busy"
        payload["hint"] = "Another InterviewCoach operation is using the browser; retry when it finishes."
    elif isinstance(exc, LoginRequired):
        payload["error_type"] = "login_required"
        payload["login_url"] = exc.login_url
        payload["hint"] = "Ask the user to run nowcoder login and sign in manually."
    elif isinstance(exc, BrowserRuntimeError) or isinstance(exc.__cause__, BrowserRuntimeError):
        payload["error_type"] = "runtime_unavailable"
        payload["hint"] = RUNTIME_HINT
    elif isinstance(exc, InvalidTransition):
        payload["error_type"] = "invalid_transition"
    elif isinstance(exc, KeyError):
        payload["error_type"] = "task_not_found"
    elif isinstance(exc, NowcoderError):
        payload["error_type"] = "nowcoder_error"
    elif isinstance(exc, ValueError):
        payload["error_type"] = "invalid_params"
    else:
        payload["error_type"] = "unexpected_error"
    return payload


class NowcoderCollectionService:
    """Shared collect->import glue for the CLI and the Agent Tool API."""

    def __init__(
        self,
        workflow: InterviewWorkflow,
        connector: NowcoderConnector | None = None,
    ) -> None:
        self.workflow = workflow
        self._connector_ref = connector

    @property
    def connector(self) -> NowcoderConnector:
        if self._connector_ref is None:
            self._connector_ref = NowcoderConnector()
        return self._connector_ref

    def close(self) -> None:
        if self._connector_ref is not None:
            self._connector_ref.close()

    def status(self) -> dict[str, Any]:
        """Read-only probe; never raises for a missing runtime or Chrome."""

        try:
            health = self.connector.runtime_status()
        except BrowserRuntimeError as exc:
            return {"ok": True, "runtime": {"running": False, "error": str(exc)}, "login": None}
        runtime = {
            "running": True,
            "connected": bool(health.get("connected")) if isinstance(health, dict) else False,
            "chrome_port": health.get("chromePort") if isinstance(health, dict) else None,
            "sessions": health.get("sessions") if isinstance(health, dict) else None,
        }
        login: dict[str, Any] | None = None
        error = ""
        if runtime["connected"]:
            try:
                login = self.connector.login_status()
            except NowcoderError as exc:
                error = str(exc)
        return {"ok": True, "runtime": runtime, "login": login, "error": error}

    def open_login(self) -> dict[str, Any]:
        return self.connector.open_login()

    def search(self, query: str, limit: int = 5, page: int = 1) -> dict[str, Any]:
        candidates = self.connector.search(query, limit=limit, page=page)
        return {
            "ok": True,
            "candidates": [{"title": item.title, "url": item.url} for item in candidates],
        }

    def suggest_experiences(self, task_id: str) -> dict[str, Any]:
        """Compose queries from the task, search Nowcoder, rank and dedupe candidates.

        Read-only: per-query failures are tolerated into `query_errors`; only global
        blockers (login/runtime/busy) or every query failing raises.
        """

        task = self.workflow.db.get_task(task_id)
        queries, used_ai = self.workflow.ai.compose_search_queries(task)
        query_errors: list[dict[str, str]] = []
        by_url: dict[str, dict[str, Any]] = {}
        with browser_execution():
            self.connector.require_login()
            for query in queries:
                try:
                    results = self.connector.search(query, limit=10)
                except NowcoderError as exc:
                    query_errors.append({"query": query, "error": str(exc)})
                    continue
                for item in results:
                    entry = by_url.setdefault(
                        item.url,
                        {"title": item.title, "url": item.url, "score": _title_score(item.title, task), "queries": []},
                    )
                    entry["queries"].append(query)
        if queries and len(query_errors) == len(queries):
            raise NowcoderError(f"所有查询都失败：{query_errors[0]['error']}")
        candidates = sorted(by_url.values(), key=lambda entry: (-entry["score"], entry["title"]))[
            :MAX_SUGGEST_CANDIDATES
        ]
        return {
            "queries": queries,
            "candidates": candidates,
            "query_errors": query_errors,
            "used_ai": used_ai,
        }

    def collect(
        self,
        task_id: str,
        *,
        urls: Sequence[str] | None = None,
        query: str | None = None,
        limit: int = 5,
        pages: Sequence[int] = (1,),
        cancel_check: Any = None,
    ) -> dict[str, Any]:
        if bool(urls) == bool(query):
            raise ValueError("Provide exactly one of urls or query")
        if urls and len(urls) > MAX_COLLECT_URLS:
            raise ValueError(f"urls exceeds {MAX_COLLECT_URLS}")
        task = self.workflow.db.get_task(task_id)
        if task["status"] not in IMPORTABLE_STATUSES:
            raise InvalidTransition(
                f"Cannot import sources while task is {task['status']}"
            )
        if urls:
            entries, rejected, failed = self._read_urls(urls, cancel_check)
        else:
            if cancel_check and cancel_check():
                raise NowcoderError("采集已取消")
            entries, rejected, failed = self._collect_query(query or "", limit, pages)
        saved = self.workflow.import_sources(task_id, entries) if entries else []
        return {
            "ok": True,
            "saved": saved,
            "requested": len(entries) + len(rejected) + len(failed),
            "duplicates": len(entries) - len(saved),
            "rejected": rejected,
            "failed": failed,
        }

    def _read_urls(
        self, urls: Sequence[str], cancel_check: Any = None
    ) -> tuple[list[dict[str, Any]], list[dict[str, str]], list[dict[str, str]]]:
        valid: list[str] = []
        rejected: list[dict[str, str]] = []
        for raw in urls:
            try:
                valid.append(validate_nowcoder_url(raw))
            except NowcoderError as exc:
                rejected.append({"url": str(raw), "error": str(exc)})
        entries: list[dict[str, Any]] = []
        failed: list[dict[str, str]] = []
        with browser_execution():
            for index, url in enumerate(valid):
                if cancel_check and cancel_check():
                    raise NowcoderError("采集已取消")
                if index:
                    time.sleep(random.uniform(*self.connector.request_delay))
                try:
                    entries.append(self.connector.read(url))
                except LoginRequired:
                    # Fail fast: a login wall blocks every remaining URL too.
                    raise
                except NowcoderError as exc:
                    failed.append({"url": url, "error": str(exc)})
        return entries, rejected, failed

    def _collect_query(
        self, query: str, limit: int, pages: Sequence[int]
    ) -> tuple[list[dict[str, Any]], list[dict[str, str]], list[dict[str, str]]]:
        entries = self.connector.collect(query, limit, pages=pages)
        return entries, [], []
