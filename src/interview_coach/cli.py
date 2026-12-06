"""Command-line interface for the InterviewCoach workflow."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .agent_api import AgentToolAPI, run_json_call
from .collection import NowcoderCollectionService, browser_error_payload
from .config import default_backup_path, default_db_path
from .workflow import InterviewWorkflow


def _json(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def _task_id(value: str) -> str:
    if not value.strip():
        raise ValueError("task id is required")
    return value.strip()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="interview-coach", description="Local-first AI interview practice workflow")
    parser.add_argument("--db", default=None, help="SQLite database path (default: data/interview_coach.db)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="Initialize the database")

    create = sub.add_parser("create", help="Create an interview task")
    create.add_argument("--role", required=True)
    create.add_argument("--jd", required=True)
    create.add_argument("--company", default="")
    create.add_argument("--city", default="")
    create.add_argument("--level", default="")
    create.add_argument("--resume-summary", default="")
    create.add_argument("--difficulty", choices=["easy", "medium", "hard"], default="medium")
    create.add_argument("--questions", type=int, default=8)

    imp = sub.add_parser("import", help="Import local interview-experience files")
    imp.add_argument("task_id")
    imp.add_argument("paths", nargs="+")

    prepare = sub.add_parser("prepare", help="Generate a question blueprint")
    prepare.add_argument("task_id")

    blueprint = sub.add_parser("blueprint", help="Print the generated blueprint")
    blueprint.add_argument("task_id")

    approve = sub.add_parser("approve", help="Approve the blueprint and start the interview")
    approve.add_argument("task_id")

    nextq = sub.add_parser("next", help="Show the current question")
    nextq.add_argument("task_id")

    answer = sub.add_parser("answer", help="Submit the user's answer for the current question")
    answer.add_argument("task_id")
    answer.add_argument("--text", default=None, help="Answer text; omit to read from stdin")

    skip = sub.add_parser("skip", help="Skip the current question")
    skip.add_argument("task_id")

    interview = sub.add_parser("interview", help="Interactive text interview loop")
    interview.add_argument("task_id")

    finish = sub.add_parser("finish", help="Generate the final report")
    finish.add_argument("task_id")
    finish.add_argument("--complete", action="store_true")

    report = sub.add_parser("report", help="Print the final report")
    report.add_argument("task_id")

    export = sub.add_parser("export", help="Export the report to Markdown")
    export.add_argument("task_id")
    export.add_argument("--output")

    backup = sub.add_parser("backup", help="Back up the SQLite database to a snapshot file")
    backup.add_argument("--output", default=None, help="Target file (default: data/backups/<timestamp>.db)")

    delete = sub.add_parser("delete", help="Delete a task and all its local data, including the audit trail")
    delete.add_argument("task_id")
    delete.add_argument("--confirm", action="store_true", help="Required: deletion is irreversible")

    dump = sub.add_parser("dump", help="Export all data of one task as JSON")
    dump.add_argument("task_id")
    dump.add_argument("--output", default=None, help="Target file (default: stdout)")
    dump.add_argument("--anonymize", action="store_true", help="Strip resume summary and answer text")

    sub.add_parser("tasks", help="List local interview tasks")

    demo = sub.add_parser("demo", help="Run an offline end-to-end demo from example files")
    demo.add_argument("--source", default="examples/interview_experience.md")
    demo.add_argument("--answers", default="examples/sample_answers.json")
    demo.add_argument("--jd", default="examples/job_description.md")

    call = sub.add_parser("agent-call", help="Call the narrow Agent Tool API with JSON")
    call.add_argument("tool")
    call.add_argument("--params", default="{}")

    web = sub.add_parser("web", help="Start the local web workbench")
    web.add_argument("--host", default="127.0.0.1")
    web.add_argument("--port", type=int, default=8800)
    web.add_argument("--no-open", action="store_true", help="Do not open the browser automatically")

    suggest = sub.add_parser("suggest", help="Suggest Nowcoder interview experiences for a task")
    suggest.add_argument("task_id")

    job = sub.add_parser("job", help="Parse job-detail URLs from BOSS/Zhaopin/51job/Liepin")
    jobsub = job.add_subparsers(dest="job_command", required=True)
    jobparse = jobsub.add_parser("parse", help="Parse a job URL into task form fields")
    jobparse.add_argument("url")

    nowcoder = sub.add_parser("nowcoder", help="Collect interview experiences from Nowcoder via the dedicated browser")
    nowsub = nowcoder.add_subparsers(dest="nowcoder_command", required=True)
    nowsub.add_parser("status", help="Probe the browser runtime and Nowcoder login state")
    nowsub.add_parser("login", help="Open the Nowcoder login page for manual sign-in")
    nowsearch = nowsub.add_parser("search", help="Preview Nowcoder discussion candidates")
    nowsearch.add_argument("query")
    nowsearch.add_argument("--limit", type=int, default=5)
    nowsearch.add_argument("--page", type=int, default=1)
    nowcollect = nowsub.add_parser("collect", help="Collect user-authorized Nowcoder discussions into a task")
    nowcollect.add_argument("task_id")
    nowcollect.add_argument("--confirm", action="store_true", help="Required: records explicit user authorization")
    nowcollect.add_argument("--urls", nargs="+", default=None, help="Discussion URLs picked by the user")
    nowcollect.add_argument("--query", default=None, help="Search shortcut; picks candidates automatically")
    nowcollect.add_argument("--limit", type=int, default=5)
    nowcollect.add_argument("--pages", default="1", help="Comma-separated search pages for --query, e.g. 1,2")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    db_path = Path(args.db) if args.db else default_db_path(Path.cwd())

    if args.command == "agent-call":
        try:
            params = json.loads(args.params)
            if not isinstance(params, dict):
                raise ValueError("--params must be a JSON object")
            _json(run_json_call(db_path, args.tool, params))
            return 0
        except Exception as exc:
            _json({"ok": False, "error": str(exc)})
            return 2

    workflow = InterviewWorkflow(db_path)
    try:
        if args.command == "init":
            _json({"ok": True, "database": str(workflow.db.path)})
        elif args.command == "create":
            task = workflow.create_task(
                target_role=args.role,
                jd=args.jd,
                company=args.company,
                city=args.city,
                level=args.level,
                resume_summary=args.resume_summary,
                difficulty=args.difficulty,
                question_count=args.questions,
            )
            _json(task)
        elif args.command == "import":
            task_id = _task_id(args.task_id)
            entries = [{"path": path, "kind": "file_import"} for path in args.paths]
            _json(workflow.import_sources(task_id, entries))
        elif args.command == "prepare":
            _json(workflow.prepare_blueprint(_task_id(args.task_id)))
        elif args.command == "blueprint":
            _json(workflow.db.get_questions(_task_id(args.task_id)))
        elif args.command == "approve":
            _json(workflow.approve_blueprint(_task_id(args.task_id)))
        elif args.command == "next":
            _json(workflow.next_question(_task_id(args.task_id)))
        elif args.command == "answer":
            text = args.text if args.text is not None else sys.stdin.read()
            _json(workflow.submit_answer(_task_id(args.task_id), text))
        elif args.command == "skip":
            _json(workflow.skip_question(_task_id(args.task_id)))
        elif args.command == "interview":
            task_id = _task_id(args.task_id)
            while True:
                try:
                    question = workflow.next_question(task_id)
                except Exception:
                    break
                print(f"\n[{question['ordinal']}] {question['prompt']}")
                text = input("回答（输入 :skip 跳过，:finish 结束）> ").strip()
                if text == ":finish":
                    break
                if text == ":skip":
                    workflow.skip_question(task_id)
                else:
                    _json(workflow.submit_answer(task_id, text))
            _json(workflow.finish(task_id))
        elif args.command == "finish":
            _json(workflow.finish(_task_id(args.task_id), complete=args.complete))
        elif args.command == "report":
            _json(workflow.db.get_report(_task_id(args.task_id)))
        elif args.command == "export":
            _json({"path": str(workflow.export_report(_task_id(args.task_id), args.output))})
        elif args.command == "backup":
            target = Path(args.output) if args.output else default_backup_path(Path.cwd())
            _json({"ok": True, "path": str(workflow.db.backup_to(target))})
        elif args.command == "delete":
            if not args.confirm:
                _json(
                    {
                        "ok": False,
                        "error": "--confirm is required; deletion is irreversible",
                        "error_type": "confirmation_required",
                    }
                )
                return 2
            with workflow.db.transaction():
                counts = workflow.db.delete_task(_task_id(args.task_id))
            _json({"ok": True, "deleted": counts})
        elif args.command == "dump":
            data = workflow.export_task_data(_task_id(args.task_id), anonymize=args.anonymize)
            if args.output:
                output = Path(args.output)
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(
                    json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
                )
                _json({"ok": True, "path": str(output), "anonymized": args.anonymize})
            else:
                _json(data)
        elif args.command == "tasks":
            _json(workflow.db.list_tasks())
        elif args.command == "suggest":
            service = NowcoderCollectionService(workflow)
            try:
                _json({"ok": True, **service.suggest_experiences(_task_id(args.task_id))})
                return 0
            except Exception as exc:
                _json(browser_error_payload(exc))
                return 2
            finally:
                service.close()
        elif args.command == "job":
            from dataclasses import asdict

            from .connectors.jobs import job_error_payload, parse_job_url

            try:
                if args.job_command == "parse":
                    _json({"ok": True, "posting": asdict(parse_job_url(args.url))})
                    return 0
                raise ValueError(f"Unknown job command: {args.job_command}")
            except Exception as exc:
                _json(job_error_payload(exc))
                return 2
        elif args.command == "web":
            from .web.server import run_server

            workflow.close()
            run_server(host=args.host, port=args.port, open_browser=not args.no_open)
            return 0
        elif args.command == "nowcoder":
            service = NowcoderCollectionService(workflow)
            try:
                if args.nowcoder_command == "status":
                    _json(service.status())
                    return 0
                if args.nowcoder_command == "login":
                    # Leave the login tab open: the user signs in after this command exits.
                    _json({"ok": True, **service.open_login()})
                    return 0
                if args.nowcoder_command == "search":
                    _json(service.search(args.query, limit=args.limit, page=args.page))
                    return 0
                if args.nowcoder_command == "collect":
                    if not args.confirm:
                        _json(
                            {
                                "ok": False,
                                "error": "confirm=true is required after the user authorizes collection",
                                "error_type": "confirmation_required",
                                "next_action": "Show the user the intended query/URLs, then repeat with --confirm",
                            }
                        )
                        return 2
                    pages = tuple(int(x) for x in str(args.pages).split(",") if x.strip()) or (1,)
                    _json(
                        service.collect(
                            args.task_id,
                            urls=args.urls,
                            query=args.query,
                            limit=args.limit,
                            pages=pages,
                        )
                    )
                    return 0
                raise ValueError(f"Unknown nowcoder command: {args.nowcoder_command}")
            except Exception as exc:
                _json(browser_error_payload(exc))
                return 2
            finally:
                if args.nowcoder_command != "login":
                    service.close()
        elif args.command == "demo":
            jd = Path(args.jd).read_text(encoding="utf-8")
            answers = json.loads(Path(args.answers).read_text(encoding="utf-8"))
            if isinstance(answers, dict):
                answers = answers.get("answers", [])
            if not isinstance(answers, list):
                raise ValueError("Sample answers must be a JSON list")
            task = workflow.create_task(
                target_role="后端工程师",
                company="示例科技",
                jd=jd,
                question_count=min(5, max(3, len(answers))),
                difficulty="medium",
            )
            workflow.import_sources(task["id"], [{"path": args.source, "kind": "file_import"}])
            workflow.prepare_blueprint(task["id"])
            workflow.approve_blueprint(task["id"])
            for answer in answers:
                workflow.submit_answer(task["id"], str(answer))
            while True:
                try:
                    workflow.skip_question(task["id"])
                except Exception:
                    break
            workflow.finish(task["id"], complete=True)
            report_path = workflow.export_report(task["id"])
            _json({"ok": True, "task_id": task["id"], "report": str(report_path)})
        return 0
    except Exception as exc:
        _json({"ok": False, "error": str(exc)})
        return 2
    finally:
        workflow.close()


if __name__ == "__main__":
    raise SystemExit(main())

