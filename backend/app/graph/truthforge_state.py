import operator
from typing import Annotated, Dict, List, Optional, TypedDict

from app.models.extractor import ExtractedClaim
from app.models.report import FactCheckReport
from app.models.research import ClaimResearchResult
from app.models.skeptic import ClaimSkepticResult
from app.models.verifier import ClaimVerificationResult
from app.models.workflow import WorkflowEvent


class PendingResearch(TypedDict):
    claim_id: str
    queries_a: List[str]
    queries_b: List[str]


class TruthForgeState(TypedDict, total=False):
    run_id: str
    started_at: str
    article_title: Optional[str]
    article_text: str

    claims: List[ExtractedClaim]
    research: Annotated[List[ClaimResearchResult], operator.add]
    skeptic_results: List[ClaimSkepticResult]
    verifications: List[ClaimVerificationResult]

    research_round: int
    max_research_rounds: int
    executed_queries: Annotated[List[str], operator.add]
    pending_research: List[PendingResearch]

    final_report: Optional[FactCheckReport]
    events: Annotated[List[WorkflowEvent], operator.add]
    errors: Annotated[List[str], operator.add]
    status: str
    use_llm: bool
    event_seq: int