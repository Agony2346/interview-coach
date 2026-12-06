"""Micro WSGI router: JSON envelope, error mapping, Origin guard."""

from __future__ import annotations

import json
import re
from typing import Any, Callable, Iterable
from urllib.parse import parse_qs, unquote

from ..state import InvalidTransition


MAX_BODY_BYTES = 5 * 1024 * 1024


class ApiError(Exception):
    """Explicit HTTP error with a machine-readable type."""

    def __init__(self, status: int, error: str, error_type: str = "", **extra: Any):
        super().__init__(error)
        self.status = status
        self.error = error
        self.error_type = error_type
        self.extra = extra


class Response:
    """Non-JSON response (e.g. Markdown download)."""

    def __init__(self, body: bytes, content_type: str, status: int = 200):
        self.body = body
        self.content_type = content_type
        self.status = status


class Request:
    def __init__(self, method: str, path: str, query: dict[str, str], body: dict[str, Any]):
        self.method = method
        self.path = path
        self.query = query
        self.body = body

    def param(self, name: str, default: Any = None) -> Any:
        return self.body.get(name, default)


def _json_bytes(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")


class Router:
    """Routes /api/* requests to handlers; other paths go to the static fallback."""

    def __init__(self) -> None:
        self._routes: list[tuple[str, re.Pattern, Callable]] = []
        self.fallback: Callable | None = None

    def route(self, method: str, pattern: str) -> Callable:
        regex = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", pattern) + "$")

        def decorator(fn: Callable) -> Callable:
            self._routes.append((method.upper(), regex, fn))
            return fn

        return decorator

    # -- WSGI entry -------------------------------------------------------

    def __call__(self, environ: dict, start_response: Callable) -> Iterable[bytes]:
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = unquote(environ.get("PATH_INFO", "/"))
        if not path.startswith("/api/"):
            if self.fallback is not None:
                return self.fallback(environ, start_response)
            return self._emit(start_response, 404, {"ok": False, "error": "Not found", "error_type": "not_found"})
        try:
            if method in ("POST", "PUT", "PATCH", "DELETE"):
                self._check_origin(environ)
            body = self._read_json(environ) if method in ("POST", "PUT", "PATCH") else {}
            query = {key: values[0] for key, values in parse_qs(environ.get("QUERY_STRING", "")).items()}
            request = Request(method, path, query, body)
            for route_method, regex, handler in self._routes:
                if route_method != method:
                    continue
                match = regex.match(path)
                if match:
                    result = handler(request, **match.groupdict())
                    if isinstance(result, Response):
                        start_response(
                            f"{result.status} OK",
                            [("Content-Type", result.content_type), ("Content-Length", str(len(result.body)))],
                        )
                        return [result.body]
                    payload = result if isinstance(result, dict) else {"ok": True, "data": result}
                    payload.setdefault("ok", True)
                    return self._emit(start_response, 200, payload)
            return self._emit(
                start_response, 404, {"ok": False, "error": "Not found", "error_type": "not_found"}
            )
        except ApiError as exc:
            payload = {"ok": False, "error": exc.error, "error_type": exc.error_type or "error", **exc.extra}
            return self._emit(start_response, exc.status, payload)
        except KeyError as exc:
            return self._emit(
                start_response,
                404,
                {"ok": False, "error": str(exc).strip("'") or "Not found", "error_type": "task_not_found"},
            )
        except InvalidTransition as exc:
            return self._emit(
                start_response,
                409,
                {"ok": False, "error": str(exc), "error_type": "invalid_transition"},
            )
        except ValueError as exc:
            return self._emit(
                start_response,
                400,
                {"ok": False, "error": str(exc), "error_type": "invalid_params"},
            )
        except Exception as exc:  # noqa: BLE001 - last-resort boundary
            return self._emit(
                start_response,
                500,
                {"ok": False, "error": str(exc), "error_type": "internal_error"},
            )

    # -- helpers ----------------------------------------------------------

    @staticmethod
    def _emit(start_response: Callable, status: int, payload: dict[str, Any]) -> list[bytes]:
        body = _json_bytes(payload)
        start_response(
            f"{status} {'OK' if status < 400 else 'ERROR'}",
            [("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(body)))],
        )
        return [body]

    @staticmethod
    def _check_origin(environ: dict) -> None:
        """CSRF guard: browser writes must be same-origin; direct local tools are fine."""

        remote = environ.get("REMOTE_ADDR", "")
        if remote not in ("127.0.0.1", "::1"):
            raise ApiError(403, "Local requests only", "local_only")
        origin = environ.get("HTTP_ORIGIN", "")
        if not origin:
            return
        host = environ.get("HTTP_HOST", "")
        if origin not in (f"http://{host}", f"https://{host}"):
            raise ApiError(403, "Cross-origin requests are not allowed", "origin_forbidden")

    @staticmethod
    def _read_json(environ: dict) -> dict[str, Any]:
        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            return {}
        if length > MAX_BODY_BYTES:
            raise ApiError(413, "Request body too large", "payload_too_large")
        raw = environ["wsgi.input"].read(length)
        if not raw:
            return {}
        try:
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiError(400, f"Invalid JSON body: {exc}", "invalid_params") from exc
        if not isinstance(value, dict):
            raise ApiError(400, "JSON body must be an object", "invalid_params")
        return value
