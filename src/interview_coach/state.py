"""Deterministic state machines for interview tasks and questions."""

from __future__ import annotations

from dataclasses import dataclass


TASK_TRANSITIONS = {
    "draft": {"sourcing", "blueprint_ready", "cancelled"},
    "sourcing": {"sources_ready", "failed", "cancelled"},
    "sources_ready": {"blueprint_ready", "failed", "cancelled"},
    "blueprint_ready": {"interviewing", "cancelled"},
    "interviewing": {"paused", "report_generating", "aborted", "failed"},
    "paused": {"interviewing", "aborted", "cancelled"},
    "report_generating": {"report_ready", "failed"},
    "report_ready": {"completed", "interviewing"},
    "report_failed": {"report_generating", "aborted"},
    "completed": set(),
    "cancelled": set(),
    "aborted": set(),
    "failed": {"draft", "sourcing", "report_generating"},
}


QUESTION_TRANSITIONS = {
    "pending": {"asked", "skipped", "abandoned"},
    "asked": {"answered", "skipped", "abandoned"},
    "answered": {"evaluated", "answered"},
    "evaluated": {"reviewed"},
    "reviewed": set(),
    "skipped": set(),
    "abandoned": set(),
}


class InvalidTransition(ValueError):
    """Raised when a workflow tries an unsupported state change."""


@dataclass(frozen=True)
class TransitionResult:
    entity: str
    from_status: str
    to_status: str


def require_task_transition(current: str, target: str) -> TransitionResult:
    allowed = TASK_TRANSITIONS.get(current)
    if allowed is None:
        raise InvalidTransition(f"Unknown task status: {current}")
    if target not in allowed:
        raise InvalidTransition(f"Invalid task transition: {current} -> {target}")
    return TransitionResult("task", current, target)


def require_question_transition(current: str, target: str) -> TransitionResult:
    allowed = QUESTION_TRANSITIONS.get(current)
    if allowed is None:
        raise InvalidTransition(f"Unknown question status: {current}")
    if target not in allowed:
        raise InvalidTransition(f"Invalid question transition: {current} -> {target}")
    return TransitionResult("question", current, target)


def can_finish_task(current: str, unanswered: int) -> bool:
    """A report may include skipped questions but never unsubmitted ones."""

    return current == "interviewing" and unanswered == 0

