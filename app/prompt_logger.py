"""Persist prompt traces for transparency and evaluation."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings
from app.models import PromptLogEntry


def _logs_dir() -> Path:
    path = Path(settings.logs_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_prompt_log(entry: PromptLogEntry) -> str:
    log_path = _logs_dir() / f"{entry.log_id}.json"
    log_path.write_text(entry.model_dump_json(indent=2), encoding="utf-8")
    return entry.log_id


def create_log_entry(
    *,
    url: str,
    system_prompt: str,
    user_prompt: str,
    structured_input: dict,
    raw_model_output: str,
    parsed_output: dict | None,
    model: str,
) -> PromptLogEntry:
    log_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid.uuid4().hex[:8]
    return PromptLogEntry(
        timestamp=datetime.now(timezone.utc).isoformat(),
        log_id=log_id,
        url=url,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        structured_input=structured_input,
        raw_model_output=raw_model_output,
        parsed_output=parsed_output,
        model=model,
    )


def list_recent_logs(limit: int = 20) -> list[dict]:
    logs_path = _logs_dir()
    files = sorted(logs_path.glob("*.json"), reverse=True)[:limit]
    results = []
    for f in files:
        try:
            results.append(json.loads(f.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            continue
    return results
