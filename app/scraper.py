"""Deterministic page scraping and metric extraction — no AI involved."""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup, NavigableString, Tag

from app.models import FactualMetrics, HeadingCounts, ImageMetrics, LinkCounts, MetaTags

# Patterns that suggest a primary action / CTA
CTA_CLASS_PATTERNS = re.compile(
    r"\b(btn|button|cta|call-to-action|primary|submit|get-started|sign-up|signup|"
    r"learn-more|contact|buy|shop|download|register|subscribe)\b",
    re.I,
)
CTA_TEXT_PATTERNS = re.compile(
    r"^(get started|sign up|sign-up|contact us|learn more|buy now|shop now|"
    r"download|subscribe|register|book a demo|request a quote|try free|start free|"
    r"join now|get a quote|schedule|call now|apply now)\b",
    re.I,
)

SKIP_LINK_SCHEMES = ("mailto:", "tel:", "javascript:", "#")


def fetch_page(url: str, timeout: int = 15) -> tuple[str, str]:
    """Fetch HTML and final URL after redirects."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; WebsiteAuditTool/1.0; "
            "+https://github.com/eight25media/audit-tool)"
        ),
        "Accept": "text/html,application/xhtml+xml",
    }
    with httpx.Client(follow_redirects=True, timeout=timeout, headers=headers) as client:
        response = client.get(url)
        response.raise_for_status()
        return response.text, str(response.url)


def _visible_text(element: Tag) -> str:
    """Extract visible text, skipping script/style/noscript."""
    for tag in element.find_all(["script", "style", "noscript", "svg"]):
        tag.decompose()
    text = element.get_text(separator=" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def _word_count(text: str) -> int:
    words = re.findall(r"\b[\w'-]+\b", text, re.UNICODE)
    return len(words)


def _count_headings(soup: BeautifulSoup) -> HeadingCounts:
    return HeadingCounts(
        h1=len(soup.find_all("h1")),
        h2=len(soup.find_all("h2")),
        h3=len(soup.find_all("h3")),
    )


def _is_internal(href: str, page_netloc: str) -> bool | None:
    """Return True/False for internal/external, None if not a countable link."""
    if not href or href.startswith(SKIP_LINK_SCHEMES):
        return None
    parsed = urlparse(href)
    if not parsed.netloc:
        return True
    # Strip www. for comparison
    link_host = parsed.netloc.lower().removeprefix("www.")
    page_host = page_netloc.lower().removeprefix("www.")
    return link_host == page_host


def _count_links(soup: BeautifulSoup, base_url: str) -> LinkCounts:
    page_netloc = urlparse(base_url).netloc
    internal = external = 0
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        result = _is_internal(href, page_netloc)
        if result is True:
            internal += 1
        elif result is False:
            external += 1
    return LinkCounts(internal=internal, external=external)


def _is_cta(element: Tag) -> bool:
    if element.name == "button":
        return True
    if element.name == "input" and element.get("type") in ("submit", "button"):
        return True
    if element.name != "a":
        return False

    classes = " ".join(element.get("class", []))
    role = element.get("role", "")
    if CTA_CLASS_PATTERNS.search(classes) or role == "button":
        return True

    text = element.get_text(strip=True)
    if text and CTA_TEXT_PATTERNS.match(text):
        return True
    return False


def _extract_ctas(soup: BeautifulSoup) -> tuple[int, list[str]]:
    seen: set[str] = set()
    examples: list[str] = []

    candidates = soup.find_all(["a", "button", "input"])
    for el in candidates:
        if not _is_cta(el):
            continue
        label = el.get("value") if el.name == "input" else el.get_text(strip=True)
        label = re.sub(r"\s+", " ", label or "").strip()[:80]
        if not label:
            label = el.get("aria-label", "").strip()[:80]
        if not label:
            continue
        key = label.lower()
        if key not in seen:
            seen.add(key)
            examples.append(label)

    return len(seen), examples[:10]


def _image_metrics(soup: BeautifulSoup) -> ImageMetrics:
    images = soup.find_all("img")
    total = len(images)
    if total == 0:
        return ImageMetrics(total=0, missing_alt=0, missing_alt_percent=0.0)

    missing = 0
    for img in images:
        alt = img.get("alt")
        if alt is None or not str(alt).strip():
            missing += 1

    percent = round((missing / total) * 100, 1)
    return ImageMetrics(total=total, missing_alt=missing, missing_alt_percent=percent)


def _extract_meta(soup: BeautifulSoup) -> MetaTags:
    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else None

    desc_tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    if not desc_tag:
        desc_tag = soup.find("meta", attrs={"property": "og:description"})
    description = desc_tag.get("content", "").strip() if desc_tag else None

    return MetaTags(
        title=title or None,
        description=description or None,
        title_length=len(title) if title else 0,
        description_length=len(description) if description else 0,
    )


def extract_content_summary(soup: BeautifulSoup, max_chars: int = 12000) -> str:
    """Build a text summary for AI context: headings + main body text."""
    parts: list[str] = []

    for level in ("h1", "h2", "h3"):
        for heading in soup.find_all(level):
            text = heading.get_text(strip=True)
            if text:
                parts.append(f"[{level.upper()}] {text}")

    main = soup.find("main") or soup.find("article") or soup.body
    if main:
        body_text = _visible_text(main if isinstance(main, Tag) else soup)
        parts.append(body_text)

    combined = "\n".join(parts)
    if len(combined) > max_chars:
        combined = combined[:max_chars] + "\n...[truncated]"
    return combined


def extract_metrics(html: str, url: str) -> tuple[FactualMetrics, str]:
    """Parse HTML and return factual metrics plus content summary for AI."""
    soup = BeautifulSoup(html, "lxml")
    final_url = url

    body = soup.body or soup
    visible = _visible_text(body if isinstance(body, Tag) else soup)

    metrics = FactualMetrics(
        url=final_url,
        word_count=_word_count(visible),
        headings=_count_headings(soup),
        cta_count=0,
        cta_examples=[],
        links=_count_links(soup, final_url),
        images=_image_metrics(soup),
        meta=_extract_meta(soup),
        page_title=soup.find("title").get_text(strip=True) if soup.find("title") else None,
    )

    cta_count, cta_examples = _extract_ctas(soup)
    metrics.cta_count = cta_count
    metrics.cta_examples = cta_examples

    content_summary = extract_content_summary(soup)
    return metrics, content_summary


def audit_url(url: str, timeout: int = 15) -> tuple[FactualMetrics, str]:
    html, final_url = fetch_page(url, timeout=timeout)
    return extract_metrics(html, final_url)
