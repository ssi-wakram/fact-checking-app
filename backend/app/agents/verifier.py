import json
from typing import Dict, List, Set, Tuple

from app.models.extractor import ExtractedClaim
from app.models.research import ClaimResearchResult, EvidenceItem, EvidenceStance, SourceQuality
from app.models.skeptic import ChallengeStatus, ClaimSkepticResult, CounterEvidenceStance
from app.models.verifier import (
    EvidenceCitation,
    VerdictType,
    VerifierDecisionDraft,
    collect_evidence_for_claim,
)
from app.tools.llm import LLMService

VERIFIER_SYSTEM = """You are the Fact Checking App Verifier Agent.

Evaluate a claim using Researcher A/B evidence and Skeptic challenges.

Tasks:
1. Judge relevance and reliability of each source (quality flags, excerpts, independence).
2. Compare supporting vs contradicting material.
3. Note researcher conflicts (same URL, divergent stances).
4. Flag missing/insufficient evidence.
5. Assess source independence.
6. Decide if more research is needed (continue_research) or finalize.
7. Propose targeted follow-up queries for A (primary) and B (alternative) — must be NEW, not duplicates.
8. Never force SUPPORTED/CONTRADICTED if evidence is thin — use INSUFFICIENT_EVIDENCE.

Verdicts (exact strings): SUPPORTED, MOSTLY_SUPPORTED, MISLEADING, UNSUPPORTED, CONTRADICTED, INSUFFICIENT_EVIDENCE.

Confidence 0–100 must reflect evidence quality, independence, and agreement — not raw source count.

Output JSON per schema with decision continue_research|finalize."""

_FINAL_VERDICTS = {
    VerdictType.SUPPORTED,
    VerdictType.MOSTLY_SUPPORTED,
    VerdictType.MISLEADING,
    VerdictType.UNSUPPORTED,
    VerdictType.CONTRADICTED,
    VerdictType.INSUFFICIENT_EVIDENCE,
}


def _bundle_payload(
    claim: ExtractedClaim,
    research: List[ClaimResearchResult],
    skeptic: ClaimSkepticResult,
    executed_queries: List[str],
    research_round: int,
    max_rounds: int,
) -> str:
    ev_a, ev_b = collect_evidence_for_claim(claim.claim_id, research)
    return json.dumps(
        {
            "claim": claim.model_dump(),
            "researcher_a_evidence": [e.model_dump(mode="json") for e in ev_a],
            "researcher_b_evidence": [e.model_dump(mode="json") for e in ev_b],
            "skeptic": skeptic.model_dump(mode="json"),
            "executed_queries": executed_queries,
            "research_round": research_round,
            "max_additional_rounds": max_rounds,
        },
        indent=2,
        default=str,
    )


def _score_confidence(
    ev_a: List[EvidenceItem],
    ev_b: List[EvidenceItem],
    skeptic: ClaimSkepticResult,
    verdict: VerdictType,
) -> float:
    support = [
        e
        for e in ev_a + ev_b
        if e.stance == EvidenceStance.SUPPORTS and e.excerpt.strip()
    ]
    contra = [
        e
        for e in ev_a + ev_b
        if e.stance == EvidenceStance.CONTRADICTS and e.excerpt.strip()
    ]
    quality_ok = sum(1 for e in support + contra if e.source_quality == SourceQuality.OK)
    base = 20.0
    if verdict == VerdictType.INSUFFICIENT_EVIDENCE:
        return min(35.0, 15.0 + len(support) * 3)
    if verdict == VerdictType.CONTRADICTED:
        base = 55.0 + min(30.0, len(contra) * 8)
    elif verdict in {VerdictType.SUPPORTED, VerdictType.MOSTLY_SUPPORTED}:
        base = 50.0 + min(35.0, len(support) * 7)
    elif verdict == VerdictType.MISLEADING:
        base = 45.0
    elif verdict == VerdictType.UNSUPPORTED:
        base = 40.0 + min(25.0, len(contra) * 6)

    if skeptic.challenge_status == ChallengeStatus.HIGH:
        base -= 15
    elif skeptic.challenge_status == ChallengeStatus.MODERATE:
        base -= 8
    if skeptic.shared_source_warnings:
        base -= 5
    if len(support) >= 2:
        urls = {e.url for e in support}
        if len(urls) >= 2:
            base += 8
    base += min(10.0, quality_ok * 2)
    return float(max(0, min(100, round(base, 1))))


def _citations_from_evidence(evidence: List[EvidenceItem]) -> Dict[str, EvidenceCitation]:
    out: Dict[str, EvidenceCitation] = {}
    for e in evidence:
        src = "researcher_a" if e.researcher == "a" else "researcher_b"
        out[e.evidence_id] = EvidenceCitation(
            evidence_id=e.evidence_id,
            url=e.url,
            title=e.title,
            excerpt=e.excerpt,
            source=src,
        )
    return out


def _demo_decision(
    claim: ExtractedClaim,
    research: List[ClaimResearchResult],
    skeptic: ClaimSkepticResult,
    executed_queries: List[str],
    research_round: int,
    max_rounds: int,
) -> VerifierDecisionDraft:
    ev_a, ev_b = collect_evidence_for_claim(claim.claim_id, research)
    all_ev = ev_a + ev_b
    support = [e for e in all_ev if e.stance == EvidenceStance.SUPPORTS and e.excerpt.strip()]
    contra = [e for e in all_ev if e.stance == EvidenceStance.CONTRADICTS and e.excerpt.strip()]
    skeptic_contra = [
        c for c in skeptic.counter_evidence if c.stance_vs_claim == CounterEvidenceStance.CONTRADICTS
    ]

    needs_more = False
    continue_reason = None
    queries_a: List[str] = []
    queries_b: List[str] = []

    if not support and not contra and not skeptic_contra:
        if research_round < max_rounds:
            needs_more = True
            continue_reason = "No substantive evidence yet; verifier requests targeted follow-up."
            queries_a = [f"official primary source {claim.normalized_claim[:80]}"]
            queries_b = [f"independent fact check contradicting {claim.normalized_claim[:80]}"]
        else:
            return VerifierDecisionDraft(
                decision="finalize",
                stop_reason="Iteration limit reached with insufficient material.",
                verdict=VerdictType.INSUFFICIENT_EVIDENCE,
                confidence_score=_score_confidence(ev_a, ev_b, skeptic, VerdictType.INSUFFICIENT_EVIDENCE),
                reasoning="Insufficient grounded evidence after maximum research rounds.",
                limitations=["Verifier stopped at iteration cap without decisive sources."],
                unresolved_questions=[claim.verification_question],
            )

    if skeptic.shared_source_warnings and research_round < max_rounds and len(support) < 3:
        needs_more = True
        continue_reason = "Researchers may share underlying sources; independence unconfirmed."
        queries_a = [f"site:gov dataset independent {claim.claim_id}"]
        queries_b = [f"third-party audit {claim.verification_question[:90]}"]

    if needs_more:
        queries_a = _filter_new_queries(queries_a, executed_queries)
        queries_b = _filter_new_queries(queries_b, executed_queries)
        if queries_a or queries_b:
            return VerifierDecisionDraft(
                decision="continue_research",
                continue_reason=continue_reason,
                follow_up_queries_a=queries_a,
                follow_up_queries_b=queries_b,
                reasoning=continue_reason or "",
            )

    if contra or skeptic_contra:
        verdict = VerdictType.CONTRADICTED
        reasoning = "Contradicting researcher or skeptic evidence outweighs support."
    elif len(support) >= 2 and not skeptic_contra:
        verdict = VerdictType.SUPPORTED
        reasoning = "Multiple independent supporting excerpts with no material contradiction."
    elif len(support) == 1:
        verdict = VerdictType.MOSTLY_SUPPORTED
        reasoning = "Limited but grounded support; not fully corroborated."
    elif not support:
        verdict = VerdictType.UNSUPPORTED
        reasoning = "No supporting excerpts located for the claim."
    else:
        verdict = VerdictType.INSUFFICIENT_EVIDENCE
        reasoning = "Evidence mix does not support a stronger verdict."

    if skeptic.challenge_status == ChallengeStatus.HIGH and verdict in {
        VerdictType.SUPPORTED,
        VerdictType.MOSTLY_SUPPORTED,
    }:
        verdict = VerdictType.MISLEADING
        reasoning = "Skeptic raised high-severity challenges suggesting misleading framing."

    conf = _score_confidence(ev_a, ev_b, skeptic, verdict)
    ids_support = [e.evidence_id for e in support]
    ids_contra = [e.evidence_id for e in contra]

    return VerifierDecisionDraft(
        decision="finalize",
        stop_reason="Evidence sufficient for verifier stop rule or iteration cap.",
        verdict=verdict,
        confidence_score=conf,
        reasoning=reasoning,
        supporting_citations=ids_support,
        contradicting_citations=ids_contra,
        limitations=list(skeptic.missing_context) if skeptic.missing_context else [],
        unresolved_questions=skeptic.suggested_follow_up_queries[:3],
    )


def _filter_new_queries(queries: List[str], executed: List[str]) -> List[str]:
    seen = {q.strip().lower() for q in executed}
    fresh = []
    for q in queries:
        if q.strip().lower() not in seen:
            fresh.append(q)
    return fresh


async def evaluate_claim(
    *,
    claim: ExtractedClaim,
    research: List[ClaimResearchResult],
    skeptic: ClaimSkepticResult,
    executed_queries: List[str],
    research_round: int,
    max_rounds: int,
    llm: LLMService,
    use_llm: bool,
) -> VerifierDecisionDraft:
    if not use_llm:
        return _demo_decision(claim, research, skeptic, executed_queries, research_round, max_rounds)

    user = _bundle_payload(claim, research, skeptic, executed_queries, research_round, max_rounds)
    draft = await llm.complete_structured(
        system=VERIFIER_SYSTEM,
        user=user,
        response_model=VerifierDecisionDraft,
        temperature=0.1,
    )
    if draft.decision == "continue_research":
        draft.follow_up_queries_a = _filter_new_queries(draft.follow_up_queries_a, executed_queries)
        draft.follow_up_queries_b = _filter_new_queries(draft.follow_up_queries_b, executed_queries)
        if not draft.follow_up_queries_a and not draft.follow_up_queries_b:
            draft.decision = "finalize"
            draft.stop_reason = draft.stop_reason or "No novel queries remain."
            draft.verdict = draft.verdict or VerdictType.INSUFFICIENT_EVIDENCE
    if draft.decision == "finalize" and draft.verdict not in _FINAL_VERDICTS:
        draft.verdict = VerdictType.INSUFFICIENT_EVIDENCE
    if draft.decision == "finalize" and draft.confidence_score is None and draft.verdict:
        ev_a, ev_b = collect_evidence_for_claim(claim.claim_id, research)
        draft.confidence_score = _score_confidence(ev_a, ev_b, skeptic, draft.verdict)
    return draft


def build_verification_result(
    *,
    claim: ExtractedClaim,
    research: List[ClaimResearchResult],
    skeptic: ClaimSkepticResult,
    draft: VerifierDecisionDraft,
    iteration_log: List,
    research_rounds_executed: int,
    stop_reason: str,
) -> "ClaimVerificationResult":
    from app.models.verifier import ClaimVerificationResult

    ev_a, ev_b = collect_evidence_for_claim(claim.claim_id, research)
    catalog = _citations_from_evidence(ev_a + ev_b)

    supporting: List[EvidenceCitation] = []
    contradicting: List[EvidenceCitation] = []
    for eid in draft.supporting_citations:
        if eid in catalog:
            supporting.append(catalog[eid])
    for eid in draft.contradicting_citations:
        if eid in catalog:
            contradicting.append(catalog[eid])

    if not supporting and not contradicting:
        for e in ev_a + ev_b:
            if e.stance == EvidenceStance.SUPPORTS and e.excerpt:
                supporting.append(catalog[e.evidence_id])
            if e.stance == EvidenceStance.CONTRADICTS and e.excerpt:
                contradicting.append(catalog[e.evidence_id])

    for c in skeptic.counter_evidence:
        if c.stance_vs_claim == CounterEvidenceStance.CONTRADICTS:
            contradicting.append(
                EvidenceCitation(
                    counter_id=c.counter_id,
                    url=c.url,
                    title=c.title,
                    excerpt=c.excerpt,
                    source="skeptic_counter",
                )
            )

    verdict = draft.verdict or VerdictType.INSUFFICIENT_EVIDENCE
    conf = draft.confidence_score if draft.confidence_score is not None else _score_confidence(
        ev_a, ev_b, skeptic, verdict
    )

    return ClaimVerificationResult(
        claim_id=claim.claim_id,
        verdict=verdict,
        confidence_score=conf,
        reasoning=draft.reasoning or stop_reason,
        supporting_evidence=supporting,
        contradicting_evidence=contradicting,
        unresolved_questions=draft.unresolved_questions,
        research_iterations=iteration_log,
        limitations=draft.limitations,
        research_rounds_executed=research_rounds_executed,
        stop_reason=stop_reason,
    )