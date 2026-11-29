from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.models.extractor import ExtractedClaim
from app.models.research import ClaimResearchResult, EvidenceItem
from app.models.skeptic import ClaimSkepticResult


class VerdictType(str, Enum):
    SUPPORTED = "SUPPORTED"
    MOSTLY_SUPPORTED = "MOSTLY_SUPPORTED"
    MISLEADING = "MISLEADING"
    UNSUPPORTED = "UNSUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class EvidenceCitation(BaseModel):
    evidence_id: Optional[str] = None
    counter_id: Optional[str] = None
    url: str
    title: str
    excerpt: str
    source: Literal["researcher_a", "researcher_b", "skeptic_counter"]


class VerifierDecisionDraft(BaseModel):
    """LLM / demo output for one verification pass."""

    decision: Literal["continue_research", "finalize"]
    continue_reason: Optional[str] = Field(default=None, max_length=4000)
    stop_reason: Optional[str] = Field(default=None, max_length=4000)
    follow_up_queries_a: List[str] = Field(default_factory=list)
    follow_up_queries_b: List[str] = Field(default_factory=list)

    verdict: Optional[VerdictType] = None
    confidence_score: Optional[float] = Field(default=None, ge=0, le=100)
    reasoning: str = Field(default="", max_length=8000)
    supporting_citations: List[str] = Field(default_factory=list)
    contradicting_citations: List[str] = Field(default_factory=list)
    unresolved_questions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)

    @field_validator("follow_up_queries_a", "follow_up_queries_b")
    @classmethod
    def strip_queries(cls, values: List[str]) -> List[str]:
        return [q.strip() for q in values if q and q.strip()]


class ResearchIterationLog(BaseModel):
    round_number: int
    action: Literal["initial_verify", "requested_research", "finalized"]
    reason: str
    queries_a: List[str] = Field(default_factory=list)
    queries_b: List[str] = Field(default_factory=list)


class ClaimVerificationResult(BaseModel):
    claim_id: str
    verdict: VerdictType
    confidence_score: float = Field(..., ge=0, le=100)
    reasoning: str
    supporting_evidence: List[EvidenceCitation]
    contradicting_evidence: List[EvidenceCitation]
    unresolved_questions: List[str]
    research_iterations: List[ResearchIterationLog]
    limitations: List[str]
    research_rounds_executed: int
    stop_reason: str


class VerifyClaimRequest(BaseModel):
    claim: ExtractedClaim
    research: List[ClaimResearchResult] = Field(..., min_length=2)
    skeptic: ClaimSkepticResult


class VerifyClaimResponse(BaseModel):
    result: ClaimVerificationResult


def collect_evidence_for_claim(
    claim_id: str, research: List[ClaimResearchResult]
) -> tuple[List[EvidenceItem], List[EvidenceItem]]:
    a: List[EvidenceItem] = []
    b: List[EvidenceItem] = []
    for row in research:
        if row.claim_id != claim_id:
            continue
        if row.researcher == "a":
            a.extend(row.evidence)
        else:
            b.extend(row.evidence)
    return a, b