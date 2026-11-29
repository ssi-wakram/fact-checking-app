from datetime import datetime, timezone
from typing import Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator

from app.models.extractor import ExtractedClaim
from app.models.research import ClaimResearchResult, EvidenceItem, SourceQuality
from app.models.skeptic import ClaimSkepticResult
from app.models.verifier import ClaimVerificationResult, EvidenceCitation, VerdictType


class SourceSaysItem(BaseModel):
    """What the retrieved source material states (excerpt), with traceable URL."""

    url: str
    title: str
    excerpt: str
    attribution: str = Field(description="researcher_a | researcher_b | skeptic_counter")


class SourceCredibilityRow(BaseModel):
    url: str
    title: str
    publisher: Optional[str] = None
    publication_date: Optional[str] = None
    source_quality: str
    researcher: Optional[str] = None
    referenced_by_claims: List[str] = Field(default_factory=list)


class ClaimReportSection(BaseModel):
    claim_id: str
    original_article_claim: str
    normalized_claim: str
    what_sources_say: List[SourceSaysItem]
    verifier_conclusion: str
    verdict: VerdictType
    confidence_score: float = Field(..., ge=0, le=100)
    supporting_evidence: List[EvidenceCitation]
    contradicting_evidence: List[EvidenceCitation]
    unresolved_questions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)


class FactCheckReport(BaseModel):
    report_id: str
    generated_at: datetime
    article_title: Optional[str] = None
    article_overview: str
    overall_assessment: str
    total_claims_extracted: int
    verdict_distribution: Dict[str, int]
    claims_analyzed: List[ClaimReportSection]
    source_credibility: List[SourceCredibilityRow]
    unresolved_questions: List[str]
    limitations: List[str]
    final_assessment: str
    markdown: str
    methodology_note: str = (
        "Fact Checking App multi-agent pipeline: Extractor → Researchers A/B → Skeptic → Verifier → Report."
    )


class ReportRequest(BaseModel):
    article_title: Optional[str] = Field(default=None, max_length=500)
    article_text: str = Field(..., min_length=1, max_length=50_000)
    claims: List[ExtractedClaim] = Field(..., min_length=1)
    verifications: List[ClaimVerificationResult] = Field(..., min_length=1)
    research: List[ClaimResearchResult] = Field(default_factory=list)
    skeptic_results: List[ClaimSkepticResult] = Field(default_factory=list)

    @model_validator(mode="after")
    def align_verifications(self) -> "ReportRequest":
        claim_ids = {c.claim_id for c in self.claims}
        v_ids = {v.claim_id for v in self.verifications}
        if claim_ids != v_ids:
            missing = claim_ids - v_ids
            extra = v_ids - claim_ids
            parts = []
            if missing:
                parts.append(f"missing verifications for {sorted(missing)}")
            if extra:
                parts.append(f"unknown verifications {sorted(extra)}")
            raise ValueError("; ".join(parts))
        return self


class ReportResponse(BaseModel):
    report: FactCheckReport


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def allowed_source_urls(
    research: List[ClaimResearchResult],
    verifications: List[ClaimVerificationResult],
    skeptic_results: List[ClaimSkepticResult],
) -> set[str]:
    urls: set[str] = set()
    for row in research:
        for ev in row.evidence:
            urls.add(ev.url)
    for v in verifications:
        for cite in v.supporting_evidence + v.contradicting_evidence:
            urls.add(cite.url)
    for s in skeptic_results:
        for c in s.counter_evidence:
            urls.add(c.url)
    return urls


def evidence_index(research: List[ClaimResearchResult]) -> Dict[str, EvidenceItem]:
    index: Dict[str, EvidenceItem] = {}
    for row in research:
        for ev in row.evidence:
            index[ev.evidence_id] = ev
    return index