from pydantic import BaseModel, Field, HttpUrl
from typing import Optional


class HeadingCounts(BaseModel):
    h1: int = 0
    h2: int = 0
    h3: int = 0


class LinkCounts(BaseModel):
    internal: int = 0
    external: int = 0


class ImageMetrics(BaseModel):
    total: int = 0
    missing_alt: int = 0
    missing_alt_percent: float = 0.0


class MetaTags(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    title_length: int = 0
    description_length: int = 0


class FactualMetrics(BaseModel):
    url: str
    word_count: int
    headings: HeadingCounts
    cta_count: int
    cta_examples: list[str] = Field(default_factory=list, max_length=10)
    links: LinkCounts
    images: ImageMetrics
    meta: MetaTags
    page_title: Optional[str] = None


class InsightSection(BaseModel):
    category: str
    rating: str = Field(description="One of: strong, adequate, needs_improvement, poor")
    summary: str
    evidence: list[str] = Field(description="Specific references to extracted metrics")


class Recommendation(BaseModel):
    priority: int = Field(ge=1, le=5)
    title: str
    action: str
    reasoning: str
    metric_references: list[str]


class AIAnalysis(BaseModel):
    insights: list[InsightSection]
    recommendations: list[Recommendation] = Field(min_length=3, max_length=5)


class AuditRequest(BaseModel):
    url: HttpUrl


class AuditResponse(BaseModel):
    metrics: FactualMetrics
    analysis: AIAnalysis
    prompt_log_id: Optional[str] = None


class PromptLogEntry(BaseModel):
    timestamp: str
    log_id: str
    url: str
    system_prompt: str
    user_prompt: str
    structured_input: dict
    raw_model_output: str
    parsed_output: Optional[dict] = None
    model: str
