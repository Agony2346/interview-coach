import json
import sqlite3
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

    def run_completed_task(self, answer="我先定义指标，再用分层缓存解决，并用压测验证，延迟从 80ms 降到 30ms。"):
        task = self.create_task()
        self.workflow.import_sources(task["id"], [{"text": "Q1. 如何处理缓存穿透？\nQ2. 如何设计订单号服务？\nQ3. 如何排查线上故障？", "rights_note": "Custom note"}])
        self.workflow.prepare_blueprint(task["id"])
        self.workflow.approve_blueprint(task["id"])
        for _ in range(3):
            self.workflow.submit_answer(task["id"], answer)
        self.workflow.finish(task["id"], complete=True)
        return task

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

    def test_report_records_prompt_version_and_used_ai(self):
        task = self.run_completed_task()
        report = self.workflow.db.get_report(task["id"])
        self.assertEqual(report["prompt_version"], "interview-coach-v1")
        self.assertFalse(report["used_ai"])
        self.assertEqual(report["model"], "offline-heuristic-v1")

    def test_delete_task_removes_all_rows(self):
        task = self.run_completed_task()
        task_id = task["id"]
        with self.workflow.db.transaction():
            counts = self.workflow.db.delete_task(task_id)
        self.assertEqual(counts["interview_sources"], 1)
        self.assertEqual(counts["interview_questions"], 3)
        self.assertEqual(counts["interview_answers"], 3)
        self.assertGreater(counts["interview_audit"], 0)
        with self.assertRaises(KeyError):
            self.workflow.db.get_task(task_id)
        connection = sqlite3.connect(self.workflow.db.path)
        try:
            for table in ("interview_sources", "interview_questions", "interview_answers", "interview_evaluations", "interview_reports", "interview_audit"):
                remaining = connection.execute(f"SELECT count(*) FROM {table} WHERE task_id = ?", (task_id,)).fetchone()[0]
                self.assertEqual(remaining, 0, table)
        finally:
            connection.close()

    def test_backup_creates_loadable_snapshot(self):
        task = self.run_completed_task()
        target = Path(self.temp.name) / "backup" / "snapshot.db"
        result = self.workflow.db.backup_to(target)
        self.assertTrue(result.exists())
        connection = sqlite3.connect(result)
        try:
            count = connection.execute("SELECT count(*) FROM interview_tasks WHERE id = ?", (task["id"],)).fetchone()[0]
            self.assertEqual(count, 1)
        finally:
            connection.close()

    def test_dump_anonymize_redacts_resume_and_answers(self):
        secret = "这是我的秘密项目经历内容"
        task = self.workflow.create_task(
            target_role="后端工程师",
            jd="Java",
            resume_summary=f"简历摘要：{secret}",
            question_count=3,
        )
        self.workflow.import_sources(task["id"], [{"text": "Q1. 测试问题？"}])
        self.workflow.prepare_blueprint(task["id"])
        self.workflow.approve_blueprint(task["id"])
        self.workflow.submit_answer(task["id"], secret)
        self.workflow.skip_question(task["id"])
        self.workflow.skip_question(task["id"])
        self.workflow.finish(task["id"], complete=True)

        plain = self.workflow.export_task_data(task["id"], anonymize=False)
        self.assertIn(secret, json.dumps(plain, ensure_ascii=False))
        self.assertEqual(plain["task"]["resume_summary"], f"简历摘要：{secret}")

        anon = self.workflow.export_task_data(task["id"], anonymize=True)
        serialized = json.dumps(anon, ensure_ascii=False)
        self.assertTrue(anon["anonymized"])
        self.assertNotIn(secret, serialized)
        self.assertEqual(anon["task"]["resume_summary"], "")
        answered = [a for a in anon["answers"] if not a["skipped"]][0]
        self.assertIn("redacted", answered["raw_text"])


if __name__ == "__main__":
    unittest.main()

