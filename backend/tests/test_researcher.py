import pytest

from app.agents.researcher import (
    _demo_queries,
    _excerpt_in_content,
    validate_and_build_evidence,
)
from app.models.extractor import ClaimCategory, ClaimImportance, ExtractedClaim
from app.models.research import (
    EvidenceAssessmentDraft,
    EvidenceAssessmentOutput,
    EvidenceStance,
    SourceQuality,
    TavilySearchHit,
)
from app.tools.tavily import TavilySearchClient, _local_search_hits
def _sample_claim() -> ExtractedClaim:
    return ExtractedClaim(
        claim_id="C1",
        original_text="renewable sources supplied 48% of grid electricity in Q3 2024",
        normalized_claim="Renewable sources supplied 48% of grid electricity in Q3 2024.",
        category=ClaimCategory.SCIENCE,
        verification_question="Did renewables supply 48% in Q3 2024?",
        importance=ClaimImportance.HIGH,
    )


def test_excerpt_must_match_content():
    assert _excerpt_in_content("coal accounted", "In 2024, coal accounted for about 16%.")
    assert not _excerpt_in_content("solar supplied 99%", "coal accounted for 16%")


def test_demo_queries_differ_between_researchers():
    claim = _sample_claim()
    qa = _demo_queries(claim, "a").queries
    qb = _demo_queries(claim, "b").queries
    assert qa != qb
    assert any("gov" in q.lower() or "government" in q.lower() for q in qa)
    assert any("contradict" in q.lower() or "alternative" in q.lower() for q in qb)


def test_drops_fabricated_url():
    hit = TavilySearchHit(
        title="Real",
        url="https://www.eia.gov/real",
        content="Renewables and nuclear together made up roughly 47–49% of generation in Q3 2024.",
    )
    assessments = EvidenceAssessmentOutput(
        items=[
            EvidenceAssessmentDraft(
                url="https://evil.example/fake",
                stance=EvidenceStance.SUPPORTS,
                excerpt="fake",
                relevance_explanation="bad",
            ),
            EvidenceAssessmentDraft(
                url=hit.url,
                stance=EvidenceStance.SUPPORTS,
                excerpt="Renewables and nuclear together made up roughly 47–49%",
                relevance_explanation="Matches claim",
                source_quality=SourceQuality.OK,
            ),
        ]
    )
    warnings: list[str] = []
    evidence = validate_and_build_evidence(
        claim_id="C1",
        researcher="a",
        assessments=assessments,
        hits_by_url={hit.url: hit},
        query_used="test",
        warnings=warnings,
    )
    assert len(evidence) == 1
    assert evidence[0].url == hit.url
    assert any("fabricated" in w.lower() or "unknown" in w.lower() for w in warnings)


@pytest.mark.asyncio
async def test_tavily_demo_search():
    from app.config import get_settings

    settings = get_settings()
    client = TavilySearchClient(settings)
    client.reset_budget()
    hits = await client.search("renewable 48% official statistics")
    assert hits
    assert all(h.url for h in hits)


def test_demo_hits_include_contradiction_for_alt_query():
    hits = _local_search_hits("alternative contradicting coal", max_results=3)
    assert any("dispute" in h.content.lower() or "contradict" in h.content.lower() for h in hits)