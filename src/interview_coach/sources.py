"""Local interview-experience importers and conservative text extraction."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any


SUPPORTED_SUFFIXES = {".txt", ".md", ".markdown", ".json", ".csv"}


def normalize_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def content_hash(text: str) -> str:
    normalized = normalize_text(text).lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def quality_score(raw_text: str, published_at: str = "") -> float:
    text = normalize_text(raw_text)
    if not text:
        return 0.0
    question_count = len(re.findall(r"[?？]", text)) + len(
        re.findall(r"(?im)^\s*(?:q\s*\d+\s*[.:：、]|[-*]\s*(?:问|问题)\s*[：:])", text)
    )
    score = 0.25 + min(len(text) / 4000, 0.35) + min(question_count / 10, 0.30)
    if published_at:
        score += 0.05
    return round(min(score, 1.0), 3)


def source_from_text(
    task_id: str,
    text: str,
    *,
    title: str,
    kind: str = "manual",
    canonical_url: str = "",
    published_at: str = "",
    rights_note: str = "User-provided local text; retained locally.",
) -> dict[str, Any]:
    normalized = normalize_text(text)
    if not normalized:
        raise ValueError("Source text is empty")
    if len(normalized) > 200_000:
        raise ValueError("Source text exceeds 200,000 characters")
    return {
        "task_id": task_id,
        "kind": kind,
        "canonical_url": canonical_url.strip()[:2000],
        "title": normalize_text(title)[:300] or "Untitled source",
        "published_at": published_at.strip()[:40],
        "content_hash": content_hash(normalized),
        "raw_text": normalized,
        "quality_score": quality_score(normalized, published_at),
        "rights_note": rights_note[:500],
    }


def read_local_file(path: str | Path) -> tuple[str, str]:
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise FileNotFoundError(file_path)
    if file_path.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise ValueError(
            f"Unsupported source format: {file_path.suffix}. Use TXT, Markdown, JSON or CSV."
        )
    raw = file_path.read_text(encoding="utf-8-sig")
    return raw, file_path.name


def _excerpt(text: str, start: int, end: int, radius: int = 160) -> str:
    left = max(0, start - radius)
    right = min(len(text), end + radius)
    return normalize_text(text[left:right])


def heuristic_extract_experiences(raw_text: str, source_id: str) -> list[dict[str, Any]]:
    """Extract explicit questions only; never invent candidate answers."""

    text = normalize_text(raw_text)
    results: list[dict[str, Any]] = []

    # Structured source files may already contain interview experiences.
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            for item in parsed:
                if not isinstance(item, dict) or not normalize_text(str(item.get("question", ""))):
                    continue
                results.append(
                    {
                        "source_id": source_id,
                        "company": str(item.get("company", ""))[:120],
                        "target_role": str(item.get("target_role", ""))[:160],
                        "round": str(item.get("round", ""))[:120],
                        "question": normalize_text(str(item["question"]))[:1000],
                        "topics": [str(x)[:80] for x in item.get("topics", [])][:8],
                        "difficulty": str(item.get("difficulty", "medium"))[:20],
                        "expected_signals": [
                            str(x)[:160] for x in item.get("expected_signals", [])
                        ][:12],
                        "evidence": normalize_text(str(item.get("evidence", item["question"])))[:1000],
                        "evidence_strength": "strong"
                        if normalize_text(str(item.get("evidence", "")))
                        else "weak",
                    }
                )
    except (json.JSONDecodeError, TypeError):
        pass

    if results:
        return results[:50]

    explicit_patterns = (
        re.compile(r"(?im)^\s*(?:q\s*\d+\s*[.:：、]|[-*]\s*(?:问|问题)\s*[：:])\s*(.+)$"),
        re.compile(r"(?im)^\s*问[：:]\s*(.+)$"),
    )
    spans: list[tuple[int, int, str]] = []
    for pattern in explicit_patterns:
        for match in pattern.finditer(text):
            question = normalize_text(match.group(1))
            if question:
                spans.append((match.start(1), match.end(1), question[:1000]))

    if not spans:
        for match in re.finditer(r"[^\n。！!?？]{4,240}[?？]", text):
            question = normalize_text(match.group(0))
            if question:
                spans.append((match.start(), match.end(), question[:1000]))

    seen: set[str] = set()
    for start, end, question in spans:
        key = question.lower()
        if key in seen:
            continue
        seen.add(key)
        difficulty = "hard" if any(k in question for k in ("设计", "权衡", "取舍", "scale", "高并发")) else "medium"
        results.append(
            {
                "source_id": source_id,
                "company": "",
                "target_role": "",
                "round": "",
                "question": question,
                "topics": [],
                "difficulty": difficulty,
                "expected_signals": [],
                "evidence": _excerpt(text, start, end),
                "evidence_strength": "strong" if "?" in question or "？" in question else "weak",
            }
        )
        if len(results) >= 50:
            break
    return results

