# Website Audit Tool

A lightweight, AI-powered single-page audit tool built for the EIGHT25MEDIA assignment. It extracts deterministic factual metrics from a URL, then uses Gemini structured outputs to generate grounded insights and prioritized recommendations.

## Quick Start

### Prerequisites

- Python 3.9+
- Gemini API key (from [Google AI Studio](https://aistudio.google.com/apikey))

### Setup

```bash
cd website-audit-tool
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set GEMINI_API_KEY
```

### Run (Web UI)

```bash
uvicorn app.main:app --reload --port 8000
```

Open [http://localhost:8000](http://localhost:8000), enter a URL, and click **Analyze Page**.

### Run (CLI)

```bash
# Full audit (metrics + AI)
python audit_cli.py https://example.com

# JSON output
python audit_cli.py https://example.com --json

# Metrics only (no API key needed)
python audit_cli.py https://example.com --metrics-only
```

### API

```bash
curl -X POST http://localhost:8000/api/audit \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}'
```

View recent prompt logs:

```bash
curl http://localhost:8000/api/prompt-logs?limit=5
```

---

## Architecture Overview

```
┌─────────────┐     POST /api/audit      ┌──────────────────┐
│  Web UI     │ ───────────────────────► │   FastAPI App    │
│  (static/)  │ ◄─────────────────────── │   app/main.py    │
└─────────────┘     JSON response        └────────┬─────────┘
                                                   │
                     ┌─────────────────────────────┼─────────────────────────────┐
                     ▼                             ▼                             ▼
              ┌─────────────┐              ┌──────────────┐              ┌──────────────┐
              │  Scraper    │              │ AI Analyzer  │              │ Prompt Logger│
              │ scraper.py  │              │ai_analyzer.py│              │prompt_logger │
              │ (httpx+BS4) │              │ (Gemini API) │              │   logs/      │
              └─────────────┘              └──────────────┘              └──────────────┘
                     │                             │
                     ▼                             ▼
              FactualMetrics               AIAnalysis (Pydantic)
              (deterministic)                (structured JSON)
```

### Layer separation

| Layer | Module | Responsibility |
|-------|--------|----------------|
| **Scraping** | `app/scraper.py` | Fetch HTML, parse DOM, compute metrics — zero AI |
| **AI** | `app/ai_analyzer.py` | Send structured metrics + content to model; parse response |
| **Prompts** | `app/prompts.py` | System/user prompt templates (version-controlled) |
| **Logging** | `app/prompt_logger.py` | Persist full prompt traces for evaluation |
| **Models** | `app/models.py` | Pydantic schemas for metrics, analysis, and API contracts |
| **UI** | `static/` | Display factual metrics and AI sections separately |

---

## Factual Metrics (Deterministic)

Extracted without AI:

- Total word count (visible text, scripts/styles stripped)
- Heading counts (H1–H3)
- CTA count (buttons + action-oriented links via class/text heuristics)
- Internal vs external links
- Image count and % missing alt text
- Meta title and meta description (with character lengths)

These appear in the UI under **Factual Metrics** with a green "Deterministic" badge.

---

## AI Design Decisions

### 1. Ground the model in structured data first

The user prompt embeds metrics as JSON **before** page content. The system prompt explicitly forbids inventing data and requires every insight to cite extracted numbers.

### 2. Structured outputs via Pydantic

Gemini's OpenAI-compatible `beta.chat.completions.parse` with `response_format=AIAnalysis` enforces:

- Five insight categories (SEO, messaging, CTAs, content depth, UX)
- Rating enum per category
- Evidence arrays referencing metrics
- 3–5 prioritized recommendations with `metric_references`

This avoids fragile free-text parsing and keeps the API response predictable.

### 3. Low temperature (0.3)

Reduces hallucination while allowing nuanced copy recommendations.

### 4. Content truncation (12k chars)

Full page text is summarized (headings + main body) to stay within context limits and control cost. Metrics remain complete regardless of truncation.

### 5. Prompt logging

Every audit writes a JSON log to `logs/` containing system prompt, user prompt, structured input preview, raw model output, and parsed result. See `logs/EXAMPLE_sample_prompt_log.json` for format.

---

## Trade-offs

| Decision | Rationale | Limitation |
|----------|-----------|------------|
| Server-side fetch only | Simple, no CORS issues | Cannot audit pages behind auth or heavy JS SPAs |
| Heuristic CTA detection | Fast, no ML dependency | May miss custom components or over-count styled links |
| Single-page only | Matches assignment scope | No site-wide SEO or internal linking analysis |
| `gemini-2.5-flash-lite` default | Cost-effective, generous free tier | Less nuanced than larger models |
| No caching | Simpler architecture | Repeated audits re-fetch and re-call the API |
| BeautifulSoup + lxml | Reliable HTML parsing | Does not execute JavaScript |

---

## What I Would Improve With More Time

1. **Headless browser (Playwright)** — Render JS-heavy sites (React/Next.js) before extraction.
2. **Lighthouse integration** — Add performance, accessibility, and Core Web Vitals as factual metrics.
3. **Caching layer** — Redis TTL cache keyed by URL hash to reduce duplicate API costs.
4. **Multi-model support** — Fallback chain or model routing based on page complexity.
5. **Export** — PDF/Markdown report generation for client deliverables.
6. **Evaluation suite** — Golden-set of pages with expected metric ranges and insight quality scoring.
7. **Deployment** — Docker + Railway/Fly.io with secrets management.

---

## Project Structure

```
website-audit-tool/
├── app/
│   ├── main.py           # FastAPI routes
│   ├── scraper.py        # HTML fetch + metric extraction
│   ├── ai_analyzer.py    # Gemini orchestration
│   ├── prompts.py        # Prompt templates
│   ├── prompt_logger.py  # Trace persistence
│   ├── models.py         # Pydantic schemas
│   └── config.py         # Settings from .env
├── static/               # Web UI
├── examples/             # Sample prompt log (deliverable)
├── logs/                 # Live prompt traces (gitignored)
├── audit_cli.py          # CLI entry point
├── requirements.txt
├── .env.example
└── README.md
```

---

## Prompt Logs Deliverable

Prompt logs are written automatically when `SAVE_PROMPT_LOGS=true` (default). Each file includes:

- `system_prompt` — full system instructions
- `user_prompt` — constructed prompt with metrics JSON and content extract
- `structured_input` — metadata sent to the model
- `raw_model_output` — model response before UI formatting
- `parsed_output` — validated Pydantic result

Example: [`examples/sample_prompt_log.json`](examples/sample_prompt_log.json)

Live logs are also accessible via `GET /api/prompt-logs`.

---

## License

MIT — built as a technical assignment demo.
