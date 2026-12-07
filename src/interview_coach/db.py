"""SQLite persistence, migrations, audit trail and recoverable workflow state."""

from __future__ import annotations

import contextlib
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS interview_tasks (
    id TEXT PRIMARY KEY,
    target_role TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    level TEXT NOT NULL DEFAULT '',
    interview_type TEXT NOT NULL DEFAULT 'technical',
    jd TEXT NOT NULL,
    resume_summary TEXT NOT NULL DEFAULT '',
    difficulty TEXT NOT NULL DEFAULT 'medium',
    question_count INTEGER NOT NULL DEFAULT 8,
    language TEXT NOT NULL DEFAULT 'zh-CN',
    status TEXT NOT NULL,
    blueprint_json TEXT NOT NULL DEFAULT '{}',
    error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS interview_sources (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES interview_tasks(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    canonical_url TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    published_at TEXT NOT NULL DEFAULT '',
    content_hash TEXT NOT NULL,
    raw_text TEXT NOT NULL,
    quality_score REAL NOT NULL DEFAULT 0.5,
    rights_note TEXT NOT NULL DEFAULT '',
    collected_at TEXT NOT NULL,
    UNIQUE(task_id, content_hash)
);

CREATE TABLE IF NOT EXISTS interview_experiences (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES interview_tasks(id) ON DELETE CASCADE,
    source_id TEXT NOT NULL REFERENCES interview_sources(id) ON DELETE CASCADE,
    company TEXT NOT NULL DEFAULT '',
    target_role TEXT NOT NULL DEFAULT '',
    round TEXT NOT NULL DEFAULT '',
    question TEXT NOT NULL,
    topics_json TEXT NOT NULL DEFAULT '[]',
    difficulty TEXT NOT NULL DEFAULT 'medium',
    expected_signals_json TEXT NOT NULL DEFAULT '[]',
    evidence TEXT NOT NULL,
    evidence_strength TEXT NOT NULL DEFAULT 'weak'
);

CREATE TABLE IF NOT EXISTS interview_questions (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES interview_tasks(id) ON DELETE CASCADE,
    ordinal INTEGER NOT NULL,
    round TEXT NOT NULL,
    prompt TEXT NOT NULL,
    topic TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    dimensions_json TEXT NOT NULL,
    expected_signals_json TEXT NOT NULL,
    source_ids_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'pending',
    UNIQUE(task_id, ordinal)
);

CREATE TABLE IF NOT EXISTS interview_answers (
    id TEXT PRIMARY KEY,
    question_id TEXT NOT NULL REFERENCES interview_questions(id) ON DELETE CASCADE,
    task_id TEXT NOT NULL REFERENCES interview_tasks(id) ON DELETE CASCADE,
    version INTEGER NOT NULL DEFAULT 1,
    raw_text TEXT NOT NULL,
    skipped INTEGER NOT NULL DEFAULT 0,
    submitted_at TEXT NOT NULL,
    UNIQUE(question_id, version)
);

CREATE TABLE IF NOT EXISTS interview_evaluations (
    id TEXT PRIMARY KEY,
    question_id TEXT NOT NULL REFERENCES interview_questions(id) ON DELETE CASCADE,
    answer_id TEXT NOT NULL REFERENCES interview_answers(id) ON DELETE CASCADE,
    task_id TEXT NOT NULL REFERENCES interview_tasks(id) ON DELETE CASCADE,
    score REAL NOT NULL,
    dimensions_json TEXT NOT NULL,
    missing_json TEXT NOT NULL DEFAULT '[]',
    improvement TEXT NOT NULL,
    model_answer_outline_json TEXT NOT NULL DEFAULT '[]',
    insufficient_evidence INTEGER NOT NULL DEFAULT 0,
    model TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(question_id, answer_id)
);

CREATE TABLE IF NOT EXISTS interview_reports (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL UNIQUE REFERENCES interview_tasks(id) ON DELETE CASCADE,
    overall_score REAL NOT NULL,
    role_fit TEXT NOT NULL,
    dimensions_json TEXT NOT NULL,
    strengths_json TEXT NOT NULL DEFAULT '[]',
    weaknesses_json TEXT NOT NULL DEFAULT '[]',
    review_json TEXT NOT NULL DEFAULT '[]',
    coverage_json TEXT NOT NULL DEFAULT '[]',
    practice_plan_json TEXT NOT NULL DEFAULT '[]',
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL DEFAULT '',
    used_ai INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS interview_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    action TEXT NOT NULL,
    entity TEXT NOT NULL DEFAULT '',
    entity_id TEXT NOT NULL DEFAULT '',
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def loads(value: str | None, default: Any = None) -> Any:
    if not value:
        return default
    return json.loads(value)


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = WAL")
        self._migrate()

    def _migrate(self) -> None:
        with self.transaction():
            self.conn.executescript(SCHEMA)
            self.conn.execute(
                "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES(1, ?)",
                (utc_now(),),
            )
            # v2: report traceability columns on databases created before v2.
            columns = {row[1] for row in self.conn.execute("PRAGMA table_info(interview_reports)")}
            if "prompt_version" not in columns:
                self.conn.execute(
                    "ALTER TABLE interview_reports ADD COLUMN prompt_version TEXT NOT NULL DEFAULT ''"
                )
            if "used_ai" not in columns:
                self.conn.execute(
                    "ALTER TABLE interview_reports ADD COLUMN used_ai INTEGER NOT NULL DEFAULT 0"
                )
            self.conn.execute(
                "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES(2, ?)",
                (utc_now(),),
            )

    @contextlib.contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        # RLock serializes statements from WSGI threads sharing one connection.
        with self._lock:
            try:
                yield self.conn
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise

    def close(self) -> None:
        self.conn.close()

    def audit(
        self,
        task_id: str,
        action: str,
        entity: str = "",
        entity_id: str = "",
        details: dict[str, Any] | None = None,
    ) -> None:
        with self._lock:
            self.conn.execute(
                "INSERT INTO interview_audit(task_id, action, entity, entity_id, details_json, created_at) "
                "VALUES(?, ?, ?, ?, ?, ?)",
                (task_id, action, entity, entity_id, dumps(details or {}), utc_now()),
            )

    def get_task(self, task_id: str) -> dict[str, Any]:
        with self._lock:
            row = self.conn.execute(
                "SELECT * FROM interview_tasks WHERE id = ?", (task_id,)
            ).fetchone()
        if row is None:
            raise KeyError(f"Task not found: {task_id}")
        data = dict(row)
        data["blueprint"] = loads(data.pop("blueprint_json"), {})
        return data

    def delete_task(self, task_id: str) -> dict[str, int]:
        """Remove a task and every related row, including the audit trail."""

        with self._lock:
            if self.conn.execute(
                "SELECT id FROM interview_tasks WHERE id = ?", (task_id,)
            ).fetchone() is None:
                raise KeyError(f"Task not found: {task_id}")
            counts: dict[str, int] = {"interview_tasks": 1}
            for table in (
                "interview_sources",
                "interview_experiences",
                "interview_questions",
                "interview_answers",
                "interview_evaluations",
                "interview_reports",
                "interview_audit",
            ):
                counts[table] = self.conn.execute(
                    f"SELECT count(*) FROM {table} WHERE task_id = ?", (task_id,)
                ).fetchone()[0]
            self.conn.execute("DELETE FROM interview_audit WHERE task_id = ?", (task_id,))
            self.conn.execute("DELETE FROM interview_tasks WHERE id = ?", (task_id,))
        return counts

    def backup_to(self, path: str | Path) -> Path:
        """Consistent snapshot of the database via the SQLite backup API."""

        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            destination = sqlite3.connect(target)
            try:
                self.conn.backup(destination)
            finally:
                destination.close()
        return target

    def list_tasks(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT id, target_role, company, city, level, difficulty, question_count, status, updated_at "
                "FROM interview_tasks ORDER BY updated_at DESC LIMIT ?",
                (max(1, min(limit, 200)),),
            ).fetchall()
            tasks = [dict(row) for row in rows]
            for task in tasks:
                task["counts"] = {
                    "sources": self.conn.execute(
                        "SELECT count(*) FROM interview_sources WHERE task_id = ?", (task["id"],)
                    ).fetchone()[0],
                    "questions": self.conn.execute(
                        "SELECT count(*) FROM interview_questions WHERE task_id = ?", (task["id"],)
                    ).fetchone()[0],
                    "resolved": self.conn.execute(
                        "SELECT count(*) FROM interview_questions WHERE task_id = ? AND status IN "
                        "('answered','evaluated','reviewed','skipped')",
                        (task["id"],),
                    ).fetchone()[0],
                }
        return tasks

    def set_task_status(self, task_id: str, status: str, error: str = "") -> None:
        with self._lock:
            self.conn.execute(
                "UPDATE interview_tasks SET status = ?, error = ?, updated_at = ? WHERE id = ?",
                (status, error, utc_now(), task_id),
            )

    def get_sources(self, task_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM interview_sources WHERE task_id = ? ORDER BY collected_at, id",
                (task_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_experiences(self, task_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM interview_experiences WHERE task_id = ? ORDER BY id",
                (task_id,),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["topics"] = loads(item.pop("topics_json"), [])
            item["expected_signals"] = loads(item.pop("expected_signals_json"), [])
            result.append(item)
        return result

    def get_questions(self, task_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM interview_questions WHERE task_id = ? ORDER BY ordinal",
                (task_id,),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["dimensions"] = loads(item.pop("dimensions_json"), {})
            item["expected_signals"] = loads(item.pop("expected_signals_json"), [])
            item["source_ids"] = loads(item.pop("source_ids_json"), [])
            result.append(item)
        return result

    def get_answer(self, question_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self.conn.execute(
                "SELECT * FROM interview_answers WHERE question_id = ? ORDER BY version DESC LIMIT 1",
                (question_id,),
            ).fetchone()
        return dict(row) if row else None

    def get_evaluations(self, task_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM interview_evaluations WHERE task_id = ? ORDER BY created_at, id",
                (task_id,),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["dimensions"] = loads(item.pop("dimensions_json"), {})
            item["missing"] = loads(item.pop("missing_json"), [])
            item["model_answer_outline"] = loads(item.pop("model_answer_outline_json"), [])
            item["insufficient_evidence"] = bool(item["insufficient_evidence"])
            result.append(item)
        return result

    def get_report(self, task_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self.conn.execute(
                "SELECT * FROM interview_reports WHERE task_id = ?", (task_id,)
            ).fetchone()
        if row is None:
            return None
        item = dict(row)
        for json_key, output_key, default in (
            ("dimensions_json", "dimensions", {}),
            ("strengths_json", "strengths", []),
            ("weaknesses_json", "weaknesses", []),
            ("review_json", "review", []),
            ("coverage_json", "coverage", []),
            ("practice_plan_json", "practice_plan", []),
        ):
            item[output_key] = loads(item.pop(json_key), default)
        item["used_ai"] = bool(item["used_ai"])
        return item

    def task_counts(self, task_id: str) -> dict[str, int]:
        """Progress counters for UI dashboards."""

        with self._lock:
            sources = self.conn.execute(
                "SELECT count(*) FROM interview_sources WHERE task_id = ?", (task_id,)
            ).fetchone()[0]
            questions = self.conn.execute(
                "SELECT count(*) FROM interview_questions WHERE task_id = ?", (task_id,)
            ).fetchone()[0]
            answered = self.conn.execute(
                "SELECT count(*) FROM interview_questions WHERE task_id = ? AND status IN ('answered','evaluated','reviewed','skipped')",
                (task_id,),
            ).fetchone()[0]
            evaluated = self.conn.execute(
                "SELECT count(*) FROM interview_evaluations WHERE task_id = ?", (task_id,)
            ).fetchone()[0]
        return {
            "sources": sources,
            "questions": questions,
            "resolved": answered,
            "evaluated": evaluated,
        }

