"""Single-active long-operation runner: daemon thread, snapshots, cooperative cancel."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from .router import ApiError


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class OperationRunner:
    """Runs one long operation at a time; the frontend polls snapshots."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._current: dict[str, Any] | None = None
        self._last: dict[str, Any] | None = None
        self._cancel = threading.Event()

    def start(
        self,
        kind: str,
        fn: Callable[[threading.Event], dict[str, Any]],
        *,
        summary: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            if self._current is not None:
                raise ApiError(
                    409,
                    f"Operation '{self._current['kind']}' is already running",
                    "op_conflict",
                    current=self._current,
                )
            self._cancel = threading.Event()
            snapshot = {
                "id": f"op_{uuid.uuid4().hex[:8]}",
                "kind": kind,
                "status": "running",
                "summary": summary or {},
                "started_at": _utc_now(),
                "finished_at": None,
                "result": None,
                "error": None,
                "error_type": None,
            }
            self._current = snapshot
            initial = dict(snapshot)
            thread = threading.Thread(
                target=self._run, args=(snapshot, fn, self._cancel), daemon=True
            )
            thread.start()
            return initial

    def cancel(self) -> dict[str, Any]:
        with self._lock:
            if self._current is None:
                raise ApiError(409, "No operation is running", "op_conflict")
            self._cancel.set()
            return {"ok": True, "cancelled": self._current["id"]}

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "current": dict(self._current) if self._current else None,
                "last": dict(self._last) if self._last else None,
            }

    def _run(
        self, snapshot: dict[str, Any], fn: Callable[[threading.Event], dict[str, Any]], cancel: threading.Event
    ) -> None:
        try:
            snapshot["result"] = fn(cancel)
            snapshot["status"] = "succeeded"
        except Exception as exc:  # noqa: BLE001 - snapshot boundary
            from ..collection import browser_error_payload

            payload = browser_error_payload(exc)
            snapshot["status"] = "cancelled" if cancel.is_set() else "failed"
            snapshot["error"] = payload.get("error", str(exc))
            snapshot["error_type"] = payload.get("error_type", "op_error")
        finally:
            snapshot["finished_at"] = _utc_now()
            with self._lock:
                if self._current is snapshot:
                    self._last = snapshot
                    self._current = None
