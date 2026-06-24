#!/usr/bin/env python3
"""CLI entry point for website audits."""

from __future__ import annotations

import argparse
import json
import sys

from app.ai_analyzer import analyze_page
from app.scraper import audit_url


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit a single webpage")
    parser.add_argument("url", help="URL to audit")
    parser.add_argument("--json", action="store_true", help="Output raw JSON")
    parser.add_argument("--metrics-only", action="store_true", help="Skip AI analysis")
    args = parser.parse_args()

    try:
        metrics, content_summary = audit_url(args.url)
    except Exception as exc:
        print(f"Error fetching/parsing: {exc}", file=sys.stderr)
        return 1

    if args.metrics_only:
        print(json.dumps(metrics.model_dump(), indent=2))
        return 0

    try:
        analysis, log_id = analyze_page(metrics, content_summary)
    except Exception as exc:
        print(f"Error during AI analysis: {exc}", file=sys.stderr)
        return 1

    result = {
        "metrics": metrics.model_dump(),
        "analysis": analysis.model_dump(),
        "prompt_log_id": log_id,
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        _print_human(result)

    return 0


def _print_human(result: dict) -> None:
    m = result["metrics"]
    print(f"\n{'='*60}")
    print("FACTUAL METRICS")
    print(f"{'='*60}")
    print(f"URL:          {m['url']}")
    print(f"Word count:   {m['word_count']}")
    print(f"Headings:     H1={m['headings']['h1']} H2={m['headings']['h2']} H3={m['headings']['h3']}")
    print(f"CTAs:         {m['cta_count']} ({', '.join(m['cta_examples'][:5]) or 'none'})")
    print(f"Links:        {m['links']['internal']} internal, {m['links']['external']} external")
    print(f"Images:       {m['images']['total']} total, {m['images']['missing_alt']} missing alt ({m['images']['missing_alt_percent']}%)")
    print(f"Meta title:   {m['meta']['title'] or 'MISSING'} ({m['meta']['title_length']} chars)")
    print(f"Meta desc:    {m['meta']['description'] or 'MISSING'} ({m['meta']['description_length']} chars)")

    print(f"\n{'='*60}")
    print("AI INSIGHTS")
    print(f"{'='*60}")
    for ins in result["analysis"]["insights"]:
        print(f"\n[{ins['category'].upper()}] — {ins['rating']}")
        print(ins["summary"])
        for ev in ins.get("evidence", []):
            print(f"  • {ev}")

    print(f"\n{'='*60}")
    print("RECOMMENDATIONS")
    print(f"{'='*60}")
    for rec in sorted(result["analysis"]["recommendations"], key=lambda r: r["priority"]):
        print(f"\n#{rec['priority']} {rec['title']}")
        print(f"  Action: {rec['action']}")
        print(f"  Why:    {rec['reasoning']}")

    if result.get("prompt_log_id"):
        print(f"\nPrompt log: logs/{result['prompt_log_id']}.json")


if __name__ == "__main__":
    raise SystemExit(main())
