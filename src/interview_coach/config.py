"""Runtime configuration with local-only defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


def _read_dotenv(root: Path | None = None) -> dict[str, str]:
    """Read key=value pairs from a local .env file; real environment variables win."""

    path = (root or Path.cwd()) / ".env"
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            values[key] = value
    return values


@dataclass(frozen=True)
class AIConfig:
    mode: str = "offline"
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    timeout_seconds: int = 45
    retries: int = 2
    retry_delay_seconds: float = 1.0

    @classmethod
    def from_env(cls, root: Path | None = None) -> "AIConfig":
        env = {**_read_dotenv(root), **os.environ}
        mode = env.get("INTERVIEW_AI_MODE", "offline").strip().lower()
        base_url = env.get("INTERVIEW_AI_BASE_URL", "").strip().rstrip("/")
        api_key = env.get("INTERVIEW_AI_API_KEY", "").strip()
        model = env.get("INTERVIEW_AI_MODEL", "").strip()
        timeout = int(env.get("INTERVIEW_AI_TIMEOUT", "45"))
        retries = int(env.get("INTERVIEW_AI_RETRIES", "2"))
        if mode not in {"offline", "openai-compatible"}:
            raise ValueError("INTERVIEW_AI_MODE must be offline or openai-compatible")
        if mode == "openai-compatible" and (not base_url or not api_key or not model):
            raise ValueError(
                "INTERVIEW_AI_BASE_URL, INTERVIEW_AI_API_KEY and INTERVIEW_AI_MODEL are required"
            )
        return cls(mode, base_url, api_key, model, timeout, max(0, retries))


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


def default_backup_path(root: Path | None = None) -> Path:
    base = root or Path.cwd()
    path = base / "data" / "backups"
    path.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return path / f"interview_coach_{stamp}.db"


ENV_FILE_KEYS = {
    "mode": "INTERVIEW_AI_MODE",
    "base_url": "INTERVIEW_AI_BASE_URL",
    "api_key": "INTERVIEW_AI_API_KEY",
    "model": "INTERVIEW_AI_MODEL",
    "timeout_seconds": "INTERVIEW_AI_TIMEOUT",
    "retries": "INTERVIEW_AI_RETRIES",
}


def write_env(root: Path | None, updates: dict[str, str]) -> Path:
    """Update AI settings in the local .env, preserving unrelated lines."""

    path = (root or Path.cwd()) / ".env"
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []
    remaining = dict(updates)
    output: list[str] = []
    for line in lines:
        key = line.partition("=")[0].strip()
        field = next((name for name, env_key in ENV_FILE_KEYS.items() if key == env_key), None)
        if field is not None and field in remaining:
            output.append(f"{ENV_FILE_KEYS[field]}={remaining.pop(field)}")
        else:
            output.append(line)
    for field, value in remaining.items():
        output.append(f"{ENV_FILE_KEYS[field]}={value}")
    path.write_text("\n".join(output) + "\n", encoding="utf-8")
    return path

