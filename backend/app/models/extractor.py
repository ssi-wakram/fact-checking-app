from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class ClaimCategory(str, Enum):
    POLITICS = "politics"
    ECONOMICS = "economics"
    SCIENCE = "science"
    HEALTH = "health"
    TECHNOLOGY = "technology"
    GENERAL_KNOWLEDGE = "general_knowledge"


class ClaimImportance(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class EntityType(str, Enum):
    PERSON = "person"
    ORGANIZATION = "organization"
    LOCATION = "location"
    DATE = "date"
    NUMBER = "number"
    OTHER = "other"


class EntityMention(BaseModel):
    name: str = Field(..., min_length=1, max_length=500)
    entity_type: EntityType


class ExtractedClaim(BaseModel):
    claim_id: str = Field(..., pattern=r"^C\d+$")
    original_text: str = Field(..., min_length=1, max_length=5000)
    normalized_claim: str = Field(..., min_length=1, max_length=5000)
    category: ClaimCategory
    entities: List[EntityMention] = Field(default_factory=list)
    relevant_dates: List[str] = Field(default_factory=list)
    verification_question: str = Field(..., min_length=1, max_length=2000)
    importance: ClaimImportance

    @field_validator("relevant_dates")
    @classmethod
    def strip_dates(cls, values: List[str]) -> List[str]:
        return [d.strip() for d in values if d and d.strip()]


class ExtractArticleRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=500)
    text: str = Field(..., min_length=1, max_length=50_000)

    @field_validator("text")
    @classmethod
    def text_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Article text must not be empty or whitespace only")
        return value


class ExtractArticleResponse(BaseModel):
    title: Optional[str] = None
    claim_count: int
    claims: List[ExtractedClaim]


class ExtractorLLMClaimDraft(BaseModel):
    """Shape returned by the LLM before server-side ID normalization."""

    original_text: str = Field(..., min_length=1)
    normalized_claim: str = Field(..., min_length=1)
    category: ClaimCategory
    entities: List[EntityMention] = Field(default_factory=list)
    relevant_dates: List[str] = Field(default_factory=list)
    verification_question: str = Field(..., min_length=1)
    importance: ClaimImportance


class ExtractorLLMOutput(BaseModel):
    claims: List[ExtractorLLMClaimDraft] = Field(default_factory=list)