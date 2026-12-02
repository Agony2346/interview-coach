import json
import unittest
import urllib.error
from unittest import mock

from src.interview_coach.ai import AIError, InterviewAI, OpenAICompatibleClient
from src.interview_coach.config import AIConfig


def make_config(**overrides):
    base = {
        "mode": "openai-compatible",
        "base_url": "http://provider.test/v1",
        "api_key": "key",
        "model": "model",
        "retries": 2,
        "retry_delay_seconds": 0.0,
    }
    base.update(overrides)
    return AIConfig(**base)


class FakeResponse:
    def __init__(self, body: bytes):
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def ok_body(content: str) -> bytes:
    return json.dumps({"choices": [{"message": {"content": content}}]}).encode("utf-8")


class RetryTests(unittest.TestCase):
    def test_retries_transient_failures_then_succeeds(self):
        client = OpenAICompatibleClient(make_config())
        calls = []

        def fake_urlopen(request, timeout=None):
            calls.append(request)
            if len(calls) < 3:
                raise urllib.error.URLError("connection reset")
            return FakeResponse(ok_body('{"x": 1}'))

        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            result = client.complete_json("sys", "user")
        self.assertEqual(result, {"x": 1})
        self.assertEqual(len(calls), 3)

    def test_gives_up_after_configured_retries(self):
        client = OpenAICompatibleClient(make_config(retries=1))
        with mock.patch(
            "urllib.request.urlopen", side_effect=urllib.error.URLError("down")
        ) as patched:
            with self.assertRaises(AIError):
                client.complete_json("sys", "user")
        self.assertEqual(patched.call_count, 2)

    def test_invalid_json_response_is_retried(self):
        client = OpenAICompatibleClient(make_config(retries=1))
        responses = [FakeResponse(ok_body("not json")), FakeResponse(ok_body('{"ok": true}'))]
        with mock.patch("urllib.request.urlopen", side_effect=responses) as patched:
            result = client.complete_json("sys", "user")
        self.assertEqual(result, {"ok": True})
        self.assertEqual(patched.call_count, 2)


class FallbackTests(unittest.TestCase):
    def test_evaluate_answer_falls_back_offline_after_retries(self):
        ai = InterviewAI(make_config(retries=0))
        task = {"target_role": "后端", "jd": "Java"}
        question = {"prompt": "如何设计缓存？", "id": "q_1"}
        with mock.patch(
            "urllib.request.urlopen", side_effect=urllib.error.URLError("down")
        ):
            evaluation, used_ai = ai.evaluate_answer(task, question, "先定义指标再分层缓存。")
        self.assertFalse(used_ai)
        self.assertIn("score", evaluation)

    def test_zero_scores_do_not_claim_stability(self):
        ai = InterviewAI(AIConfig(mode="offline"))
        questions = [{"id": "q_1", "prompt": "题", "topic": "t", "source_ids": []}]
        evaluations = [
            {
                "question_id": "q_1",
                "score": 0,
                "dimensions": {name: {"score": 0} for name in ("knowledge", "problem_solving", "evidence", "communication", "role_fit")},
                "missing": ["回答过短"],
                "improvement": "补充",
            }
        ]
        report = ai.compose_report({"jd": ""}, questions, evaluations)[0]
        self.assertFalse(any("表现相对稳定" in item for item in report["strengths"]))


if __name__ == "__main__":
    unittest.main()
