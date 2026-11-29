from typing import Any, Dict, List

from langgraph.graph import END, StateGraph

from app.agents.researcher import run_researcher_for_claim
from app.agents.verifier import build_verification_result, evaluate_claim
from app.config import Settings
from app.graph.state import VerifierGraphState
from app.models.research import ClaimResearchResult
from app.models.verifier import ResearchIterationLog, VerdictType
from app.tools.llm import LLMService
from app.tools.tavily import TavilySearchClient


class VerifierGraphDeps:
    def __init__(
        self,
        settings: Settings,
        llm: LLMService,
        tavily: TavilySearchClient,
    ) -> None:
        self.settings = settings
        self.llm = llm
        self.tavily = tavily


def _deps(config: Dict[str, Any]) -> VerifierGraphDeps:
    return config["configurable"]["deps"]


async def verify_node(state: VerifierGraphState, config: Dict[str, Any]) -> Dict[str, Any]:
    deps = _deps(config)
    executed = list(state["executed_queries"])
    draft = await evaluate_claim(
        claim=state["claim"],
        research=state["research"],
        skeptic=state["skeptic"],
        executed_queries=executed,
        research_round=state["research_round"],
        max_rounds=state["max_research_rounds"],
        llm=deps.llm,
        use_llm=state["use_llm"],
    )

    log_entry = ResearchIterationLog(
        round_number=state["research_round"],
        action="initial_verify" if state["research_round"] == 0 else "requested_research",
        reason=draft.continue_reason or draft.stop_reason or draft.reasoning,
        queries_a=draft.follow_up_queries_a,
        queries_b=draft.follow_up_queries_b,
    )

    if draft.decision == "finalize" or state["research_round"] >= state["max_research_rounds"]:
        stop = draft.stop_reason or "Verifier finalized."
        if state["research_round"] >= state["max_research_rounds"] and draft.decision == "continue_research":
            stop = "Maximum additional research rounds reached."
            draft.verdict = draft.verdict or VerdictType.INSUFFICIENT_EVIDENCE
            draft.decision = "finalize"
        result = build_verification_result(
            claim=state["claim"],
            research=state["research"],
            skeptic=state["skeptic"],
            draft=draft,
            iteration_log=state["iteration_log"] + [log_entry],
            research_rounds_executed=state["research_round"],
            stop_reason=stop,
        )
        return {
            "final_result": result,
            "stop_reason": stop,
            "iteration_log": [log_entry],
        }

    return {
        "pending_queries_a": draft.follow_up_queries_a,
        "pending_queries_b": draft.follow_up_queries_b,
        "continue_reason": draft.continue_reason or "Verifier requested more research.",
        "iteration_log": [log_entry],
    }


async def run_research_round(state: VerifierGraphState, config: Dict[str, Any]) -> Dict[str, Any]:
    deps = _deps(config)
    claim = state["claim"]
    queries_a: List[str] = state.get("pending_queries_a", [])
    queries_b: List[str] = state.get("pending_queries_b", [])

    ev_a, queries_run_a, _ = await run_researcher_for_claim(
        claim=claim,
        researcher="a",
        llm=deps.llm,
        tavily=deps.tavily,
        use_llm=state["use_llm"],
        max_queries=deps.settings.max_queries_per_researcher,
        max_results=deps.settings.tavily_max_results,
        fixed_queries=queries_a,
    )
    ev_b, queries_run_b, _ = await run_researcher_for_claim(
        claim=claim,
        researcher="b",
        llm=deps.llm,
        tavily=deps.tavily,
        use_llm=state["use_llm"],
        max_queries=deps.settings.max_queries_per_researcher,
        max_results=deps.settings.tavily_max_results,
        fixed_queries=queries_b,
    )

    new_rows = [
        ClaimResearchResult(
            claim_id=claim.claim_id,
            researcher="a",
            queries_executed=queries_run_a,
            evidence=ev_a,
        ),
        ClaimResearchResult(
            claim_id=claim.claim_id,
            researcher="b",
            queries_executed=queries_run_b,
            evidence=ev_b,
        ),
    ]
    merged_queries = list(queries_run_a) + list(queries_run_b)
    return {
        "research": new_rows,
        "research_round": state["research_round"] + 1,
        "executed_queries": merged_queries,
    }


def route_after_verify(state: VerifierGraphState) -> str:
    if state.get("final_result"):
        return "end"
    return "run_research"


def build_verifier_graph():
    graph = StateGraph(VerifierGraphState)
    graph.add_node("verify", verify_node)
    graph.add_node("run_research", run_research_round)
    graph.set_entry_point("verify")
    graph.add_conditional_edges(
        "verify", route_after_verify, {"run_research": "run_research", "end": END}
    )
    graph.add_edge("run_research", "verify")
    return graph.compile()


async def run_verifier_graph(
    *,
    initial_state: VerifierGraphState,
    deps: VerifierGraphDeps,
) -> VerifierGraphState:
    app = build_verifier_graph()
    config = {"configurable": {"deps": deps}}
    final = await app.ainvoke(initial_state, config=config)
    return final