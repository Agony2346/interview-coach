"""WSGI server assembly: routing, static frontend hosting, launch."""

from __future__ import annotations

import threading
import webbrowser
from pathlib import Path
from socketserver import ThreadingMixIn
from typing import Any
from urllib.parse import unquote
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from ..collection import NowcoderCollectionService
from ..workflow import InterviewWorkflow
from .api import build_app
from .operations import OperationRunner

FRONTEND_DIR = Path(__file__).parent / "frontend" / "dist"

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".ico": "image/x-icon",
    ".json": "application/json; charset=utf-8",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
}


class ThreadingWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


def make_static_handler(frontend_dir: Path):
    root = frontend_dir.resolve()

    def fallback(environ: dict, start_response: Any) -> list[bytes]:
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = unquote(environ.get("PATH_INFO", "/"))
        if method not in ("GET", "HEAD"):
            body = b'{"ok": false, "error": "Not found", "error_type": "not_found"}'
            start_response("404 ERROR", [("Content-Type", "application/json; charset=utf-8")])
            return [body]
        requested = (root / path.lstrip("/")).resolve()
        if not str(requested).startswith(str(root)):
            body = b'{"ok": false, "error": "Forbidden", "error_type": "forbidden"}'
            start_response("403 ERROR", [("Content-Type", "application/json; charset=utf-8")])
            return [body]
        if requested.is_file():
            data = requested.read_bytes()
            content_type = MIME_TYPES.get(requested.suffix.lower(), "application/octet-stream")
            start_response("200 OK", [("Content-Type", content_type), ("Content-Length", str(len(data)))])
            return [data]
        # SPA fallback: any unknown non-API path renders the app shell.
        index = root / "index.html"
        data = index.read_bytes()
        start_response(
            "200 OK",
            [("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(data)))],
        )
        return [data]

    return fallback


def run_server(
    *,
    workflow: InterviewWorkflow | None = None,
    host: str = "127.0.0.1",
    port: int = 8800,
    open_browser: bool = True,
    frontend_dir: Path | None = None,
) -> None:
    frontend = Path(frontend_dir) if frontend_dir else FRONTEND_DIR
    index = frontend / "index.html"
    if not index.is_file():
        raise RuntimeError(
            f"Frontend build not found at {index}. "
            "Run: cd src/interview_coach/web/frontend && npm ci && npm run build"
        )
    owns_workflow = workflow is None
    if workflow is None:
        workflow = InterviewWorkflow()
    collection = NowcoderCollectionService(workflow)
    runner = OperationRunner()
    app = build_app(workflow, collection, runner)
    app.fallback = make_static_handler(frontend)
    try:
        server = make_server(host, port, app, server_class=ThreadingWSGIServer, handler_class=WSGIRequestHandler)
    except OSError as exc:
        if owns_workflow:
            workflow.close()
        raise RuntimeError(f"Cannot bind {host}:{port} — {exc}. Is another instance running?") from exc

    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(f"http://{host}:{port}")).start()
    print(f"[InterviewCoach] Web workbench: http://{host}:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[InterviewCoach] Shutting down.")
    finally:
        server.server_close()
        collection.close()
        if owns_workflow:
            workflow.close()
