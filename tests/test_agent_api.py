import tempfile
import unittest
from pathlib import Path

from fake_browser import FakeBrowserRuntimeClient
from src.interview_coach.agent_api import AgentToolAPI
from src.interview_coach.config import AIConfig
from src.interview_coach.connectors.nowcoder import NowcoderConnector
from src.interview_coach.workflow import InterviewWorkflow


class AgentAPITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.workflow = InterviewWorkflow(
            root=Path(self.temp.name), ai_config=AIConfig(mode="offline")
        )
        self.api = AgentToolAPI(self.workflow)

    def tearDown(self):
        self.workflow.close()
        self.temp.cleanup()

    def test_task_apply_requires_confirmation(self):
        params = {"target_role": "后端工程师", "jd": "Java, MySQL", "confirm": False}
        result = self.api.task_apply(params)
        self.assertFalse(result["ok"])

    def test_zero_argument_tools_can_be_dispatched(self):
        self.assertIn("tools", self.api.handle("tools", {}))
        self.assertIn("tasks", self.api.handle("state", {}))

    def test_blueprint_approve_requires_confirmation(self):
        task = self.api.task_apply(
            {"target_role": "后端工程师", "jd": "Java, MySQL", "question_count": 3, "confirm": True}
        )["task"]
        self.api.sources_import({"task_id": task["id"], "sources": [{"text": "Q1. 测试问题？"}]})
        self.api.blueprint_prepare({"task_id": task["id"]})
        result = self.api.blueprint_approve({"task_id": task["id"], "confirm": False})
        self.assertFalse(result["ok"])


class NowcoderToolTests(unittest.TestCase):
    url = "https://www.nowcoder.com/discuss/42"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.workflow = InterviewWorkflow(
            root=Path(self.temp.name), ai_config=AIConfig(mode="offline")
        )
        self.fake = FakeBrowserRuntimeClient(
            search_items=[{"title": "Java 面经", "url": self.url}],
            articles={self.url: {"title": "Java 面经", "rawText": "Q1. 如何处理缓存穿透？" * 10}},
        )
        self.connector = NowcoderConnector(self.fake, request_delay=(0, 0))
        self.api = AgentToolAPI(self.workflow, nowcoder=self.connector)

    def tearDown(self):
        self.connector.close()
        self.workflow.close()
        self.temp.cleanup()

    def create_task(self):
        return self.api.task_apply(
            {"target_role": "后端工程师", "jd": "Java, MySQL", "question_count": 3, "confirm": True}
        )["task"]

    def test_collect_requires_confirmation_before_any_browsing(self):
        task = self.create_task()
        result = self.api.nowcoder_collect({"task_id": task["id"], "urls": [self.url], "confirm": False})
        self.assertFalse(result["ok"])
        self.assertEqual(result["error_type"], "confirmation_required")
        self.assertEqual(self.fake.calls, [])
        self.assertEqual(self.workflow.db.get_sources(task["id"]), [])

    def test_collect_with_confirmation_imports_with_rights_note(self):
        task = self.create_task()
        result = self.api.nowcoder_collect(
            {"task_id": task["id"], "urls": [self.url], "confirm": True}
        )
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["saved"]), 1)
        sources = self.workflow.db.get_sources(task["id"])
        self.assertEqual(len(sources), 1)
        self.assertIn("Nowcoder", sources[0]["rights_note"])
        # Re-collecting the same URL reports duplicates instead of failing silently.
        again = self.api.nowcoder_collect(
            {"task_id": task["id"], "urls": [self.url], "confirm": True}
        )
        self.assertEqual(again["duplicates"], 1)
        self.assertEqual(again["saved"], [])

    def test_collect_rejects_both_urls_and_query(self):
        task = self.create_task()
        result = self.api.nowcoder_collect(
            {"task_id": task["id"], "urls": [self.url], "query": "java", "confirm": True}
        )
        self.assertFalse(result["ok"])
        self.assertEqual(result["error_type"], "invalid_params")

    def test_collect_unknown_task(self):
        result = self.api.nowcoder_collect(
            {"task_id": "task_missing", "urls": [self.url], "confirm": True}
        )
        self.assertFalse(result["ok"])
        self.assertEqual(result["error_type"], "task_not_found")

    def test_collect_without_login_returns_login_required(self):
        self.fake.logged_in = False
        task = self.create_task()
        result = self.api.nowcoder_collect(
            {"task_id": task["id"], "urls": [self.url], "confirm": True}
        )
        self.assertFalse(result["ok"])
        self.assertEqual(result["error_type"], "login_required")
        self.assertIn("login", result["login_url"])

    def test_status_and_search_need_no_confirmation(self):
        status = self.api.nowcoder_status({})
        self.assertTrue(status["ok"])
        self.assertTrue(status["runtime"]["running"])
        self.assertTrue(status["login"]["logged_in"])
        search = self.api.nowcoder_search({"query": "java"})
        self.assertTrue(search["ok"])
        self.assertEqual(search["candidates"][0]["url"], self.url)

    def test_sources_suggest_dispatch(self):
        from unittest import mock as unittest_mock

        result_value = {
            "queries": ["后端 面经"],
            "candidates": [{"title": "后端面经", "url": "u", "score": 3, "queries": ["后端 面经"]}],
            "query_errors": [],
            "used_ai": False,
        }
        with unittest_mock.patch.object(self.api._nowcoder_service, "suggest_experiences", return_value=result_value):
            result = self.api.sources_suggest({"task_id": "task_x"})
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["candidates"]), 1)
        self.assertIn("nowcoder_collect", result["next_action"])
        self.assertEqual(self.api.sources_suggest({})["error_type"], "invalid_params")

    def test_job_parse_dispatch_and_errors(self):
        from unittest import mock

        from src.interview_coach.connectors.jobs import JobParseError, JobPosting

        posting = JobPosting(
            platform="boss", url="u", title="T", company="C", city="", salary="",
            experience="", education="", jd="JD",
        )
        with mock.patch("src.interview_coach.agent_api.parse_job_url", return_value=posting):
            result = self.api.job_parse({"url": "https://www.zhipin.com/job_detail/1.html"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["posting"]["title"], "T")
        self.assertIn("task_apply", result["next_action"])
        with mock.patch(
            "src.interview_coach.agent_api.parse_job_url",
            side_effect=JobParseError("captcha", "验证码"),
        ):
            result = self.api.job_parse({"url": "https://x/y"})
        self.assertEqual(result["error_type"], "captcha")
        self.assertEqual(self.api.job_parse({})["error_type"], "invalid_params")


if __name__ == "__main__":
    unittest.main()

