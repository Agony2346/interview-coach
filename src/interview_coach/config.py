"""Runtime configuration with local-only defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AIConfig:
    mode: str = "offline"
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    timeout_seconds: int = 45

    @classmethod
    def from_env(cls, root: Path | None = None) -> "AIConfig":
        mode = os.getenv("INTERVIEW_AI_MODE", "offline").strip().lower()
        base_url = os.getenv("INTERVIEW_AI_BASE_URL", "").strip().rstrip("/")
        api_key = os.getenv("INTERVIEW_AI_API_KEY", "").strip()
        model = os.getenv("INTERVIEW_AI_MODEL", "").strip()
        timeout = int(os.getenv("INTERVIEW_AI_TIMEOUT", "45"))
        if mode not in {"offline", "openai-compatible"}:
            raise ValueError("INTERVIEW_AI_MODE must be offline or openai-compatible")
        if mode == "openai-compatible" and (not base_url or not api_key or not model):
            raise ValueError(
                "INTERVIEW_AI_BASE_URL, INTERVIEW_AI_API_KEY and INTERVIEW_AI_MODEL are required"
            )
        return cls(mode, base_url, api_key, model, timeout)


def default_db_path(root: Path | None = None) -> Path:
    base = root or Path.cwd()
    data_dir = base / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "interview_coach.db"


def default_report_dir(root: Path | None = None) -> Path:
    base = root or Path.cwd()
    path = base / "data" / "reports"
    path.mkdir(parents=True, exist_ok=True)
    return path

