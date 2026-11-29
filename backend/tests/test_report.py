from datetime import datetime, timezone

import pytest

from app.agents.report import build_fact_check_report, validate_report_citations
from app.config import get_settings
from app.models.extractor import ClaimCategory, ClaimImportance, ExtractedClaim
from app.models.report import ReportRequest, allowed_source_urls
from app.models.research import ClaimResearchResult, EvidenceItem, EvidenceStance, SourceQuality
from app.models.verifier import (
    ClaimVerificationResult,
    EvidenceCitation,
    VerdictType,
)
from app.tools.llm import LLMService


def _fixtures():
    claim = ExtractedClaim(
        claim_id="C1",
        original_text="renewable sources supplied 48% of grid electricity in Q3 2024",
        normalized_claim="Renewable sources supplied 48% of grid electricity in Q3 2024.",
        category=ClaimCategory.SCIENCE,
        verification_question="Did renewables supply 48% in Q3 2024?",
        importance=ClaimImportance.HIGH,
    )
    url = "https://www.eia.gov/monthly"
    ev = EvidenceItem(
        evidence_id="E1",
        claim_id="C1",
        researcher="a",
        title="EIA Monthly",
        url=url,
        retrieved_at=datetime.now(timezone.utc),
        excerpt="Renewables and nuclear together made up roughly 47–49% of generation in Q3 2024.",
        stance=EvidenceStance.SUPPORTS,
        relevance_explanation="Official",
        source_quality=SourceQuality.OK,
        query_used="q",
    )
    research = [
        ClaimResearchResult(claim_id="C1", researcher="a", queries_executed=["q"], evidence=[ev]),
        ClaimResearchResult(claim_id="C1", researcher="b", queries_executed=["q"], evidence=[]),
    ]
    cite = EvidenceCitation(
        evidence_id="E1",
        url=url,
        title="EIA Monthly",
        excerpt=ev.excerpt,
        source="researcher_a",
    )
    verification = ClaimVerificationResult(
        claim_id="C1",
        verdict=VerdictType.SUPPORTED,
        confidence_score=82.0,
        reasoning="Official statistics align with the claim.",
        supporting_evidence=[cite],
        contradicting_evidence=[],
        unresolved_questions=["Was 'grid' defined consistently?"],
        research_iterations=[],
        limitations=["Single primary source family."],
        research_rounds_executed=0,
        stop_reason="Evidence sufficient.",
    )
    request = ReportRequest(
        article_title="Energy brief",
        article_text="Renewables supplied 48% ...",
        claims=[claim],
        verifications=[verification],
        research=research,
        skeptic_results=[],
    )
    return request, url


@pytest.mark.asyncio
async def test_report_completeness():
    request, url = _fixtures()
    settings = get_settings()
    report = await build_fact_check_report(request, llm=LLMService(settings), use_llm=False)
    assert report.total_claims_extracted == 1
    assert report.article_overview
    assert report.overall_assessment
    assert report.final_assessment
    assert report.verdict_distribution.get(VerdictType.SUPPORTED.value) == 1
    assert len(report.claims_analyzed) == 1
    section = report.claims_analyzed[0]
    assert section.original_article_claim
    assert section.verifier_conclusion
    assert section.what_sources_say
    assert section.supporting_evidence
    assert url in report.markdown
    assert "## 11. Final assessment" in report.markdown


@pytest.mark.asyncio
async def test_citation_integrity_allowed_urls_only():
    request, url = _fixtures()
    allowed = allowed_source_urls(request.research, request.verifications, request.skeptic_results)
    assert url in allowed
    settings = get_settings()
    report = await build_fact_check_report(request, llm=LLMService(settings), use_llm=False)
    assert validate_report_citations(report, allowed) == []


@pytest.mark.asyncio
async def test_citation_validator_catches_unknown_url():
    request, _ = _fixtures()
    settings = get_settings()
    allowed = allowed_source_urls(request.research, request.verifications, request.skeptic_results)
    report = await build_fact_check_report(request, llm=LLMService(settings), use_llm=False)
    bad = report.model_copy(deep=True)
    bad.claims_analyzed[0].supporting_evidence.append(
        EvidenceCitation(
            evidence_id="X",
            url="https://fabricated.example/not-in-research",
            title="Fake",
            excerpt="nope",
            source="researcher_b",
        )
    )
    violations = validate_report_citations(bad, allowed)
    assert violations
    assert any("fabricated" in v.lower() or "unknown" in v.lower() for v in violations)


def test_report_request_requires_matching_verifications():
    request, _ = _fixtures()
    bad = request.model_copy(
        update={
            "verifications": [
                request.verifications[0].model_copy(update={"claim_id": "C2"}),
            ]
        }
    )
    with pytest.raises(ValueError):
        ReportRequest.model_validate(bad.model_dump())