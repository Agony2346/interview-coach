"""Deterministic orchestration for interview tasks, questions and reports."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .ai import PROMPT_VERSION, InterviewAI
from .config import AIConfig, default_db_path, default_report_dir
from .db import Database, dumps, loads, utc_now
from .sources import heuristic_extract_experiences, read_local_file, source_from_text
from .state import InvalidTransition, can_finish_task, require_question_transition, require_task_transition


def _id(prefix: str) -> str:
    return f"{prefix}_{datetime.now(timezone.utc):%Y%m%d%H%M%S}_{uuid.uuid4().hex[:8]}"


def _clean_required(value: Any, field: str, max_length: int) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if not text:
        raise ValueError(f"{field} is required")
    if len(text) > max_length:
        raise ValueError(f"{field} exceeds {max_length} characters")
    return text


class InterviewWorkflow:
    def __init__(
        self,
        db_path: str | Path | None = None,
        *,
        root: Path | None = None,
        ai_config: AIConfig | None = None,
    ):
        self.root = root or Path.cwd()
        self.db = Database(db_path or default_db_path(self.root))
        self.ai = InterviewAI(ai_config or AIConfig.from_env(self.root))
        self.report_dir = default_report_dir(self.root)

    def close(self) -> None:
        self.db.close()

    def create_task(self, **fields: Any) -> dict[str, Any]:
        target_role = _clean_required(fields.get("target_role"), "target_role", 160)
        jd = _clean_required(fields.get("jd"), "jd", 30_000)
        resume_summary = re.sub(r"\s+", " ", str(fields.get("resume_summary") or "")).strip()
        if len(resume_summary) > 20_000:
            raise ValueError("resume_summary exceeds 20,000 characters")
        question_count = int(fields.get("question_count", 8))
        if not 3 <= question_count <= 20:
            raise ValueError("question_count must be between 3 and 20")
        difficulty = str(fields.get("difficulty", "medium")).lower()
        if difficulty not in {"easy", "medium", "hard"}:
            raise ValueError("difficulty must be easy, medium or hard")
        language = str(fields.get("language", "zh-CN"))[:20] or "zh-CN"
        task_id = _id("task")
        now = utc_now()
        with self.db.transaction():
            self.db.conn.execute(
                """INSERT INTO interview_tasks(
                    id, target_role, company, city, level, interview_type, jd, resume_summary,
                    difficulty, question_count, language, status, blueprint_json, error, created_at, updated_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', '{}', '', ?, ?)""",
                (
                    task_id,
                    target_role,
                    _clean_required(fields.get("company"), "company", 120) if fields.get("company") else "",
                    str(fields.get("city") or "")[:120],
                    str(fields.get("level") or "")[:80],
                    str(fields.get("interview_type") or "technical")[:80],
                    jd,
                    resume_summary,
                    difficulty,
                    question_count,
                    language,
                    now,
                    now,
                ),
            )
            self.db.audit(task_id, "task_created", "task", task_id, {"target_role": target_role})
        return self.db.get_task(task_id)

    def import_sources(self, task_id: str, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        task = self.db.get_task(task_id)
        if task["status"] not in {"draft", "sourcing", "sources_ready"}:
            raise InvalidTransition(f"Cannot import sources while task is {task['status']}")
        if not entries:
            raise ValueError("At least one source is required")
        if task["status"] == "draft":
            require_task_transition(task["status"], "sourcing")
        saved: list[dict[str, Any]] = []
        with self.db.transaction():
            self.db.set_task_status(task_id, "sourcing")
            for entry in entries:
                rights_note = entry.get("rights_note") or "User-provided local text; retained locally."
                if "path" in entry:
                    raw, title = read_local_file(entry["path"])
                    source = source_from_text(
                        task_id,
                        raw,
                        title=entry.get("title") or title,
                        kind=entry.get("kind", "file_import"),
                        canonical_url=entry.get("canonical_url", ""),
                        published_at=entry.get("published_at", ""),
                        rights_note=rights_note,
                    )
                else:
                    source = source_from_text(
                        task_id,
                        str(entry.get("text", "")),
                        title=str(entry.get("title", "User provided source")),
                        kind=entry.get("kind", "manual"),
                        canonical_url=entry.get("canonical_url", ""),
                        published_at=entry.get("published_at", ""),
                        rights_note=rights_note,
                    )
                row = self.db.conn.execute(
                    "SELECT id FROM interview_sources WHERE task_id = ? AND content_hash = ?",
                    (task_id, source["content_hash"]),
                ).fetchone()
                if row:
                    continue
                source_id = _id("src")
                self.db.conn.execute(
                    """INSERT INTO interview_sources(
                        id, task_id, kind, canonical_url, title, published_at, content_hash, raw_text,
                        quality_score, rights_note, collected_at
                    ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        source_id,
                        task_id,
                        source["kind"],
                        source["canonical_url"],
                        source["title"],
                        source["published_at"],
                        source["content_hash"],
                        source["raw_text"],
                        source["quality_score"],
                        source["rights_note"],
                        utc_now(),
                    ),
                )
                heuristic = heuristic_extract_experiences(source["raw_text"], source_id)
                extracted, used_ai = self.ai.extract_experiences(
                    {"id": source_id, **source}, heuristic
                )
                for item in extracted:
                    self.db.conn.execute(
                        """INSERT INTO interview_experiences(
                            id, task_id, source_id, company, target_role, round, question, topics_json,
                            difficulty, expected_signals_json, evidence, evidence_strength
                        ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            _id("exp"),
                            task_id,
                            source_id,
                            item["company"],
                            item["target_role"],
                            item["round"],
                            item["question"],
                            dumps(item["topics"]),
                            item["difficulty"],
                            dumps(item["expected_signals"]),
                            item["evidence"],
                            item["evidence_strength"],
                        ),
                    )
                saved.append({"source_id": source_id, "experience_count": len(extracted), "ai_used": used_ai})
            self.db.set_task_status(task_id, "sources_ready")
            self.db.audit(task_id, "sources_imported", details={"count": len(saved)})
        return saved

    def prepare_blueprint(self, task_id: str) -> dict[str, Any]:
        task = self.db.get_task(task_id)
        if task["status"] not in {"draft", "sources_ready", "blueprint_ready"}:
            raise InvalidTransition(f"Cannot prepare blueprint while task is {task['status']}")
        experiences = self.db.get_experiences(task_id)
        payload, used_ai = self.ai.generate_blueprint(task, experiences, task["question_count"])
        questions = payload.get("questions", [])
        if not questions:
            raise RuntimeError("Question generation returned no questions")
        with self.db.transaction():
            self.db.conn.execute("DELETE FROM interview_questions WHERE task_id = ?", (task_id,))
            for question in questions:
                question_id = _id("q")
                self.db.conn.execute(
                    """INSERT INTO interview_questions(
                        id, task_id, ordinal, round, prompt, topic, difficulty, dimensions_json,
                        expected_signals_json, source_ids_json, status
                    ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
                    (
                        question_id,
                        task_id,
                        question["ordinal"],
                        question["round"],
                        question["prompt"],
                        question["topic"],
                        question["difficulty"],
                        dumps(question["dimensions"]),
                        dumps(question["expected_signals"]),
                        dumps(question["source_ids"]),
                    ),
                )
            self.db.conn.execute(
                "UPDATE interview_tasks SET blueprint_json = ?, status = 'blueprint_ready', updated_at = ? WHERE id = ?",
                (dumps({"questions": questions, "ai_used": used_ai, "prompt_version": payload.get("prompt_version", "")}), utc_now(), task_id),
            )
            self.db.audit(task_id, "blueprint_prepared", details={"question_count": len(questions), "ai_used": used_ai})
        return {"task": self.db.get_task(task_id), "questions": self.db.get_questions(task_id), "ai_used": used_ai}

    def approve_blueprint(self, task_id: str) -> dict[str, Any]:
        task = self.db.get_task(task_id)
        require_task_transition(task["status"], "interviewing")
        questions = self.db.get_questions(task_id)
        if not questions:
            raise ValueError("Blueprint has no questions")
        with self.db.transaction():
            self.db.set_task_status(task_id, "interviewing")
            self.db.conn.execute(
                "UPDATE interview_questions SET status = 'asked' WHERE id = ?",
                (questions[0]["id"],),
            )
            self.db.audit(task_id, "blueprint_approved", "question", questions[0]["id"])
        return self.next_question(task_id)

    def next_question(self, task_id: str) -> dict[str, Any]:
        task = self.db.get_task(task_id)
        if task["status"] != "interviewing":
            raise InvalidTransition(f"Cannot ask questions while task is {task['status']}")
        questions = self.db.get_questions(task_id)
        for question in questions:
            if question["status"] in {"asked", "pending"}:
                if question["status"] == "pending":
                    with self.db.transaction():
                        require_question_transition("pending", "asked")
                        self.db.conn.execute(
                            "UPDATE interview_questions SET status = 'asked' WHERE id = ?",
                            (question["id"],),
                        )
                    question["status"] = "asked"
                return question
        raise InvalidTransition("All questions are already answered or skipped")

    def submit_answer(self, task_id: str, answer: str) -> dict[str, Any]:
        text = str(answer or "").strip()
        if not text:
            raise ValueError("answer must not be empty; use skip instead")
        if len(text) > 20_000:
            raise ValueError("answer exceeds 20,000 characters")
        question = self.next_question(task_id)
        task = self.db.get_task(task_id)
        with self.db.transaction():
            require_question_transition(question["status"], "answered")
            answer_id = _id("ans")
            self.db.conn.execute(
                "INSERT INTO interview_answers(id, question_id, task_id, version, raw_text, skipped, submitted_at) VALUES(?, ?, ?, 1, ?, 0, ?)",
                (answer_id, question["id"], task_id, text, utc_now()),
            )
            self.db.conn.execute("UPDATE interview_questions SET status = 'answered' WHERE id = ?", (question["id"],))
            self.db.audit(task_id, "answer_submitted", "question", question["id"], {"length": len(text)})
        evaluation, used_ai = self.ai.evaluate_answer(task, question, text)
        with self.db.transaction():
            evaluation_id = _id("eval")
            self.db.conn.execute(
                """INSERT INTO interview_evaluations(
                    id, question_id, answer_id, task_id, score, dimensions_json, missing_json, improvement,
                    model_answer_outline_json, insufficient_evidence, model, created_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    evaluation_id,
                    question["id"],
                    answer_id,
                    task_id,
                    evaluation["score"],
                    dumps(evaluation["dimensions"]),
                    dumps(evaluation["missing"]),
                    evaluation["improvement"],
                    dumps(evaluation["model_answer_outline"]),
                    1 if evaluation["insufficient_evidence"] else 0,
                    self.ai.model_name if used_ai else "offline-heuristic-v1",
                    utc_now(),
                ),
            )
            require_question_transition("answered", "evaluated")
            self.db.conn.execute("UPDATE interview_questions SET status = 'evaluated' WHERE id = ?", (question["id"],))
            self.db.audit(task_id, "answer_evaluated", "question", question["id"], {"ai_used": used_ai})
        return {"question_id": question["id"], "answer_id": answer_id, "evaluation_id": evaluation_id, "evaluation": evaluation, "ai_used": used_ai}

    def skip_question(self, task_id: str) -> dict[str, Any]:
        question = self.next_question(task_id)
        with self.db.transaction():
            require_question_transition(question["status"], "skipped")
            answer_id = _id("ans")
            self.db.conn.execute(
                "INSERT INTO interview_answers(id, question_id, task_id, version, raw_text, skipped, submitted_at) VALUES(?, ?, ?, 1, '', 1, ?)",
                (answer_id, question["id"], task_id, utc_now()),
            )
            self.db.conn.execute("UPDATE interview_questions SET status = 'skipped' WHERE id = ?", (question["id"],))
            self.db.audit(task_id, "question_skipped", "question", question["id"])
        return {"question_id": question["id"], "answer_id": answer_id}

    def finish(self, task_id: str, complete: bool = False) -> dict[str, Any]:
        task = self.db.get_task(task_id)
        questions = self.db.get_questions(task_id)
        unanswered = sum(1 for q in questions if q["status"] in {"pending", "asked", "answered"})
        if not can_finish_task(task["status"], unanswered):
            raise InvalidTransition(f"Cannot finish task from {task['status']} with {unanswered} unanswered questions")
        with self.db.transaction():
            self.db.set_task_status(task_id, "report_generating")
        evaluations = self.db.get_evaluations(task_id)
        report_payload, used_ai = self.ai.compose_report(task, questions, evaluations)
        report_id = _id("report")
        with self.db.transaction():
            self.db.conn.execute(
                """INSERT INTO interview_reports(
                    id, task_id, overall_score, role_fit, dimensions_json, strengths_json, weaknesses_json,
                    review_json, coverage_json, practice_plan_json, model, prompt_version, used_ai, created_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    report_id,
                    task_id,
                    report_payload["overall_score"],
                    report_payload["role_fit"],
                    dumps(report_payload["dimensions"]),
                    dumps(report_payload["strengths"]),
                    dumps(report_payload["weaknesses"]),
                    dumps(report_payload["review"]),
                    dumps(report_payload["coverage"]),
                    dumps(report_payload["practice_plan"]),
                    self.ai.model_name if used_ai else "offline-heuristic-v1",
                    PROMPT_VERSION,
                    1 if used_ai else 0,
                    utc_now(),
                ),
            )
            self.db.set_task_status(task_id, "report_ready")
            self.db.audit(task_id, "report_generated", "report", report_id, {"ai_used": used_ai})
            if complete:
                self.db.set_task_status(task_id, "completed")
                self.db.audit(task_id, "task_completed", "task", task_id)
        return {"report_id": report_id, "report": self.db.get_report(task_id), "ai_used": used_ai}

    def export_report(self, task_id: str, output: str | Path | None = None) -> Path:
        task = self.db.get_task(task_id)
        report = self.db.get_report(task_id)
        if report is None:
            raise ValueError("Report is not ready")
        path = Path(output) if output else self.report_dir / f"{task_id}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            f"# 模拟面试报告：{task['target_role']}",
            "",
            f"- 任务：`{task_id}`",
            f"- 公司：{task['company'] or '未填写'}",
            f"- 难度：{task['difficulty']}",
            f"- 总体分数：{report['overall_score']}/100",
            f"- 岗位匹配：{report['role_fit']}",
            f"- 评估模型：{report['model']}",
            f"- 评估模式：{'AI 评估' if report.get('used_ai') else '离线启发式（仅供参考）'}",
            f"- 提示词版本：{report.get('prompt_version') or '未知'}",
            "",
            "## 能力维度",
            "",
            "| 维度 | 分数 |",
            "|---|---:|",
        ]
        lines.extend(f"| {name} | {score} |" for name, score in report["dimensions"].items())
        lines.extend(["", "## 优势", ""])
        lines.extend(f"- {item}" for item in report["strengths"])
        lines.extend(["", "## 薄弱项", ""])
        lines.extend(f"- {item}" for item in report["weaknesses"])
        lines.extend(["", "## 逐题回顾", ""])
        for item in report["review"]:
            lines.extend(
                [
                    f"### {item.get('prompt', item.get('question_id', '题目'))}",
                    f"- 分数：{item.get('score', 0)}",
                    f"- 缺失：{'; '.join(item.get('missing', [])) or '无'}",
                    f"- 改进：{item.get('improvement', '')}",
                    "",
                ]
            )
        lines.extend(["## 七天练习计划", ""])
        for item in report["practice_plan"]:
            lines.append(f"- **{item.get('day', '')}｜{item.get('focus', '')}**：{item.get('task', '')} 验收：{item.get('acceptance', '')}")
        lines.extend(["", "> 本报告仅用于面试训练，不代表真实面试结果。", ""])
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    def export_task_data(self, task_id: str, anonymize: bool = False) -> dict[str, Any]:
        """Export all local data of one task as JSON; anonymize strips resume and answer text."""

        task = self.db.get_task(task_id)
        sources = self.db.get_sources(task_id)
        questions = self.db.get_questions(task_id)
        evaluations = self.db.get_evaluations(task_id)
        report = self.db.get_report(task_id)
        answers = []
        for question in questions:
            answer = self.db.get_answer(question["id"])
            if answer:
                answers.append(answer)
        if anonymize:
            task = {**task, "resume_summary": ""}
            sources = [
                {
                    **{key: value for key, value in source.items() if key != "raw_text"},
                    "raw_text_length": len(source["raw_text"]),
                }
                for source in sources
            ]
            answers = [
                {
                    **{key: value for key, value in answer.items() if key != "raw_text"},
                    "raw_text": "" if answer["skipped"] else f"<redacted {len(answer['raw_text'])} chars>",
                }
                for answer in answers
            ]
        return {
            "exported_at": utc_now(),
            "anonymized": anonymize,
            "task": task,
            "sources": sources,
            "questions": questions,
            "answers": answers,
            "evaluations": evaluations,
            "report": report,
        }

