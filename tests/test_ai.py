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


class QueryCompositionTests(unittest.TestCase):
    def test_rule_queries_with_and_without_company(self):
        from src.interview_coach.ai import InterviewAI

        full = InterviewAI.rule_search_queries({"company": "示例科技", "target_role": "后端工程师"})
        self.assertEqual(
            full,
            ["示例科技 后端工程师 面经", "示例科技 面经", "后端工程师 面经"],
        )
        no_company = InterviewAI.rule_search_queries({"company": "", "target_role": "后端"})
        self.assertEqual(no_company, ["后端 面经"])

    def test_offline_composition_uses_rules(self):
        ai = InterviewAI(AIConfig(mode="offline"))
        queries, used_ai = ai.compose_search_queries({"company": "A公司", "target_role": "前端"})
        self.assertEqual(queries, ["A公司 前端 面经", "A公司 面经", "前端 面经"])
        self.assertFalse(used_ai)

    def test_garbage_ai_queries_fall_back_or_filter(self):
        from src.interview_coach.ai import InterviewAI

        task = {"company": "A", "target_role": "后端"}
        filtered = InterviewAI._filter_search_queries(
            [
                "https://evil.example/x",      # URL -> dropped
                "bad\nquery",                  # newline -> dropped
                "x",                           # too short
                "字节 后端 一面 面经",              # valid
                "字节 后端 一面 面经",              # dup
                "A 后端 面经",                    # overlaps rule template? ("A 后端 面经" != rule "A 后端 面经")
                "q" * 80,                      # too long
                "再来一个有效词",
                "第四个词",
            ],
            task,
        )
        self.assertIn("字节 后端 一面 面经", filtered)
        self.assertLessEqual(len(filtered), 3)
        self.assertTrue(all("http" not in q and "\n" not in q for q in filtered))

    def test_all_garbage_returns_rules(self):
        from src.interview_coach.ai import InterviewAI

        task = {"company": "A", "target_role": "后端"}
        self.assertEqual(
            InterviewAI._filter_search_queries(["https://x", "y"], task),
            InterviewAI.rule_search_queries(task),
        )


class FallbackTests(unittest.TestCase):
    def test_flat_dimension_scores_are_kept(self):
        from src.interview_coach.ai import validate_evaluation_payload

        evaluation = validate_evaluation_payload(
            {
                "score": 72,
                "dimensions": {"knowledge": 85, "problem_solving": 70, "evidence": 60},
            }
        )
        self.assertEqual(evaluation["dimensions"]["knowledge"]["score"], 85)
        self.assertEqual(evaluation["dimensions"]["problem_solving"]["score"], 70)
        self.assertEqual(evaluation["dimensions"]["role_fit"]["score"], 0)

    def test_wrapped_payload_is_unwrapped(self):
        from src.interview_coach.ai import validate_evaluation_payload

        evaluation = validate_evaluation_payload(
            {"evaluation": {"score": 80, "dimensions": {"knowledge": {"score": 77, "evidence": "ok"}}}}
        )
        self.assertEqual(evaluation["score"], 80)
        self.assertEqual(evaluation["dimensions"]["knowledge"]["score"], 77)

    def test_string_outline_is_split_into_lines(self):
        from src.interview_coach.ai import validate_evaluation_payload

        evaluation = validate_evaluation_payload(
            {"score": 50, "model_answer_outline": "第一点\n第二点"}
        )
        self.assertEqual(evaluation["model_answer_outline"][:2], ["第一点", "第二点"])

    def test_unusable_payload_falls_back_to_offline(self):
        ai = InterviewAI(make_config(retries=0))
        task = {"target_role": "后端", "jd": "Java"}
        question = {"prompt": "如何设计缓存？", "id": "q_1"}
        with mock.patch(
            "urllib.request.urlopen",
            return_value=FakeResponse(ok_body('{"unexpected": "shape"}')),
        ):
            evaluation, used_ai = ai.evaluate_answer(task, question, "先定义指标再分层缓存。")
        self.assertFalse(used_ai)
        self.assertIn("score", evaluation)

    def test_numeric_role_fit_falls_back_in_report(self):
        ai = InterviewAI(make_config(retries=0))
        questions = [{"id": "q_1", "prompt": "题", "topic": "t", "source_ids": []}]
        evaluations = [
            {
                "question_id": "q_1",
                "score": 70,
                "dimensions": {name: {"score": 70} for name in ("knowledge", "problem_solving", "evidence", "communication", "role_fit")},
                "missing": [],
                "improvement": "ok",
            }
        ]
        with mock.patch(
            "urllib.request.urlopen",
            return_value=FakeResponse(ok_body('{"overall_score": 50, "role_fit": 7, "dimensions": {}}')),
        ):
            report, _used_ai = ai.compose_report({"jd": ""}, questions, evaluations)
        self.assertFalse(report["role_fit"].replace(".", "", 1).isdigit())

    def test_dict_role_fit_keeps_summary_prose(self):
        ai = InterviewAI(make_config(retries=0))
        questions = [{"id": "q_1", "prompt": "题", "topic": "t", "source_ids": []}]
        evaluations = [
            {
                "question_id": "q_1",
                "score": 70,
                "dimensions": {name: {"score": 70} for name in ("knowledge", "problem_solving", "evidence", "communication", "role_fit")},
                "missing": [],
                "improvement": "ok",
            }
        ]
        payload = '{"overall_score": 52, "role_fit": {"score": 52, "summary": "证据不足"}, "dimensions": {}}'
        with mock.patch("urllib.request.urlopen", return_value=FakeResponse(ok_body(payload))):
            report, _used_ai = ai.compose_report({"jd": ""}, questions, evaluations)
        self.assertEqual(report["role_fit"], "证据不足")

    def test_report_accepts_nested_dimension_scores(self):
        ai = InterviewAI(make_config(retries=0))
        questions = [{"id": "q_1", "prompt": "题", "topic": "t", "source_ids": []}]
        evaluations = [
            {
                "question_id": "q_1",
                "score": 70,
                "dimensions": {name: {"score": 70} for name in ("knowledge", "problem_solving", "evidence", "communication", "role_fit")},
                "missing": [],
                "improvement": "ok",
            }
        ]
        payload = {
            "overall_score": 66,
            "role_fit": "基本匹配",
            "dimensions": {name: {"score": 61, "evidence": "ok"} for name in ("knowledge", "problem_solving")},
            "strengths": [],
            "weaknesses": [],
        }
        with mock.patch("urllib.request.urlopen", return_value=FakeResponse(ok_body(json.dumps(payload)))):
            report, _used_ai = ai.compose_report({"jd": ""}, questions, evaluations)
        self.assertEqual(report["dimensions"]["knowledge"], 61)
        self.assertEqual(report["dimensions"]["role_fit"], 70)  # falls back to computed mean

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
