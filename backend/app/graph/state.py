from typing import Annotated, List, Optional, TypedDict

import operator

from app.models.extractor import ExtractedClaim
from app.models.research import ClaimResearchResult
from app.models.skeptic import ClaimSkepticResult
from app.models.verifier import ClaimVerificationResult, ResearchIterationLog


class VerifierGraphState(TypedDict, total=False):
    claim: ExtractedClaim
    skeptic: ClaimSkepticResult
    research: Annotated[List[ClaimResearchResult], operator.add]
    research_round: int
    max_research_rounds: int
    executed_queries: Annotated[List[str], operator.add]
    iteration_log: Annotated[List[ResearchIterationLog], operator.add]
    final_result: Optional[ClaimVerificationResult]
    stop_reason: str
    use_llm: bool
    pending_queries_a: List[str]
    pending_queries_b: List[str]
    continue_reason: str