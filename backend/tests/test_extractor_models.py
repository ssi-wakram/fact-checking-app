import pytest
from pydantic import ValidationError

from app.models.extractor import (
    ClaimCategory,
    ClaimImportance,
    ExtractArticleRequest,
    ExtractedClaim,
)


def test_extract_article_request_rejects_blank_text():
    with pytest.raises(ValidationError):
        ExtractArticleRequest(text="   ")


def test_extracted_claim_requires_valid_id():
    with pytest.raises(ValidationError):
        ExtractedClaim(
            claim_id="claim-1",
            original_text="Energy use rose 48% in Q3.",
            normalized_claim="Renewables supplied 48% of grid power in Q3 2024.",
            category=ClaimCategory.SCIENCE,
            verification_question="Did renewables supply 48%?",
            importance=ClaimImportance.MEDIUM,
        )


def test_extracted_claim_valid_instance():
    claim = ExtractedClaim(
        claim_id="C1",
        original_text="Renewables supplied 48% of electricity in Q3 2024.",
        normalized_claim="Renewable sources supplied 48% of electricity in Q3 2024.",
        category=ClaimCategory.SCIENCE,
        verification_question="Did renewables supply 48% of electricity in Q3 2024?",
        importance=ClaimImportance.MEDIUM,
    )
    assert claim.claim_id == "C1"