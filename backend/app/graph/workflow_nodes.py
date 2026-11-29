import asyncio
from typing import Any, Dict, List, Optional, Tuple

from app.agents.extractor import extract_claims_from_article
from app.agents.report import build_fact_check_report
from app.agents.researcher import run_researcher_for_claim
from app.agents.skeptic import run_skeptic_for_claim
from app.agents.verifier import build_verification_result, evaluate_claim
from app.config import Settings
from app.graph.truthforge_state import PendingResearch, TruthForgeState
from app.graph.workflow_deps import WorkflowGraphDeps, get_deps
from app.models.report import ReportRequest
from app.models.research import ClaimResearchResult
from app.models.skeptic import ChallengeStatus, ClaimSkepticResult
from app.models.verifier import VerdictType
from app.models.workflow import WorkflowEvent, WorkflowPhase, utc_now
from app.tools.llm_errors import LLMError


def _next_seq(state: TruthForgeState) -> int:
    return int(state.get("event_seq", 0)) + 1


def _emit(
    state: TruthForgeState,
    deps: WorkflowGraphDeps,
    *,
    node: str,
    phase: WorkflowPhase,
    message: str,
    claim_id: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Tuple[WorkflowEvent, int]:
    seq = _next_seq(state)
    event = WorkflowEvent(
        seq=seq,
        run_id=state["run_id"],
        timestamp=utc_now(),
        phase=phase,
        node=node,
        message=message,
        claim_id=claim_id,
        payload=payload or {},
    )
    if deps.event_sink:
        deps.event_sink(event)
    return event, seq


async def extract_node(state: TruthForgeState, config: Dict[str, Any]) -> Dict[str, Any]:
    deps = get_deps(config)
    ev, seq = _emit(
        state,
        deps,
        node="extract",
        phase=WorkflowPhase.EXTRACT,
        message="Extractor analyzing article for verifiable claims.",
    )
    try:
        claims = await extract_claims_from_article(
            text=state["article_text"],
            title=state.get("article_title"),
            llm=deps.llm,
            use_llm=state["use_llm"],
            max_claims=deps.settings.max_claims,
        )
    except Exception as exc:
        err = f"Extractor failed: {exc}"
        ev2, seq2 = _emit(
            {**state, "event_seq": seq},
            deps,
            node="extract",
            phase=WorkflowPhase.EXTRACT,
            message=err,
            payload={"error": True},
        )
        return {
            "errors": [err],
            "status": "failed",
            "events": [ev, ev2],
            "event_seq": seq2,
        }
    if not claims:
        msg = "No verifiable claims extracted; ending run."
        ev2, seq2 = _emit(
            {**state, "event_seq": seq},
            deps,
            node="extract",
            phase=WorkflowPhase.EXTRACT,
            message=msg,
            payload={"claim_count": 0},
        )
        return {
            "claims": [],
            "status": "no_claims",
            "events": [ev, ev2],
            "event_seq": seq2,
        }
    ev2, seq2 = _emit(
        {**state, "event_seq": seq},
        deps,
        node="extract",
        phase=WorkflowPhase.EXTRACT,
        message=f"Extractor identified {len(claims)} claim(s).",
        payload={
            "claim_count": len(claims),
            "claim_ids": [c.claim_id for c in claims],
            "claims": [c.model_dump(mode="json") for c in claims],
        },
    )
    return {"claims": claims, "events": [ev, ev2], "event_seq": seq2, "status": "running"}


async def _research_claim_pair(
    deps: WorkflowGraphDeps,
    state: TruthForgeState,
    claim,
    fixed_a: Optional[List[str]],
    fixed_b: Optional[List[str]],
) -> List[ClaimResearchResult]:
    sem = asyncio.Semaphore(deps.settings.research_concurrency)

    async def _run(researcher: str, fixed: Optional[List[str]]):
        async with sem:
            try:
                evidence, queries, warnings = await run_researcher_for_claim(
                    claim=claim,
                    researcher=researcher,  # type: ignore[arg-type]
                    llm=deps.llm,
                    tavily=deps.tavily,
                    use_llm=state["use_llm"],
                    max_queries=deps.settings.max_queries_per_researcher,
                    max_results=deps.settings.tavily_max_results,
                    fixed_queries=fixed,
                )
                return ClaimResearchResult(
                    claim_id=claim.claim_id,
                    researcher=researcher,  # type: ignore[arg-type]
                    queries_executed=queries,
                    evidence=evidence,
                    warnings=warnings,
                ), queries, warnings
            except Exception as exc:
                return (
                    ClaimResearchResult(
                        claim_id=claim.claim_id,
                        researcher=researcher,  # type: ignore[arg-type]
                        queries_executed=[],
                        evidence=[],
                        warnings=[str(exc)],
                    ),
                    [],
                    [str(exc)],
                )

    a_result, b_result = await asyncio.gather(_run("a", fixed_a), _run("b", fixed_b))
    rows = [a_result[0], b_result[0]]
    return rows


async def research_node(state: TruthForgeState, config: Dict[str, Any]) -> Dict[str, Any]:
    deps = get_deps(config)
    round_no = state.get("research_round", 0)
    pending_map = {p["claim_id"]: p for p in state.get("pending_research", [])}
    ev, seq = _emit(
        state,
        deps,
        node="research",
        phase=WorkflowPhase.RESEARCH,
        message=f"Research round {round_no}: dispatching Researcher A and B per claim.",
        payload={"research_round": round_no},
    )
    if not state.get("claims"):
        return {"events": [ev], "event_seq": seq}

    pending_ids = {p["claim_id"] for p in state.get("pending_research", [])}
    claims_batch = (
        [c for c in state["claims"] if c.claim_id in pending_ids]
        if pending_ids
        else list(state["claims"])
    )

    tasks = []
    for claim in claims_batch:
        pend = pending_map.get(claim.claim_id)
        fixed_a = pend["queries_a"] if pend else None
        fixed_b = pend["queries_b"] if pend else None
        tasks.append(_research_claim_pair(deps, state, claim, fixed_a, fixed_b))

    nested = await asyncio.gather(*tasks)
    rows: List[ClaimResearchResult] = []
    run_warnings: List[str] = []
    queries: List[str] = []
    for group in nested:
        rows.extend(group)
        for row in group:
            run_warnings.extend(row.warnings)
            queries.extend(row.queries_executed)

    ev2, seq2 = _emit(
        {**state, "event_seq": seq},
        deps,
        node="research",
        phase=WorkflowPhase.RESEARCH,
        message=f"Research round {round_no} complete; {len(rows)} researcher result rows.",
        payload={
            "research_round": round_no,
            "evidence_items": sum(len(r.evidence) for r in rows),
            "warnings": run_warnings[:5],
            "claim_ids": [c.claim_id for c in claims_batch],
            "research_batch": [r.model_dump(mode="json") for r in rows],
        },
    )
    return {
        "research": rows,
        "executed_queries": queries,
        "pending_research": [],
        "events": [ev, ev2],
        "event_seq": seq2,
    }


def _skeptic_for_claim(
    state: TruthForgeState,
    claim_id: str,
) -> Optional[ClaimSkepticResult]:
    for item in state.get("skeptic_results", []):
        if item.claim_id == claim_id:
            return item
    return None


def _research_for_claim(state: TruthForgeState, claim_id: str) -> List[ClaimResearchResult]:
    return [r for r in state.get("research", []) if r.claim_id == claim_id]


async def skeptic_node(state: TruthForgeState, config: Dict[str, Any]) -> Dict[str, Any]:
    deps = get_deps(config)
    ev, seq = _emit(
        state,
        deps,
        node="skeptic",
        phase=WorkflowPhase.SKEPTIC,
        message="Skeptic challenging researcher evidence.",
    )
    results: List[ClaimSkepticResult] = []
    errors: List[str] = []
    for claim in state.get("claims", []):
        research = _research_for_claim(state, claim.claim_id)
        try:
            sk = await run_skeptic_for_claim(
                claim=claim,
                research=research,
                llm=deps.llm,
                tavily=deps.tavily,
                use_llm=state["use_llm"],
                max_queries=deps.settings.max_skeptic_queries_per_claim,
                max_results=deps.settings.tavily_max_results,
            )
            results.append(sk)
        except Exception as exc:
            errors.append(f"Skeptic failed for {claim.claim_id}: {exc}")
            results.append(
                ClaimSkepticResult(
                    claim_id=claim.claim_id,
                    challenge_status=ChallengeStatus.LOW,
                    objections=[],
                    counter_evidence=[],
                    source_quality_concerns=[],
                    missing_context=[],
                    suggested_follow_up_queries=[],
                    shared_source_warnings=[],
                    warnings=[str(exc)],
                )
            )
    ev2, seq2 = _emit(
        {**state, "event_seq": seq},
        deps,
        node="skeptic",
        phase=WorkflowPhase.SKEPTIC,
        message=f"Skeptic completed for {len(results)} claim(s).",
        payload={
            "claim_ids": [r.claim_id for r in results],
            "skeptic_results": [r.model_dump(mode="json") for r in results],
        },
    )
    return {
        "skeptic_results": results,
        "errors": errors,
        "events": [ev, ev2],
        "event_seq": seq2,
    }


async def verify_node(state: TruthForgeState, config: Dict[str, Any]) -> Dict[str, Any]:
    deps = get_deps(config)
    round_no = state.get("research_round", 0)
    max_rounds = state.get("max_research_rounds", deps.settings.max_verifier_research_rounds)
    executed = list(state.get("executed_queries", []))
    ev, seq = _emit(
        state,
        deps,
        node="verify",
        phase=WorkflowPhase.VERIFY,
        message=f"Verifier evaluating evidence (round {round_no}).",
        payload={"research_round": round_no},
    )

    finalized = {v.claim_id: v for v in state.get("verifications", [])}
    new_verifications = []
    pending: List[PendingResearch] = []
    continue_any = False
    errors: List[str] = []

    for claim in state.get("claims", []):
        if claim.claim_id in finalized:
            continue
        skeptic = _skeptic_for_claim(state, claim.claim_id)
        if not skeptic:
            errors.append(f"Missing skeptic output for {claim.claim_id}")
            continue
        research = _research_for_claim(state, claim.claim_id)
        try:
            draft = await evaluate_claim(
                claim=claim,
                research=research,
                skeptic=skeptic,
                executed_queries=executed,
                research_round=round_no,
                max_rounds=max_rounds,
                llm=deps.llm,
                use_llm=state["use_llm"],
            )
        except LLMError as exc:
            errors.append(f"Verifier LLM error {claim.claim_id}: {exc}")
            draft = await evaluate_claim(
                claim=claim,
                research=research,
                skeptic=skeptic,
                executed_queries=executed,
                research_round=max_rounds,
                max_rounds=max_rounds,
                llm=deps.llm,
                use_llm=False,
            )

        force_finalize = round_no >= max_rounds
        if draft.decision == "continue_research" and not force_finalize:
            if draft.follow_up_queries_a or draft.follow_up_queries_b:
                continue_any = True
                pending.append(
                    PendingResearch(
                        claim_id=claim.claim_id,
                        queries_a=draft.follow_up_queries_a,
                        queries_b=draft.follow_up_queries_b,
                    )
                )
                ev_claim, seq = _emit(
                    {**state, "event_seq": seq},
                    deps,
                    node="verify",
                    phase=WorkflowPhase.VERIFY,
                    message=draft.continue_reason or "Additional research requested.",
                    claim_id=claim.claim_id,
                    payload={"decision": "continue_research", "round": round_no},
                )
            else:
                force_finalize = True

        if force_finalize or draft.decision == "finalize":
            stop = draft.stop_reason or "Verifier finalized."
            if force_finalize and draft.decision == "continue_research":
                stop = "Maximum research iterations reached."
                draft.verdict = draft.verdict or VerdictType.INSUFFICIENT_EVIDENCE
            result = build_verification_result(
                claim=claim,
                research=research,
                skeptic=skeptic,
                draft=draft,
                iteration_log=[],
                research_rounds_executed=round_no,
                stop_reason=stop,
            )
            new_verifications.append(result)

    verifications = list(finalized.values()) + new_verifications

    if continue_any and round_no < max_rounds:
        ev2, seq2 = _emit(
            {**state, "event_seq": seq},
            deps,
            node="verify",
            phase=WorkflowPhase.VERIFY,
            message="Verifier routed to additional research round.",
            payload={"pending_claims": [p["claim_id"] for p in pending]},
        )
        return {
            "verifications": verifications,
            "pending_research": pending,
            "events": [ev, ev2],
            "event_seq": seq2,
        }

    ev2, seq2 = _emit(
        {**state, "event_seq": seq},
        deps,
        node="verify",
        phase=WorkflowPhase.VERIFY,
        message="Verifier finalized all claims.",
        payload={
            "verdicts": [v.verdict.value for v in verifications],
            "verifications": [v.model_dump(mode="json") for v in verifications],
        },
    )
    return {
        "verifications": verifications,
        "pending_research": [],
        "events": [ev, ev2],
        "event_seq": seq2,
        "status": "verified",
    }


async def report_node(state: TruthForgeState, config: Dict[str, Any]) -> Dict[str, Any]:
    deps = get_deps(config)
    ev, seq = _emit(
        state,
        deps,
        node="report",
        phase=WorkflowPhase.REPORT,
        message="Report agent compiling final fact-check.",
    )
    if not state.get("verifications"):
        err = "Cannot generate report without verifications."
        return {"errors": [err], "status": "failed", "events": [ev], "event_seq": seq}
    try:
        request = ReportRequest(
            article_title=state.get("article_title"),
            article_text=state["article_text"],
            claims=state["claims"],
            verifications=state["verifications"],
            research=state.get("research", []),
            skeptic_results=state.get("skeptic_results", []),
        )
        report = await build_fact_check_report(request, llm=deps.llm, use_llm=state["use_llm"])
    except Exception as exc:
        err = f"Report generation failed: {exc}"
        ev2, seq2 = _emit(
            {**state, "event_seq": seq},
            deps,
            node="report",
            phase=WorkflowPhase.REPORT,
            message=err,
            payload={"error": True},
        )
        return {"errors": [err], "status": "failed", "events": [ev, ev2], "event_seq": seq2}

    ev2, seq2 = _emit(
        {**state, "event_seq": seq},
        deps,
        node="report",
        phase=WorkflowPhase.REPORT,
        message="Report agent completed structured report.",
        payload={"report_id": report.report_id},
    )
    return {
        "final_report": report,
        "status": "completed",
        "events": [ev, ev2],
        "event_seq": seq2,
    }


def route_after_extract(state: TruthForgeState) -> str:
    if state.get("status") in {"failed", "no_claims"}:
        return "end"
    return "run_research"


def route_after_verify(state: TruthForgeState) -> str:
    if state.get("pending_research"):
        return "research_again"
    if state.get("status") == "verified" and state.get("verifications"):
        return "report"
    return "end"