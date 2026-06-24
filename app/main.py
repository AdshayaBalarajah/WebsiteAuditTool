"""Website Audit Tool — FastAPI application."""

from __future__ import annotations

from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.ai_analyzer import analyze_page
from app.config import settings
from app.models import AuditRequest, AuditResponse
from app.prompt_logger import list_recent_logs
from app.scraper import audit_url

app = FastAPI(
    title="Website Audit Tool",
    description="AI-powered single-page audit for SEO, content, CTAs, and UX.",
    version="1.0.0",
)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
async def health():
    return {"status": "ok", "model": settings.gemini_model}


@app.post("/api/audit", response_model=AuditResponse)
async def run_audit(request: AuditRequest):
    url = str(request.url)

    try:
        metrics, content_summary = audit_url(url, timeout=settings.request_timeout_seconds)
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to fetch URL (HTTP {exc.response.status_code})",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch URL: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Scraping failed: {exc}") from exc

    try:
        analysis, log_id = analyze_page(metrics, content_summary)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"AI analysis failed: {exc}") from exc

    return AuditResponse(metrics=metrics, analysis=analysis, prompt_log_id=log_id)


@app.get("/api/prompt-logs")
async def get_prompt_logs(limit: int = 10):
    return {"logs": list_recent_logs(limit=min(limit, 50))}
