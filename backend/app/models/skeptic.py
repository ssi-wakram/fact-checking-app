from datetime import datetime
from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.models.extractor import ExtractedClaim
from app.models.research import ClaimResearchResult


class ChallengeStatus(str, Enum):
    NONE = "none"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class ObjectionCategory(str, Enum):
    WEAK_EVIDENCE = "weak_evidence"
    OUTDATED_SOURCE = "outdated_source"
    MISLEADING_COMPARISON = "misleading_comparison"
    MISSING_CONTEXT = "missing_context"
    DUPLICATE_SOURCE = "duplicate_source"
    UNSUPPORTED_CONCLUSION = "unsupported_conclusion"
    AMBIGUOUS_WORDING = "ambiguous_wording"


class ObjectionSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Objection(BaseModel):
    objection_id: str
    category: ObjectionCategory
    description: str = Field(..., min_length=1, max_length=4000)
    severity: ObjectionSeverity
    related_evidence_ids: List[str] = Field(default_factory=list)


class CounterEvidenceStance(str, Enum):
    CONTRADICTS = "contradicts"
    COMPLICATES = "complicates"
    NEUTRAL = "neutral"


class CounterEvidenceItem(BaseModel):
    counter_id: str
    url: str
    title: str
    excerpt: str = Field(..., max_length=4000)
    publication_date: Optional[str] = None
    retrieved_at: datetime
    stance_vs_claim: CounterEvidenceStance
    relevance_explanation: str = Field(..., max_length=2000)
    query_used: str


class SourceConcernType(str, Enum):
    OUTDATED = "outdated"
    LOW_QUALITY = "low_quality"
    INACCESSIBLE = "inaccessible"
    DUPLICATE_SOURCE = "duplicate_source"
    SINGLE_SOURCE_RELIANCE = "single_source_reliance"


class SourceQualityConcern(BaseModel):
    concern_id: str
    concern_type: SourceConcernType
    description: str = Field(..., max_length=2000)
    url: Optional[str] = None
    evidence_id: Optional[str] = None


class SkepticLLMOutput(BaseModel):
    objections: List[Objection] = Field(default_factory=list)
    counter_evidence_drafts: List["CounterEvidenceDraft"] = Field(default_factory=list)
    source_quality_concerns: List[SourceQualityConcern] = Field(default_factory=list)
    missing_context: List[str] = Field(default_factory=list)
    suggested_follow_up_queries: List[str] = Field(default_factory=list)
    challenge_status: ChallengeStatus = ChallengeStatus.LOW
    analytical_notes: str = Field(default="", max_length=4000)


class CounterEvidenceDraft(BaseModel):
    url: str
    excerpt: str = Field(..., max_length=4000)
    stance_vs_claim: CounterEvidenceStance
    relevance_explanation: str = Field(..., max_length=2000)
    publication_date: Optional[str] = None


class ClaimSkepticResult(BaseModel):
    claim_id: str
    challenge_status: ChallengeStatus
    objections: List[Objection]
    counter_evidence: List[CounterEvidenceItem]
    source_quality_concerns: List[SourceQualityConcern]
    missing_context: List[str]
    suggested_follow_up_queries: List[str]
    shared_source_warnings: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class SkepticRequest(BaseModel):
    claims: List[ExtractedClaim] = Field(..., min_length=1, max_length=50)
    research: List[ClaimResearchResult] = Field(..., min_length=1)

    @field_validator("research")
    @classmethod
    def validate_research_pairing(cls, research: List[ClaimResearchResult]) -> List[ClaimResearchResult]:
        if not research:
            return research
        return research


class SkepticResponse(BaseModel):
    result_count: int
    results: List[ClaimSkepticResult]


SkepticLLMOutput.model_rebuild()