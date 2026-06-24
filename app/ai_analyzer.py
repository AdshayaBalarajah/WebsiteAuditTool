"""AI analysis layer — structured outputs grounded in scraped metrics."""

from __future__ import annotations

import json

from openai import OpenAI

from app.config import settings
from app.models import AIAnalysis, FactualMetrics, PromptLogEntry
from app.prompt_logger import create_log_entry, save_prompt_log
from app.prompts import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE


def _build_structured_input(metrics: FactualMetrics, content_summary: str) -> dict:
    return {
        "metrics": metrics.model_dump(),
        "content_summary_chars": len(content_summary),
        "content_summary_preview": content_summary[:500] + ("..." if len(content_summary) > 500 else ""),
    }


def _build_user_prompt(metrics: FactualMetrics, content_summary: str) -> str:
    metrics_json = json.dumps(metrics.model_dump(), indent=2)
    return USER_PROMPT_TEMPLATE.format(
        url=metrics.url,
        metrics_json=metrics_json,
        content_summary=content_summary,
    )


def analyze_page(
    metrics: FactualMetrics,
    content_summary: str,
) -> tuple[AIAnalysis, str | None]:
    """
    Run AI analysis on extracted metrics and content.
    Returns (analysis, prompt_log_id).
    """
    if not settings.gemini_api_key:
        raise ValueError(
            "GEMINI_API_KEY is not set. Copy .env.example to .env and add your API key."
        )

    client = OpenAI(
        api_key=settings.gemini_api_key,
        base_url=settings.gemini_base_url,
    )
    user_prompt = _build_user_prompt(metrics, content_summary)
    structured_input = _build_structured_input(metrics, content_summary)

    response = client.beta.chat.completions.parse(
        model=settings.gemini_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        response_format=AIAnalysis,
        temperature=0.3,
    )

    message = response.choices[0].message
    raw_output = message.content or json.dumps(message.parsed.model_dump() if message.parsed else {})
    analysis = message.parsed

    if analysis is None:
        raise ValueError("Model did not return a valid structured analysis.")

    # Sort recommendations by priority
    analysis.recommendations.sort(key=lambda r: r.priority)

    log_id: str | None = None
    if settings.save_prompt_logs:
        entry: PromptLogEntry = create_log_entry(
            url=metrics.url,
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
            structured_input=structured_input,
            raw_model_output=raw_output,
            parsed_output=analysis.model_dump(),
            model=settings.gemini_model,
        )
        log_id = save_prompt_log(entry)

    return analysis, log_id
