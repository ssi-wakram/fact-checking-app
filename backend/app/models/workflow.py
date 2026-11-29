from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from app.models.report import FactCheckReport


class WorkflowPhase(str, Enum):
    EXTRACT = "extract"
    RESEARCH = "research"
    SKEPTIC = "skeptic"
    VERIFY = "verify"
    REPORT = "report"
    RUN = "run"


class WorkflowEvent(BaseModel):
    seq: int
    run_id: str
    timestamp: datetime
    phase: WorkflowPhase
    node: str
    message: str
    claim_id: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)


class FactCheckRunRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=500)
    text: str = Field(..., min_length=1, max_length=50_000)

    @field_validator("text")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Article text must not be empty")
        return value


class FactCheckRunResponse(BaseModel):
    run_id: str
    status: str
    claim_count: int
    research_rounds: int
    report: Optional[FactCheckReport] = None
    errors: List[str] = Field(default_factory=list)


class RunStatusResponse(BaseModel):
    run_id: str
    status: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    claim_count: int = 0
    research_round: int = 0
    errors: List[str] = Field(default_factory=list)
    has_report: bool = False


def utc_now() -> datetime:
    return datetime.now(timezone.utc)