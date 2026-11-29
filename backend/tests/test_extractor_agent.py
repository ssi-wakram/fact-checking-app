import pytest

from app.agents.extractor import (
    assign_claim_ids,
    filter_claims_anchored_to_article,
    _demo_extract,
)
from app.models.extractor import (
    ClaimCategory,
    ClaimImportance,
    ExtractorLLMClaimDraft,
    ExtractorLLMOutput,
)


ARTICLE = (
    "The National Energy Council announced that renewable sources supplied 48% "
    "of grid electricity in Q3 2024. Critics claim coal still dominates, but "
    "analysts disagree."
)


def test_assign_claim_ids_sequential():
    drafts = [
        ExtractorLLMClaimDraft(
            original_text="renewable sources supplied 48%",
            normalized_claim="Renewables supplied 48% of grid electricity in Q3 2024.",
            category=ClaimCategory.SCIENCE,
            verification_question="Verify renewable share.",
            importance=ClaimImportance.HIGH,
        ),
        ExtractorLLMClaimDraft(
            original_text="Critics claim coal still dominates",
            normalized_claim="Coal dominates US electricity generation.",
            category=ClaimCategory.POLITICS,
            verification_question="Verify coal share.",
            importance=ClaimImportance.LOW,
        ),
    ]
    claims = assign_claim_ids(drafts, max_claims=12)
    assert [c.claim_id for c in claims] == ["C1", "C2"]


def test_filter_drops_unanchored_original_text():
    drafts = [
        ExtractorLLMClaimDraft(
            original_text="renewable sources supplied 48% of grid electricity in Q3 2024",
            normalized_claim="Norm 1",
            category=ClaimCategory.SCIENCE,
            verification_question="Q1",
            importance=ClaimImportance.MEDIUM,
        ),
        ExtractorLLMClaimDraft(
            original_text="This text never appeared in the article.",
            normalized_claim="Norm 2",
            category=ClaimCategory.GENERAL_KNOWLEDGE,
            verification_question="Q2",
            importance=ClaimImportance.LOW,
        ),
    ]
    kept = filter_claims_anchored_to_article(drafts, ARTICLE)
    assert len(kept) == 1
    assert "48%" in kept[0].original_text


def test_demo_extract_finds_factual_sentences():
    output = _demo_extract(ARTICLE, max_claims=5)
    assert output.claims
    assert any("48%" in c.original_text for c in output.claims)


@pytest.mark.asyncio
async def test_stub_llm_extraction_flow():
    from app.agents.extractor import extract_claims_from_article
    from app.tools.llm import LLMService
    from app.config import Settings

    class StubLLM(LLMService):
        async def complete_structured(self, **kwargs):
            return ExtractorLLMOutput(
                claims=[
                    ExtractorLLMClaimDraft(
                        original_text="renewable sources supplied 48% of grid electricity in Q3 2024",
                        normalized_claim="Renewable sources supplied 48% of grid electricity in Q3 2024.",
                        category=ClaimCategory.SCIENCE,
                        entities=[],
                        relevant_dates=["Q3 2024"],
                        verification_question="Did renewables supply 48% in Q3 2024?",
                        importance=ClaimImportance.HIGH,
                    )
                ]
            )

    settings = Settings()
    llm = StubLLM(settings)
    claims = await extract_claims_from_article(
        text=ARTICLE,
        title="Briefing",
        llm=llm,
        use_llm=True,
        max_claims=12,
    )
    assert len(claims) == 1
    assert claims[0].claim_id == "C1"
    assert claims[0].relevant_dates == ["Q3 2024"]