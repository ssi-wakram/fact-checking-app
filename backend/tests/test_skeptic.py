import pytest
from datetime import datetime, timezone

from app.agents.skeptic import (
    detect_shared_sources,
    validate_counter_evidence,
)
from app.models.extractor import ClaimCategory, ClaimImportance, ExtractedClaim
from app.models.research import (
    EvidenceItem,
    EvidenceStance,
    SourceQuality,
    TavilySearchHit,
)
from app.models.skeptic import (
    ChallengeStatus,
    CounterEvidenceDraft,
    CounterEvidenceStance,
)


def _evidence(**kwargs) -> EvidenceItem:
    defaults = dict(
        evidence_id="E-a-1",
        claim_id="C1",
        researcher="a",
        title="T",
        url="https://www.eia.gov/stats",
        retrieved_at=datetime.now(timezone.utc),
        excerpt="Renewables supplied about 48% in Q3 2024.",
        stance=EvidenceStance.SUPPORTS,
        relevance_explanation="Official",
        source_quality=SourceQuality.OK,
        query_used="q",
    )
    defaults.update(kwargs)
    return EvidenceItem(**defaults)


def test_detect_shared_sources_across_researchers():
    ev_a = _evidence(researcher="a", evidence_id="E1", url="https://www.eia.gov/same")
    ev_b = _evidence(researcher="b", evidence_id="E2", url="https://www.eia.gov/same")
    warnings, concerns = detect_shared_sources([ev_a, ev_b])
    assert warnings
    assert concerns
    assert concerns[0].concern_type.value == "duplicate_source"


def test_validate_counter_evidence_drops_fabricated_url():
    hit = TavilySearchHit(
        title="Counter",
        url="https://example.org/dispute",
        content="Analysts dispute the 48% renewable figure.",
    )
    drafts = [
        CounterEvidenceDraft(
            url="https://fabricated.example/fake",
            excerpt="fake",
            stance_vs_claim=CounterEvidenceStance.CONTRADICTS,
            relevance_explanation="bad",
        ),
        CounterEvidenceDraft(
            url=hit.url,
            excerpt="Analysts dispute the 48%",
            stance_vs_claim=CounterEvidenceStance.CONTRADICTS,
            relevance_explanation="Grounded counter",
        ),
    ]
    warnings: list[str] = []
    items = validate_counter_evidence(drafts, {hit.url: hit}, "q1", warnings)
    assert len(items) == 1
    assert items[0].url == hit.url
    assert any("ungrounded" in w.lower() for w in warnings)


@pytest.mark.asyncio
async def test_run_skeptic_demo():
    from app.agents.skeptic import run_skeptic_for_claim
    from app.config import get_settings
    from app.models.research import ClaimResearchResult
    from app.tools.tavily import TavilySearchClient
    from app.tools.llm import LLMService

    claim = ExtractedClaim(
        claim_id="C1",
        original_text="renewable sources supplied 48% of grid electricity in Q3 2024",
        normalized_claim="Renewable sources supplied 48% of grid electricity in Q3 2024.",
        category=ClaimCategory.SCIENCE,
        verification_question="Did renewables supply 48% in Q3 2024?",
        importance=ClaimImportance.HIGH,
    )
    ev = _evidence()
    research = [
        ClaimResearchResult(claim_id="C1", researcher="a", queries_executed=["q"], evidence=[ev]),
        ClaimResearchResult(
            claim_id="C1",
            researcher="b",
            queries_executed=["q"],
            evidence=[_evidence(researcher="b", evidence_id="E2", url="https://www.eia.gov/stats")],
        ),
    ]
    settings = get_settings()
    result = await run_skeptic_for_claim(
        claim=claim,
        research=research,
        llm=LLMService(settings),
        tavily=TavilySearchClient(settings),
        use_llm=False,
        max_queries=2,
        max_results=3,
    )
    assert result.claim_id == "C1"
    assert result.challenge_status in ChallengeStatus
    assert result.suggested_follow_up_queries
    # Shared url should be flagged
    assert result.shared_source_warnings or result.source_quality_concerns