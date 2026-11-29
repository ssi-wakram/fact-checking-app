import re
from typing import List, Optional

from app.models.extractor import (
    ClaimCategory,
    ClaimImportance,
    EntityMention,
    EntityType,
    ExtractedClaim,
    ExtractorLLMClaimDraft,
    ExtractorLLMOutput,
)
from app.tools.llm import LLMService

EXTRACTOR_SYSTEM = """You are the Fact Checking App Extractor Agent.

Your job is to read an article and list independently verifiable factual claims.

Rules:
- Include only statements that can be checked against public evidence (statistics, events, attributions, measurable facts).
- EXCLUDE opinions, subjective judgments, predictions, rhetoric, sarcasm, and pure speculation.
- Preserve original_text as an exact substring from the article (verbatim wording).
- normalized_claim should be a clear, standalone factual statement without opinion language.
- entities: people, organizations, locations, dates, and numerical values mentioned in the claim.
- relevant_dates: ISO-like or human dates tied to the claim (strings).
- verification_question: one precise question a researcher should answer to verify the claim.
- importance: high (central to the piece), medium, or low (peripheral).
- category: one of politics, economics, science, health, technology, general_knowledge.

Return compact JSON with a "claims" array. Do not invent facts not present in the article."""

FACTUAL_HINT = re.compile(
    r"\d|%|million|billion|percent|according to|announced|reported|study|data",
    re.IGNORECASE,
)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def assign_claim_ids(
    drafts: List[ExtractorLLMClaimDraft],
    *,
    max_claims: int,
) -> List[ExtractedClaim]:
    claims: List[ExtractedClaim] = []
    for idx, draft in enumerate(drafts[:max_claims], start=1):
        claims.append(
            ExtractedClaim(
                claim_id=f"C{idx}",
                original_text=draft.original_text.strip(),
                normalized_claim=draft.normalized_claim.strip(),
                category=draft.category,
                entities=draft.entities,
                relevant_dates=draft.relevant_dates,
                verification_question=draft.verification_question.strip(),
                importance=draft.importance,
            )
        )
    return claims


def filter_claims_anchored_to_article(
    drafts: List[ExtractorLLMClaimDraft],
    article_text: str,
) -> List[ExtractorLLMClaimDraft]:
    """Drop drafts whose original_text cannot be located in the article (case-insensitive)."""
    body = article_text
    body_lower = body.lower()
    kept: List[ExtractorLLMClaimDraft] = []
    for draft in drafts:
        fragment = draft.original_text.strip()
        if not fragment:
            continue
        if fragment in body or fragment.lower() in body_lower:
            kept.append(draft)
            continue
        # Allow minor whitespace differences
        collapsed = re.sub(r"\s+", " ", fragment)
        collapsed_body = re.sub(r"\s+", " ", body)
        if collapsed in collapsed_body or collapsed.lower() in collapsed_body.lower():
            kept.append(draft)
    return kept


def _demo_extract(article_text: str, *, max_claims: int) -> ExtractorLLMOutput:
    """Deterministic fallback when LiteLLM is unavailable (demo/tests)."""
    sentences = SENTENCE_SPLIT.split(article_text.strip())
    drafts: List[ExtractorLLMClaimDraft] = []
    for sentence in sentences:
        s = sentence.strip()
        if len(s) < 20 or not FACTUAL_HINT.search(s):
            continue
        drafts.append(
            ExtractorLLMClaimDraft(
                original_text=s,
                normalized_claim=s,
                category=ClaimCategory.GENERAL_KNOWLEDGE,
                entities=[],
                relevant_dates=[],
                verification_question=f"Is the following statement supported by evidence: {s[:180]}?",
                importance=ClaimImportance.MEDIUM,
            )
        )
        if len(drafts) >= max_claims:
            break
    return ExtractorLLMOutput(claims=drafts)


def _build_user_message(title: Optional[str], text: str) -> str:
    parts = []
    if title:
        parts.append(f"Title: {title}")
    parts.append("Article:")
    parts.append(text)
    return "\n\n".join(parts)


async def extract_claims_from_article(
    *,
    text: str,
    title: Optional[str],
    llm: LLMService,
    use_llm: bool,
    max_claims: int,
) -> List[ExtractedClaim]:
    if use_llm:
        output = await llm.complete_structured(
            system=EXTRACTOR_SYSTEM,
            user=_build_user_message(title, text),
            response_model=ExtractorLLMOutput,
            temperature=0.1,
            repair_attempts=1,
        )
        drafts = output.claims
    else:
        output = _demo_extract(text, max_claims=max_claims)
        drafts = output.claims

    drafts = filter_claims_anchored_to_article(drafts, text)
    return assign_claim_ids(drafts, max_claims=max_claims)