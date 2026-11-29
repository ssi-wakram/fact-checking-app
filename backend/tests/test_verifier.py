from datetime import datetime, timezone

import pytest

from app.agents.verifier import evaluate_claim
from app.config import get_settings
from app.graph.verifier_graph import VerifierGraphDeps, run_verifier_graph
from app.graph.state import VerifierGraphState
from app.models.extractor import ClaimCategory, ClaimImportance, ExtractedClaim
from app.models.research import ClaimResearchResult, EvidenceItem, EvidenceStance, SourceQuality
from app.models.skeptic import ChallengeStatus, ClaimSkepticResult
from app.models.verifier import VerdictType
from app.tools.llm import LLMService
from app.tools.tavily import TavilySearchClient


def _claim() -> ExtractedClaim:
    return ExtractedClaim(
        claim_id="C1",
        original_text="renewable sources supplied 48% of grid electricity in Q3 2024",
        normalized_claim="Renewable sources supplied 48% of grid electricity in Q3 2024.",
        category=ClaimCategory.SCIENCE,
        verification_question="Did renewables supply 48% in Q3 2024?",
        importance=ClaimImportance.HIGH,
    )


def _ev(researcher: str, stance: EvidenceStance, url: str, eid: str, excerpt: str) -> EvidenceItem:
    return EvidenceItem(
        evidence_id=eid,
        claim_id="C1",
        researcher=researcher,
        title="Source",
        url=url,
        retrieved_at=datetime.now(timezone.utc),
        excerpt=excerpt,
        stance=stance,
        relevance_explanation="r",
        source_quality=SourceQuality.OK,
        query_used="q",
    )


def _research(rows) -> list[ClaimResearchResult]:
    return rows


def _skeptic(**kwargs) -> ClaimSkepticResult:
    base = dict(
        claim_id="C1",
        challenge_status=ChallengeStatus.LOW,
        objections=[],
        counter_evidence=[],
        source_quality_concerns=[],
        missing_context=[],
        suggested_follow_up_queries=[],
        shared_source_warnings=[],
        warnings=[],
    )
    base.update(kwargs)
    return ClaimSkepticResult(**base)


@pytest.mark.asyncio
async def test_successful_verification_supported():
    settings = get_settings()
    llm = LLMService(settings)
    claim = _claim()
    research = _research(
        [
            ClaimResearchResult(
                claim_id="C1",
                researcher="a",
                queries_executed=["qa"],
                evidence=[
                    _ev("a", EvidenceStance.SUPPORTS, "https://eia.gov/a", "E1", "Renewables supplied 48% in Q3 2024."),
                ],
            ),
            ClaimResearchResult(
                claim_id="C1",
                researcher="b",
                queries_executed=["qb"],
                evidence=[
                    _ev("b", EvidenceStance.SUPPORTS, "https://eia.gov/b", "E2", "Grid renewables near 48% in Q3."),
                ],
            ),
        ]
    )
    draft = await evaluate_claim(
        claim=claim,
        research=research,
        skeptic=_skeptic(),
        executed_queries=["qa", "qb"],
        research_round=0,
        max_rounds=2,
        llm=llm,
        use_llm=False,
    )
    assert draft.decision == "finalize"
    assert draft.verdict in {VerdictType.SUPPORTED, VerdictType.MOSTLY_SUPPORTED}
    assert draft.confidence_score is not None
    assert draft.confidence_score > 40


@pytest.mark.asyncio
async def test_conflicting_evidence():
    settings = get_settings()
    llm = LLMService(settings)
    claim = _claim()
    research = _research(
        [
            ClaimResearchResult(
                claim_id="C1",
                researcher="a",
                queries_executed=["qa"],
                evidence=[
                    _ev("a", EvidenceStance.SUPPORTS, "https://eia.gov/a", "E1", "Renewables supplied 48%."),
                ],
            ),
            ClaimResearchResult(
                claim_id="C1",
                researcher="b",
                queries_executed=["qb"],
                evidence=[
                    _ev("b", EvidenceStance.CONTRADICTS, "https://example.org/c", "E2", "The 48% figure is disputed."),
                ],
            ),
        ]
    )
    draft = await evaluate_claim(
        claim=claim,
        research=research,
        skeptic=_skeptic(),
        executed_queries=["qa", "qb"],
        research_round=0,
        max_rounds=0,
        llm=llm,
        use_llm=False,
    )
    assert draft.verdict == VerdictType.CONTRADICTED


@pytest.mark.asyncio
async def test_insufficient_evidence_no_force_verdict():
    settings = get_settings()
    llm = LLMService(settings)
    claim = _claim()
    research = _research(
        [
            ClaimResearchResult(claim_id="C1", researcher="a", queries_executed=[], evidence=[]),
            ClaimResearchResult(claim_id="C1", researcher="b", queries_executed=[], evidence=[]),
        ]
    )
    draft = await evaluate_claim(
        claim=claim,
        research=research,
        skeptic=_skeptic(),
        executed_queries=[],
        research_round=2,
        max_rounds=2,
        llm=llm,
        use_llm=False,
    )
    assert draft.verdict == VerdictType.INSUFFICIENT_EVIDENCE


@pytest.mark.asyncio
async def test_langgraph_max_research_iterations():
    settings = get_settings()
    settings = settings.model_copy(update={"max_verifier_research_rounds": 2})
    llm = LLMService(settings)
    tavily = TavilySearchClient(settings)
    tavily.reset_budget()
    claim = _claim()
    shared_url = "https://www.eia.gov/shared"
    research = [
        ClaimResearchResult(
            claim_id="C1",
            researcher="a",
            queries_executed=["initial-a"],
            evidence=[_ev("a", EvidenceStance.SUPPORTS, shared_url, "E1", "Renewables supplied about 48%.")],
        ),
        ClaimResearchResult(
            claim_id="C1",
            researcher="b",
            queries_executed=["initial-b"],
            evidence=[_ev("b", EvidenceStance.SUPPORTS, shared_url, "E2", "Renewables supplied about 48%.")],
        ),
    ]
    skeptic = _skeptic(
        shared_source_warnings=["Researchers A and B both relied on the same source."],
        challenge_status=ChallengeStatus.MODERATE,
    )
    state: VerifierGraphState = {
        "claim": claim,
        "skeptic": skeptic,
        "research": research,
        "research_round": 0,
        "max_research_rounds": 2,
        "executed_queries": ["initial-a", "initial-b"],
        "iteration_log": [],
        "final_result": None,
        "stop_reason": "",
        "use_llm": False,
    }
    deps = VerifierGraphDeps(settings, llm, tavily)
    final = await run_verifier_graph(initial_state=state, deps=deps)
    result = final["final_result"]
    assert result is not None
    assert result.research_rounds_executed <= 2
    assert result.research_iterations
    assert any("iteration" in result.stop_reason.lower() or "round" in result.stop_reason.lower()
               for _ in [0]) or result.stop_reason
    assert any(
        log.action in {"requested_research", "finalized", "initial_verify"}
        for log in result.research_iterations
    )