import tempfile
import unittest
from pathlib import Path

from src.interview_coach.config import AIConfig
from src.interview_coach.workflow import InterviewWorkflow


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.workflow = InterviewWorkflow(root=root, ai_config=AIConfig(mode="offline"))

    def tearDown(self):
        self.workflow.close()
        self.temp.cleanup()

    def create_task(self, question_count=3):
        return self.workflow.create_task(
            target_role="后端工程师",
            company="示例科技",
            jd="负责高并发交易系统，使用 Java、MySQL、Redis、Kafka。",
            question_count=question_count,
        )

    def test_full_offline_loop(self):
        task = self.create_task()
        self.workflow.import_sources(
            task["id"],
            [{"title": "面经", "text": "Q1. 如何处理缓存穿透？\nQ2. 如何设计订单号服务？\nQ3. 如何排查线上故障？"}],
        )
        prepared = self.workflow.prepare_blueprint(task["id"])
        self.assertEqual(len(prepared["questions"]), 3)
        self.workflow.approve_blueprint(task["id"])
        answer = "我先定义指标，再根据缓存空值和布隆过滤器解决穿透，并用限流降级控制风险。上线后延迟从 80ms 降到 30ms。"
        for _ in range(3):
            result = self.workflow.submit_answer(task["id"], answer)
            self.assertTrue(result["evaluation"])
        finished = self.workflow.finish(task["id"], complete=True)
        self.assertGreaterEqual(finished["report"]["overall_score"], 0)
        path = self.workflow.export_report(task["id"])
        self.assertTrue(path.exists())
        self.assertEqual(self.workflow.db.get_task(task["id"])["status"], "completed")

    def test_question_without_answer_is_not_evaluated(self):
        task = self.create_task()
        self.workflow.import_sources(task["id"], [{"text": "Q1. 测试问题？"}])
        self.workflow.prepare_blueprint(task["id"])
        self.workflow.approve_blueprint(task["id"])
        questions = self.workflow.db.get_questions(task["id"])
        self.assertEqual(questions[0]["status"], "asked")
        self.assertEqual(self.workflow.db.get_evaluations(task["id"]), [])
        with self.assertRaises(Exception):
            self.workflow.finish(task["id"])

    def test_rights_note_is_forwarded(self):
        task = self.create_task()
        self.workflow.import_sources(
            task["id"],
            [
                {"text": "Q1. 自定义来源？", "rights_note": "Custom note"},
                {"text": "Q2. 默认来源？"},
            ],
        )
        notes = {s["raw_text"]: s["rights_note"] for s in self.workflow.db.get_sources(task["id"])}
        self.assertEqual(notes["Q1. 自定义来源？"], "Custom note")
        self.assertEqual(notes["Q2. 默认来源？"], "User-provided local text; retained locally.")


if __name__ == "__main__":
    unittest.main()

