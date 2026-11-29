from datetime import datetime, timezone
from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.models.extractor import ExtractedClaim


class EvidenceStance(str, Enum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    IRRELEVANT = "irrelevant"


class SourceQuality(str, Enum):
    OK = "ok"
    LOW = "low"
    INACCESSIBLE = "inaccessible"


ResearcherId = Literal["a", "b"]


class SearchQueryPlan(BaseModel):
    queries: List[str] = Field(..., min_length=1, max_length=4)

    @field_validator("queries")
    @classmethod
    def strip_nonempty(cls, values: List[str]) -> List[str]:
        cleaned = [q.strip() for q in values if q and q.strip()]
        if not cleaned:
            raise ValueError("At least one non-empty query is required")
        return cleaned


class TavilySearchHit(BaseModel):
    """Normalized Tavily result — only data returned by the search API."""

    title: str
    url: str
    content: str
    score: float = 0.0
    published_date: Optional[str] = None
    raw_content: Optional[str] = None


class EvidenceAssessmentDraft(BaseModel):
    url: str
    stance: EvidenceStance
    excerpt: str = Field(..., max_length=4000)
    relevance_explanation: str = Field(..., max_length=2000)
    publisher: Optional[str] = Field(default=None, max_length=500)
    publication_date: Optional[str] = Field(default=None, max_length=100)
    source_quality: SourceQuality = SourceQuality.OK


class EvidenceAssessmentOutput(BaseModel):
    items: List[EvidenceAssessmentDraft] = Field(default_factory=list)


class EvidenceItem(BaseModel):
    evidence_id: str
    claim_id: str
    researcher: ResearcherId
    title: str
    url: str
    publisher: Optional[str] = None
    publication_date: Optional[str] = None
    retrieved_at: datetime
    excerpt: str
    stance: EvidenceStance
    relevance_explanation: str
    source_quality: SourceQuality
    query_used: str


class ClaimResearchResult(BaseModel):
    claim_id: str
    researcher: ResearcherId
    queries_executed: List[str]
    evidence: List[EvidenceItem]
    warnings: List[str] = Field(default_factory=list)


class ResearchRequest(BaseModel):
    claims: List[ExtractedClaim] = Field(..., min_length=1, max_length=50)


class ResearchResponse(BaseModel):
    result_count: int
    results: List[ClaimResearchResult]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)