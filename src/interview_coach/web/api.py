"""HTTP endpoint handlers over InterviewWorkflow and NowcoderCollectionService."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from ..collection import MAX_COLLECT_URLS, NowcoderCollectionService, browser_error_payload
from ..config import AIConfig, default_backup_path
from ..connectors.jobs import job_error_payload, parse_job_url
from ..state import InvalidTransition
from ..workflow import InterviewWorkflow
from .operations import OperationRunner
from .router import ApiError, Request, Response, Router


def mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}***{value[-4:]}"


def _preview_fields(body: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "target_role", "company", "city", "level", "interview_type",
        "jd", "resume_summary", "difficulty", "question_count", "language",
    }
    preview = {key: value for key, value in body.items() if key in allowed}
    errors = []
    for field in ("target_role", "jd"):
        if not str(preview.get(field, "")).strip():
            errors.append(f"{field} is required")
    try:
        count = int(preview.get("question_count", 8))
        if not 3 <= count <= 20:
            errors.append("question_count must be between 3 and 20")
    except (TypeError, ValueError):
        errors.append("question_count must be an integer")
    return {"ok": not errors, "errors": errors, "preview": preview}


def build_app(
    workflow: InterviewWorkflow,
    collection: NowcoderCollectionService,
    runner: OperationRunner,
) -> Router:
    app = Router()

    # -- reads ------------------------------------------------------------

    @app.route("GET", "/api/health")
    def health(_req: Request) -> dict[str, Any]:
        return {
            "ok": True,
            "ai_mode": workflow.ai.config.mode,
            "ai_model": workflow.ai.model_name,
            "version": "0.1.0",
        }

    @app.route("GET", "/api/state")
    def state(_req: Request) -> dict[str, Any]:
        return {
            "ok": True,
            "tasks": workflow.db.list_tasks(),
            "ops": runner.snapshot(),
            "ai": {"mode": workflow.ai.config.mode, "model": workflow.ai.model_name},
        }

    @app.route("GET", "/api/ops")
    def ops(_req: Request) -> dict[str, Any]:
        return {"ok": True, **runner.snapshot()}

    @app.route("GET", "/api/tasks/{task_id}")
    def task_detail(_req: Request, task_id: str) -> dict[str, Any]:
        task = workflow.db.get_task(task_id)
        return {"ok": True, "task": task, "counts": workflow.db.task_counts(task_id)}

    @app.route("GET", "/api/tasks/{task_id}/sources")
    def task_sources(_req: Request, task_id: str) -> dict[str, Any]:
        workflow.db.get_task(task_id)
        return {"ok": True, "sources": workflow.db.get_sources(task_id)}

    @app.route("GET", "/api/tasks/{task_id}/blueprint")
    def task_blueprint(_req: Request, task_id: str) -> dict[str, Any]:
        task = workflow.db.get_task(task_id)
        return {
            "ok": True,
            "task_status": task["status"],
            "questions": workflow.db.get_questions(task_id),
        }

    @app.route("GET", "/api/tasks/{task_id}/question")
    def task_question(_req: Request, task_id: str) -> dict[str, Any]:
        """Read-only peek at the current question; never mutates state."""

        workflow.db.get_task(task_id)
        for question in workflow.db.get_questions(task_id):
            if question["status"] in ("asked", "pending"):
                return {"ok": True, "question": question}
        return {"ok": True, "question": None}

    @app.route("GET", "/api/tasks/{task_id}/report")
    def task_report(_req: Request, task_id: str) -> dict[str, Any]:
        report = workflow.db.get_report(task_id)
        if report is None:
            raise ApiError(404, "Report is not ready", "report_not_ready")
        return {"ok": True, "report": report}

    @app.route("GET", "/api/tasks/{task_id}/report.md")
    def task_report_md(_req: Request, task_id: str) -> Response:
        path = workflow.export_report(task_id)
        return Response(path.read_bytes(), "text/markdown; charset=utf-8")

    @app.route("GET", "/api/nowcoder/status")
    def nowcoder_status(_req: Request) -> dict[str, Any]:
        try:
            return collection.status()
        except Exception as exc:  # noqa: BLE001 - probe must never crash the dashboard
            return browser_error_payload(exc)

    @app.route("GET", "/api/config/ai")
    def ai_config(_req: Request) -> dict[str, Any]:
        config: AIConfig = workflow.ai.config
        return {
            "ok": True,
            "config": {
                "mode": config.mode,
                "model": config.model,
                "base_url": config.base_url,
                "api_key_masked": mask_secret(config.api_key),
                "timeout_seconds": config.timeout_seconds,
                "retries": config.retries,
            },
        }

    # -- instant writes (confirm gates) -----------------------------------

    @app.route("POST", "/api/tasks/preview")
    def task_preview(req: Request) -> dict[str, Any]:
        return _preview_fields(req.body)

    @app.route("POST", "/api/tasks")
    def task_create(req: Request) -> dict[str, Any]:
        if req.param("confirm") is not True:
            raise ApiError(409, "confirm=true is required after the user reviews the preview", "confirmation_required")
        preview = _preview_fields(req.body)
        if not preview["ok"]:
            raise ApiError(400, "; ".join(preview["errors"]), "invalid_params")
        task = workflow.create_task(**preview["preview"])
        return {"ok": True, "task": task}

    @app.route("POST", "/api/tasks/{task_id}/blueprint/approve")
    def blueprint_approve(req: Request, task_id: str) -> dict[str, Any]:
        if req.param("confirm") is not True:
            raise ApiError(409, "confirm=true is required after the user approves the blueprint", "confirmation_required")
        return {"ok": True, "question": workflow.approve_blueprint(task_id)}

    @app.route("POST", "/api/tasks/{task_id}/skip")
    def question_skip(_req: Request, task_id: str) -> dict[str, Any]:
        return {"ok": True, **workflow.skip_question(task_id)}

    @app.route("POST", "/api/tasks/{task_id}/delete")
    def task_delete(req: Request, task_id: str) -> dict[str, Any]:
        if req.param("ack") != "DELETE":
            raise ApiError(409, 'Deletion requires ack: "DELETE"', "confirmation_required")
        with workflow.db.transaction():
            counts = workflow.db.delete_task(task_id)
        return {"ok": True, "deleted": counts}

    @app.route("POST", "/api/backup")
    def backup(_req: Request) -> dict[str, Any]:
        target = workflow.db.backup_to(default_backup_path(workflow.root))
        return {"ok": True, "path": str(target)}

    @app.route("POST", "/api/tasks/{task_id}/export")
    def task_export(req: Request, task_id: str) -> dict[str, Any]:
        data = workflow.export_task_data(task_id, anonymize=bool(req.param("anonymize", False)))
        return {"ok": True, **data}

    @app.route("POST", "/api/nowcoder/login")
    def nowcoder_login(_req: Request) -> dict[str, Any]:
        try:
            return {"ok": True, **collection.open_login()}
        except Exception as exc:  # noqa: BLE001 - mapped to structured error
            payload = browser_error_payload(exc)
            raise ApiError(502, payload.get("error", str(exc)), payload.get("error_type", "nowcoder_error"), **{
                key: value for key, value in payload.items() if key in ("login_url", "hint")
            }) from exc

    @app.route("POST", "/api/jobs/parse")
    def job_parse(req: Request) -> dict[str, Any]:
        url = str(req.param("url", "") or "").strip()
        if not url:
            raise ApiError(400, "url is required", "invalid_params")
        try:
            posting = parse_job_url(url)
        except Exception as exc:  # noqa: BLE001 - mapped to structured error
            payload = job_error_payload(exc)
            raise ApiError(
                400 if payload.get("error_type") == "invalid_url" else 502,
                payload.get("error", str(exc)),
                payload.get("error_type", "unexpected_error"),
                **{key: value for key, value in payload.items() if key in ("hint",)},
            ) from exc
        return {"ok": True, "posting": asdict(posting)}

    # -- long operations ---------------------------------------------------

    def _start(kind: str, summary: dict[str, Any], fn) -> dict[str, Any]:
        try:
            snapshot = runner.start(kind, fn, summary=summary)
        except ApiError:
            raise
        return {"ok": True, "op": snapshot}

    @app.route("POST", "/api/ops/import")
    def op_import(req: Request) -> dict[str, Any]:
        task_id = str(req.param("task_id", ""))
        entries = req.param("sources") or req.param("entries") or []
        if not isinstance(entries, list) or not entries:
            raise ApiError(400, "sources must be a non-empty list", "invalid_params")
        workflow.db.get_task(task_id)
        return _start(
            "import",
            {"task_id": task_id, "count": len(entries)},
            lambda cancel: {"saved": workflow.import_sources(task_id, entries)},
        )

    @app.route("POST", "/api/ops/nowcoder-collect")
    def op_nowcoder_collect(req: Request) -> dict[str, Any]:
        if req.param("confirm") is not True:
            raise ApiError(409, "confirm=true is required after the user authorizes collection", "confirmation_required")
        task_id = str(req.param("task_id", ""))
        urls = req.param("urls")
        query = req.param("query")
        if bool(urls) == bool(query):
            raise ApiError(400, "Provide exactly one of urls or query", "invalid_params")
        if isinstance(urls, list) and len(urls) > MAX_COLLECT_URLS:
            raise ApiError(400, f"urls exceeds {MAX_COLLECT_URLS}", "invalid_params")
        workflow.db.get_task(task_id)
        return _start(
            "nowcoder-collect",
            {"task_id": task_id, "urls": urls, "query": query},
            lambda cancel: collection.collect(
                task_id,
                urls=[str(x) for x in urls] if isinstance(urls, list) else None,
                query=str(query) if query else None,
                limit=int(req.param("limit", 5)),
                pages=tuple(int(x) for x in req.param("pages", [1])) or (1,),
                cancel_check=cancel.is_set,
            ),
        )

    @app.route("POST", "/api/ops/prepare")
    def op_prepare(req: Request) -> dict[str, Any]:
        task_id = str(req.param("task_id", ""))
        workflow.db.get_task(task_id)
        return _start(
            "prepare",
            {"task_id": task_id},
            lambda cancel: workflow.prepare_blueprint(task_id),
        )

    @app.route("POST", "/api/ops/suggest")
    def op_suggest(req: Request) -> dict[str, Any]:
        task_id = str(req.param("task_id", ""))
        workflow.db.get_task(task_id)
        return _start(
            "suggest",
            {"task_id": task_id},
            lambda cancel: collection.suggest_experiences(task_id),
        )

    @app.route("POST", "/api/ops/smart-prepare")
    def op_smart_prepare(req: Request) -> dict[str, Any]:
        if req.param("confirm") is not True:
            raise ApiError(
                409,
                "confirm=true is required after the user reviews the suggested candidates",
                "confirmation_required",
            )
        task_id = str(req.param("task_id", ""))
        urls = req.param("urls")
        if not isinstance(urls, list) or not urls:
            raise ApiError(400, "urls must be a non-empty list", "invalid_params")
        if len(urls) > MAX_COLLECT_URLS:
            raise ApiError(400, f"urls exceeds {MAX_COLLECT_URLS}", "invalid_params")
        workflow.db.get_task(task_id)

        def run(cancel: Any) -> dict[str, Any]:
            collect_result = collection.collect(task_id, urls=[str(url) for url in urls])
            try:
                prepared = workflow.prepare_blueprint(task_id)
            except Exception as exc:  # noqa: BLE001 - stage-aware recovery message
                raise RuntimeError(
                    f"题单生成失败（面经已入库，可单独重试『生成题单』）：{exc}"
                ) from exc
            return {
                "collect": collect_result,
                "prepare": {
                    "question_count": len(prepared["questions"]),
                    "ai_used": prepared["ai_used"],
                },
            }

        return _start("smart_prepare", {"task_id": task_id, "count": len(urls)}, run)

    @app.route("POST", "/api/ops/answer")
    def op_answer(req: Request) -> dict[str, Any]:
        task_id = str(req.param("task_id", ""))
        text = str(req.param("text", "") or "")
        if not text.strip():
            raise ApiError(400, "answer text must not be empty; use skip instead", "invalid_params")
        if len(text) > 20_000:
            raise ApiError(400, "answer exceeds 20,000 characters", "invalid_params")
        workflow.db.get_task(task_id)
        return _start(
            "answer",
            {"task_id": task_id, "length": len(text)},
            lambda cancel: workflow.submit_answer(task_id, text),
        )

    @app.route("POST", "/api/ops/finish")
    def op_finish(req: Request) -> dict[str, Any]:
        task_id = str(req.param("task_id", ""))
        complete = bool(req.param("complete", False))
        workflow.db.get_task(task_id)
        return _start(
            "finish",
            {"task_id": task_id},
            lambda cancel: workflow.finish(task_id, complete=complete),
        )

    @app.route("POST", "/api/ops/cancel")
    def op_cancel(_req: Request) -> dict[str, Any]:
        return runner.cancel()

    return app
