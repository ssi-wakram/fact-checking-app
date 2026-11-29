from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from app.models.report import FactCheckReport


class AnalyzeArticleRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=500)
    text: str = Field(..., min_length=1, max_length=50_000)
    article: Optional[str] = Field(default=None, max_length=50_000)

    @field_validator("text")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Article text must not be empty")
        return value

    def resolved_text(self) -> str:
        if self.article and self.article.strip():
            return self.article.strip()
        return self.text.strip()


class AnalyzeStartResponse(BaseModel):
    execution_id: str
    status: str


class AnalysisStateResponse(BaseModel):
    execution_id: str
    status: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    article_title: Optional[str] = None
    article_text: Optional[str] = None
    research_round: int = 0
    claim_count: int = 0
    errors: List[str] = Field(default_factory=list)
    has_report: bool = False
    claims: List[Dict[str, Any]] = Field(default_factory=list)
    research: List[Dict[str, Any]] = Field(default_factory=list)
    skeptic_results: List[Dict[str, Any]] = Field(default_factory=list)
    verifications: List[Dict[str, Any]] = Field(default_factory=list)
    events: List[Dict[str, Any]] = Field(default_factory=list)


class AnalysisReportResponse(BaseModel):
    execution_id: str
    status: str
    report: FactCheckReport