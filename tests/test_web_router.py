import unittest

from src.interview_coach.state import InvalidTransition
from src.interview_coach.web.router import ApiError, Response, Router
from wsgi_client import call


def make_app():
    app = Router()

    @app.route("GET", "/api/ping")
    def ping(_req):
        return {"ok": True, "pong": True}

    @app.route("GET", "/api/tasks/{task_id}")
    def detail(_req, task_id):
        return {"ok": True, "task_id": task_id}

    @app.route("POST", "/api/echo")
    def echo(req):
        return {"ok": True, "body": req.body}

    @app.route("POST", "/api/boom")
    def boom(req):
        kind = req.param("kind")
        if kind == "key":
            raise KeyError("Task not found: x")
        if kind == "value":
            raise ValueError("bad value")
        if kind == "transition":
            raise InvalidTransition("Invalid task transition: draft -> interviewing")
        raise ApiError(409, "confirm required", "confirmation_required")

    @app.route("GET", "/api/file")
    def file_handler(_req):
        return Response(b"# hello", "text/markdown; charset=utf-8")

    return app


class RouterTests(unittest.TestCase):
    def setUp(self):
        self.app = make_app()

    def test_dispatch_with_path_params(self):
        status, data = call(self.app, "GET", "/api/tasks/task_123")
        self.assertEqual(status, 200)
        self.assertEqual(data["task_id"], "task_123")
        self.assertTrue(data["ok"])

    def test_unknown_route_is_404_json_never_spa(self):
        status, data = call(self.app, "GET", "/api/unknown")
        self.assertEqual(status, 404)
        self.assertEqual(data["error_type"], "not_found")

    def test_json_body_parsing(self):
        status, data = call(self.app, "POST", "/api/echo", {"a": 1})
        self.assertEqual(status, 200)
        self.assertEqual(data["body"], {"a": 1})

    def test_invalid_json_body_is_400(self):
        import io

        environ = {
            "REQUEST_METHOD": "POST",
            "PATH_INFO": "/api/echo",
            "CONTENT_LENGTH": "9",
            "wsgi.input": io.BytesIO(b"not json"),
            "REMOTE_ADDR": "127.0.0.1",
        }
        captured = {}

        def start_response(status, headers):
            captured["status"] = int(status.split()[0])

        body = b"".join(self.app(environ, start_response))
        self.assertEqual(captured["status"], 400)
        self.assertIn(b"invalid_params", body)

    def test_error_mapping(self):
        cases = {
            "key": (404, "task_not_found"),
            "value": (400, "invalid_params"),
            "transition": (409, "invalid_transition"),
        }
        for kind, (status_code, error_type) in cases.items():
            status, data = call(self.app, "POST", "/api/boom", {"kind": kind})
            self.assertEqual(status, status_code, kind)
            self.assertEqual(data["error_type"], error_type, kind)
        status, data = call(self.app, "POST", "/api/boom", {})
        self.assertEqual(status, 409)
        self.assertEqual(data["error_type"], "confirmation_required")

    def test_origin_guard_blocks_cross_origin_writes(self):
        status, data = call(
            self.app, "POST", "/api/echo", {"a": 1}, headers={"Origin": "http://evil.example"}
        )
        self.assertEqual(status, 403)
        self.assertEqual(data["error_type"], "origin_forbidden")

    def test_origin_guard_allows_same_origin_and_bare_tools(self):
        status, _ = call(
            self.app, "POST", "/api/echo", {"a": 1}, headers={"Origin": "http://127.0.0.1:8800", "Host": "127.0.0.1:8800"}
        )
        self.assertEqual(status, 200)
        status, _ = call(self.app, "POST", "/api/echo", {"a": 1})
        self.assertEqual(status, 200)

    def test_origin_guard_blocks_non_loopback(self):
        status, data = call(self.app, "POST", "/api/echo", {"a": 1}, remote="192.168.1.9")
        self.assertEqual(status, 403)
        self.assertEqual(data["error_type"], "local_only")

    def test_non_json_response_passthrough(self):
        status, body = call(self.app, "GET", "/api/file")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"# hello")

    def test_static_fallback_serves_non_api_paths(self):
        def fallback(environ, start_response):
            start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
            return [b"<html>app</html>"]

        self.app.fallback = fallback
        status, body = call(self.app, "GET", "/some/spa/route")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"<html>app</html>")


if __name__ == "__main__":
    unittest.main()
