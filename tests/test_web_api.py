import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from fake_browser import FakeBrowserRuntimeClient
from src.interview_coach.collection import NowcoderCollectionService
from src.interview_coach.config import AIConfig
from src.interview_coach.connectors.jobs import JobParseError, JobPosting
from src.interview_coach.connectors.nowcoder import NowcoderConnector
from src.interview_coach.web.api import build_app, mask_secret
from src.interview_coach.web.operations import OperationRunner
from src.interview_coach.workflow import InterviewWorkflow
from wsgi_client import call


class WebApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.workflow = InterviewWorkflow(root=Path(self.temp.name), ai_config=AIConfig(mode="offline"))
        self.url = "https://www.nowcoder.com/discuss/42"
        self.fake = FakeBrowserRuntimeClient(
            search_items=[{"title": "Java 面经", "url": self.url}],
            articles={self.url: {"title": "Java 面经", "rawText": "Q1. 如何处理缓存穿透？" * 10}},
        )
        self.connector = NowcoderConnector(self.fake, request_delay=(0, 0))
        self.collection = NowcoderCollectionService(self.workflow, self.connector)
        self.runner = OperationRunner()
        self.app = build_app(self.workflow, self.collection, self.runner)

    def tearDown(self):
        self.connector.close()
        self.workflow.close()
        self.temp.cleanup()

    def create_task(self):
        status, data = call(
            self.app,
            "POST",
            "/api/tasks",
            {"target_role": "后端工程师", "jd": "Java, MySQL", "question_count": 3, "confirm": True},
        )
        self.assertEqual(status, 200)
        return data["task"]

    def wait_op(self, timeout=10.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            _status, data = call(self.app, "GET", "/api/ops")
            if data["current"] is None:
                return data["last"]
            time.sleep(0.02)
        raise AssertionError("operation did not finish")

    # -- reads ---------------------------------------------------------------

    def test_health_and_state(self):
        status, data = call(self.app, "GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["ai_mode"], "offline")
        status, data = call(self.app, "GET", "/api/state")
        self.assertEqual(status, 200)
        self.assertIn("tasks", data)
        self.assertIn("ops", data)

    def test_question_peek_is_read_only(self):
        task = self.create_task()
        call(self.app, "POST", "/api/ops/import", {"task_id": task["id"], "sources": [{"text": "Q1. 测试问题？"}]})
        self.wait_op()
        call(self.app, "POST", "/api/ops/prepare", {"task_id": task["id"]})
        self.wait_op()
        status, data = call(self.app, "GET", f"/api/tasks/{task['id']}/question")
        self.assertEqual(status, 200)
        self.assertEqual(data["question"]["status"], "pending")
        _status, bp = call(self.app, "GET", f"/api/tasks/{task['id']}/blueprint")
        self.assertEqual(bp["questions"][0]["status"], "pending")

    def test_report_not_ready_is_404(self):
        task = self.create_task()
        status, data = call(self.app, "GET", f"/api/tasks/{task['id']}/report")
        self.assertEqual(status, 404)
        self.assertEqual(data["error_type"], "report_not_ready")

    def test_config_masks_api_key(self):
        self.assertEqual(mask_secret("sk-secret-12345678"), "sk-s***5678")
        workflow = InterviewWorkflow(
            root=Path(self.temp.name) / "second",
            ai_config=AIConfig(
                mode="openai-compatible",
                base_url="http://provider.test/v1",
                api_key="sk-secret-12345678",
                model="demo",
            ),
        )
        try:
            app = build_app(workflow, NowcoderCollectionService(workflow), OperationRunner())
            status, data = call(app, "GET", "/api/config/ai")
            self.assertEqual(status, 200)
            serialized = json.dumps(data, ensure_ascii=False)
            self.assertNotIn("sk-secret", serialized)
            self.assertEqual(data["config"]["api_key_masked"], "sk-s***5678")
        finally:
            workflow.close()

    # -- confirm gates ----------------------------------------------------------

    def test_create_requires_confirm(self):
        status, data = call(self.app, "POST", "/api/tasks", {"target_role": "后端", "jd": "Java"})
        self.assertEqual(status, 409)
        self.assertEqual(data["error_type"], "confirmation_required")
        _status, state = call(self.app, "GET", "/api/state")
        self.assertEqual(state["tasks"], [])

    def test_approve_requires_confirm(self):
        task = self.create_task()
        call(self.app, "POST", "/api/ops/import", {"task_id": task["id"], "sources": [{"text": "Q1. 测试问题？"}]})
        self.wait_op()
        call(self.app, "POST", "/api/ops/prepare", {"task_id": task["id"]})
        self.wait_op()
        status, data = call(self.app, "POST", f"/api/tasks/{task['id']}/blueprint/approve", {})
        self.assertEqual(status, 409)
        self.assertEqual(data["error_type"], "confirmation_required")

    def test_delete_requires_typed_ack(self):
        task = self.create_task()
        status, data = call(self.app, "POST", f"/api/tasks/{task['id']}/delete", {})
        self.assertEqual(status, 409)
        self.assertEqual(data["error_type"], "confirmation_required")
        status, data = call(self.app, "POST", f"/api/tasks/{task['id']}/delete", {"ack": "DELETE"})
        self.assertEqual(status, 200)
        self.assertEqual(data["deleted"]["interview_tasks"], 1)
        status, _data = call(self.app, "GET", f"/api/tasks/{task['id']}")
        self.assertEqual(status, 404)

    # -- long operations ---------------------------------------------------------

    def test_answer_op_preserves_user_text_verbatim(self):
        task = self.create_task()
        call(self.app, "POST", "/api/ops/import", {"task_id": task["id"], "sources": [{"text": "Q1. 测试问题？"}]})
        self.wait_op()
        call(self.app, "POST", "/api/ops/prepare", {"task_id": task["id"]})
        self.wait_op()
        call(self.app, "POST", f"/api/tasks/{task['id']}/blueprint/approve", {"confirm": True})
        answer = "这是用户亲自输入的 100% 原样回答 <script>"
        status, _data = call(self.app, "POST", "/api/ops/answer", {"task_id": task["id"], "text": answer})
        self.assertEqual(status, 200)
        op = self.wait_op()
        self.assertEqual(op["status"], "succeeded")
        stored = self.workflow.db.get_answer(op["result"]["question_id"])
        self.assertEqual(stored["raw_text"], answer)

    def test_empty_answer_is_400(self):
        task = self.create_task()
        status, data = call(self.app, "POST", "/api/ops/answer", {"task_id": task["id"], "text": "  "})
        self.assertEqual(status, 400)
        self.assertEqual(data["error_type"], "invalid_params")

    def test_finish_report_and_markdown_download(self):
        task = self.create_task()
        call(self.app, "POST", "/api/ops/import", {"task_id": task["id"], "sources": [{"text": "Q1. 测试问题？"}]})
        self.wait_op()
        call(self.app, "POST", "/api/ops/prepare", {"task_id": task["id"]})
        self.wait_op()
        call(self.app, "POST", f"/api/tasks/{task['id']}/blueprint/approve", {"confirm": True})
        call(self.app, "POST", "/api/ops/answer", {"task_id": task["id"], "text": "回答"})
        self.wait_op()
        call(self.app, "POST", f"/api/tasks/{task['id']}/skip", {})
        call(self.app, "POST", f"/api/tasks/{task['id']}/skip", {})
        status, _data = call(self.app, "POST", "/api/ops/finish", {"task_id": task["id"], "complete": True})
        self.assertEqual(status, 200)
        op = self.wait_op()
        self.assertEqual(op["status"], "succeeded")
        status, data = call(self.app, "GET", f"/api/tasks/{task['id']}/report")
        self.assertEqual(status, 200)
        self.assertFalse(data["report"]["used_ai"])
        status, body = call(self.app, "GET", f"/api/tasks/{task['id']}/report.md")
        self.assertEqual(status, 200)
        self.assertIn("模拟面试报告", body.decode("utf-8"))

    def test_nowcoder_collect_confirm_gate_and_flow(self):
        task = self.create_task()
        status, data = call(
            self.app, "POST", "/api/ops/nowcoder-collect", {"task_id": task["id"], "urls": [self.url]}
        )
        self.assertEqual(status, 409)
        self.assertEqual(data["error_type"], "confirmation_required")
        status, _data = call(
            self.app,
            "POST",
            "/api/ops/nowcoder-collect",
            {"task_id": task["id"], "urls": [self.url], "confirm": True},
        )
        self.assertEqual(status, 200)
        op = self.wait_op()
        self.assertEqual(op["status"], "succeeded")
        self.assertEqual(len(op["result"]["saved"]), 1)
        sources = self.workflow.db.get_sources(task["id"])
        self.assertIn("Nowcoder", sources[0]["rights_note"])

    def test_nowcoder_status_probe(self):
        status, data = call(self.app, "GET", "/api/nowcoder/status")
        self.assertEqual(status, 200)
        self.assertTrue(data["runtime"]["running"])

    # -- job URL parsing --------------------------------------------------------

    def test_job_parse_endpoint_returns_posting(self):
        posting = JobPosting(
            platform="boss", url="https://www.zhipin.com/job_detail/1.html",
            title="后端工程师", company="示例科技", city="北京", salary="15-25K",
            experience="3年", education="本科", jd="职责",
        )
        with mock.patch("src.interview_coach.web.api.parse_job_url", return_value=posting):
            status, data = call(self.app, "POST", "/api/jobs/parse", {"url": "https://www.zhipin.com/job_detail/1.html"})
        self.assertEqual(status, 200)
        self.assertEqual(data["posting"]["title"], "后端工程师")

    def test_job_parse_structured_errors(self):
        status, data = call(self.app, "POST", "/api/jobs/parse", {})
        self.assertEqual(status, 400)
        self.assertEqual(data["error_type"], "invalid_params")
        with mock.patch(
            "src.interview_coach.web.api.parse_job_url",
            side_effect=JobParseError("login_required", "需要登录", hint="请手动登录"),
        ):
            status, data = call(self.app, "POST", "/api/jobs/parse", {"url": "https://x/y"})
        self.assertEqual(status, 502)
        self.assertEqual(data["error_type"], "login_required")
        self.assertEqual(data["hint"], "请手动登录")

    # -- smart sourcing (suggest + smart-prepare) --------------------------------

    def test_suggest_op_ranks_and_dedups(self):
        task = self.create_task()
        self.fake.search_items = [
            {"title": "Java 面经", "url": "https://www.nowcoder.com/discuss/2"},
            {"title": "后端工程师 面经分享", "url": "https://www.nowcoder.com/discuss/1"},
            {"title": "后端工程师 面经分享", "url": "https://www.nowcoder.com/discuss/1/"},
        ]
        status, _data = call(self.app, "POST", "/api/ops/suggest", {"task_id": task["id"]})
        self.assertEqual(status, 200)
        op = self.wait_op()
        self.assertEqual(op["status"], "succeeded")
        result = op["result"]
        self.assertEqual(len(result["candidates"]), 2)
        self.assertIn("后端", result["candidates"][0]["title"])  # ranked first
        self.assertTrue(result["queries"])

    def test_suggest_zero_candidates_is_success(self):
        task = self.create_task()
        self.fake.search_items = []
        call(self.app, "POST", "/api/ops/suggest", {"task_id": task["id"]})
        op = self.wait_op()
        self.assertEqual(op["status"], "succeeded")
        self.assertEqual(op["result"]["candidates"], [])

    def test_smart_prepare_requires_confirm_before_any_browsing(self):
        task = self.create_task()
        status, data = call(self.app, "POST", "/api/ops/smart-prepare", {"task_id": task["id"], "urls": [self.url]})
        self.assertEqual(status, 409)
        self.assertEqual(data["error_type"], "confirmation_required")
        self.assertEqual(self.fake.calls, [])

    def test_smart_prepare_runs_both_stages(self):
        task = self.create_task()
        status, _data = call(
            self.app,
            "POST",
            "/api/ops/smart-prepare",
            {"task_id": task["id"], "urls": [self.url], "confirm": True},
        )
        self.assertEqual(status, 200)
        op = self.wait_op()
        self.assertEqual(op["status"], "succeeded")
        self.assertEqual(len(op["result"]["collect"]["saved"]), 1)
        self.assertGreaterEqual(op["result"]["prepare"]["question_count"], 1)
        _status, bp = call(self.app, "GET", f"/api/tasks/{task['id']}/blueprint")
        self.assertEqual(bp["task_status"], "blueprint_ready")

    def test_smart_prepare_prepare_failure_keeps_sources_with_hint(self):
        task = self.create_task()
        with mock.patch.object(self.workflow, "prepare_blueprint", side_effect=ValueError("boom")):
            call(
                self.app,
                "POST",
                "/api/ops/smart-prepare",
                {"task_id": task["id"], "urls": [self.url], "confirm": True},
            )
            op = self.wait_op()
        self.assertEqual(op["status"], "failed")
        self.assertIn("题单生成失败", op["error"])
        self.assertIn("可单独重试", op["error"])
        self.assertEqual(self.workflow.db.get_task(task["id"])["status"], "sources_ready")

    def test_smart_prepare_url_caps(self):
        task = self.create_task()
        status, data = call(self.app, "POST", "/api/ops/smart-prepare", {"task_id": task["id"], "confirm": True})
        self.assertEqual(status, 400)
        self.assertEqual(data["error_type"], "invalid_params")
        status, data = call(
            self.app,
            "POST",
            "/api/ops/smart-prepare",
            {"task_id": task["id"], "urls": ["https://www.nowcoder.com/discuss/x"] * 11, "confirm": True},
        )
        self.assertEqual(status, 400)
        self.assertEqual(data["error_type"], "invalid_params")

    # -- polish: counts, blueprint regeneration, AI config UI ------------------------

    def test_state_includes_task_counts(self):
        task = self.create_task()
        call(self.app, "POST", "/api/ops/import", {"task_id": task["id"], "sources": [{"text": "Q1. 测试问题？"}]})
        self.wait_op()
        _status, state = call(self.app, "GET", "/api/state")
        entry = next(item for item in state["tasks"] if item["id"] == task["id"])
        self.assertEqual(entry["counts"]["sources"], 1)
        self.assertEqual(entry["counts"]["questions"], 0)

    def test_blueprint_can_be_regenerated(self):
        task = self.create_task()
        call(self.app, "POST", "/api/ops/import", {"task_id": task["id"], "sources": [{"text": "Q1. 测试问题？"}]})
        self.wait_op()
        call(self.app, "POST", "/api/ops/prepare", {"task_id": task["id"]})
        self.wait_op()
        call(self.app, "POST", "/api/ops/prepare", {"task_id": task["id"]})  # regenerate from blueprint_ready
        op = self.wait_op()
        self.assertEqual(op["status"], "succeeded")

    def test_ai_config_write_and_masked_key_preservation(self):
        workflow = InterviewWorkflow(
            root=Path(self.temp.name) / "cfg",
            ai_config=AIConfig(
                mode="openai-compatible",
                base_url="http://provider.test/v1",
                api_key="sk-secret-12345678",
                model="demo",
            ),
        )
        try:
            app = build_app(workflow, NowcoderCollectionService(workflow), OperationRunner())
            # Posting back the mask keeps the existing key.
            status, data = call(
                app, "POST", "/api/config/ai",
                {"mode": "openai-compatible", "base_url": "http://provider.test/v1", "model": "demo2", "api_key": "sk-s***5678"},
            )
            self.assertEqual(status, 200)
            self.assertNotIn("sk-secret", json.dumps(data))
            self.assertEqual(workflow.ai.config.api_key, "sk-secret-12345678")
            self.assertEqual(workflow.ai.config.model, "demo2")
            env_text = (Path(self.temp.name) / "cfg" / ".env").read_text(encoding="utf-8")
            self.assertIn("INTERVIEW_AI_API_KEY=sk-secret-12345678", env_text)
            self.assertIn("INTERVIEW_AI_MODEL=demo2", env_text)
            # A brand-new key replaces it.
            status, _data = call(
                app, "POST", "/api/config/ai",
                {"mode": "openai-compatible", "base_url": "http://provider.test/v1", "model": "demo2", "api_key": "sk-new-key-87654321"},
            )
            self.assertEqual(status, 200)
            self.assertEqual(workflow.ai.config.api_key, "sk-new-key-87654321")
            # Missing fields for openai mode are rejected.
            status, data = call(app, "POST", "/api/config/ai", {"mode": "openai-compatible", "base_url": "", "model": "", "api_key": ""})
            self.assertEqual(status, 400)
            self.assertEqual(data["error_type"], "invalid_params")
        finally:
            workflow.close()

    def test_ai_config_test_offline_message(self):
        status, data = call(self.app, "POST", "/api/config/ai/test", {})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertIn("offline", data["message"])


if __name__ == "__main__":
    unittest.main()
